"""Accept master output commands and serialize preference writes off the GUI loop."""

from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import suppress
from dataclasses import replace
from math import log10

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from zap_radio.core.safety import SafetyStorageError
from zap_radio.database.master import MasterState, MasterStore
from zap_radio.scheduler.runtime import PlaybackBackendError


class MasterControls(QObject):
    changed = Signal()

    def __init__(
        self,
        store: MasterStore,
        apply: Callable[[float, bool], None],
        on_muted: Callable[[], None],
        on_fault: Callable[[], None],
    ) -> None:
        super().__init__()
        self._store = store
        self._apply = apply
        self._on_muted = on_muted
        self._on_fault = on_fault
        self._accepted = self._desired = MasterState()
        self._revision = 0
        self._failed = False
        self._job: Future | None = None
        self._writer = ThreadPoolExecutor(max_workers=1, thread_name_prefix="master-settings")
        self._timer = QTimer(self)
        self._timer.setInterval(45)
        self._timer.timeout.connect(self._poll)
        try:
            self._accepted = self._desired = store.read()
            self._apply(self._accepted.gain, self._accepted.muted)
        except (SafetyStorageError, PlaybackBackendError):
            self._fault()

    @Property(int, notify=changed)
    def percent(self) -> int:
        return self._accepted.percent

    @Property(int, notify=changed)
    def requestedPercent(self) -> int:
        return self._accepted.percent if self._failed else self._desired.percent

    @Property(str, notify=changed)
    def decibels(self) -> str:
        gain = self._accepted.gain
        return f"{20 * log10(gain):.1f}".replace(".", ",").replace("-", "−") if gain else "−∞"

    @Property(bool, notify=changed)
    def muted(self) -> bool:
        return self._accepted.muted

    @Property(bool, notify=changed)
    def failed(self) -> bool:
        return self._failed

    @Property(bool, notify=changed)
    def pending(self) -> bool:
        return self._job is not None or self._timer.isActive()

    def _fault(self) -> None:
        self._failed = True
        self._timer.stop()
        self._accepted = replace(self._accepted, muted=True)
        with suppress(PlaybackBackendError):
            self._apply(self._accepted.gain, True)
        self._on_fault()
        self.changed.emit()

    def _request(self, state: MasterState) -> None:
        if self._failed or state == self._desired:
            return
        self._desired = state
        self._revision += 1
        if not self._timer.isActive():
            self._timer.start()
        self.changed.emit()

    @Slot(int)
    def setPercent(self, percent: int) -> None:
        if 0 <= percent <= 100:
            self._request(replace(self._desired, percent=percent))

    @Slot()
    def toggleMute(self) -> None:
        if self._failed:
            return
        muted = not self._desired.muted
        if muted:
            try:
                self._apply(self._accepted.gain, True)
            except PlaybackBackendError:
                self._fault()
                return
            self._accepted = replace(self._accepted, muted=True)
            self._on_muted()
        self._request(replace(self._desired, muted=muted))

    def _write(self, revision: int, state: MasterState) -> tuple[int, MasterState]:
        self._store.save(state)
        return revision, state

    def _poll(self) -> None:
        if self._job is None:
            self._job = self._writer.submit(self._write, self._revision, self._desired)
            return
        if not self._job.done():
            return
        job, self._job = self._job, None
        try:
            revision, state = job.result()
            if revision != self._revision:
                self._job = self._writer.submit(self._write, self._revision, self._desired)
                return
            self._apply(state.gain, state.muted)
        except (SafetyStorageError, PlaybackBackendError):
            self._fault()
            return
        self._timer.stop()
        self._accepted = state
        self.changed.emit()

    def finish(self) -> None:
        """Flush the final pending preference once the runtime has stopped."""
        pending = self.pending
        self._timer.stop()
        try:
            saved_revision = self._job.result()[0] if self._job is not None else -1
            if pending and not self._failed and saved_revision != self._revision:
                self._store.save(self._desired)
        except SafetyStorageError:
            self._fault()
        finally:
            self._writer.shutdown()
