"""Expose the application's safety decisions to QML."""

from PySide6.QtCore import Property, QObject, Qt, QTimer, Signal, Slot

from zap_radio import VERSION
from zap_radio.core.safety import SafetyService
from zap_radio.scheduler.evaluator import PlaybackReason
from zap_radio.scheduler.runtime import RuntimeCoordinator
from zap_radio.ui.air_queue import AirQueueModel
from zap_radio.ui.audio_output import AudioOutputControls
from zap_radio.ui.broadcast import BroadcastControls
from zap_radio.ui.commissioning import CommissioningControls
from zap_radio.ui.dashboard import DashboardControls
from zap_radio.ui.library import LibraryControls
from zap_radio.ui.master import MasterControls
from zap_radio.ui.operator_audio import OperatorAudioControls
from zap_radio.ui.schedule import ScheduleControls


class ShellController(QObject):
    stateChanged = Signal()

    def __init__(
        self,
        safety: SafetyService,
        runtime: RuntimeCoordinator | None = None,
        audio_output: AudioOutputControls | None = None,
        operator_audio: OperatorAudioControls | None = None,
        library: LibraryControls | None = None,
        dashboard: DashboardControls | None = None,
        schedule: ScheduleControls | None = None,
        commissioning: CommissioningControls | None = None,
        master: MasterControls | None = None,
        broadcast: BroadcastControls | None = None,
        air_queue: AirQueueModel | None = None,
    ) -> None:
        super().__init__()
        self._safety = safety
        self._runtime = runtime
        self._audio_output = audio_output
        self._operator_audio = operator_audio
        self._library = library
        self._dashboard = dashboard
        self._schedule = schedule
        self._commissioning = commissioning
        self._master = master
        self._broadcast = broadcast
        self._air_queue = air_queue
        if master is not None:
            master.changed.connect(self.stateChanged)
        if commissioning is not None:
            commissioning.changed.connect(self.stateChanged)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self.refresh_runtime)

    def refresh_runtime(self) -> None:
        if self._runtime is None:
            return
        if self._commissioning is not None:
            self._commissioning.refresh()
        previous = self._runtime.reason
        if self._runtime.tick() != previous:
            self.stateChanged.emit()
        if self._operator_audio is not None:
            self._operator_audio.refresh()
        if self._library is not None:
            self._library.refresh()
        if self._dashboard is not None:
            self._dashboard.refresh()
        if self._broadcast is not None:
            self._broadcast.refresh()
        if self._air_queue is not None:
            self._air_queue.refresh()
        self._timer.start(self._runtime.next_delay_ms())

    def close_runtime(self) -> bool:
        self._timer.stop()
        return self._runtime is None or self._runtime.shutdown()

    @Property(str, constant=True)
    def version(self) -> str:
        return VERSION

    @Property(QObject, constant=True)
    def master(self) -> MasterControls | None:
        return self._master

    @Property(QObject, constant=True)
    def broadcast(self) -> BroadcastControls | None:
        return self._broadcast

    @Property(QObject, constant=True)
    def airQueue(self) -> AirQueueModel | None:
        return self._air_queue

    @Property(QObject, constant=True)
    def audioOutput(self) -> AudioOutputControls | None:
        return self._audio_output

    @Property(QObject, constant=True)
    def operatorAudio(self) -> OperatorAudioControls | None:
        return self._operator_audio

    @Property(QObject, constant=True)
    def library(self) -> LibraryControls | None:
        return self._library

    @Property(QObject, constant=True)
    def dashboard(self) -> DashboardControls | None:
        return self._dashboard

    @Property(QObject, constant=True)
    def schedule(self) -> ScheduleControls | None:
        return self._schedule

    @Property(QObject, constant=True)
    def commissioning(self) -> CommissioningControls | None:
        return self._commissioning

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
    def automationAllowed(self) -> bool:
        snapshot = (
            self._commissioning.runtime_safety()
            if self._commissioning is not None
            else self._safety.snapshot
        )
        return snapshot.automation_allowed

    @Property(bool, notify=stateChanged)
    def recoveryRequired(self) -> bool:
        return self._safety.snapshot.recovery_required

    @Property(bool, notify=stateChanged)
    def canReleaseStop(self) -> bool:
        return (
            self._runtime is not None
            and self._runtime.can_acknowledge_lockout()
            and self.storageAvailable
            and (self.stopSaved or self.recoveryRequired)
        )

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
            if self._operator_audio is not None:
                self._operator_audio.finished(generation, failed)
            self._runtime.playback_ended(generation, failed=failed)
            if self._operator_audio is not None:
                self._operator_audio.refresh()
            if self._library is not None:
                self._library.refresh()
            if self._dashboard is not None:
                self._dashboard.refresh()
            if self._broadcast is not None:
                self._broadcast.refresh()
            if self._air_queue is not None:
                self._air_queue.refresh()
            if self._runtime.reason != previous:
                self.stateChanged.emit()

    @Slot(int)
    def playback_started(self, generation: int) -> None:
        previous = self._runtime.reason if self._runtime is not None else None
        if self._library is not None:
            self._library.playback_started(generation)
        if self._broadcast is not None:
            self._broadcast.refresh()
        if self._runtime is not None and self._runtime.reason != previous:
            self.stateChanged.emit()

    @Slot()
    def requestStop(self) -> None:
        tested = self._commissioning.stop_test_candidate() if self._commissioning else None
        if self._runtime is not None:
            self._runtime.request_stop()
        self._safety.request_stop()
        if self._commissioning is not None:
            self._commissioning.confirm_stop_test(tested)
        if self._operator_audio is not None:
            self._operator_audio.lockout()
        if self._library is not None:
            self._library.refresh()
        if self._dashboard is not None:
            self._dashboard.refresh()
        if self._broadcast is not None:
            self._broadcast.refresh()
        if self._air_queue is not None:
            self._air_queue.refresh()
        self.stateChanged.emit()

    @Slot()
    def releaseStop(self) -> None:
        if self.canReleaseStop and self._runtime is not None:
            self._safety.acknowledge_lockout()
            self._runtime.acknowledge_lockout()
            self.refresh_runtime()
        self.stateChanged.emit()
