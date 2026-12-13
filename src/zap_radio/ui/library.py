"""Expose the background library snapshot and queue operator requests."""

import ctypes
import sys
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from time import monotonic
from zoneinfo import ZoneInfo

from PySide6.QtCore import Property, QCollator, QDir, QLocale, QObject, Qt, QUrl, Signal, Slot
from PySide6.QtWidgets import QFileDialog

from zap_radio.database.library import Track
from zap_radio.database.playlists import validate_playlist_name
from zap_radio.library.normalization import NormalizationSettings
from zap_radio.library.playlists import PlaylistPlayback
from zap_radio.library.service import LibraryService
from zap_radio.scheduler.evaluator import SCHOOL_TIME_ZONE
from zap_radio.ui.track_list import TrackListModel
from zap_radio.ui.waveform import WaveformControls


class LibraryControls(QObject):
    stateChanged = Signal()
    orderChanged = Signal()
    playlistsChanged = Signal()
    historyChanged = Signal()
    progressChanged = Signal()

    def __init__(
        self,
        service: LibraryService,
        playback: PlaylistPlayback,
        waveform: WaveformControls | None = None,
    ) -> None:
        super().__init__()
        self._service = service
        self._playback = playback
        self._waveform = waveform
        self._snapshot = service.snapshot
        self._preparation_pending = service.preparation_pending
        self._playing = None
        self._playing_generation: int | None = None
        self._playback_status: tuple[int, int, int, str] | None = None
        self._effective_gain: tuple[int, float] | None = None
        self._status_at = 0.0
        self._advancing = False
        self._filter = ""
        self._sort = "title"
        self._descending = False
        self._collator = QCollator(QLocale("pl_PL"))
        self._collator.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._collator.setNumericMode(True)
        self._selected_playlist = ""
        self._memberships = self._index_memberships()
        self._playlist_rows: list[dict] = []
        self._visible_tracks: list[Track] = []
        self._track_model = TrackListModel(self)
        self._message = ""
        self._file_picker: QFileDialog | None = None
        self._update_track_model(resort=True)

    def refresh(self) -> None:
        if self._waveform is not None:
            self._waveform.refresh()
        snapshot, playing = self._service.snapshot, self._playback.playing
        title = playing.track.title if playing and playing.started else None
        generation = playing.command.generation if playing is not None else None
        pending = self._service.preparation_pending
        if (
            snapshot is not self._snapshot
            or title != self._playing
            or generation != self._playing_generation
            or pending != self._preparation_pending
        ):
            previous = self._snapshot
            playlists_changed = snapshot.playlists != previous.playlists
            tracks_changed = snapshot.tracks != previous.tracks
            self._snapshot, self._playing = snapshot, title
            self._preparation_pending = pending
            self._playing_generation = generation
            if playlists_changed:
                self._memberships = self._index_memberships()
                self.playlistsChanged.emit()
            if playlists_changed or tracks_changed:
                self._refresh_order()
            if (
                tracks_changed
                or playlists_changed
                or snapshot.settings != previous.settings
                or snapshot.ready_tracks != previous.ready_tracks
                or snapshot.records != previous.records
            ):
                self._update_track_model(resort=tracks_changed)
            if snapshot.history != previous.history:
                self.historyChanged.emit()
            if snapshot.progress != previous.progress:
                self.progressChanged.emit()
            self.stateChanged.emit()

    def playback_started(self, generation: int) -> None:
        self._playback.started(generation)
        self.refresh()

    @Slot(int, int, int, str, float, float)
    def playback_status(
        self, generation: int, position: int, duration: int, mode: str, sampled: float, gain: float
    ) -> None:
        playing = self._playback.playing
        if playing is not None and playing.command.generation == generation:
            previous = self._playback_status
            self._advancing = (
                previous is not None and previous[0] == generation and position > previous[1]
            )
            self._status_at = sampled
            self._effective_gain = generation, gain
            self._playback_status = (generation, position, duration, mode)
            self.stateChanged.emit()

    @Property(QObject, constant=True)
    def waveform(self) -> WaveformControls | None:
        return self._waveform

    @Property("QVariantMap", notify=stateChanged)
    def nowPlaying(self) -> dict:
        playing = self._playback.playing
        if playing is None:
            return {}
        status = self._playback_status
        if playing.paused or status is None or status[0] != playing.command.generation:
            status = (
                playing.command.generation,
                playing.position_ms,
                playing.track.duration_ms,
                "paused" if playing.paused else "playing" if playing.started else "loading",
            )
        generation, position, duration, mode = status
        effective = self._effective_gain
        advancing = self._advancing and monotonic() - self._status_at < 0.6
        return {
            "generation": generation,
            "title": playing.track.title,
            "artist": playing.track.artist,
            "playlist": "Komunikat" if playing.announcement else playing.playlist.name,
            "effectiveGain": effective[1] if effective and effective[0] == generation else 0.0,
            "advancing": advancing if status is self._playback_status else False,
            "sampleAgeMs": max(0, round((monotonic() - self._status_at) * 1000))
            if status is self._playback_status
            else 0,
            "positionMs": position,
            "durationMs": duration,
            "mode": mode,
        }

    def playlist_names(self) -> dict[str, str]:
        return {key: playlist.name for key, playlist in self._snapshot.playlists.items()}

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
            or self._snapshot.notice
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

    @Property(bool, notify=stateChanged)
    def normalizationEnabled(self) -> bool:
        return self._snapshot.settings.enabled

    @Property(bool, notify=stateChanged)
    def preparationPending(self) -> bool:
        return self._service.preparation_pending

    @Property(int, notify=progressChanged)
    def normalizationCompleted(self) -> int:
        return self._snapshot.progress.completed

    @Property(int, notify=progressChanged)
    def normalizationTotal(self) -> int:
        return self._snapshot.progress.total

    @Property(str, notify=progressChanged)
    def normalizationTitle(self) -> str:
        return self._snapshot.progress.current_title

    @Property(bool, notify=progressChanged)
    def normalizationActive(self) -> bool:
        return self._snapshot.progress.active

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
        if order in ("title", "duration", "artist") and (order, descending) != (
            self._sort,
            self._descending,
        ):
            self._sort, self._descending = order, descending
            self._update_track_model(resort=True)

    @Property(QObject, constant=True)
    def trackModel(self) -> TrackListModel:
        return self._track_model

    @property
    def tracks(self) -> list[dict]:
        return self._track_model.rows

    def _sort_tracks(self) -> list[Track]:
        state = self._snapshot
        sort_key = {
            "title": lambda track: self._collator.sortKey(track.title),
            "artist": lambda track: self._collator.sortKey(track.artist),
            "duration": lambda track: track.duration_ms,
        }[self._sort]
        matches = (
            track
            for track in state.tracks.values()
            if not self._filter
            or self._filter in (f"{track.title} {track.artist} {track.path.name}".casefold())
        )
        return sorted(
            matches,
            key=lambda track: (sort_key(track), self._collator.sortKey(track.title), track.id),
            reverse=self._descending,
        )

    def _update_track_model(self, *, resort: bool) -> None:
        if resort:
            self._visible_tracks = self._sort_tracks()
        state = self._snapshot
        result = []
        for track in self._visible_tracks:
            record = state.records.get(state.settings.key(track.digest)) if track.digest else None
            status = track.status
            problem = track.error
            if track.id in state.ready_tracks:
                status = "ready"
            elif track.status == "verified":
                status = record.status if record and record.status != "ready" else "pending"
                problem = record.error if record else ""
            result.append({**self._describe_track(track), "status": status, "problem": problem})
        self._track_model.replace_rows(result)

    @Property("QVariantList", notify=playlistsChanged)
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

    @Property("QVariantList", notify=historyChanged)
    def history(self) -> list[dict]:
        return [
            {
                "when": datetime.fromtimestamp(
                    entry.occurred_at, ZoneInfo(SCHOOL_TIME_ZONE)
                ).strftime("%d.%m.%Y %H:%M"),
                "playlist": "Komunikat" if entry.source == "announcement" else entry.playlist_name,
                "title": entry.track_title,
                "event": entry.event,
            }
            for entry in self._snapshot.history
        ]

    @Slot(str)
    def search(self, text: str) -> None:
        query = text.strip().casefold()
        if query != self._filter:
            self._filter = query
            self._update_track_model(resort=True)

    @Slot()
    def chooseMusicFiles(self) -> None:
        self._choose_import(folder=False)

    @Slot()
    def chooseMusicFolder(self) -> None:
        self._choose_import(folder=True)

    def _choose_import(self, *, folder: bool) -> None:
        if self._file_picker is not None:
            choosing_folder = self._file_picker.fileMode() == QFileDialog.FileMode.Directory
            if folder == choosing_folder:
                self._file_picker.raise_()
                self._file_picker.activateWindow()
                return
            self._file_picker.reject()

        picker = QFileDialog()
        picker.setOption(QFileDialog.Option.DontUseNativeDialog)
        picker.setOption(QFileDialog.Option.ReadOnly)
        picker.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)
        if folder:
            picker.setWindowTitle("Wybierz folder muzyczny")
            picker.setFileMode(QFileDialog.FileMode.Directory)
            picker.setOption(QFileDialog.Option.ShowDirsOnly)
            picker.setDirectory(QDir.currentPath())
            drives = [drive.absoluteFilePath() for drive in QDir.drives()]
            if sys.platform == "win32":
                get_drive_type = ctypes.windll.kernel32.GetDriveTypeW
                get_drive_type.argtypes = [ctypes.c_wchar_p]
                local_types = {2, 3, 5, 6}  # Removable, fixed, optical, RAM disk.
                drives = [
                    drive
                    for drive in drives
                    if get_drive_type(QDir.toNativeSeparators(drive)) in local_types
                ]
            picker.setSidebarUrls([QUrl.fromLocalFile(drive) for drive in drives])
        else:
            picker.setWindowTitle("Wybierz pliki muzyczne")
            picker.setFileMode(QFileDialog.FileMode.ExistingFiles)
            picker.setNameFilter("Muzyka (*.mp3 *.wav)")
        picker.setLabelText(QFileDialog.DialogLabel.Accept, "Dodaj")
        picker.setLabelText(QFileDialog.DialogLabel.Reject, "Anuluj")
        picker.accepted.connect(self._import_file_selection)
        picker.finished.connect(self._release_file_picker)
        self._file_picker = picker
        picker.show()  # A non-modal picker keeps STOP accessible.

    def close_file_picker(self) -> None:
        if self._file_picker is not None:
            self._file_picker.reject()

    @Slot()
    def _release_file_picker(self) -> None:
        if self._file_picker is not None:
            self._file_picker.deleteLater()
            self._file_picker = None

    @Slot()
    def _import_file_selection(self) -> None:
        if self._file_picker is not None:
            self._import_files(self._file_picker.selectedUrls())

    def _import_files(self, urls: list[QUrl]) -> None:
        paths = tuple(Path(url.toLocalFile()) for url in urls if url.isLocalFile())
        if paths:
            self._accepted(self._service.import_paths(paths))

    @Slot()
    def retry(self) -> None:
        self._accepted(self._service.retry())

    @Slot(int)
    def removeTrack(self, track_id: int) -> None:
        self._edit_playlist(lambda: self._service.tracks.remove(track_id), invalidate=True)

    def _edit_playlist(self, action: Callable[[], None], *, invalidate: bool = False) -> bool:
        accepted = self._service.submit(action, invalidate=invalidate, playlist_edit=True)
        if accepted or not self._service.snapshot.progress.active:
            self._accepted(accepted)
        return accepted

    @Slot(str, result=bool)
    def createPlaylist(self, name: str) -> bool:
        return bool(name.strip()) and self._edit_playlist(
            lambda: self._service.playlists.create(name)
        )

    @Slot(str, str, result=bool)
    def renamePlaylist(self, key: str, name: str) -> bool:
        try:
            name = validate_playlist_name(name)
        except ValueError:
            return False
        if key not in self._snapshot.playlists:
            return False
        if any(
            playlist.id != key and playlist.name.casefold() == name.casefold()
            for playlist in self._snapshot.playlists.values()
        ):
            self._message = "playlist_name_in_use"
            self.stateChanged.emit()
            return False
        return self._edit_playlist(lambda: self._service.playlists.rename(key, name))

    @Slot(str, result=bool)
    def deletePlaylist(self, key: str) -> bool:
        return key in self._snapshot.playlists and self._edit_playlist(
            lambda: self._service.playlists.delete(key),
            invalidate=True,
        )

    @Slot(str, bool, bool)
    def configurePlaylist(self, key: str, shuffle: bool, resume: bool) -> None:
        self._edit_playlist(
            lambda: self._service.playlists.configure(key, shuffle=shuffle, resume=resume),
            invalidate=True,
        )

    @Slot(str, int, bool)
    def setPlaylistMember(self, key: str, track_id: int, included: bool) -> None:
        change = self._service.playlists.add if included else self._service.playlists.remove
        self._edit_playlist(lambda: change(key, track_id), invalidate=True)

    @Slot(str, int, int)
    def movePlaylistTrack(self, key: str, track_id: int, target_id: int) -> None:
        if key and track_id != target_id:
            self._edit_playlist(lambda: self._service.playlists.move(key, track_id, target_id))

    @Slot(int, int)
    def setNormalization(self, target: int, maximum: int) -> None:
        previous = self._snapshot.settings
        try:
            settings = NormalizationSettings(target, maximum, previous.enabled)
        except ValueError:
            return
        if settings != previous:
            self._accepted(self._service.set_preparation(settings))

    @Slot(bool)
    def setNormalizationEnabled(self, enabled: bool) -> None:
        if enabled != self._snapshot.settings.enabled:
            self._accepted(
                self._service.set_preparation(replace(self._snapshot.settings, enabled=enabled))
            )
