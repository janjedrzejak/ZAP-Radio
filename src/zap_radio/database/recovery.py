"""Verified snapshots and exclusive replacement of a local configuration."""

import os
import shutil
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from enum import StrEnum
from pathlib import Path
from time import monotonic
from uuid import uuid4

from zap_radio.database.master import read_master
from zap_radio.database.schedule_store import ScheduleStorageError, ScheduleStore
from zap_radio.database.store import MIGRATIONS, Database, SchemaError


class RecoveryProblem(StrEnum):
    INVALID_COPY = "invalid_copy"
    UNSUPPORTED_VERSION = "unsupported_version"
    FILE_UNAVAILABLE = "file_unavailable"
    BUSY = "busy"


class RecoveryError(RuntimeError):
    def __init__(self, problem: RecoveryProblem) -> None:
        super().__init__(problem.value)
        self.problem = problem


@contextmanager
def _staging_directory(parent: Path, prefix: str) -> Iterator[Path]:
    directory = parent / f"{prefix}{uuid4().hex[:12]}"
    # tempfile can retry access denied on Windows despite the directory's NTFS permissions.
    directory.mkdir(mode=0o700)
    try:
        yield directory
    finally:
        shutil.rmtree(directory, ignore_errors=True)


def _read_only(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=1.0)


def _copy_database(source: Path, destination: Path) -> None:
    deadline = monotonic() + 10

    def limit_copy(status: int, remaining: int, total: int) -> None:
        if status != sqlite3.SQLITE_DONE and monotonic() >= deadline:
            raise RecoveryError(RecoveryProblem.BUSY)

    with closing(_read_only(source)) as origin, closing(sqlite3.connect(destination)) as target:
        target.execute("PRAGMA synchronous = FULL")
        origin.backup(target, pages=64, progress=limit_copy, sleep=0.05)


def _schema(connection: sqlite3.Connection) -> list[tuple]:
    return connection.execute(
        "SELECT type, name, tbl_name, sql FROM sqlite_schema"
        " WHERE name NOT GLOB 'sqlite_*' ORDER BY type, name"
    ).fetchall()


def _validate_schema(connection: sqlite3.Connection) -> None:
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version == 0:
        raise RecoveryError(RecoveryProblem.INVALID_COPY)
    if not 1 <= version <= len(MIGRATIONS):
        raise RecoveryError(RecoveryProblem.UNSUPPORTED_VERSION)
    with closing(sqlite3.connect(":memory:")) as reference:
        for migration in MIGRATIONS[:version]:
            for statement in migration:
                reference.execute(statement)
        if _schema(connection) != _schema(reference):
            raise RecoveryError(RecoveryProblem.INVALID_COPY)
    if (
        connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
        or connection.execute("PRAGMA foreign_key_check").fetchone() is not None
    ):
        raise RecoveryError(RecoveryProblem.INVALID_COPY)


def _stage_configuration(path: Path, *, preserve_stop: bool) -> None:
    database = Database(path)
    try:
        with database.connect() as connection:
            connection.execute("PRAGMA trusted_schema = OFF")
            _validate_schema(connection)
            connection.execute("PRAGMA journal_mode = DELETE")
        database.initialize()
        ScheduleStore(database).read()
        with database.transaction() as connection:
            read_master(connection)
            connection.execute("UPDATE master_output SET muted = 1 WHERE id = 1")
            connection.execute(
                """UPDATE safety_state
                    SET emergency_stop = MAX(emergency_stop, ?), automation_enabled = 0,
                        active_session = NULL, recovery_required = 1,
                        commissioning_key = NULL, stop_check_key = NULL
                    WHERE id = 1""",
                (int(preserve_stop),),
            )
    except (sqlite3.Error, ScheduleStorageError, SchemaError) as error:
        raise RecoveryError(RecoveryProblem.INVALID_COPY) from error


def _has_sidecars(path: Path) -> bool:
    suffixes = ("-wal", "-shm", "-journal")
    return any(path.with_name(path.name + suffix).exists() for suffix in suffixes)


def _validate_archive_file(path: Path) -> None:
    if not path.is_file() or _has_sidecars(path):
        raise RecoveryError(RecoveryProblem.INVALID_COPY)
    with path.open("rb") as archive:
        header = archive.read(20)
        # A standalone archive uses rollback journal format, including older copies.
        if not header.startswith(b"SQLite format 3\x00") or header[18:20] != b"\x01\x01":
            raise RecoveryError(RecoveryProblem.INVALID_COPY)


def _publish_backup(staged: Path, destination: Path) -> None:
    if os.name == "nt":
        os.rename(staged, destination)  # On Windows rename fails if the destination now exists.
    else:
        os.link(staged, destination)


def _saved_stop(path: Path) -> bool:
    try:
        with closing(_read_only(path)) as connection:
            connection.execute("PRAGMA trusted_schema = OFF")
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version > len(MIGRATIONS):
                raise RecoveryError(RecoveryProblem.UNSUPPORTED_VERSION)
            row = connection.execute("SELECT emergency_stop FROM safety_state WHERE id = 1")
            return row.fetchone() == (1,)
    except sqlite3.Error:
        return False  # The staged restore always latches recovery, even with no readable STOP.


class ConfigurationRecovery:
    def __init__(self, database: Database) -> None:
        self._active = database.path.absolute()
        self.rescue_path = self._active.with_name(f"{self._active.stem}.pre-restore.sqlite3")

    def backup(self, destination: Path) -> None:
        """Publish a validated snapshot while the application can still use the profile."""
        try:
            destination = destination.resolve()
            protected = (self._active.resolve(), self.rescue_path.resolve())
            if destination.exists() or destination in protected:
                raise RecoveryError(RecoveryProblem.FILE_UNAVAILABLE)
            if not self._active.is_file():
                raise RecoveryError(RecoveryProblem.INVALID_COPY)
            with _staging_directory(destination.parent, ".zap-backup-") as workspace:
                staged = workspace / "configuration.sqlite3"
                _copy_database(self._active, staged)
                _stage_configuration(staged, preserve_stop=False)
                _publish_backup(staged, destination)
        except sqlite3.DatabaseError as error:
            raise RecoveryError(RecoveryProblem.INVALID_COPY) from error
        except RecoveryError:
            raise
        except (OSError, RuntimeError) as error:
            raise RecoveryError(RecoveryProblem.FILE_UNAVAILABLE) from error

    def restore_offline(self, source: Path) -> Path | None:
        """Replace the profile under the instance lock after all profile users stop."""
        try:
            source = source.resolve(strict=True)
            if source in (self._active.resolve(), self.rescue_path.resolve()):
                raise RecoveryError(RecoveryProblem.INVALID_COPY)
            _validate_archive_file(source)
            if self._active.is_symlink():
                raise RecoveryError(RecoveryProblem.FILE_UNAVAILABLE)
            if _has_sidecars(self._active) or _has_sidecars(self.rescue_path):
                raise RecoveryError(RecoveryProblem.BUSY)
            with _staging_directory(self._active.parent, ".zap-restore-") as workspace:
                staged = workspace / "configuration.sqlite3"
                _copy_database(source, staged)
                had_profile = self._active.exists()
                _stage_configuration(
                    staged, preserve_stop=had_profile and _saved_stop(self._active)
                )
                if had_profile:
                    if _has_sidecars(self._active):
                        raise RecoveryError(RecoveryProblem.BUSY)
                    rescued = workspace / "original.sqlite3"
                    shutil.copyfile(self._active, rescued)
                    with rescued.open("r+b") as backup_file:
                        os.fsync(backup_file.fileno())
                    os.replace(rescued, self.rescue_path)
                os.replace(staged, self._active)
                return self.rescue_path if had_profile else None
        except sqlite3.DatabaseError as error:
            raise RecoveryError(RecoveryProblem.INVALID_COPY) from error
        except RecoveryError:
            raise
        except (OSError, RuntimeError) as error:
            raise RecoveryError(RecoveryProblem.FILE_UNAVAILABLE) from error
