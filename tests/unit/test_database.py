import sqlite3
from contextlib import closing

import pytest

from zap_radio.core.safety import SafetyService
from zap_radio.database import store
from zap_radio.database.store import Database, SchemaError


def test_initialize_is_repeatable_and_keeps_stop(tmp_path):
    database = Database(tmp_path / "private" / "state.sqlite3")
    database.initialize()
    safety = SafetyService(database)
    assert not safety.snapshot.emergency_stop
    assert not safety.snapshot.automation_allowed
    safety.request_stop()
    safety.request_stop()
    safety.finish()

    reopened = Database(database.path)
    reopened.initialize()
    snapshot = SafetyService(reopened).snapshot
    assert snapshot.emergency_stop
    assert not snapshot.recovery_required


def test_stop_disables_automation_atomically(tmp_path):
    database = Database(tmp_path / "state.sqlite3")
    database.initialize()
    with closing(sqlite3.connect(database.path)) as connection, connection:
        connection.execute("UPDATE safety_state SET automation_enabled = 1")
    safety = SafetyService(database)
    assert safety.snapshot.automation_allowed
    safety.request_stop()
    with closing(sqlite3.connect(database.path)) as connection, connection:
        state = connection.execute("SELECT emergency_stop, automation_enabled FROM safety_state")
        assert state.fetchone() == (1, 0)
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("UPDATE safety_state SET automation_enabled = 1")


def test_future_schema_is_rejected_without_update(tmp_path):
    database = Database(tmp_path / "state.sqlite3")
    database.initialize()
    with closing(sqlite3.connect(database.path)) as connection, connection:
        connection.execute("PRAGMA user_version = 999")
    with pytest.raises(SchemaError, match="Unsupported schema version"):
        database.initialize()
    with closing(sqlite3.connect(database.path)) as connection:
        assert connection.execute("PRAGMA user_version").fetchone() == (999,)


def test_failed_migration_rolls_back_schema_and_version(tmp_path, monkeypatch):
    database = Database(tmp_path / "state.sqlite3")
    monkeypatch.setattr(store, "MIGRATIONS", (*store.MIGRATIONS, ("INVALID SQL",)))
    with pytest.raises(sqlite3.OperationalError):
        database.initialize()
    with closing(sqlite3.connect(database.path)) as connection:
        assert connection.execute("PRAGMA user_version").fetchone() == (0,)
        assert connection.execute("SELECT name FROM sqlite_schema").fetchall() == []


def test_corrupt_database_is_preserved(tmp_path):
    database = Database(tmp_path / "state.sqlite3")
    contents = b"not a SQLite database"
    database.path.write_bytes(contents)
    with pytest.raises(sqlite3.DatabaseError):
        database.initialize()
    assert database.path.read_bytes() == contents


@pytest.mark.parametrize("stop, armed", [(1, 0), (0, 1), (0, 0)])
def test_v1_migration_preserves_stop_and_disarms_legacy_state(tmp_path, stop, armed):
    database = Database(tmp_path / "state.sqlite3")
    with closing(sqlite3.connect(database.path)) as connection, connection:
        for statement in store.MIGRATIONS[0]:
            connection.execute(statement)
        connection.execute("PRAGMA user_version = 1")
        connection.execute(
            "UPDATE safety_state SET emergency_stop = ?, automation_enabled = ?", (stop, armed)
        )
    snapshot = SafetyService(database).snapshot
    assert snapshot.storage_available
    assert snapshot.emergency_stop is bool(stop)
    assert snapshot.recovery_required is bool(armed)
    assert not snapshot.automation_allowed


def test_missing_safety_row_blocks_startup_without_recreating_it(tmp_path):
    database = Database(tmp_path / "state.sqlite3")
    database.initialize()
    with closing(sqlite3.connect(database.path)) as connection, connection:
        connection.execute("DELETE FROM safety_state")

    snapshot = SafetyService(database).snapshot
    assert snapshot.inhibited
    assert not snapshot.storage_available
    with closing(sqlite3.connect(database.path)) as connection:
        assert connection.execute("SELECT * FROM safety_state").fetchall() == []


def test_malformed_safety_row_blocks_startup(tmp_path):
    database = Database(tmp_path / "state.sqlite3")
    database.initialize()
    with closing(sqlite3.connect(database.path)) as connection, connection:
        connection.execute("PRAGMA ignore_check_constraints = ON")
        connection.execute("UPDATE safety_state SET recovery_required = 1, automation_enabled = 1")
    snapshot = SafetyService(database).snapshot
    assert snapshot.inhibited
    assert not snapshot.storage_available
