"""Durable metadata for read-only local music files."""

from dataclasses import dataclass
from pathlib import Path
from sqlite3 import Row

from zap_radio.database.store import Database
from zap_radio.library.sources import FileStamp, Source, path_key


@dataclass(frozen=True, slots=True)
class Track:
    id: int
    path: Path
    title: str
    artist: str
    duration_ms: int
    stamp: FileStamp
    digest: str
    status: str
    error: str

    @classmethod
    def from_row(cls, row: Row) -> "Track":
        return cls(
            row["id"],
            Path(row["path"]),
            row["title"],
            row["artist"],
            row["duration_ms"],
            FileStamp(row["size"], row["modified_ns"], row["changed_ns"]),
            row["digest"],
            row["status"],
            row["error"],
        )


class LibraryStore:
    def __init__(self, database: Database) -> None:
        self.database = database

    def tracks(self) -> tuple[Track, ...]:
        with self.database.connect() as connection:
            self.database.require_current_schema(connection)
            connection.row_factory = Row
            return tuple(
                map(Track.from_row, connection.execute("SELECT * FROM tracks ORDER BY id"))
            )

    def register(
        self,
        path: Path,
        source: Source | None,
        status: str,
        error: str = "",
        *,
        failed_stamp: FileStamp | None = None,
    ) -> None:
        stamp = source.stamp if source else failed_stamp or FileStamp(0, 0, 0)
        with self.database.transaction() as connection:
            self.database.require_current_schema(connection)
            connection.execute(
                """INSERT INTO tracks (
                    path, path_key, title, artist, duration_ms, size, modified_ns, changed_ns,
                    digest, status, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(path_key) DO UPDATE SET
                    path=excluded.path, title=excluded.title, artist=excluded.artist,
                    duration_ms=excluded.duration_ms, size=excluded.size,
                    modified_ns=excluded.modified_ns, changed_ns=excluded.changed_ns,
                    digest=excluded.digest, status=excluded.status, error=excluded.error""",
                (
                    str(path),
                    path_key(path),
                    source.title if source else path.stem[:240],
                    source.artist if source else "",
                    source.duration_ms if source else 0,
                    stamp.size,
                    stamp.modified_ns,
                    stamp.changed_ns,
                    source.digest if source else "",
                    status,
                    error,
                ),
            )

    def remove(self, track_id: int) -> None:
        with self.database.transaction() as connection:
            self.database.require_current_schema(connection)
            connection.execute("DELETE FROM tracks WHERE id=?", (track_id,))
