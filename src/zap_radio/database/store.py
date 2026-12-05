"""Transactional schema bootstrap for local application state."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Final

from zap_radio.core.safety import SafetySnapshot, SafetyStorageError
from zap_radio.database.library_schema import CACHE_MIGRATION, CATALOG_MIGRATION, PLAYLIST_MIGRATION
from zap_radio.database.schedule_schema import SCHEDULE_MIGRATION


class SchemaError(SafetyStorageError):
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
    (
        """ALTER TABLE safety_state ADD COLUMN active_session TEXT
            CHECK (active_session IS NULL OR length(active_session) = 32)""",
        """ALTER TABLE safety_state ADD COLUMN recovery_required INTEGER NOT NULL DEFAULT 0
            CHECK (recovery_required IN (0, 1))
            CHECK (recovery_required = 0 OR automation_enabled = 0)""",
        """UPDATE safety_state SET recovery_required = 1, automation_enabled = 0
            WHERE automation_enabled = 1""",
    ),
    SCHEDULE_MIGRATION,
    (
        """CREATE TABLE audio_output_selection (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            device_id BLOB NOT NULL CHECK (length(device_id) > 0)
        ) STRICT""",
    ),
    (
        """ALTER TABLE audio_output_selection ADD COLUMN calibrated_percent INTEGER
            CHECK (calibrated_percent BETWEEN 1 AND 10)""",
    ),
    CATALOG_MIGRATION,
    CACHE_MIGRATION,
    PLAYLIST_MIGRATION,
)


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.path, isolation_level="IMMEDIATE", timeout=1.0)) as conn:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA synchronous = FULL")
            yield conn

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction() as connection:
            self._migrate(connection)

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self.connect() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            yield connection

    @staticmethod
    def require_current_schema(connection: sqlite3.Connection) -> None:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version != len(MIGRATIONS):
            raise SchemaError(f"Unsupported schema version: {version}")

    def _migrate(self, connection: sqlite3.Connection) -> None:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if not 0 <= version <= len(MIGRATIONS):
            raise SchemaError(f"Unsupported schema version: {version}")
        for next_version, statements in enumerate(MIGRATIONS[version:], start=version + 1):
            for statement in statements:
                connection.execute(statement)
            connection.execute(f"PRAGMA user_version = {next_version}")
        self._read_snapshot(connection)

    @staticmethod
    def _read_snapshot(connection: sqlite3.Connection) -> SafetySnapshot:
        rows = connection.execute(
            "SELECT id, emergency_stop, automation_enabled, recovery_required, active_session"
            " FROM safety_state LIMIT 2"
        ).fetchall()
        if len(rows) != 1:
            raise SchemaError("Missing or invalid safety state")
        row_id, stop, automation, recovery, active_session = rows[0]
        if (
            row_id != 1
            or (stop, automation) not in ((0, 0), (0, 1), (1, 0))
            or (recovery, automation) not in ((0, 0), (0, 1), (1, 0))
            or (
                active_session is not None
                and (not isinstance(active_session, str) or len(active_session) != 32)
            )
        ):
            raise SchemaError("Missing or invalid safety state")
        return SafetySnapshot(
            emergency_stop=bool(stop),
            automation_configured=bool(automation),
            recovery_required=bool(recovery),
            session_active=active_session is not None,
        )

    @contextmanager
    def _safety_transaction(self) -> Iterator[sqlite3.Connection]:
        try:
            with self.transaction() as connection:
                yield connection
        except (OSError, sqlite3.Error) as error:
            raise SafetyStorageError("Safety state could not be saved or validated") from error

    def start_safety_session(self, session_id: str) -> SafetySnapshot:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise SafetyStorageError("Safety data directory is unavailable") from error
        with self._safety_transaction() as connection:
            self._migrate(connection)
            connection.execute(
                """UPDATE safety_state SET
                    recovery_required = CASE WHEN active_session IS NOT NULL THEN 1
                                             ELSE recovery_required END,
                    automation_enabled = CASE WHEN active_session IS NOT NULL THEN 0
                                              ELSE automation_enabled END,
                    active_session = ?
                    WHERE id = 1""",
                (session_id,),
            )
            return self._read_snapshot(connection)

    def engage_emergency_stop(self, session_id: str) -> SafetySnapshot:
        return self._update_owned_session(
            session_id,
            """UPDATE safety_state SET emergency_stop = 1, automation_enabled = 0
                WHERE id = 1 AND active_session = ?""",
        )

    def acknowledge_safety_lockout(self, session_id: str) -> SafetySnapshot:
        return self._update_owned_session(
            session_id,
            """UPDATE safety_state SET emergency_stop = 0, recovery_required = 0,
                automation_enabled = 0 WHERE id = 1 AND active_session = ?""",
        )

    def finish_safety_session(self, session_id: str) -> SafetySnapshot:
        return self._update_owned_session(
            session_id,
            "UPDATE safety_state SET active_session = NULL WHERE id = 1 AND active_session = ?",
        )

    def _update_owned_session(self, session_id: str, statement: str) -> SafetySnapshot:
        with self._safety_transaction() as connection:
            self.require_current_schema(connection)
            self._read_snapshot(connection)
            result = connection.execute(statement, (session_id,))
            if result.rowcount != 1:
                raise SchemaError("Current process does not own the active safety session")
            return self._read_snapshot(connection)
