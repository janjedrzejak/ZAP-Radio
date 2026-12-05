"""Expose the background library snapshot and queue operator requests."""

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Property, QCollator, QLocale, QObject, Qt, QUrl, Signal, Slot

from zap_radio.database.library import Track
from zap_radio.library.normalization import NormalizationSettings
from zap_radio.library.playlists import PlaylistPlayback
from zap_radio.library.service import LibraryService


class LibraryControls(QObject):
    stateChanged = Signal()
    orderChanged = Signal()

    def __init__(self, service: LibraryService, playback: PlaylistPlayback) -> None:
        super().__init__()
        self._service = service
        self._playback = playback
        self._snapshot = service.snapshot
        self._playing = None
        self._filter = ""
        self._sort = "title"
        self._descending = False
        self._collator = QCollator(QLocale("pl_PL"))
        self._collator.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._collator.setNumericMode(True)
        self._selected_playlist = ""
        self._memberships = self._index_memberships()
        self._playlist_rows: list[dict] = []
        self._message = ""

    def refresh(self) -> None:
        snapshot, playing = self._service.snapshot, self._playback.playing
        title = playing.track.title if playing and playing.started else None
        if snapshot is not self._snapshot or title != self._playing:
            playlists_changed = snapshot.playlists != self._snapshot.playlists
            self._snapshot, self._playing = snapshot, title
            if playlists_changed:
                self._memberships = self._index_memberships()
            self._refresh_order()
            self.stateChanged.emit()

    def playback_started(self, generation: int) -> None:
        self._playback.started(generation)
        self.refresh()

    def _accepted(self, accepted: bool) -> None:
        self._message = "" if accepted else "queue_full"
        self.stateChanged.emit()

    @Property(str, notify=stateChanged)
    def status(self) -> str:
        return (
            self._message
            or self._snapshot.error
            or self._snapshot.busy
            or ("tools_unavailable" if not self._service.tools_available else "")
        )

    @Property(str, notify=stateChanged)
    def playingTrack(self) -> str:
        return self._playing or ""

    @Property(int, notify=stateChanged)
    def readyCount(self) -> int:
        return len(self._snapshot.ready_tracks)

    @Property(int, notify=stateChanged)
    def trackCount(self) -> int:
        return len(self._snapshot.tracks)

    @Property(int, notify=stateChanged)
    def targetLufs(self) -> int:
        return self._snapshot.settings.target_lufs

    @Property(int, notify=stateChanged)
    def maximumDbtp(self) -> int:
        return self._snapshot.settings.maximum_dbtp

    def _index_memberships(self) -> dict[int, list[str]]:
        memberships: dict[int, list[str]] = {}
        for playlist in self._snapshot.playlists.values():
            for track_id in playlist.track_ids:
                memberships.setdefault(track_id, []).append(playlist.name)
        return memberships

    def _describe_track(self, track: Track) -> dict:
        seconds = track.duration_ms // 1000
        return {
            "trackId": track.id,
            "title": track.title,
            "artist": track.artist,
            "duration": f"{seconds // 60}:{seconds % 60:02d}" if track.duration_ms else "",
            "playlistNames": self._memberships.get(track.id, []),
        }

    def _refresh_order(self) -> None:
        playlist = self._snapshot.playlists.get(self._selected_playlist)
        tracks = self._snapshot.tracks
        rows = (
            [self._describe_track(tracks[key]) for key in playlist.track_ids if key in tracks]
            if playlist
            else []
        )
        if rows != self._playlist_rows:
            self._playlist_rows = rows
            self.orderChanged.emit()

    @Property("QVariantList", notify=orderChanged)
    def playlistTracks(self) -> list[dict]:
        return self._playlist_rows

    @Slot(str)
    def showPlaylist(self, key: str) -> None:
        self._selected_playlist = key
        self._refresh_order()

    @Slot(str, bool)
    def sortTracks(self, order: str, descending: bool) -> None:
        if order in ("title", "duration", "artist"):
            self._sort, self._descending = order, descending
            self.stateChanged.emit()

    @Property("QVariantList", notify=stateChanged)
    def tracks(self) -> list[dict]:
        state = self._snapshot
        sort_key = {
            "title": lambda track: self._collator.sortKey(track.title),
            "artist": lambda track: self._collator.sortKey(track.artist),
            "duration": lambda track: track.duration_ms,
        }[self._sort]
        tracks = sorted(
            state.tracks.values(),
            key=lambda track: (sort_key(track), self._collator.sortKey(track.title), track.id),
            reverse=self._descending,
        )
        result = []
        for track in tracks:
            if self._filter and self._filter not in (
                f"{track.title} {track.artist} {track.path.name}".casefold()
            ):
                continue
            record = state.records.get(state.settings.key(track.digest)) if track.digest else None
            status = track.status
            problem = track.error
            if track.id in state.ready_tracks:
                status = "ready"
            elif track.status == "verified":
                status = record.status if record and record.status != "ready" else "pending"
                problem = record.error if record else ""
            result.append({**self._describe_track(track), "status": status, "problem": problem})
        return result

    @Property("QVariantList", notify=stateChanged)
    def playlists(self) -> list[dict]:
        return [
            {
                "playlistId": p.id,
                "name": p.name,
                "shuffle": p.shuffle,
                "resume": p.resume,
                "tracks": list(p.track_ids),
            }
            for p in self._snapshot.playlists.values()
        ]

    @Property("QVariantList", notify=stateChanged)
    def history(self) -> list[dict]:
        return [
            {
                "when": datetime.fromtimestamp(entry.occurred_at).strftime("%d.%m.%Y %H:%M"),
                "playlist": entry.playlist_name,
                "title": entry.track_title,
                "event": entry.event,
            }
            for entry in self._snapshot.history
        ]

    @Slot(str)
    def search(self, text: str) -> None:
        self._filter = text.strip().casefold()
        self.stateChanged.emit()

    @Slot("QVariantList")
    def importFiles(self, urls: list[QUrl]) -> None:
        paths = tuple(Path(url.toLocalFile()) for url in urls if url.isLocalFile())
        if paths:
            self._accepted(self._service.import_paths(paths))

    @Slot(QUrl)
    def importFolder(self, url: QUrl) -> None:
        self.importFiles([url])

    @Slot()
    def retry(self) -> None:
        self._accepted(self._service.retry())

    @Slot(int)
    def removeTrack(self, track_id: int) -> None:
        self._accepted(
            self._service.submit(
                lambda: self._service.tracks.remove(track_id),
                invalidate=True,
            )
        )

    @Slot(str)
    def createPlaylist(self, name: str) -> None:
        if name.strip():
            self._accepted(self._service.submit(lambda: self._service.playlists.create(name)))

    @Slot(str, bool, bool)
    def configurePlaylist(self, key: str, shuffle: bool, resume: bool) -> None:
        self._accepted(
            self._service.submit(
                lambda: self._service.playlists.configure(key, shuffle=shuffle, resume=resume),
                invalidate=True,
            )
        )

    @Slot(str, int, bool)
    def setPlaylistMember(self, key: str, track_id: int, included: bool) -> None:
        change = self._service.playlists.add if included else self._service.playlists.remove
        self._accepted(self._service.submit(lambda: change(key, track_id), invalidate=True))

    @Slot(str, int, int)
    def movePlaylistTrack(self, key: str, track_id: int, target_id: int) -> None:
        if key and track_id != target_id:
            self._accepted(
                self._service.submit(lambda: self._service.playlists.move(key, track_id, target_id))
            )

    @Slot(int, int)
    def setNormalization(self, target: int, maximum: int) -> None:
        try:
            settings = NormalizationSettings(target, maximum)
        except ValueError:
            return
        if settings != self._snapshot.settings:
            self._accepted(
                self._service.submit(
                    lambda: self._service.normalization.set_settings(settings),
                    invalidate=True,
                )
            )
