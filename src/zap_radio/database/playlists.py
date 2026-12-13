"""Playlists, optional resume cursors and bounded local playback history."""

from contextlib import contextmanager
from dataclasses import dataclass
from json import dumps, loads
from uuid import uuid4

from zap_radio.database.store import Database

HISTORY_LIMIT = 5000
HISTORY_SECONDS = 90 * 86400


def validate_playlist_name(name: str) -> str:
    name = name.strip()
    if not 1 <= len(name) <= 100:
        raise ValueError("Invalid playlist name")
    return name


def decode_order(value: str | None) -> tuple[int, ...]:
    if value is None:
        return ()
    order = loads(value)
    if not isinstance(order, list) or any(type(track) is not int or track < 1 for track in order):
        raise ValueError("Invalid persisted shuffle order")
    if len(set(order)) != len(order):
        raise ValueError("Duplicate track in persisted shuffle order")
    return tuple(order)


@dataclass(frozen=True, slots=True)
class Playlist:
    id: str
    name: str
    shuffle: bool
    resume: bool
    track_ids: tuple[int, ...]
    cursor_track: int | None
    cursor_cycle: int
    cursor_order: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class HistoryEntry:
    occurred_at: int
    playlist_name: str
    track_title: str
    event: str
    cursor: tuple[int, int, str] | None = None
    cursor_order: tuple[int, ...] = ()
    source: str = "music"


class PlaylistStore:
    def __init__(self, database: Database) -> None:
        self.database = database

    @contextmanager
    def _transaction(self, *, timeout: float = 1.0):
        with self.database.transaction(timeout=timeout) as connection:
            self.database.require_current_schema(connection)
            yield connection

    def playlists(self) -> tuple[Playlist, ...]:
        with self.database.connect() as connection, connection:
            self.database.require_current_schema(connection)
            connection.execute("BEGIN")
            members: dict[str, list[int]] = {}
            for playlist_id, track_id in connection.execute(
                "SELECT playlist_id,track_id FROM playlist_tracks ORDER BY playlist_id,position"
            ):
                members.setdefault(playlist_id, []).append(track_id)
            return tuple(
                Playlist(
                    key,
                    name,
                    bool(shuffle),
                    bool(resume),
                    tuple(members.get(key, ())),
                    cursor,
                    cycle,
                    decode_order(order),
                )
                for key, name, shuffle, resume, cursor, cycle, order in connection.execute(
                    """SELECT id,name,shuffle,resume,COALESCE(cursor_anchor,cursor_track),
                        cursor_cycle,cursor_order
                        FROM playlists
                        ORDER BY name_key"""
                )
            )

    def create(self, name: str) -> str:
        name = validate_playlist_name(name)
        key = uuid4().hex
        with self._transaction() as connection:
            connection.execute(
                "INSERT INTO playlists(id,name,name_key,resume) VALUES (?,?,?,1)",
                (key, name, name.casefold()),
            )
        return key

    def rename(self, key: str, name: str) -> None:
        name = validate_playlist_name(name)
        with self._transaction() as connection:
            connection.execute(
                "UPDATE playlists SET name=?,name_key=? WHERE id=?",
                (name, name.casefold(), key),
            )

    def delete(self, key: str) -> None:
        with self._transaction() as connection:
            connection.execute("DELETE FROM playlists WHERE id=?", (key,))

    def configure(self, key: str, *, shuffle: bool, resume: bool) -> None:
        with self._transaction() as connection:
            connection.execute(
                """UPDATE playlists SET shuffle=?,resume=?,
                    cursor_track=CASE WHEN shuffle=? AND ? THEN cursor_track ELSE NULL END,
                    cursor_cycle=CASE WHEN shuffle=? AND ? THEN cursor_cycle ELSE 0 END,
                    cursor_order=CASE WHEN shuffle=? AND ? THEN cursor_order ELSE NULL END,
                    cursor_anchor=CASE WHEN shuffle=? AND ? THEN cursor_anchor ELSE NULL END
                    WHERE id=?""",
                (shuffle, resume, *((shuffle, resume) * 4), key),
            )

    def add(self, key: str, track_id: int) -> None:
        with self._transaction() as connection:
            connection.execute(
                """INSERT INTO playlist_tracks(playlist_id,track_id,position)
                    SELECT ?,?,COALESCE(MAX(position)+1,0) FROM playlist_tracks WHERE playlist_id=?
                    ON CONFLICT(playlist_id,track_id) DO NOTHING""",
                (key, track_id, key),
            )

    def remove(self, key: str, track_id: int) -> None:
        with self._transaction() as connection:
            connection.execute(
                "DELETE FROM playlist_tracks WHERE playlist_id=? AND track_id=?", (key, track_id)
            )
            connection.execute(
                """UPDATE playlists SET cursor_track=NULL,cursor_cycle=0
                    WHERE id=? AND cursor_track=? AND shuffle=0""",
                (key, track_id),
            )

    def move(self, key: str, track_id: int, target_id: int) -> None:
        """Move a member to the current position of another member."""
        if track_id == target_id:
            return
        with self._transaction() as connection:
            members = connection.execute(
                """SELECT track_id, position FROM playlist_tracks
                    WHERE playlist_id=? ORDER BY position""",
                (key,),
            ).fetchall()
            positions = {member: index for index, (member, _) in enumerate(members)}
            if track_id not in positions or target_id not in positions:
                return
            start, end = sorted((positions[track_id], positions[target_id]))
            affected = members[start : end + 1]
            ordered = [member for member, _ in affected if member != track_id]
            ordered.insert(positions[target_id] - start, track_id)
            connection.execute(
                """DELETE FROM playlist_tracks
                    WHERE playlist_id=? AND position BETWEEN ? AND ?""",
                (key, affected[0][1], affected[-1][1]),
            )
            connection.executemany(
                "INSERT INTO playlist_tracks(playlist_id,track_id,position) VALUES (?,?,?)",
                [
                    (key, member, position)
                    for member, (_, position) in zip(ordered, affected, strict=True)
                ],
            )

    def write_history(
        self, entries: tuple[HistoryEntry, ...], now: int, *, timeout: float = 1.0
    ) -> None:
        with self._transaction(timeout=timeout) as connection:
            connection.executemany(
                """INSERT INTO playback_history(occurred_at,playlist_name,track_title,event,source)
                    VALUES (?,?,?,?,?)""",
                [
                    (e.occurred_at, e.playlist_name, e.track_title, e.event, e.source)
                    for e in entries
                ],
            )
            connection.executemany(
                """UPDATE playlists SET cursor_track=?,cursor_cycle=?,
                    cursor_order=?,cursor_anchor=?
                    WHERE id=? AND resume=1 AND EXISTS (
                        SELECT 1 FROM playlist_tracks WHERE playlist_id=playlists.id AND track_id=?
                    )""",
                [
                    (
                        track,
                        cycle,
                        dumps(e.cursor_order) if e.cursor_order else None,
                        track if e.cursor_order else None,
                        key,
                        track,
                    )
                    for e in entries
                    if e.cursor
                    for track, cycle, key in (e.cursor,)
                ],
            )
            connection.execute(
                "DELETE FROM playback_history WHERE occurred_at<?", (now - HISTORY_SECONDS,)
            )
            connection.execute(
                """DELETE FROM playback_history WHERE id <= COALESCE(
                    (SELECT id FROM playback_history ORDER BY id DESC LIMIT 1 OFFSET ?),0)""",
                (HISTORY_LIMIT,),
            )

    def history(self, *, limit: int = 100) -> tuple[HistoryEntry, ...]:
        with self.database.connect() as connection:
            self.database.require_current_schema(connection)
            return tuple(
                HistoryEntry(at, playlist, title, event, source=source)
                for at, playlist, title, event, source in connection.execute(
                    """SELECT occurred_at,playlist_name,track_title,event,source
                        FROM playback_history
                    ORDER BY id DESC LIMIT ?""",
                    (limit,),
                )
            )
