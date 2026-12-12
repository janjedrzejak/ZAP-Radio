"""Persist the accepted master output preference in the operator profile."""

import sqlite3
from dataclasses import dataclass

from zap_radio.core.safety import SafetyStorageError
from zap_radio.database.store import Database, SchemaError


@dataclass(frozen=True, slots=True)
class MasterState:
    percent: int = 100
    muted: bool = True

    def __post_init__(self) -> None:
        if type(self.percent) is not int or not 0 <= self.percent <= 100:
            raise ValueError("Invalid master amplitude")
        if type(self.muted) is not bool:
            raise ValueError("Invalid mute preference")

    @property
    def gain(self) -> float:
        return self.percent / 100


def read_master(connection: sqlite3.Connection) -> MasterState:
    row = connection.execute("SELECT percent, muted FROM master_output WHERE id = 1").fetchone()
    if row is None or row[1] not in (0, 1):
        raise SchemaError("Invalid master preference")
    try:
        return MasterState(row[0], bool(row[1]))
    except ValueError as error:
        raise SchemaError("Invalid master preference") from error


class MasterStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def read(self) -> MasterState:
        try:
            with self._database.connect() as connection:
                self._database.require_current_schema(connection)
                return read_master(connection)
        except (OSError, sqlite3.Error) as error:
            raise SafetyStorageError("Could not read the master preference") from error

    def save(self, state: MasterState) -> None:
        try:
            with self._database.transaction() as connection:
                self._database.require_current_schema(connection)
                read_master(connection)
                connection.execute(
                    "UPDATE master_output SET percent = ?, muted = ? WHERE id = 1",
                    (state.percent, int(state.muted)),
                )
        except (OSError, sqlite3.Error) as error:
            raise SafetyStorageError("Could not save the master preference") from error
