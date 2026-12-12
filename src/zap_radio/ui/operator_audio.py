"""Expose explicit, finite audio checks and per-output commissioning to QML."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from zap_radio.audio.playback import GainSettings, PlaybackGrant
from zap_radio.audio.routing import OutputRouteError, OutputStorageError
from zap_radio.audio.test_signal import CALIBRATION_MAX_PERCENT, write_test_signal
from zap_radio.database.audio_output import AudioOutputStore
from zap_radio.scheduler.evaluator import PlaybackReason
from zap_radio.scheduler.runtime import OperatorSession, PlaybackBackendError, RuntimeCoordinator
from zap_radio.ui.audio_output import AudioOutputControls


@dataclass(slots=True)
class Calibration:
    generation: int
    identifier: bytes
    percent: int
    target_reached: bool = False
    completed: bool = False


class OperatorAudioControls(QObject):
    stateChanged = Signal()

    def __init__(
        self,
        runtime: RuntimeCoordinator,
        output: AudioOutputControls,
        store: AudioOutputStore,
        start_audio: Callable[[bytes, PlaybackGrant], None],
        inhibited: Callable[[], bool],
        destination: Path,
    ) -> None:
        super().__init__()
        self._runtime = runtime
        self._output = output
        self._store = store
        self._start_audio = start_audio
        self._inhibited = inhibited
        self._destination = destination
        self._source: Path | None = None
        self._identifier: bytes | None = None
        self._calibration: Calibration | None = None
        self._manual_gain_generation: int | None = None
        self._limit = 0
        self._message = ""
        self._seconds = 0
        self._mode = ""
        output.stateChanged.connect(self.output_changed)
        self.output_changed()

    @Property(int, constant=True)
    def maximumTestPercent(self) -> int:
        return CALIBRATION_MAX_PERCENT

    @Property(int, notify=stateChanged)
    def calibratedPercent(self) -> int:
        return self._limit

    @Property(int, notify=stateChanged)
    def remainingSeconds(self) -> int:
        return self._seconds

    @Property(str, notify=stateChanged)
    def mode(self) -> str:
        return self._mode

    @Property(str, notify=stateChanged)
    def message(self) -> str:
        return self._message

    @Property(bool, notify=stateChanged)
    def canSave(self) -> bool:
        candidate = self._calibration
        return (
            candidate is not None
            and candidate.completed
            and not self._inhibited()
            and self._runtime.operator_session is None
            and self._identifier == candidate.identifier
        )

    @Property(int, notify=stateChanged)
    def testedPercent(self) -> int:
        return self._calibration.percent if self.canSave and self._calibration is not None else 0

    def _read_limit(self, identifier: bytes) -> int | None:
        try:
            return self._store.read_calibration(identifier) or 0
        except OutputStorageError:
            self._message = "storage_error"
            self._limit = 0
            return None

    def scheduled_gain(self) -> GainSettings:
        identifier = self._output.ready_identifier()
        limit = self._store.read_calibration(identifier) if identifier is not None else None
        gain = (limit or 0) / 100
        return GainSettings(requested=gain, maximum=gain)

    @Slot()
    def output_changed(self) -> None:
        identifier = self._output.ready_identifier()
        if identifier != self._identifier:
            self._calibration = None
            if self._runtime.operator_session is not None:
                self._runtime.cancel_operator()
                self._message = "interrupted"
            elif self._message != "interrupted":
                self._message = ""
            self._identifier = identifier
            self._limit = (self._read_limit(identifier) or 0) if identifier is not None else 0
        self.refresh()
        self.stateChanged.emit()

    def refresh(self) -> None:
        session = self._runtime.operator_session
        seconds = self._runtime.operator_seconds
        mode = session.mode.value if session is not None and seconds else ""
        if (mode, seconds) != (self._mode, self._seconds):
            if self._mode and not mode and self._message == "":
                self._calibration = None
                self._message = "interrupted"
            self._mode, self._seconds = mode, seconds
            self.stateChanged.emit()

    def _start(self, mode: PlaybackReason, percent: int = 0) -> None:
        if self._runtime.operator_session is not None:
            return
        self._calibration = None
        self._manual_gain_generation = None
        identifier = self._output.ready_identifier()
        self._message = "unavailable"
        if identifier is not None and not self._inhibited():
            saved = self._read_limit(identifier)
            if saved is not None:
                self._limit = saved
                if mode is PlaybackReason.MANUAL and saved == 0:
                    self._message = "needs_calibration"
                else:
                    level = saved if mode is PlaybackReason.MANUAL else percent
                    self._begin(mode, identifier, level)
        self.refresh()
        self.stateChanged.emit()

    def _begin(self, mode: PlaybackReason, identifier: bytes, percent: int) -> None:
        def begin(session: OperatorSession) -> None:
            if mode is PlaybackReason.CALIBRATION:
                self._calibration = Calibration(session.generation, identifier, percent)
            try:
                if self._source is None:
                    self._source = write_test_signal(self._destination)
                gain = percent / 100
                self._start_audio(
                    identifier,
                    PlaybackGrant(
                        session.generation,
                        session.monotonic_deadline,
                        self._source,
                        GainSettings(requested=gain, maximum=gain),
                        fade_lead_seconds=0.4,
                    ),
                )
            except (OSError, OutputRouteError) as error:
                raise PlaybackBackendError("The test signal could not start") from error

        if self._runtime.start_operator(mode, begin):
            self._message = ""
        else:
            self._calibration = None

    @Slot(int)
    def startCalibration(self, percent: int) -> None:
        if type(percent) is int and 1 <= percent <= CALIBRATION_MAX_PERCENT:
            self._start(PlaybackReason.CALIBRATION, percent)

    @Slot()
    def startManual(self) -> None:
        self._start(PlaybackReason.MANUAL)

    @Slot()
    def cancel(self) -> None:
        self._calibration = None
        self._message = "cancelled" if self._runtime.cancel_operator() else "interrupted"
        self.refresh()
        self.stateChanged.emit()

    def lockout(self) -> None:
        self._calibration = None
        self._message = ""
        self.refresh()
        self.stateChanged.emit()

    @Slot(int)
    def target_reached(self, generation: int) -> None:
        if self._calibration is not None and self._calibration.generation == generation:
            self._calibration.target_reached = True
        session = self._runtime.operator_session
        if (
            session is not None
            and session.generation == generation
            and session.mode is PlaybackReason.MANUAL
        ):
            self._manual_gain_generation = generation

    def manual_check_at_gain(self) -> bool:
        session = self._runtime.operator_session
        return (
            session is not None
            and session.mode is PlaybackReason.MANUAL
            and session.generation == self._manual_gain_generation
            and self._runtime.operator_seconds > 1
        )

    def finished(self, generation: int, failed: bool) -> None:
        session = self._runtime.operator_session
        if session is None or session.generation != generation:
            return
        candidate = self._calibration
        if failed or self._inhibited():
            self._calibration = None
            self._message = "interrupted"
        elif candidate is not None and candidate.target_reached:
            candidate.completed = True
            self._message = "confirm_limit"
        else:
            self._calibration = None
            self._message = "finished" if candidate is None else "interrupted"

    @Slot(int)
    def saveCalibration(self, percent: int) -> None:
        candidate = self._calibration
        if (
            not self.canSave
            or candidate is None
            or candidate.percent != percent
            or candidate.identifier != self._output.ready_identifier()
        ):
            return
        try:
            self._store.save_calibration(candidate.identifier, candidate.percent)
        except OutputStorageError:
            self._message = "storage_error"
            self._limit = 0
        else:
            self._limit = candidate.percent
            self._calibration = None
            self._message = "limit_saved"
        self.stateChanged.emit()
