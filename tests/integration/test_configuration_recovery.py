import os
import sqlite3
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
from pathlib import Path
from threading import Barrier

import pytest

from zap_radio.core.safety import SafetyService
from zap_radio.database import recovery as recovery_module
from zap_radio.database.recovery import ConfigurationRecovery, RecoveryError, RecoveryProblem
from zap_radio.database.schedule_store import ScheduleStore
from zap_radio.database.store import MIGRATIONS, Database
from zap_radio.scheduler.timetable import CalendarException, ExceptionKind, Slot, Weekday

MONDAY = date(2026, 12, 7)
MORNING = Slot("Morning break", 540, 550, "morning")
EVENT = Slot("School event", 660, 690, "event")


@pytest.fixture
def database(tmp_path):
    profile = tmp_path / "profile"
    database = Database(profile / "radio.sqlite3")
    database.initialize()
    return database


def safety_row(database):
    with database.connect() as connection:
        return connection.execute(
            "SELECT emergency_stop, automation_enabled, recovery_required, active_session"
            " FROM safety_state"
        ).fetchone()


def test_online_backup_includes_committed_wal_but_excludes_pending_changes(database, tmp_path):
    backup = tmp_path / "configuration#1.sqlite3"
    with database.connect() as writer:
        assert writer.execute("PRAGMA journal_mode = WAL").fetchone() == ("wal",)
        writer.execute("PRAGMA wal_autocheckpoint = 0")
        store = ScheduleStore(database)
        store.replace_weekday(Weekday.MONDAY, (MORNING,))
        store.replace_exception(CalendarException(MONDAY, ExceptionKind.EVENT, (EVENT,)))
        with writer:
            writer.execute("UPDATE safety_state SET automation_enabled = 1")
        assert database.path.with_suffix(".sqlite3-wal").is_file()
        writer.execute("DELETE FROM exception_slots")
        ConfigurationRecovery(database).backup(backup)
        writer.rollback()

    snapshot = Database(backup)
    assert ScheduleStore(snapshot).read() == store.read()
    assert safety_row(snapshot) == (0, 0, 1, None)
    assert safety_row(database) == (0, 1, 0, None)
    with snapshot.connect() as connection:
        assert connection.execute("PRAGMA journal_mode").fetchone() == ("delete",)


def test_restore_keeps_current_stop_and_creates_exact_rescue(database, tmp_path):
    backups = ConfigurationRecovery(database)
    archive = tmp_path / "configuration.sqlite3"
    store = ScheduleStore(database)
    store.replace_weekday(Weekday.MONDAY, (MORNING,))
    store.replace_exception(CalendarException(MONDAY, ExceptionKind.EVENT, (EVENT,)))
    saved = store.read()
    backups.backup(archive)
    original_archive = archive.read_bytes()

    safety = SafetyService(database)
    safety.request_stop()
    safety.finish()
    store.replace_weekday(Weekday.MONDAY, ())
    store.remove_exception(MONDAY)
    previous_contents = database.path.read_bytes()
    rescue = backups.restore_offline(archive)

    assert rescue == backups.rescue_path
    assert rescue.read_bytes() == previous_contents
    assert store.read() == saved
    assert archive.read_bytes() == original_archive
    assert safety_row(database) == (1, 0, 1, None)
    restarted = SafetyService(database)
    assert restarted.snapshot.emergency_stop
    assert not restarted.snapshot.automation_allowed
    restarted.finish()


@pytest.mark.parametrize("version", [1, 2, 3, 4, 5, 6, 7])
def test_legacy_backup_is_migrated_without_editing_archive(database, tmp_path, version):
    archive = tmp_path / "legacy.sqlite3"
    with closing(sqlite3.connect(archive)) as connection, connection:
        for migration in MIGRATIONS[:version]:
            for statement in migration:
                connection.execute(statement)
        connection.execute("UPDATE safety_state SET emergency_stop = 1")
        connection.execute(f"PRAGMA user_version = {version}")
    original_archive = archive.read_bytes()

    ConfigurationRecovery(database).restore_offline(archive)

    assert archive.read_bytes() == original_archive
    assert safety_row(database) == (1, 0, 1, None)
    assert not ScheduleStore(database).read().slots_for(MONDAY)


@pytest.mark.parametrize(
    ("defect", "problem"),
    [
        ("truncated", RecoveryProblem.INVALID_COPY),
        ("DELETE FROM safety_state", RecoveryProblem.INVALID_COPY),
        ("DROP TABLE weekly_slots", RecoveryProblem.INVALID_COPY),
        ("DROP TRIGGER weekly_slots_insert_overlap", RecoveryProblem.INVALID_COPY),
        (
            "INSERT INTO calendar_exceptions VALUES ('2026-02-31', 'exam')",
            RecoveryProblem.INVALID_COPY,
        ),
        (
            "INSERT INTO exception_slots VALUES ('2026-12-07', 540, 550, 'Break', 'a', 1)",
            RecoveryProblem.INVALID_COPY,
        ),
        ("PRAGMA user_version = 999", RecoveryProblem.UNSUPPORTED_VERSION),
    ],
)
def test_restore_rejects_invalid_archive_before_replacement(database, tmp_path, defect, problem):
    archive = tmp_path / "configuration.sqlite3"
    recovery = ConfigurationRecovery(database)
    recovery.backup(archive)
    if defect == "truncated":
        archive.write_bytes(archive.read_bytes()[:512])
    else:
        with closing(sqlite3.connect(archive)) as connection, connection:
            connection.execute(defect)
    original = database.path.read_bytes()

    with pytest.raises(RecoveryError) as raised:
        recovery.restore_offline(archive)

    assert raised.value.problem is problem
    assert database.path.read_bytes() == original
    assert not recovery.rescue_path.exists()


def test_restore_can_rescue_a_corrupt_local_profile(database, tmp_path):
    archive = tmp_path / "configuration.sqlite3"
    recovery = ConfigurationRecovery(database)
    recovery.backup(archive)
    database.path.write_bytes(b"corrupt original configuration")

    rescue = recovery.restore_offline(archive)

    assert rescue.read_bytes() == b"corrupt original configuration"
    assert safety_row(database) == (0, 0, 1, None)


@pytest.mark.parametrize("failure_point", ["rescue", "active"])
def test_replace_failure_preserves_the_original_profile(
    database, tmp_path, monkeypatch, failure_point
):
    archive = tmp_path / "configuration.sqlite3"
    recovery = ConfigurationRecovery(database)
    recovery.backup(archive)
    ScheduleStore(database).replace_weekday(Weekday.MONDAY, (MORNING,))
    original = database.path.read_bytes()
    old_archive = archive.read_bytes()
    rejected = recovery.rescue_path if failure_point == "rescue" else database.path
    replace = os.replace

    def reject_one_replacement(source, target):
        if target == rejected:
            raise PermissionError("Test file is in use")
        replace(source, target)

    monkeypatch.setattr(os, "replace", reject_one_replacement)
    with pytest.raises(RecoveryError) as failed:
        recovery.restore_offline(archive)

    assert failed.value.problem is RecoveryProblem.FILE_UNAVAILABLE
    assert database.path.read_bytes() == original
    assert archive.read_bytes() == old_archive
    if failure_point == "active":
        assert recovery.rescue_path.read_bytes() == original
    assert not list(database.path.parent.glob(".zap-restore-*"))


def test_restore_rejects_unresolved_journal_and_keeps_both_files(database, tmp_path):
    archive = tmp_path / "configuration.sqlite3"
    recovery = ConfigurationRecovery(database)
    recovery.backup(archive)
    original = database.path.read_bytes()
    journal = database.path.with_suffix(".sqlite3-journal")
    journal.write_bytes(b"pending journal")

    with pytest.raises(RecoveryError) as failed:
        recovery.restore_offline(archive)

    assert failed.value.problem is RecoveryProblem.BUSY
    assert database.path.read_bytes() == original
    assert journal.read_bytes() == b"pending journal"


def test_backup_does_not_overwrite_and_invalid_source_does_not_publish(database, tmp_path):
    recovery = ConfigurationRecovery(database)
    existing = tmp_path / "existing.sqlite3"
    existing.write_bytes(b"keep")

    with pytest.raises(RecoveryError) as failed:
        recovery.backup(existing)
    assert failed.value.problem is RecoveryProblem.FILE_UNAVAILABLE
    assert existing.read_bytes() == b"keep"

    with database.transaction() as connection:
        connection.execute("DELETE FROM safety_state")
    target = tmp_path / "invalid.sqlite3"
    with pytest.raises(RecoveryError) as failed:
        recovery.backup(target)
    assert failed.value.problem is RecoveryProblem.INVALID_COPY
    assert not target.exists()


def test_backup_does_not_retry_directory_creation_when_access_is_denied(
    database, tmp_path, monkeypatch
):
    destination = tmp_path / "denied"
    destination.mkdir()
    attempts = []
    mkdir = os.mkdir
    access = os.access

    def deny_staging(path, mode=0o777, *, dir_fd=None):
        if Path(path).parent == destination:
            attempts.append(path)
            raise PermissionError("The filesystem denied directory creation")
        return mkdir(path, mode) if dir_fd is None else mkdir(path, mode, dir_fd=dir_fd)

    def report_writable(path, mode, **kwargs):
        return True if Path(path) == destination else access(path, mode, **kwargs)

    monkeypatch.setattr(os, "mkdir", deny_staging)
    monkeypatch.setattr(os, "access", report_writable)
    monkeypatch.setattr(tempfile, "TMP_MAX", 3)

    with pytest.raises(RecoveryError) as failed:
        ConfigurationRecovery(database).backup(destination / "configuration.sqlite3")

    assert failed.value.problem is RecoveryProblem.FILE_UNAVAILABLE
    assert len(attempts) == 1
    assert not list(destination.iterdir())


def test_concurrent_backups_cannot_overwrite_the_same_destination(database, tmp_path, monkeypatch):
    recovery = ConfigurationRecovery(database)
    target = tmp_path / "concurrent.sqlite3"
    ready = Barrier(2, timeout=5)
    publish = recovery_module._publish_backup

    def race(staged, destination):
        ready.wait()
        publish(staged, destination)

    def create():
        try:
            recovery.backup(target)
        except RecoveryError as error:
            return error.problem
        return "published"

    monkeypatch.setattr(recovery_module, "_publish_backup", race)
    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(lambda _: create(), range(2)))

    assert sorted(results) == [RecoveryProblem.FILE_UNAVAILABLE, "published"]
    assert safety_row(Database(target)) == (0, 0, 1, None)


def test_restore_refuses_to_replace_newer_active_configuration(database, tmp_path):
    recovery = ConfigurationRecovery(database)
    archive = tmp_path / "configuration.sqlite3"
    recovery.backup(archive)
    with database.transaction() as connection:
        connection.execute("PRAGMA user_version = 999")
    original = database.path.read_bytes()

    with pytest.raises(RecoveryError) as failed:
        recovery.restore_offline(archive)

    assert failed.value.problem is RecoveryProblem.UNSUPPORTED_VERSION
    assert database.path.read_bytes() == original
    assert not recovery.rescue_path.exists()
