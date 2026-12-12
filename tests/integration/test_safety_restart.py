import sqlite3
import subprocess
import sys
from contextlib import closing

import pytest

from zap_radio.core.safety import SafetyService
from zap_radio.database.store import Database

INTERRUPTED_PROCESS = """
import os
import sqlite3
import sys
from pathlib import Path

from zap_radio.core.safety import SafetyService
from zap_radio.database.store import Database

database = Database(Path(sys.argv[1]))
stage = sys.argv[2]
safety = SafetyService(database)
assert safety.snapshot.automation_allowed

def interrupt_before_commit(session_id):
    connection = sqlite3.connect(database.path)
    connection.execute(
        'UPDATE safety_state SET emergency_stop = 1, automation_enabled = 0 '
        'WHERE active_session = ?',
        (session_id,),
    )
    os._exit(73)

if stage == 'before_commit':
    database.engage_emergency_stop = interrupt_before_commit
if stage != 'idle':
    safety.request_stop()
    assert safety.snapshot.emergency_stop
os._exit(73)
"""


@pytest.mark.parametrize("stage", ["idle", "before_commit", "after_commit"])
def test_interrupted_process_disarms_next_startup(tmp_path, stage):
    database = Database(tmp_path / "state.sqlite3")
    database.initialize()
    with closing(sqlite3.connect(database.path)) as connection, connection:
        connection.execute("UPDATE safety_state SET automation_enabled = 1")

    result = subprocess.run(
        [sys.executable, "-c", INTERRUPTED_PROCESS, str(database.path), stage],
        check=False,
        timeout=15,
    )
    assert result.returncode == 73
    recovery = SafetyService(database)
    assert recovery.snapshot.storage_available
    assert recovery.snapshot.recovery_required
    assert recovery.snapshot.emergency_stop is (stage == "after_commit")
    assert not recovery.snapshot.automation_allowed
    recovery.finish()

    restarted = SafetyService(database)
    assert restarted.snapshot.recovery_required
    restarted.acknowledge_lockout()
    assert not restarted.snapshot.recovery_required
    assert not restarted.snapshot.emergency_stop
    assert not restarted.snapshot.automation_allowed
    restarted.finish()
    assert restarted.snapshot.inhibited
    assert not SafetyService(database).snapshot.inhibited


def test_stale_session_cannot_clear_another_sessions_marker(tmp_path):
    database = Database(tmp_path / "state.sqlite3")
    stale = SafetyService(database)
    current = SafetyService(database)
    assert current.snapshot.recovery_required
    current.acknowledge_lockout()
    stale.finish()
    assert not stale.snapshot.storage_available
    assert SafetyService(database).snapshot.recovery_required


def test_clean_restarts_preserve_previously_valid_configuration(tmp_path):
    database = Database(tmp_path / "state.sqlite3")
    database.initialize()
    with closing(sqlite3.connect(database.path)) as connection, connection:
        connection.execute("UPDATE safety_state SET automation_enabled = 1")

    safety = SafetyService(database)
    assert safety.snapshot.automation_allowed
    safety.finish()
    assert safety.snapshot.inhibited
    assert not safety.snapshot.automation_allowed

    reopened = SafetyService(database)
    assert not reopened.snapshot.recovery_required
    assert reopened.snapshot.automation_allowed


def test_busy_sqlite_writer_keeps_marker_after_failed_stop(tmp_path):
    database = Database(tmp_path / "state.sqlite3")
    safety = SafetyService(database)
    with closing(sqlite3.connect(database.path)) as writer, writer:
        writer.execute("BEGIN IMMEDIATE")
        safety.request_stop()
        assert safety.snapshot.inhibited
        assert not safety.snapshot.storage_available
    safety.finish()

    restarted = SafetyService(database)
    assert restarted.snapshot.storage_available
    assert restarted.snapshot.recovery_required
    assert not restarted.snapshot.emergency_stop
    assert not restarted.snapshot.automation_allowed
    restarted.request_stop()
    assert restarted.snapshot.emergency_stop
