"""Transactional schema bootstrap for local application state."""

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Final


class SchemaError(RuntimeError):
    """The database schema or safety state cannot be used safely."""


MIGRATIONS: Final = (
    (
        """CREATE TABLE safety_state (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            emergency_stop INTEGER NOT NULL CHECK (emergency_stop IN (0, 1)),
            automation_enabled INTEGER NOT NULL CHECK (automation_enabled IN (0, 1)),
            CHECK (emergency_stop = 0 OR automation_enabled = 0)
        ) STRICT""",
        "INSERT INTO safety_state VALUES (1, 0, 0)",
    ),
)


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, isolation_level="IMMEDIATE", timeout=1.0)
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA synchronous = FULL")
        return connection

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if not 0 <= version <= len(MIGRATIONS):
                raise SchemaError(f"Unsupported schema version: {version}")
            for next_version, statements in enumerate(MIGRATIONS[version:], start=version + 1):
                for statement in statements:
                    connection.execute(statement)
                connection.execute(f"PRAGMA user_version = {next_version}")
            self._read_stop(connection)

    @staticmethod
    def _read_stop(connection: sqlite3.Connection) -> bool:
        state = connection.execute(
            "SELECT emergency_stop, automation_enabled FROM safety_state WHERE id = 1"
        ).fetchone()
        if state not in ((0, 0), (0, 1), (1, 0)):
            raise SchemaError("Missing or invalid safety state")
        return bool(state[0])

    def emergency_stop_active(self) -> bool:
        with closing(self._connect()) as connection:
            return self._read_stop(connection)

    def engage_emergency_stop(self) -> None:
        with closing(self._connect()) as connection, connection:
            result = connection.execute(
                "UPDATE safety_state SET emergency_stop = 1, automation_enabled = 0 WHERE id = 1"
            )
            if result.rowcount != 1:
                raise SchemaError("Missing safety state")
