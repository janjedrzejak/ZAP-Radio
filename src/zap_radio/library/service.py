"""Own catalog jobs, normalization and history persistence outside the GUI thread."""

import sqlite3
from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from itertools import chain
from pathlib import Path
from queue import Empty, Full, Queue
from threading import Event, Lock, Thread
from time import monotonic, time

from zap_radio.audio.tools import MediaTools
from zap_radio.database.broadcast import BroadcastSettings, BroadcastStore
from zap_radio.database.library import LibraryStore, Track
from zap_radio.database.normalization import CacheRecord, NormalizationStore
from zap_radio.database.playlists import HistoryEntry, Playlist, PlaylistStore
from zap_radio.database.store import Database, SchemaError
from zap_radio.library.cache import NormalizationCache
from zap_radio.library.catalog import Catalog
from zap_radio.library.normalization import NormalizationSettings, Normalizer
from zap_radio.library.sources import SOURCE_FORMATS, canonical_path, path_key


@dataclass(frozen=True, slots=True)
class NormalizationProgress:
    completed: int = 0
    total: int = 0
    current_title: str = ""

    @property
    def active(self) -> bool:
        return self.completed < self.total


@dataclass(frozen=True, slots=True)
class LibrarySnapshot:
    tracks: Mapping[int, Track] = field(default_factory=dict)
    playlists: Mapping[str, Playlist] = field(default_factory=dict)
    records: Mapping[str, CacheRecord] = field(default_factory=dict)
    ready_tracks: frozenset[int] = frozenset()
    ready_playlists: frozenset[str] = frozenset()
    settings: NormalizationSettings = field(default_factory=NormalizationSettings)
    history: tuple[HistoryEntry, ...] = ()
    error: str = ""
    busy: str = ""
    progress: NormalizationProgress = field(default_factory=NormalizationProgress)
    loaded: bool = False
    notice: str = ""
    broadcast: BroadcastSettings = field(default_factory=BroadcastSettings)


class LibraryService:
    def __init__(self, database: Database, tool_directory: Path) -> None:
        self._stop = Event()
        self._render_cancelled = Event()
        self._commands: Queue[tuple[Callable[[], None], bool, bool]] = Queue(maxsize=24)
        self._history: deque[HistoryEntry] = deque(maxlen=256)
        self._history_lock = Lock()
        self._cursor_lock = Lock()
        self._pending_changes = 0
        self._pending_lock = Lock()
        self._tools = MediaTools(tool_directory, self._stop)
        self.tracks = LibraryStore(database)
        self.playlists = PlaylistStore(database)
        self.broadcast = BroadcastStore(database)
        self.normalization = NormalizationStore(database)
        self.cache = NormalizationCache(
            database.path.parent / "normalized",
            self.normalization,
            Normalizer(
                MediaTools(tool_directory, self._render_cancelled), self._render_cancelled.is_set
            ),
        )
        self.catalog = Catalog(
            self.tracks,
            self._tools,
            self._stop.is_set,
            excluded_directory=self.cache.directory.resolve(),
        )
        self.snapshot = LibrarySnapshot()
        self._thread = Thread(target=self._run, name="Music library")
        self._last_scan = 0.0
        self._last_cleanup = 0.0
        self._last_progress = 0.0
        self._batch: set[str] = set()
        self._notice = ""

    @property
    def tools_available(self) -> bool:
        return self._tools.available

    @property
    def ready_playlists(self) -> frozenset[str]:
        with self._pending_lock:
            return frozenset() if self._pending_changes else self.snapshot.ready_playlists

    def import_announcement(self, selected: Path, name: str) -> bool:
        def action() -> None:
            try:
                path = canonical_path(selected)
                valid_file = path.is_file() and path.suffix.casefold() in SOURCE_FORMATS
            except (OSError, ValueError):
                valid_file = False
            if not valid_file or not self.catalog.import_paths((path,), self._progress):
                self._notice = "announcement_import_failed"
                return
            track = next(
                (track for track in self.tracks.tracks() if path_key(track.path) == path_key(path)),
                None,
            )
            if track is not None and track.status == "verified":
                self.broadcast.add_announcement(track.id, name or track.title)
                self._notice = "announcement_assigned"
            else:
                self._notice = "announcement_import_failed"

        return self.submit(action)

    def validate_playlists(self, requested: frozenset[str]) -> frozenset[str]:
        state = self.snapshot
        valid = set()
        for key in requested & self.ready_playlists:
            playlist = state.playlists.get(key)
            if playlist is None:
                continue
            for track_id in state.ready_tracks.intersection(playlist.track_ids):
                track = state.tracks[track_id]
                record = state.records.get(state.settings.key(track.digest))
                if self.cache.path_if_current(track, state.settings, record) is not None:
                    valid.add(key)
                    break
        return frozenset(valid) & self.ready_playlists

    def start(self) -> None:
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        self._render_cancelled.set()
        self._thread.join()

    @property
    def preparation_pending(self) -> bool:
        return self._render_cancelled.is_set()

    def set_preparation(self, settings: NormalizationSettings) -> bool:
        return self.submit(
            lambda: self.normalization.set_settings(settings), invalidate=True, change_recipe=True
        )

    def submit(
        self,
        action: Callable[[], None],
        *,
        invalidate: bool = False,
        playlist_edit: bool = False,
        change_recipe: bool = False,
    ) -> bool:
        try:
            with self._pending_lock:
                if playlist_edit and self.snapshot.progress.active:
                    return False
                if change_recipe and self.preparation_pending:
                    return False
                self._commands.put_nowait((action, invalidate, change_recipe))
                self._pending_changes += int(invalidate)
                if change_recipe:
                    self._render_cancelled.set()
            return True
        except Full:
            return False

    def _batch_progress(
        self, settings: NormalizationSettings, keys: set[str], records: Mapping[str, CacheRecord]
    ) -> NormalizationProgress:
        if not self.tools_available:
            self._batch.clear()
            return NormalizationProgress()
        pending = {
            key
            for key in keys
            if key not in records or records[key].status in ("pending", "working")
        }
        if settings != self.snapshot.settings or (pending and not self.snapshot.progress.active):
            self._batch.clear()
        self._batch.update(pending)
        return NormalizationProgress(len(self._batch) - len(pending), len(self._batch))

    def import_paths(self, paths: tuple[Path, ...]) -> bool:
        def action() -> None:
            self.snapshot = replace(self.snapshot, busy="importing")
            unavailable = False

            def on_error(_error: OSError) -> None:
                nonlocal unavailable
                unavailable = True

            checked = self.catalog.import_paths(paths, self._progress, on_error=on_error)
            if unavailable:
                self._notice = "import_incomplete" if checked else "import_access_error"
            else:
                self._notice = "import_complete" if checked else "no_importable_files"

        return self.submit(action)

    def retry(self) -> bool:
        def action() -> None:
            self.catalog.refresh(retry_unavailable=True)
            self.normalization.retry_failed()

        return self.submit(action, invalidate=True)

    def record(self, entry: HistoryEntry) -> None:
        with self._history_lock:
            self._history.append(entry)

    def record_start(self, entry: HistoryEntry) -> None:
        """Commit a started cursor before allowing its generation to produce gain."""
        if not self._cursor_lock.acquire(timeout=0.1):
            raise SchemaError("The playlist cursor store is busy")
        try:
            self._flush_history(entry, timeout=0.1)
            if entry.cursor is not None:
                track, cycle, key = entry.cursor
                state = self.snapshot
                playlist = state.playlists.get(key)
                if playlist is not None and playlist.resume:
                    playlists = dict(state.playlists)
                    playlists[key] = replace(
                        playlist,
                        cursor_track=track,
                        cursor_cycle=cycle,
                        cursor_order=entry.cursor_order,
                    )
                    self.snapshot = replace(state, playlists=playlists)
        finally:
            self._cursor_lock.release()

    def _flush_history(self, started: HistoryEntry | None = None, *, timeout: float = 1.0) -> None:
        with self._history_lock:
            entries = tuple(self._history)
            self._history.clear()
        if entries or started is not None:
            try:
                self.playlists.write_history(
                    entries if started is None else (*entries, started),
                    int(time()),
                    timeout=timeout,
                )
            except (OSError, sqlite3.Error, SchemaError):
                with self._history_lock:
                    self._history.extendleft(reversed(entries))
                raise

    def _publish(self, *, busy: str = "") -> LibrarySnapshot:
        tracks = {track.id: track for track in self.tracks.tracks()}
        settings = self.normalization.settings()
        records = self.normalization.records()
        broadcast = self.broadcast.read()
        keys = {track.id: settings.key(track.digest) for track in tracks.values() if track.digest}
        ready = frozenset(
            track_id
            for track_id, key in keys.items()
            if self.cache.path_if_current(tracks[track_id], settings, records.get(key))
        )
        required = {key for track_id, key in keys.items() if tracks[track_id].status == "verified"}
        for item in broadcast.announcements:
            track = tracks.get(item.track_id)
            if track is not None and track.status == "verified":
                required.add(settings.for_announcement().key(track.digest))
        progress = self._batch_progress(settings, required, records)
        snapshot = LibrarySnapshot(
            tracks,
            records=records,
            ready_tracks=ready,
            settings=settings,
            history=self.playlists.history(),
            busy=busy,
            progress=progress,
            loaded=True,
            notice=self._notice,
            broadcast=broadcast,
        )
        with self._cursor_lock:
            playlists = {playlist.id: playlist for playlist in self.playlists.playlists()}
            snapshot = replace(
                snapshot,
                playlists=playlists,
                ready_playlists=frozenset(
                    key
                    for key, playlist in playlists.items()
                    if ready.intersection(playlist.track_ids)
                ),
            )
            if snapshot != self.snapshot:
                with self._pending_lock:
                    self.snapshot = snapshot
            return self.snapshot

    def _progress(self) -> None:
        current = monotonic()
        if current - self._last_progress >= 0.5:
            self._last_progress = current
            self._publish(busy="importing")

    def _normalize(self, state: LibrarySnapshot) -> bool:
        if not self.tools_available or self.preparation_pending:
            return False
        priority = (
            (state.tracks[item.track_id], state.settings.for_announcement())
            for item in state.broadcast.announcements
            if item.track_id in state.tracks
        )
        music = ((track, state.settings) for track in state.tracks.values())
        for track, settings in chain(priority, music):
            if self.preparation_pending:
                return False
            if track.status != "verified":
                continue
            key = settings.key(track.digest)
            record = state.records.get(key)
            if record and (record.status != "pending" or record.retry_at > self.cache.now()):
                continue
            self.snapshot = replace(
                self.snapshot, progress=replace(self.snapshot.progress, current_title=track.title)
            )
            if self.cache.build(track, settings):
                return True
        return False

    def _maintain(self) -> None:
        current = monotonic()
        if current - self._last_scan >= 10:
            self.catalog.refresh()
            self._last_scan = current
        with self._cursor_lock:
            self._flush_history()
        self.cache.flush_usage()
        previous = self.snapshot
        state = self._publish()
        if (
            current - self._last_cleanup >= 10
            or state.tracks != previous.tracks
            or state.settings != previous.settings
        ):
            other_mode = replace(state.settings, enabled=not state.settings.enabled)
            keys = {
                settings.key(track.digest)
                for track in state.tracks.values()
                if track.digest
                for settings in (state.settings, other_mode)
            }
            self.cache.cleanup(keys, dict(state.records))
            self._last_cleanup = current

    def _run(self) -> None:
        initialized = False
        while not self._stop.is_set():
            action, invalidate, change_recipe = None, False, False
            try:
                if not initialized:
                    self.cache.recover()
                    self.playlists.write_history((), int(time()))
                    initialized = True
                try:
                    action, invalidate, change_recipe = self._commands.get(timeout=0.75)
                    self._notice = "operation_complete"
                    action()
                except Empty:
                    pass
                self._maintain()
                if action is None and not self._stop.is_set() and self._normalize(self.snapshot):
                    self._publish()
            except sqlite3.IntegrityError:
                if action is None:
                    initialized = False
                    self._batch.clear()
                    self.snapshot = LibrarySnapshot(error="storage_error")
                else:
                    self.snapshot = replace(self.snapshot, error="invalid_edit", busy="")
                self._stop.wait(0.5)
            except (OSError, sqlite3.Error, SchemaError, ValueError):
                initialized = False
                self._batch.clear()
                self.snapshot = LibrarySnapshot(error="storage_error")
                self._stop.wait(1)
            finally:
                if invalidate:
                    with self._pending_lock:
                        self._pending_changes -= 1
                        if change_recipe and not self._stop.is_set():
                            self._render_cancelled.clear()
        try:
            if initialized:
                self._flush_history()
        except (OSError, sqlite3.Error, SchemaError):
            pass
