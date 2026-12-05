"""Expose the application's safety decisions to QML."""

from PySide6.QtCore import Property, QObject, Qt, QTimer, Signal, Slot

from zap_radio import VERSION
from zap_radio.core.safety import SafetyService
from zap_radio.scheduler.evaluator import PlaybackReason
from zap_radio.scheduler.runtime import RuntimeCoordinator
from zap_radio.ui.audio_output import AudioOutputControls


class ShellController(QObject):
    stateChanged = Signal()

    def __init__(
        self,
        safety: SafetyService,
        runtime: RuntimeCoordinator | None = None,
        audio_output: AudioOutputControls | None = None,
    ) -> None:
        super().__init__()
        self._safety = safety
        self._runtime = runtime
        self._audio_output = audio_output
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self.refresh_runtime)

    def refresh_runtime(self) -> None:
        if self._runtime is None:
            return
        previous = self._runtime.reason
        if self._runtime.tick() != previous:
            self.stateChanged.emit()
        self._timer.start(self._runtime.next_delay_ms())

    def close_runtime(self) -> bool:
        self._timer.stop()
        return self._runtime is None or self._runtime.shutdown()

    @Property(str, constant=True)
    def version(self) -> str:
        return VERSION

    @Property(QObject, constant=True)
    def audioOutput(self) -> AudioOutputControls | None:
        return self._audio_output

    @Property(bool, notify=stateChanged)
    def storageAvailable(self) -> bool:
        return self._safety.snapshot.storage_available

    @Property(bool, notify=stateChanged)
    def stopActive(self) -> bool:
        return self._safety.snapshot.inhibited

    @Property(bool, notify=stateChanged)
    def stopSaved(self) -> bool:
        return self._safety.snapshot.emergency_stop

    @Property(bool, notify=stateChanged)
    def recoveryRequired(self) -> bool:
        return self._safety.snapshot.recovery_required

    @Property(str, notify=stateChanged)
    def scheduleReason(self) -> str:
        reason = (
            self._runtime.reason
            if self._runtime is not None
            else PlaybackReason.AUTOMATION_DISABLED
        )
        return reason.value

    @Slot(int, bool)
    def playback_finished(self, generation: int, failed: bool) -> None:
        if self._runtime is not None:
            previous = self._runtime.reason
            self._runtime.playback_ended(generation, failed=failed)
            if self._runtime.reason != previous:
                self.stateChanged.emit()

    @Slot()
    def requestStop(self) -> None:
        if self._runtime is not None:
            self._runtime.request_stop()
        self._safety.request_stop()
        self.stateChanged.emit()
