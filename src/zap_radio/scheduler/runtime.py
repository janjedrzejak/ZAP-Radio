"""Reconcile schedule decisions with a single generation of playback."""

from collections.abc import Callable, Set
from dataclasses import dataclass
from datetime import UTC, date, datetime
from math import ceil, isfinite
from typing import Protocol

from zap_radio.core.safety import SafetySnapshot
from zap_radio.scheduler.evaluator import Clock, Occurrence, PlaybackReason, ScheduleEvaluator
from zap_radio.scheduler.timetable import Timetable

HEARTBEAT_MS = 250
MAX_TICK_GAP_SECONDS = 2.0
MAX_CLOCK_DRIFT_SECONDS = 0.5


class PlaybackBackendError(RuntimeError):
    """The output adapter could not execute a command safely."""


@dataclass(frozen=True, slots=True)
class PlaybackCommand:
    generation: int
    occurrence: Occurrence
    monotonic_deadline: float


@dataclass(frozen=True, slots=True)
class OperatorSession:
    generation: int
    mode: PlaybackReason
    monotonic_deadline: float


OPERATOR_DURATIONS = {PlaybackReason.MANUAL: 10, PlaybackReason.CALIBRATION: 5}


class PlaybackPort(Protocol):
    """An adapter enforces the monotonic cutoff and rejects stale or expired commands."""

    def start(self, command: PlaybackCommand) -> None: ...
    def fade_out(self, command: PlaybackCommand) -> None: ...

    def stop(self, generation: int) -> None:
        """Synchronously silence and invalidate pending work for the generation."""
        ...


@dataclass(frozen=True, slots=True)
class ClockSample:
    utc: datetime
    monotonic: float

    def deadline(self, utc: datetime) -> float:
        return self.monotonic + (utc - self.utc).total_seconds()


class RuntimeCoordinator:
    def __init__(
        self,
        *,
        clock: Clock,
        monotonic: Callable[[], float],
        evaluator: ScheduleEvaluator,
        read_safety: Callable[[], SafetySnapshot],
        read_timetable: Callable[[], Timetable | None],
        ready_playlists: Callable[[], Set[str]],
        audio: PlaybackPort,
        continue_track: Callable[[int, bool], bool] = lambda _generation, _failed: False,
        current_track_valid: Callable[[], bool] = lambda: True,
    ) -> None:
        self._clock = clock
        self._monotonic = monotonic
        self._evaluator = evaluator
        self._read_safety = read_safety
        self._read_timetable = read_timetable
        self._ready_playlists = ready_playlists
        self._audio = audio
        self._continue_track = continue_track
        self._current_track_valid = current_track_valid
        self._last_sample: ClockSample | None = None
        self._next_deadline: float | None = None
        self._last_occurrence: tuple[date, int] | None = None
        self._active: PlaybackCommand | OperatorSession | None = None
        self._generation = 0
        self._fading = False
        self._stop_required = False
        self._emergency = False
        self._closed = False
        self.reason = PlaybackReason.AUTOMATION_DISABLED

    def _silence(self, reason: PlaybackReason) -> PlaybackReason:
        self._next_deadline = None
        if self._active is not None:
            command, self._active = self._active, None
            try:
                self._audio.stop(command.generation)
            except PlaybackBackendError:
                self._active = command
                self._stop_required = True
                self.reason = PlaybackReason.OUTPUT_STOP_FAILED
                return self.reason
            self._active = None
            self._fading = False
        self._stop_required = False
        self.reason = reason
        return reason

    def request_stop(self) -> None:
        self._emergency = True
        self._silence(PlaybackReason.STOP)

    def pause_automation(self) -> None:
        if isinstance(self._active, PlaybackCommand):
            self._silence(PlaybackReason.AUTOMATION_DISABLED)

    def can_acknowledge_lockout(self) -> bool:
        return not (self._closed or self._stop_required) and self._active is None

    def acknowledge_lockout(self) -> None:
        if self.can_acknowledge_lockout() and not self._read_safety().inhibited:
            self._emergency = False

    def validate_active_output(self) -> bool:
        """Revoke stale authorization before raising gain without issuing a new grant."""
        active = self._active
        if active is None:
            return not self._stop_required
        safety = self._read_safety()
        sample = self._observe()
        if self._closed or self._emergency or safety.inhibited or self._stop_required:
            reason = PlaybackReason.STOP if self._emergency else PlaybackReason.SAFETY_INHIBIT
        elif isinstance(sample, PlaybackReason):
            reason = sample
        elif sample.monotonic >= active.monotonic_deadline:
            reason = PlaybackReason.OUTSIDE_SLOT
        elif isinstance(active, PlaybackCommand):
            decision = self._evaluator.evaluate(
                self._read_timetable(), safety, self._ready_playlists(), observed_at=sample.utc
            )
            if decision.authorized and decision.occurrence == active.occurrence:
                if self._current_track_valid():
                    return True
                reason = PlaybackReason.PLAYLIST_UNAVAILABLE
            else:
                reason = decision.reason
        else:
            return True
        return self._silence(reason) is not PlaybackReason.OUTPUT_STOP_FAILED

    def active_countdown(self) -> tuple[str, int, int] | None:
        """Observe the current grant without reconciling or authorizing playback."""
        active = self._active
        if active is None or self._stop_required or self._emergency or self._closed:
            return None
        try:
            now = self._monotonic()
            if not isfinite(now) or (
                self._last_sample is not None and now < self._last_sample.monotonic
            ):
                return None
            milliseconds = max(0, ceil((active.monotonic_deadline - now) * 1000))
        except (OSError, OverflowError, TypeError, ValueError):
            return None
        mode = active.mode.value if isinstance(active, OperatorSession) else "scheduled"
        return mode, active.generation, milliseconds

    @property
    def operator_session(self) -> OperatorSession | None:
        return self._active if isinstance(self._active, OperatorSession) else None

    @property
    def operator_seconds(self) -> int:
        session = self.operator_session
        if session is not None and not self._stop_required:
            try:
                return max(0, ceil(session.monotonic_deadline - self._monotonic()))
            except (OSError, OverflowError, TypeError, ValueError):
                pass
        return 0

    def start_operator(
        self, mode: PlaybackReason, begin: Callable[[OperatorSession], None]
    ) -> bool:
        duration = OPERATOR_DURATIONS.get(mode)
        if (
            duration is None
            or self._closed
            or self._emergency
            or self._stop_required
            or self._read_safety().inhibited
            or self._active is not None
        ):
            return False
        sample = self._observe()
        if isinstance(sample, PlaybackReason):
            self._silence(sample)
            return False
        self._generation += 1
        session = OperatorSession(self._generation, mode, sample.monotonic + duration)
        self._active = session
        self._next_deadline = session.monotonic_deadline
        self.reason = mode
        try:
            begin(session)
        except PlaybackBackendError:
            self._silence(PlaybackReason.OUTPUT_UNAVAILABLE)
            return False
        return self._active is session

    def cancel_operator(self) -> bool:
        if self.operator_session is None:
            return False
        return self._silence(PlaybackReason.OUTPUT_ENDED) is PlaybackReason.OUTPUT_ENDED

    def resume(self) -> None:
        self._last_sample = None
        self._silence(
            PlaybackReason.STOP if self._emergency else PlaybackReason.CLOCK_DISCONTINUITY
        )

    def playback_ended(self, generation: int, *, failed: bool = False) -> None:
        if self._active is not None and self._active.generation == generation:
            command = self._active
            reason = PlaybackReason.OUTPUT_UNAVAILABLE if failed else PlaybackReason.OUTPUT_ENDED
            if self._emergency:
                reason = PlaybackReason.STOP
            continuation = (
                isinstance(command, PlaybackCommand)
                and not (self._closed or self._emergency or self._stop_required or self._fading)
                and self._continue_track(generation, failed)
            )
            if self._silence(reason) is reason and continuation:
                self.tick(continuing=command.occurrence)

    def shutdown(self) -> bool:
        self._closed = True
        return self._silence(PlaybackReason.SHUTDOWN) is PlaybackReason.SHUTDOWN

    def _observe(self) -> ClockSample | PlaybackReason:
        try:
            now = self._clock.now()
            monotonic = self._monotonic()
            if not isinstance(now, datetime) or now.utcoffset() is None or not isfinite(monotonic):
                raise ValueError("Invalid clock sample")
            sample = ClockSample(now.astimezone(UTC), monotonic)
        except (OSError, OverflowError, TypeError, ValueError):
            self._last_sample = None
            return PlaybackReason.CLOCK_UNAVAILABLE

        previous, self._last_sample = self._last_sample, sample
        if previous is not None:
            elapsed = sample.monotonic - previous.monotonic
            wall_elapsed = (sample.utc - previous.utc).total_seconds()
            if (
                not 0 <= elapsed <= MAX_TICK_GAP_SECONDS
                or wall_elapsed < 0
                or abs(wall_elapsed - elapsed) > MAX_CLOCK_DRIFT_SECONDS
            ):
                return PlaybackReason.CLOCK_DISCONTINUITY
        return sample

    def tick(self, *, continuing: Occurrence | None = None) -> PlaybackReason:
        if self._closed:
            return self._silence(PlaybackReason.SHUTDOWN)
        if self._emergency:
            return self._silence(PlaybackReason.STOP)
        safety = self._read_safety()
        if self.operator_session is not None:
            session = self.operator_session
            if safety.inhibited or self._stop_required:
                return self._silence(PlaybackReason.SAFETY_INHIBIT)
            sample = self._observe()
            if isinstance(sample, PlaybackReason):
                return self._silence(sample)
            if sample.monotonic >= session.monotonic_deadline:
                return self._silence(PlaybackReason.OUTPUT_ENDED)
            self.reason = session.mode
            return self.reason
        if not safety.automation_allowed:
            self._last_sample = None
            return self._silence(self._evaluator.evaluate(None, safety, frozenset()).reason)
        if self._stop_required:
            return self._silence(PlaybackReason.OUTPUT_UNAVAILABLE)

        if self._active is not None:
            sample = self._observe()
            if isinstance(sample, PlaybackReason):
                return self._silence(sample)
            expired = (
                sample.utc >= self._active.occurrence.ends_at
                or sample.monotonic >= self._active.monotonic_deadline
            )
            if (
                expired
                and self._silence(PlaybackReason.OUTSIDE_SLOT) is PlaybackReason.OUTPUT_STOP_FAILED
            ):
                return self.reason

        timetable = self._read_timetable()
        ready = self._ready_playlists()
        if self._emergency:
            return self._silence(PlaybackReason.STOP)
        if self._closed:
            return self._silence(PlaybackReason.SHUTDOWN)
        safety = self._read_safety()
        sample = self._observe()
        if isinstance(sample, PlaybackReason):
            return self._silence(sample)
        decision = self._evaluator.evaluate(timetable, safety, ready, observed_at=sample.utc)
        occurrence = decision.occurrence
        if not decision.authorized or occurrence is None:
            reason = self._silence(decision.reason)
            if decision.recheck_at is not None and not self._stop_required:
                self._next_deadline = sample.deadline(decision.recheck_at)
            return reason

        if self._active is not None and not self._current_track_valid():
            return self._silence(PlaybackReason.PLAYLIST_UNAVAILABLE)

        replacing = self._active is not None and self._active.occurrence != occurrence
        if (
            replacing
            and self._silence(PlaybackReason.OUTSIDE_SLOT) is PlaybackReason.OUTPUT_STOP_FAILED
        ):
            return self.reason
        if self._active is None:
            can_continue = (
                occurrence == continuing and decision.reason is PlaybackReason.SCHEDULED_PLAYBACK
            )
            if (
                self._last_occurrence is not None
                and occurrence.identity <= self._last_occurrence
                and not can_continue
            ):
                return self._silence(PlaybackReason.OCCURRENCE_RETIRED)
            self._generation += 1
            command = PlaybackCommand(
                self._generation, occurrence, sample.deadline(occurrence.ends_at)
            )
            self._active = command
            self._last_occurrence = occurrence.identity
            try:
                self._audio.start(command)
            except PlaybackBackendError:
                return self._silence(PlaybackReason.OUTPUT_UNAVAILABLE)

        command = self._active
        if command is None or self._stop_required:
            return self.reason
        if decision.reason is PlaybackReason.SCHEDULED_FADE_OUT and not self._fading:
            try:
                self._audio.fade_out(command)
            except PlaybackBackendError:
                return self._silence(PlaybackReason.OUTPUT_UNAVAILABLE)
            if self._active is not command or self._stop_required:
                return self.reason
            self._fading = True
        if decision.recheck_at is not None:
            self._next_deadline = min(
                sample.deadline(decision.recheck_at), command.monotonic_deadline
            )
        self.reason = decision.reason
        return self.reason

    def next_delay_ms(self) -> int:
        if self._next_deadline is None:
            return HEARTBEAT_MS
        try:
            delay = ceil((self._next_deadline - self._monotonic()) * 1000)
        except (OSError, OverflowError, TypeError, ValueError):
            return HEARTBEAT_MS
        return max(1, min(HEARTBEAT_MS, delay))
