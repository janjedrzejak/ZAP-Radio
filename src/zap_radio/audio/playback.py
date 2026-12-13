"""Play one authorized generation with bounded gain and a monotonic cutoff."""

from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from typing import Protocol

from zap_radio.scheduler.runtime import (
    CUTOFF_MARGIN_SECONDS,
    PlaybackBackendError,
    PlaybackCommand,
)


@dataclass(frozen=True, slots=True)
class GainSettings:
    requested: float = 0.0
    maximum: float = 0.0
    fade_in_seconds: float = 0.4


@dataclass(frozen=True, slots=True)
class PlaybackGrant:
    generation: int
    monotonic_deadline: float
    source: Path | None
    levels: GainSettings
    fade_lead_seconds: float
    position_ms: int = 0
    await_confirmation: bool = False
    latest_start: float | None = None


class MediaTransport(Protocol):
    def start_muted(self, generation: int, source: Path) -> None: ...
    def start_at_muted(self, generation: int, source: Path, position_ms: int) -> None: ...
    def set_gain(self, gain: float) -> None: ...
    def stop_muted(self) -> None: ...


@dataclass(slots=True)
class _Session:
    generation: int
    cutoff: float
    fade_at: float
    target: float
    fade_in: float
    began_at: float | None = None
    last_gain: float = 0.0
    fade_gain: float | None = None
    fade_master: float | None = None
    envelope_gain: float = 0.0
    use_master: bool = False
    await_confirmation: bool = False
    latest_start: float | None = None


class PlaybackEngine:
    def __init__(
        self,
        transport: MediaTransport,
        monotonic: Callable[[], float],
        report_finished: Callable[[int, bool], None],
        report_target_gain: Callable[[int], None] | None = None,
    ) -> None:
        self._transport = transport
        self._monotonic = monotonic
        self._report_finished = report_finished
        self._report_target_gain = report_target_gain
        self._latest_generation = 0
        self._session: _Session | None = None
        self._last_sample: float | None = None
        self._stop_pending = False
        self._master_gain = 1.0
        self._muted = False

    @property
    def needs_service(self) -> bool:
        return self._session is not None or self._stop_pending

    def _time(self) -> float:
        try:
            now = self._monotonic()
            if not isfinite(now) or (self._last_sample is not None and now < self._last_sample):
                raise ValueError("Invalid monotonic clock")
        except (OSError, OverflowError, TypeError, ValueError) as error:
            raise PlaybackBackendError("The audio deadline clock is unavailable") from error
        self._last_sample = now
        return now

    def start(self, command: PlaybackCommand, source: Path | None, levels: GainSettings) -> None:
        fade_lead = (command.occurrence.ends_at - command.occurrence.fades_at).total_seconds()
        self.start_grant(
            PlaybackGrant(
                command.generation,
                command.monotonic_deadline,
                source,
                levels,
                fade_lead,
                command.position_ms,
                command.await_confirmation,
                command.latest_start,
            ),
            use_master=True,
        )

    def set_master(self, gain: float, muted: bool) -> None:
        if type(gain) not in (int, float) or not 0 <= gain <= 1 or type(muted) is not bool:
            self._muted = True
            self.tick()
            raise PlaybackBackendError("Invalid master gain or mute state")
        self._master_gain, self._muted = gain, muted
        self.tick()

    def start_grant(self, grant: PlaybackGrant, *, use_master: bool = False) -> None:
        if grant.generation <= self._latest_generation:
            raise PlaybackBackendError("The playback generation has retired")
        self._halt()
        self._latest_generation = grant.generation
        source, levels = grant.source, grant.levels
        try:
            local_source = source is not None and source.is_absolute() and source.is_file()
        except OSError:
            local_source = False
        if not local_source:
            raise PlaybackBackendError("No current validated local track is available")
        if not (
            0 <= levels.requested <= 1
            and 0 < levels.maximum <= 1
            and isfinite(levels.fade_in_seconds)
            and levels.fade_in_seconds >= 0
            and isfinite(grant.fade_lead_seconds)
            and grant.fade_lead_seconds >= 0
        ):
            raise PlaybackBackendError("Playback gain has not been commissioned")

        cutoff = grant.monotonic_deadline - CUTOFF_MARGIN_SECONDS
        if not isfinite(cutoff) or self._time() >= cutoff:
            raise PlaybackBackendError("The playback deadline has passed")
        self._session = _Session(
            grant.generation,
            cutoff,
            cutoff - grant.fade_lead_seconds,
            min(levels.requested, levels.maximum),
            levels.fade_in_seconds,
            use_master=use_master,
            await_confirmation=grant.await_confirmation,
            latest_start=grant.latest_start,
        )
        try:
            if grant.position_ms:
                self._transport.start_at_muted(grant.generation, source, grant.position_ms)
            else:
                self._transport.start_muted(grant.generation, source)
        except RuntimeError as error:
            self._halt()
            raise PlaybackBackendError("The selected output could not start") from error

    def started(self, generation: int, *, confirmed: bool = False) -> None:
        session = self._session
        if session is not None and session.generation == generation and session.began_at is None:
            if session.await_confirmation and not confirmed:
                return
            try:
                now = self._time()
            except PlaybackBackendError:
                self._finish(generation, failed=True)
                return
            if session.latest_start is not None and now >= session.latest_start:
                self._finish(generation, failed=True)
                return
            session.began_at = now
            self.tick()

    def fade_out(self, command: PlaybackCommand) -> None:
        session = self._session
        if session is not None and session.generation == command.generation:
            try:
                session.fade_at = min(session.fade_at, self._time())
            except PlaybackBackendError:
                self._finish(command.generation, failed=True)
                return
            self.tick()

    def stop(self, generation: int) -> None:
        if self._session is not None and self._session.generation != generation:
            return
        if generation >= self._latest_generation:
            self._latest_generation = generation
            self._halt()

    def tick(self) -> None:
        session = self._session
        if session is None:
            if self._stop_pending:
                with suppress(PlaybackBackendError):
                    self._halt()
            return
        try:
            now = self._time()
            if (
                session.began_at is None
                and session.latest_start is not None
                and now >= session.latest_start
            ):
                self._finish(session.generation, failed=True)
                return
            if now < session.cutoff:
                self._apply_gain(session, now)
                return
        except RuntimeError:
            self._finish(session.generation, failed=True)
            return
        self._finish(session.generation, failed=False)

    def _apply_gain(self, session: _Session, now: float) -> None:
        if session.began_at is None:
            return
        if now >= session.fade_at:
            if session.fade_gain is None:
                session.fade_gain = session.envelope_gain
                session.fade_master = self._master_gain
            span = max(session.cutoff - session.fade_at, 0.001)
            gain = session.fade_gain * min(1.0, (session.cutoff - now) / span)
        elif session.fade_in > 0:
            gain = session.target * min(1.0, (now - session.began_at) / session.fade_in)
        else:
            gain = session.target
        session.envelope_gain = gain
        if session.use_master:
            master = self._master_gain
            if session.fade_master is not None:
                master = session.fade_master = min(master, session.fade_master)
            gain *= master
        if self._muted:
            gain = 0.0
        if gain != session.last_gain:
            self._transport.set_gain(gain)
            session.last_gain = gain
            if self._report_target_gain is not None and gain == session.target and gain > 0:
                self._report_target_gain(session.generation)

    def ended(self, generation: int, failed: bool = False) -> None:
        if self._session is not None and self._session.generation == generation:
            self._finish(generation, failed=failed)

    def route_lost(self) -> None:
        if self._session is not None:
            self._finish(self._session.generation, failed=True)

    def close(self) -> None:
        self._halt()

    def _finish(self, generation: int, *, failed: bool) -> None:
        try:
            self._halt()
        except PlaybackBackendError:
            failed = True
        self._report_finished(generation, failed)

    def _halt(self) -> None:
        self._stop_pending = self._stop_pending or self._session is not None
        self._session = None
        if self._stop_pending:
            try:
                self._transport.stop_muted()
            except RuntimeError as error:
                raise PlaybackBackendError("Could not confirm media output shutdown") from error
            self._stop_pending = False
