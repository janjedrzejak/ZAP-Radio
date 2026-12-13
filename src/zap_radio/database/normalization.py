"""Persist normalization results, retry state and operator targets."""

from contextlib import contextmanager
from dataclasses import dataclass
from sqlite3 import Row

from zap_radio.database.store import Database, SchemaError
from zap_radio.library.normalization import Loudness, NormalizationSettings
from zap_radio.library.sources import FileStamp

MAX_ATTEMPTS = 3


@dataclass(frozen=True, slots=True)
class CacheRecord:
    key: str
    status: str
    attempts: int
    retry_at: int
    error: str
    stamp: FileStamp
    integrated: float | None
    true_peak: float | None
    range_lu: float | None
    used_at: int

    @classmethod
    def from_row(cls, row: Row) -> "CacheRecord":
        return cls(
            row["key"],
            row["status"],
            row["attempts"],
            row["retry_at"],
            row["error"],
            FileStamp(row["size"], row["modified_ns"], row["changed_ns"]),
            row["integrated"],
            row["true_peak"],
            row["range_lu"],
            row["used_at"],
        )


class NormalizationStore:
    def __init__(self, database: Database) -> None:
        self.database = database

    @contextmanager
    def _transaction(self):
        with self.database.transaction() as connection:
            self.database.require_current_schema(connection)
            yield connection

    def settings(self) -> NormalizationSettings:
        with self.database.connect() as connection:
            self.database.require_current_schema(connection)
            row = connection.execute(
                "SELECT target_lufs,maximum_dbtp,enabled FROM normalization_settings WHERE id=1"
            ).fetchone()
            if row is None or row[2] not in (0, 1):
                raise SchemaError("Missing or invalid normalization settings")
            return NormalizationSettings(row[0], row[1], bool(row[2]))

    def set_settings(self, settings: NormalizationSettings) -> None:
        with self._transaction() as connection:
            cursor = connection.execute(
                """UPDATE normalization_settings SET target_lufs=?,maximum_dbtp=?,enabled=?
                    WHERE id=1""",
                (settings.target_lufs, settings.maximum_dbtp, settings.enabled),
            )
            if cursor.rowcount != 1:
                raise SchemaError("Missing normalization settings")

    def records(self) -> dict[str, CacheRecord]:
        with self.database.connect() as connection:
            self.database.require_current_schema(connection)
            connection.row_factory = Row
            return {
                row["key"]: CacheRecord.from_row(row)
                for row in connection.execute("SELECT * FROM normalized_audio")
            }

    def recover(self) -> None:
        with self._transaction() as connection:
            connection.execute(
                """UPDATE normalized_audio SET status=CASE WHEN attempts < ? THEN 'pending'
                    ELSE 'failed' END, error='interrupted' WHERE status='working'""",
                (MAX_ATTEMPTS,),
            )

    def claim(self, key: str, now: int) -> bool:
        with self._transaction() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO normalized_audio(key,status) VALUES (?,'pending')", (key,)
            )
            cursor = connection.execute(
                """UPDATE normalized_audio SET status='working',attempts=attempts+1,error=''
                    WHERE key=? AND status='pending' AND retry_at<=? AND attempts<?""",
                (key, now, MAX_ATTEMPTS),
            )
            return cursor.rowcount == 1

    def failure(self, key: str, code: str, retryable: bool, retry_at: int) -> None:
        with self._transaction() as connection:
            connection.execute(
                """UPDATE normalized_audio SET status=CASE WHEN ? AND attempts < ?
                    THEN 'pending' ELSE 'failed' END, error=?,retry_at=?
                    WHERE key=? AND status='working'""",
                (retryable, MAX_ATTEMPTS, code, retry_at, key),
            )

    def cancel(self, key: str) -> None:
        with self._transaction() as connection:
            connection.execute(
                """UPDATE normalized_audio SET status='pending',attempts=attempts-1,retry_at=0
                    WHERE key=? AND status='working' AND attempts>0""",
                (key,),
            )

    def publish(
        self,
        key: str,
        stamp: FileStamp,
        metrics: Loudness,
        track_id: int,
        digest: str,
        settings: NormalizationSettings,
        now: int,
    ) -> bool:
        with self._transaction() as connection:
            cursor = connection.execute(
                """UPDATE normalized_audio SET status='ready',size=?,modified_ns=?,
                    changed_ns=?,integrated=?,true_peak=?,range_lu=?,used_at=?
                    WHERE key=? AND status='working'
                    AND EXISTS (SELECT 1 FROM tracks WHERE id=? AND digest=? AND status='verified')
                    AND EXISTS (SELECT 1 FROM normalization_settings
                        WHERE id=1 AND target_lufs=? AND maximum_dbtp=? AND (
                            enabled=? OR (?=1 AND EXISTS (
                                SELECT 1 FROM broadcast_controls WHERE id=1 AND announcement_track=?
                            ))
                        ))""",
                (
                    stamp.size,
                    stamp.modified_ns,
                    stamp.changed_ns,
                    metrics.integrated,
                    metrics.true_peak,
                    metrics.range_lu,
                    now,
                    key,
                    track_id,
                    digest,
                    settings.target_lufs,
                    settings.maximum_dbtp,
                    settings.enabled,
                    settings.enabled,
                    track_id,
                ),
            )
            return cursor.rowcount == 1

    def retire(self, key: str) -> None:
        with self._transaction() as connection:
            connection.execute("DELETE FROM normalized_audio WHERE key=?", (key,))

    def evict(self, key: str) -> None:
        with self._transaction() as connection:
            connection.execute(
                "UPDATE normalized_audio SET status='failed',error='cache_evicted' WHERE key=?",
                (key,),
            )

    def retry_failed(self) -> None:
        with self._transaction() as connection:
            connection.execute(
                """UPDATE normalized_audio SET status='pending',attempts=0,retry_at=0,error=''
                    WHERE status='failed'"""
            )

    def touch(self, key: str, now: int) -> None:
        with self._transaction() as connection:
            connection.execute("UPDATE normalized_audio SET used_at=? WHERE key=?", (now, key))
