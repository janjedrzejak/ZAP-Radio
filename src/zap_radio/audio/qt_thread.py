"""Own Qt Multimedia and playback deadlines in a dedicated event loop."""

from collections.abc import Callable
from concurrent.futures import Future
from functools import partial
from pathlib import Path
from threading import Lock
from time import monotonic

from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal, Slot

from zap_radio.audio.playback import GainSettings, PlaybackEngine, PlaybackGrant
from zap_radio.audio.qt_backend import QtAudioBackend
from zap_radio.audio.routing import OutputDevice
from zap_radio.scheduler.runtime import PlaybackBackendError, PlaybackCommand

MEDIA_TICK_MS = 20


class _AudioWorker(QObject):
    outputsChanged = Signal()
    bindingLost = Signal()
    playbackFinished = Signal(int, bool)
    playbackStarted = Signal(int)
    targetGainReached = Signal(int)
    playbackStatus = Signal(int, int, int, str, float, float)

    def __init__(self) -> None:
        super().__init__()
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(MEDIA_TICK_MS)
        self.timer.timeout.connect(self.tick)

    def initialize(self, clock: Callable[[], float]) -> None:
        self._clock = clock
        self._last_status_at = float("-inf")
        self.backend = QtAudioBackend()
        self.backend.setParent(self)
        self.engine = PlaybackEngine(
            self.backend, clock, self.playbackFinished.emit, self.targetGainReached.emit
        )
        self.backend.outputsChanged.connect(self.outputsChanged)
        self.backend.bindingLost.connect(self._route_lost)
        self.backend.playbackStarted.connect(self.engine.started)
        self.backend.playbackStarted.connect(self.playbackStarted)
        self.backend.playbackEnded.connect(self._media_ended)

    @Slot(object)
    def execute(self, payload: tuple[Callable[[], object], Future[object]]) -> None:
        action, result = payload
        try:
            result.set_result(action())
        except Exception as error:
            result.set_exception(error)
        finally:
            if hasattr(self, "engine"):
                self._update_timer()

    @Slot(object)
    def apply_pending_master(self, take: Callable[[], tuple[float, bool] | None]) -> None:
        state = take()
        if state is not None:
            self.engine.set_master(*state)
            self._update_timer()

    @Slot()
    def tick(self) -> None:
        self.engine.tick()
        self._update_timer()
        now = self._clock()
        if now - self._last_status_at >= 0.25:
            status = self.backend.playback_status()
            if status is not None:
                self._last_status_at = now
                self.playbackStatus.emit(*status, now, self.backend.effective_gain())

    @Slot()
    def _route_lost(self) -> None:
        self.engine.route_lost()
        self._update_timer()
        self.bindingLost.emit()

    @Slot(int, bool)
    def _media_ended(self, generation: int, failed: bool) -> None:
        self.engine.ended(generation, failed)
        self._update_timer()

    def _update_timer(self) -> None:
        if self.engine.needs_service:
            if not self.timer.isActive():
                self.timer.start()
        else:
            self.timer.stop()

    def detach(self) -> None:
        self.engine.route_lost()
        self.backend.silence_and_detach()

    def start_operator(self, identifier: bytes, grant: PlaybackGrant) -> None:
        self.backend.require_output(identifier)
        self.engine.start_grant(grant)

    def stop_with_position(self, generation: int) -> int:
        status = self.backend.playback_status()
        if status is None or status[0] != generation:
            raise PlaybackBackendError("The scheduled media position is unavailable")
        self.engine.stop(generation)
        return status[1]

    def confirm_started(self, generation: int) -> None:
        self.engine.started(generation, confirmed=True)

    def shutdown(self) -> None:
        try:
            self.engine.close()
        finally:
            self.backend.silence_and_detach()


class QtAudioThread(QObject):
    """Synchronous routing and STOP calls with asynchronous media notifications."""

    outputsChanged = Signal()
    bindingLost = Signal()
    playbackFinished = Signal(int, bool)
    playbackStarted = Signal(int)
    targetGainReached = Signal(int)
    playbackStatus = Signal(int, int, int, str, float, float)
    _execute = Signal(object)
    _master_changed = Signal(object)

    def __init__(
        self,
        resolve_source: Callable[[str], Path | None],
        read_gain: Callable[[], GainSettings],
        clock: Callable[[], float] = monotonic,
    ) -> None:
        super().__init__()
        self._resolve_source = resolve_source
        self._read_gain = read_gain
        self._master_lock = Lock()
        self._pending_master: tuple[float, bool] | None = None
        self._thread = QThread(self)
        self._worker = _AudioWorker()
        self._worker.moveToThread(self._thread)
        self._thread.finished.connect(self._worker.deleteLater)
        self._execute.connect(self._worker.execute, Qt.ConnectionType.BlockingQueuedConnection)
        self._master_changed.connect(
            self._worker.apply_pending_master, Qt.ConnectionType.QueuedConnection
        )
        self._worker.outputsChanged.connect(self.outputsChanged)
        self._worker.bindingLost.connect(self.bindingLost)
        self._worker.playbackFinished.connect(self.playbackFinished)
        self._worker.playbackStarted.connect(self.playbackStarted)
        self._worker.targetGainReached.connect(self.targetGainReached)
        self._worker.playbackStatus.connect(self.playbackStatus)
        self._thread.start()
        try:
            self._call(self._worker.initialize, clock)
        except Exception:
            self._thread.quit()
            self._thread.wait()
            raise

    def _call[T](self, action: Callable[..., T], *args: object) -> T:
        if not self._thread.isRunning():
            raise PlaybackBackendError("The audio event loop is not running")
        result: Future[T] = Future()
        self._execute.emit((partial(action, *args), result))
        return result.result()

    def outputs(self) -> tuple[OutputDevice, ...]:
        return self._call(self._worker.backend.outputs)

    def bind_muted(self, identifier: bytes) -> None:
        self._call(self._worker.backend.bind_muted, identifier)

    def silence_and_detach(self) -> None:
        self._call(self._worker.detach)

    def is_available(self) -> bool:
        return self._call(self._worker.backend.is_available)

    def start(self, command: PlaybackCommand) -> None:
        try:
            source = self._resolve_source(command.occurrence.slot.playlist_id)
        except (OSError, RuntimeError, ValueError) as error:
            self._call(self._worker.engine.close)
            raise PlaybackBackendError("Could not validate playback source") from error
        self.start_source(command, source)

    def start_source(self, command: PlaybackCommand, source: Path | None) -> None:
        try:
            levels = self._read_gain()
        except (OSError, RuntimeError, ValueError) as error:
            self._call(self._worker.engine.close)
            raise PlaybackBackendError("Could not validate playback gain") from error
        self._call(self._worker.engine.start, command, source, levels)

    def _take_master(self) -> tuple[float, bool] | None:
        with self._master_lock:
            pending, self._pending_master = self._pending_master, None
        return pending

    def set_master(self, gain: float, muted: bool) -> None:
        if muted:
            self._take_master()
            self._call(self._worker.engine.set_master, gain, muted)
            return
        if not self._thread.isRunning():
            raise PlaybackBackendError("The audio event loop is not running")
        with self._master_lock:
            notify = self._pending_master is None
            self._pending_master = gain, muted
        if notify:
            self._master_changed.emit(self._take_master)

    def fade_out(self, command: PlaybackCommand) -> None:
        self._call(self._worker.engine.fade_out, command)

    def start_operator(self, identifier: bytes, grant: PlaybackGrant) -> None:
        self._call(self._worker.start_operator, identifier, grant)

    def stop(self, generation: int) -> None:
        self._call(self._worker.engine.stop, generation)

    def stop_with_position(self, generation: int) -> int:
        return self._call(self._worker.stop_with_position, generation)

    def confirm_started(self, generation: int) -> None:
        self._call(self._worker.confirm_started, generation)

    def close(self) -> bool:
        if self._thread.isRunning():
            try:
                self._call(self._worker.shutdown)
            except PlaybackBackendError:
                return False
            finally:
                self._thread.quit()
                self._thread.wait()
        return True
