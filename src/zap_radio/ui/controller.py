"""Expose the foundation's persisted STOP and observed startup status to QML."""

import sqlite3

from PySide6.QtCore import Property, QObject, Signal, Slot

from zap_radio import VERSION
from zap_radio.database.store import Database, SchemaError


class ShellController(QObject):
    stateChanged = Signal()

    def __init__(self, database: Database) -> None:
        super().__init__()
        self._database = database
        self._storage_available = False
        self._stop_active = False
        try:
            database.initialize()
            self._stop_active = database.emergency_stop_active()
            self._storage_available = True
        except (OSError, sqlite3.Error, SchemaError):
            self._stop_active = True

    @Property(str, constant=True)
    def version(self) -> str:
        return VERSION

    @Property(bool, notify=stateChanged)
    def storageAvailable(self) -> bool:
        return self._storage_available

    @Property(bool, notify=stateChanged)
    def stopActive(self) -> bool:
        return self._stop_active

    @Slot()
    def requestStop(self) -> None:
        self._stop_active = True
        if self._storage_available:
            try:
                self._database.engage_emergency_stop()
            except (OSError, sqlite3.Error, SchemaError):
                self._storage_available = False
        self.stateChanged.emit()
