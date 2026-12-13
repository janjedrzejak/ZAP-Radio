"""Choose validated music and switch sources inside a scheduled grant."""

from __future__ import annotations

import sqlite3
import wave
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from random import Random
from time import time
from typing import Protocol

from zap_radio.database.library import Track
from zap_radio.database.playlists import HistoryEntry, Playlist
from zap_radio.database.store import SchemaError
from zap_radio.library.service import LibraryService, LibrarySnapshot
from zap_radio.scheduler.evaluator import Occurrence
from zap_radio.scheduler.runtime import (
    CUTOFF_MARGIN_SECONDS,
    PlaybackBackendError,
    PlaybackCommand,
    PlaybackPort,
    RuntimeCoordinator,
)

# Leave the media guard and one control heartbeat for preparation.
ANNOUNCEMENT_MARGIN = CUTOFF_MARGIN_SECONDS + 0.250


class MusicOutput(PlaybackPort, Protocol):
    def start_source(self, command: PlaybackCommand, source: Path) -> None: ...
    def stop_with_position(self, generation: int) -> int: ...


def playlist_order(playlist: Playlist, cycle: int) -> tuple[int, ...]:
    tracks = list(playlist.track_ids)
    if playlist.shuffle:
        Random(f"{playlist.id}:{cycle}").shuffle(tracks)
    return tuple(tracks)


@dataclass(frozen=True, slots=True)
class QueuePosition:
    track: int
    cycle: int
    order: tuple[int, ...] = ()


def saved_cursor(playlist: Playlist) -> QueuePosition | None:
    if playlist.resume and playlist.cursor_track is not None:
        return QueuePosition(playlist.cursor_track, playlist.cursor_cycle, playlist.cursor_order)
    return None


def queue_candidates(playlist: Playlist, cursor: QueuePosition | None) -> Iterator[QueuePosition]:
    cycle = cursor.cycle if cursor is not None else 0
    order = (
        cursor.order
        if playlist.shuffle and cursor is not None and cursor.order
        else playlist_order(playlist, cycle)
    )
    index = order.index(cursor.track) + 1 if cursor is not None and cursor.track in order else 0
    members = set(playlist.track_ids)
    for track in order[index:]:
        if track in members:
            yield QueuePosition(track, cycle, order if playlist.shuffle else ())
    # Try one new cycle. This also admits newly added members of a shuffled playlist.
    if index or order != playlist_order(playlist, cycle):
        order = playlist_order(playlist, cycle + 1)
        for track in order:
            yield QueuePosition(track, cycle + 1, order if playlist.shuffle else ())


def available_candidates(
    playlist: Playlist, cursor: QueuePosition | None, ready: frozenset[int]
) -> Iterator[QueuePosition]:
    return (
        candidate for candidate in queue_candidates(playlist, cursor) if candidate.track in ready
    )


@dataclass(slots=True)
class PlayingTrack:
    command: PlaybackCommand
    playlist: Playlist
    track: Track
    path: Path
    queue_position: QueuePosition | None
    started: bool = False
    reported: bool = False
    observed_at: float | None = None
    position_ms: int = 0
    paused: bool = False
    announcement: bool = False
    announcement_id: int | None = None
    return_to: PlayingTrack | None = None
    route: tuple[bytes, int] | None = None


class PlaylistPlayback:
    def __init__(
        self,
        library: LibraryService,
        audio: MusicOutput,
        output_ready: Callable[[], bool],
        *,
        now: Callable[[], float] = time,
        confirm_started: Callable[[int], None] = lambda _generation: None,
        allow_started: Callable[[int], bool] = lambda _generation: True,
        storage_fault: Callable[[], None] = lambda: None,
        output_identity: Callable[[], tuple[bytes, int] | None] = lambda: None,
    ) -> None:
        self.library = library
        self.audio = audio
        self.output_ready = output_ready
        self.now = now
        self._confirm_started = confirm_started
        self._allow_started = allow_started
        self._storage_fault = storage_fault
        self._output_identity = output_identity
        self.playing: PlayingTrack | None = None
        self.occurrence: Occurrence | None = None
        self.failed_tracks: frozenset[int] = frozenset()
        self.cursor: QueuePosition | None = None

    def start(self, command: PlaybackCommand) -> None:
        state = self.library.snapshot
        playlist = state.playlists.get(command.occurrence.slot.playlist_id)
        if playlist is None or playlist.id not in self.library.ready_playlists:
            raise PlaybackBackendError("The scheduled playlist is unavailable")
        if command.occurrence != self.occurrence:
            self.occurrence = command.occurrence
            self.failed_tracks = frozenset()
            self.cursor = saved_cursor(playlist)
        for candidate in available_candidates(
            playlist, self.cursor, state.ready_tracks - self.failed_tracks
        ):
            track = state.tracks[candidate.track]
            path = self._path(track, state, pin=True)
            if path is not None:
                self._start_track(
                    PlayingTrack(
                        command, playlist, track, path, candidate, route=self._output_identity()
                    )
                )
                return
        raise PlaybackBackendError("No current validated track is available")

    def _path(
        self, track: Track, state: LibrarySnapshot, *, pin: bool = False, announcement: bool = False
    ) -> Path | None:
        if state.error or not track.digest:
            return None
        cache = self.library.cache
        lookup = cache.pin if pin else cache.path_if_current
        settings = state.settings.for_announcement() if announcement else state.settings
        return lookup(track, settings, state.records.get(settings.key(track.digest)))

    def _start_track(self, playing: PlayingTrack) -> None:
        self.playing = playing
        if not playing.paused:
            try:
                self.audio.start_source(
                    replace(
                        playing.command, position_ms=playing.position_ms, await_confirmation=True
                    ),
                    playing.path,
                )
            except PlaybackBackendError:
                self._report(playing, "failed")
                raise

    def _report(self, playing: PlayingTrack, event: str) -> None:
        playing.reported = True
        self.library.record(
            HistoryEntry(
                int(self.now()),
                playing.playlist.name,
                playing.track.title,
                event,
                source="announcement" if playing.announcement else "music",
            )
        )

    def started(self, generation: int) -> None:
        playing = self.playing
        if (
            playing is None
            or playing.command.generation != generation
            or playing.started
            or playing.paused
            or not self._allow_started(generation)
        ):
            return
        playing.started = True
        if playing.observed_at is None:
            playing.observed_at = self.now()
            position = playing.queue_position
            cursor = None
            if position is not None and playing.playlist.resume:
                cursor = (position.track, position.cycle, playing.playlist.id)
            try:
                self.library.record_start(
                    HistoryEntry(
                        int(playing.observed_at),
                        playing.playlist.name,
                        playing.track.title,
                        "started",
                        cursor,
                        position.order if position is not None else (),
                        source="announcement" if playing.announcement else "music",
                    )
                )
            except (OSError, sqlite3.Error, SchemaError):
                self._storage_fault()
                return
            if position is not None:
                self.cursor = position
        if self._allow_started(generation):
            self._confirm_started(generation)

    def ended(self, generation: int, failed: bool) -> bool:
        playing = self.playing
        if playing is None or playing.command.generation != generation:
            return False
        self._report(playing, "failed" if failed else "ended")
        if failed or not playing.started:
            self.failed_tracks |= {playing.track.id}
        state = self.library.snapshot
        playlist = state.playlists.get(playing.playlist.id)
        return (
            self.output_ready()
            and playing.route == self._output_identity()
            and playlist is not None
            and bool(state.ready_tracks.intersection(playlist.track_ids) - self.failed_tracks)
        )

    def _valid(self, playing: PlayingTrack) -> bool:
        state = self.library.snapshot
        track = state.tracks.get(playing.track.id)
        playlist = state.playlists.get(playing.playlist.id)
        return (
            self.output_ready()
            and playlist is not None
            and playlist.id in self.library.ready_playlists
            and track == playing.track
            and (
                any(
                    item.id == playing.announcement_id and item.track_id == track.id
                    for item in state.broadcast.announcements
                )
                if playing.announcement
                else track.id in playlist.track_ids
            )
            and self._path(track, state, announcement=playing.announcement) == playing.path
        )

    def current_track_valid(self) -> bool:
        return self.playing is not None and self._valid(self.playing)

    def fade_out(self, command: PlaybackCommand) -> None:
        self.audio.fade_out(command)

    def stop(self, generation: int) -> None:
        self.audio.stop(generation)
        self._release(generation)

    def _release(self, generation: int, *, switching: bool = False) -> None:
        playing = self.playing
        if playing is not None and playing.command.generation == generation:
            self.playing = None
            self.library.cache.release(playing.path)
            if not playing.reported and not switching:
                self._report(playing, "stopped")

    def _park(self, playing: PlayingTrack, generation: int) -> None:
        if playing.paused:
            self.audio.stop(generation)
        else:
            playing.position_ms = self.audio.stop_with_position(generation)
        self._release(generation, switching=True)

    def _restore(self, saved: PlayingTrack, command: PlaybackCommand, *, paused: bool) -> None:
        if not self._valid(saved):
            self._report(saved, "stopped")
            raise PlaybackBackendError("The parked music is no longer authorized")
        path = self._path(saved.track, self.library.snapshot, pin=True)
        if path != saved.path:
            if path is not None:
                self.library.cache.release(path)
            self._report(saved, "stopped")
            raise PlaybackBackendError("The parked music cache changed")
        self._start_track(
            replace(saved, command=command, started=paused, reported=False, paused=paused)
        )

    def toggle_pause(self, runtime: RuntimeCoordinator) -> bool:
        return self.set_paused(runtime, not (self.playing and self.playing.paused))

    def set_paused(self, runtime: RuntimeCoordinator, paused: bool) -> bool:
        playing = self.playing
        if playing is None or not playing.started or playing.announcement:
            return False
        if playing.paused == paused:
            return True
        return runtime.replace_scheduled(
            lambda generation: self._park(playing, generation),
            lambda command: self._restore(playing, command, paused=paused),
            paused=paused,
        )

    def announcement_status(
        self, runtime: RuntimeCoordinator, announcement_id: int | None = None
    ) -> str:
        state = self.library.snapshot
        item = state.broadcast.announcement(announcement_id)
        if item is None:
            return "unassigned"
        asset = self._announcement_asset(state, item.id)
        if asset is None:
            return "unavailable"
        playing = self.playing
        if playing is not None and playing.announcement:
            return "busy"
        remaining = runtime.transition_seconds()
        if remaining <= 0 or playing is None or not playing.started or not self.output_ready():
            return "outside"
        return "ready" if asset[2] + ANNOUNCEMENT_MARGIN < remaining else "too_long"

    def _announcement_asset(
        self, state: LibrarySnapshot, announcement_id: int | None = None
    ) -> tuple[Track, Path, float] | None:
        item = state.broadcast.announcement(announcement_id)
        track = state.tracks.get(item.track_id) if item else None
        if track is None:
            return None
        path = self._path(track, state, announcement=True)
        if path is None:
            return None
        try:
            with wave.open(str(path), "rb") as media:
                if (media.getnchannels(), media.getsampwidth(), media.getframerate()) != (
                    2,
                    2,
                    48000,
                ):
                    return None
                duration = media.getnframes() / media.getframerate()
        except (OSError, wave.Error, EOFError):
            return None
        return (track, path, duration) if duration > 0 else None

    def announce(self, runtime: RuntimeCoordinator, announcement_id: int | None = None) -> str:
        state = self.library.snapshot
        item = state.broadcast.announcement(announcement_id)
        if item is None:
            return "unassigned"
        status = self.announcement_status(runtime, item.id)
        if status != "ready":
            return status
        asset = self._announcement_asset(state, item.id)
        music = self.playing
        if asset is None or music is None:
            return "unavailable"
        track, expected, duration = asset
        path = self._path(track, state, pin=True, announcement=True)
        if path is None:
            return "unavailable"
        handed_off = False
        try:
            if path != expected:
                return "unavailable"
            required = duration + ANNOUNCEMENT_MARGIN
            if required >= runtime.transition_seconds():
                return "too_long"

            def start(command: PlaybackCommand) -> None:
                nonlocal handed_off
                if (
                    not any(
                        current.id == item.id and current.track_id == track.id
                        for current in self.library.snapshot.broadcast.announcements
                    )
                    or self._path(track, self.library.snapshot, announcement=True) != path
                    or not self.output_ready()
                    or music.route != self._output_identity()
                ):
                    raise PlaybackBackendError("The announcement is no longer authorized")
                handed_off = True
                command = replace(
                    command,
                    latest_start=command.monotonic_deadline - duration - CUTOFF_MARGIN_SECONDS,
                )
                self._start_track(
                    PlayingTrack(
                        command,
                        music.playlist,
                        track,
                        path,
                        None,
                        announcement=True,
                        announcement_id=item.id,
                        return_to=music,
                        route=music.route,
                    )
                )

            restored = False

            def restore_if_late(command: PlaybackCommand) -> None:
                nonlocal restored
                self._restore(music, command, paused=music.paused)
                restored = True

            switched = runtime.replace_scheduled(
                lambda generation: self._park(music, generation),
                start,
                required_seconds=required,
                on_insufficient_time=restore_if_late,
                fallback_paused=music.paused,
            )
            if switched:
                return "busy"
            return "too_long" if restored else "switch_failed"
        finally:
            if not handed_off:
                self.library.cache.release(path)

    def complete_announcement(
        self, runtime: RuntimeCoordinator, generation: int, failed: bool
    ) -> bool:
        playing = self.playing
        if playing is None or not playing.announcement or playing.command.generation != generation:
            return False
        saved = playing.return_to
        if failed or not playing.started:
            self._report(playing, "failed")
        elif runtime.remaining_seconds() <= CUTOFF_MARGIN_SECONDS:
            self._report(playing, "stopped")
        else:
            self._report(playing, "ended")
            assert saved is not None
            if runtime.replace_scheduled(
                self.stop,
                lambda command: self._restore(saved, command, paused=saved.paused),
                paused=saved.paused,
            ):
                return True
        runtime.cancel_scheduled(generation)
        return True
