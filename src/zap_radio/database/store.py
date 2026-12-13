"""Transactional schema bootstrap for local application state."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from string import hexdigits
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
    (
        """ALTER TABLE safety_state ADD COLUMN commissioning_key TEXT
            CHECK (commissioning_key IS NULL OR length(commissioning_key) = 64)""",
        """ALTER TABLE safety_state ADD COLUMN stop_check_key TEXT
            CHECK (stop_check_key IS NULL OR length(stop_check_key) = 64)""",
        "UPDATE safety_state SET automation_enabled = 0",
    ),
    (
        """CREATE TABLE master_output (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            percent INTEGER NOT NULL CHECK (percent BETWEEN 0 AND 100),
            muted INTEGER NOT NULL CHECK (muted IN (0, 1))
        ) STRICT""",
        "INSERT INTO master_output VALUES (1, 100, 1)",
    ),
    (
        "UPDATE playlists SET resume=1",
        "ALTER TABLE playlists ADD COLUMN cursor_order TEXT",
        "ALTER TABLE playlists ADD COLUMN cursor_anchor INTEGER",
        """ALTER TABLE playback_history ADD COLUMN source TEXT NOT NULL DEFAULT 'music'
            CHECK(source IN ('music','announcement'))""",
        """CREATE TABLE broadcast_controls (
            id INTEGER PRIMARY KEY CHECK(id=1),
            announcement_track INTEGER REFERENCES tracks(id) ON DELETE SET NULL,
            midi_device TEXT,
            midi_family INTEGER CHECK(midi_family IN (144,176)),
            midi_channel INTEGER CHECK(midi_channel BETWEEN 0 AND 15),
            midi_control INTEGER CHECK(midi_control BETWEEN 0 AND 127),
            CHECK((midi_family IS NULL AND midi_channel IS NULL AND midi_control IS NULL)
                OR (midi_device IS NOT NULL AND midi_family IS NOT NULL
                    AND midi_channel IS NOT NULL AND midi_control IS NOT NULL))
        ) STRICT""",
        "INSERT INTO broadcast_controls(id) VALUES (1)",
    ),
    (
        """ALTER TABLE normalization_settings ADD COLUMN enabled INTEGER NOT NULL DEFAULT 1
            CHECK(enabled IN (0,1))""",
    ),
    (
        "ALTER TABLE broadcast_controls RENAME TO legacy_broadcast_controls",
        """CREATE TABLE announcements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            track_id INTEGER NOT NULL REFERENCES tracks(id) ON DELETE CASCADE,
            name TEXT NOT NULL CHECK(length(trim(name)) BETWEEN 1 AND 240)
        ) STRICT""",
        """INSERT INTO announcements(id,track_id,name)
            SELECT 1, tracks.id,
                COALESCE(NULLIF(substr(trim(tracks.title), 1, 240), ''), 'Komunikat')
            FROM legacy_broadcast_controls JOIN tracks
                ON tracks.id=legacy_broadcast_controls.announcement_track""",
        """CREATE TABLE broadcast_controls (
            id INTEGER PRIMARY KEY CHECK(id=1),
            quick_announcement INTEGER REFERENCES announcements(id) ON DELETE SET NULL,
            midi_device TEXT
        ) STRICT""",
        """INSERT INTO broadcast_controls
            SELECT 1, (SELECT id FROM announcements WHERE id=1), midi_device
            FROM legacy_broadcast_controls""",
        """CREATE TABLE midi_mappings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device TEXT NOT NULL CHECK(length(device)>0),
            family INTEGER NOT NULL CHECK(family IN (144,176)),
            channel INTEGER NOT NULL CHECK(channel BETWEEN 0 AND 15),
            control INTEGER NOT NULL CHECK(control BETWEEN 0 AND 127),
            action TEXT NOT NULL CHECK(action IN ('announce','pause','resume')),
            announcement_id INTEGER REFERENCES announcements(id) ON DELETE CASCADE,
            CHECK(action='announce' OR announcement_id IS NULL),
            UNIQUE(device,family,channel,control)
        ) STRICT""",
        """INSERT INTO midi_mappings(device,family,channel,control,action,announcement_id)
            SELECT midi_device,midi_family,midi_channel,midi_control,'announce',
                (SELECT quick_announcement FROM broadcast_controls WHERE id=1)
            FROM legacy_broadcast_controls
            WHERE midi_family IS NOT NULL AND length(midi_device)>0""",
        "DROP TABLE legacy_broadcast_controls",
    ),
)


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path

    @contextmanager
    def connect(self, *, timeout: float = 1.0) -> Iterator[sqlite3.Connection]:
        with closing(
            sqlite3.connect(self.path, isolation_level="IMMEDIATE", timeout=timeout)
        ) as conn:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA synchronous = FULL")
            yield conn

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction() as connection:
            self._migrate(connection)

    @contextmanager
    def transaction(self, *, timeout: float = 1.0) -> Iterator[sqlite3.Connection]:
        with self.connect(timeout=timeout) as connection, connection:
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
            "SELECT id, emergency_stop, automation_enabled, recovery_required, active_session,"
            " commissioning_key, stop_check_key"
            " FROM safety_state LIMIT 2"
        ).fetchall()
        if len(rows) != 1:
            raise SchemaError("Missing or invalid safety state")
        row_id, stop, automation, recovery, active_session, commissioning_key, stop_check_key = (
            rows[0]
        )
        if (
            row_id != 1
            or (stop, automation) not in ((0, 0), (0, 1), (1, 0))
            or (recovery, automation) not in ((0, 0), (0, 1), (1, 0))
            or (
                active_session is not None
                and (not isinstance(active_session, str) or len(active_session) != 32)
            )
            or any(
                key is not None and (len(key) != 64 or not all(char in hexdigits for char in key))
                for key in (commissioning_key, stop_check_key)
            )
        ):
            raise SchemaError("Missing or invalid safety state")
        return SafetySnapshot(
            emergency_stop=bool(stop),
            automation_configured=bool(automation),
            recovery_required=bool(recovery),
            session_active=active_session is not None,
            commissioning_key=commissioning_key,
            stop_check_key=stop_check_key,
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
                    commissioning_key = CASE WHEN active_session IS NOT NULL THEN NULL
                                             ELSE commissioning_key END,
                    stop_check_key = CASE WHEN active_session IS NOT NULL THEN NULL
                                          ELSE stop_check_key END,
                    active_session = ?
                    WHERE id = 1""",
                (session_id,),
            )
            return self._read_snapshot(connection)

    def engage_emergency_stop(self, session_id: str) -> SafetySnapshot:
        return self._update_owned_session(
            session_id,
            """UPDATE safety_state SET emergency_stop = 1, automation_enabled = 0,
                commissioning_key = NULL
                WHERE id = 1 AND active_session = ?""",
        )

    def acknowledge_safety_lockout(self, session_id: str) -> SafetySnapshot:
        return self._update_owned_session(
            session_id,
            """UPDATE safety_state SET emergency_stop = 0, recovery_required = 0,
                automation_enabled = 0, commissioning_key = NULL
                WHERE id = 1 AND active_session = ?""",
        )

    def save_stop_check(self, session_id: str, key: str) -> SafetySnapshot:
        return self._update_owned_session(
            session_id,
            """UPDATE safety_state SET stop_check_key = ?
                WHERE id = 1 AND emergency_stop = 1 AND active_session = ?""",
            key,
        )

    def configure_automation(self, session_id: str, key: str | None) -> SafetySnapshot:
        return self._update_owned_session(
            session_id,
            """UPDATE safety_state SET automation_enabled = ?, commissioning_key = ?
                WHERE id = 1 AND emergency_stop = 0 AND recovery_required = 0
                    AND active_session = ?""",
            int(key is not None),
            key,
        )

    def finish_safety_session(self, session_id: str) -> SafetySnapshot:
        return self._update_owned_session(
            session_id,
            "UPDATE safety_state SET active_session = NULL WHERE id = 1 AND active_session = ?",
        )

    def _update_owned_session(
        self, session_id: str, statement: str, *parameters: object
    ) -> SafetySnapshot:
        with self._safety_transaction() as connection:
            self.require_current_schema(connection)
            self._read_snapshot(connection)
            result = connection.execute(statement, (*parameters, session_id))
            if result.rowcount != 1:
                raise SchemaError("Current process does not own the active safety session")
            return self._read_snapshot(connection)
