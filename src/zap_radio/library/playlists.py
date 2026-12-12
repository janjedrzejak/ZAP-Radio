"""Select one current, validated track for each scheduled playback generation."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from random import Random
from time import time
from typing import Protocol

from zap_radio.database.library import Track
from zap_radio.database.playlists import HistoryEntry, Playlist
from zap_radio.library.service import LibraryService
from zap_radio.scheduler.evaluator import Occurrence
from zap_radio.scheduler.runtime import PlaybackBackendError, PlaybackCommand, PlaybackPort


class MusicOutput(PlaybackPort, Protocol):
    def start_source(self, command: PlaybackCommand, source: Path) -> None: ...


def playlist_order(playlist: Playlist, cycle: int) -> tuple[int, ...]:
    tracks = list(playlist.track_ids)
    if playlist.shuffle:
        Random(f"{playlist.id}:{cycle}").shuffle(tracks)
    return tuple(tracks)


@dataclass(slots=True)
class PlayingTrack:
    command: PlaybackCommand
    playlist: Playlist
    track: Track
    path: Path
    cycle: int
    started: bool = False
    reported: bool = False


class PlaylistPlayback:
    def __init__(
        self,
        library: LibraryService,
        audio: MusicOutput,
        output_ready: Callable[[], bool],
        *,
        now: Callable[[], int] = lambda: int(time()),
    ) -> None:
        self.library = library
        self.audio = audio
        self.output_ready = output_ready
        self.now = now
        self.playing: PlayingTrack | None = None
        self._occurrence: Occurrence | None = None
        self._failed: set[int] = set()
        self._cursor: tuple[int, int] | None = None
        self._recent: dict[str, tuple[int, int, bool]] = {}

    def _candidates(self, playlist: Playlist):
        cursor = self._cursor
        cycle = cursor[1] if cursor else 0
        order = playlist_order(playlist, cycle)
        if cursor and cursor[0] in order:
            yield from ((track_id, cycle) for track_id in order[order.index(cursor[0]) + 1 :])
            yield from ((track_id, cycle + 1) for track_id in playlist_order(playlist, cycle + 1))
        else:
            yield from ((track_id, cycle) for track_id in order)

    def start(self, command: PlaybackCommand) -> None:
        state = self.library.snapshot
        playlist = state.playlists.get(command.occurrence.slot.playlist_id)
        if playlist is None or playlist.id not in self.library.ready_playlists:
            raise PlaybackBackendError("The scheduled playlist is unavailable")
        if command.occurrence != self._occurrence:
            self._occurrence = command.occurrence
            self._failed.clear()
            self._cursor = None
            if playlist.resume:
                recent = self._recent.get(playlist.id)
                if recent and recent[2] == playlist.shuffle:
                    self._cursor = recent[:2]
                elif playlist.cursor_track is not None:
                    self._cursor = (playlist.cursor_track, playlist.cursor_cycle)
        for track_id, cycle in self._candidates(playlist):
            if track_id not in state.ready_tracks or track_id in self._failed:
                continue
            track = state.tracks[track_id]
            key = state.settings.key(track.digest)
            path = self.library.cache.pin(track, state.settings, state.records.get(key))
            if path is None:
                continue
            self.playing = PlayingTrack(command, playlist, track, path, cycle)
            self._cursor = (track_id, cycle)
            try:
                self.audio.start_source(command, path)
            except PlaybackBackendError:
                self._report(self.playing, "failed")
                raise
            return
        raise PlaybackBackendError("No current validated track is available")

    def _report(self, playing: PlayingTrack, event: str) -> None:
        cursor = None
        if event == "started":
            track = playing.track.id
            self._recent[playing.playlist.id] = (track, playing.cycle, playing.playlist.shuffle)
            if playing.playlist.resume:
                cursor = (track, playing.cycle, playing.playlist.id)
        else:
            playing.reported = True
        self.library.record(
            HistoryEntry(
                self.now(),
                playing.playlist.name,
                playing.track.title,
                event,
                cursor,
            )
        )

    def started(self, generation: int) -> None:
        playing = self.playing
        if playing is not None and playing.command.generation == generation and not playing.started:
            playing.started = True
            self._report(playing, "started")

    def ended(self, generation: int, failed: bool) -> bool:
        playing = self.playing
        if playing is None or playing.command.generation != generation:
            return False
        self._report(playing, "failed" if failed else "ended")
        if failed:
            self._failed.add(playing.track.id)
        state = self.library.snapshot
        playlist = state.playlists.get(playing.playlist.id)
        return (
            self.output_ready()
            and playlist is not None
            and bool(state.ready_tracks.intersection(playlist.track_ids) - self._failed)
        )

    def current_track_valid(self) -> bool:
        playing = self.playing
        if playing is None or not self.output_ready():
            return False
        state = self.library.snapshot
        playlist = state.playlists.get(playing.playlist.id)
        track = state.tracks.get(playing.track.id)
        if (
            playlist is None
            or playlist.id not in self.library.ready_playlists
            or playing.track.id not in playlist.track_ids
            or track != playing.track
        ):
            return False
        key = state.settings.key(track.digest)
        return (
            self.library.cache.path_if_current(track, state.settings, state.records.get(key))
            == playing.path
        )

    def fade_out(self, command: PlaybackCommand) -> None:
        self.audio.fade_out(command)

    def stop(self, generation: int) -> None:
        self.audio.stop(generation)
        playing = self.playing
        if playing is not None and playing.command.generation == generation:
            self.playing = None
            self.library.cache.release(playing.path)
            if not playing.reported:
                self._report(playing, "stopped")
