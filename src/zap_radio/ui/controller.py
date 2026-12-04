"""Expose the application's safety decisions to QML."""

from PySide6.QtCore import Property, QObject, Signal, Slot

from zap_radio import VERSION
from zap_radio.core.safety import SafetyService


class ShellController(QObject):
    stateChanged = Signal()

    def __init__(self, safety: SafetyService) -> None:
        super().__init__()
        self._safety = safety

    @Property(str, constant=True)
    def version(self) -> str:
        return VERSION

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

    @Slot()
    def requestStop(self) -> None:
        self._safety.request_stop()
        self.stateChanged.emit()
