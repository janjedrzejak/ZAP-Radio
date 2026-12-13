"""Project the same playlist candidates without taking pins or writing cursors."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta

from zap_radio.database.library import Track
from zap_radio.library.playlists import QueuePosition, available_candidates, saved_cursor
from zap_radio.library.service import LibrarySnapshot
from zap_radio.scheduler.evaluator import Occurrence
from zap_radio.scheduler.runtime import CUTOFF_MARGIN_SECONDS

MEDIA_GUARD = timedelta(seconds=CUTOFF_MARGIN_SECONDS)


@dataclass(frozen=True, slots=True)
class OnAir:
    occurrence: Occurrence
    track: Track
    observed_at: datetime | None
    remaining_ms: int
    position_ms: int
    cursor: QueuePosition | None
    estimate_from: datetime
    paused: bool = False


@dataclass(frozen=True, slots=True)
class ForecastRow:
    occurrence: Occurrence
    track: Track | None = None
    start: datetime | None = None
    play_ms: int = 0
    current: bool = False
    observed: bool = False
    conditional: bool = False


def milliseconds(span: timedelta) -> int:
    return max(0, span // timedelta(milliseconds=1))


def project_queue(
    state: LibrarySnapshot,
    occurrences: tuple[Occurrence, ...],
    now: datetime,
    current: OnAir | None,
    *,
    retired: frozenset[Occurrence] = frozenset(),
    failed: frozenset[int] = frozenset(),
    validate: Callable[[Track], bool] = lambda _track: True,
    cancelled: Callable[[], bool] = lambda: False,
) -> Iterator[ForecastRow]:
    needed = {item.slot.playlist_id for item in occurrences}
    members = {
        track_id
        for key in needed
        if (playlist := state.playlists.get(key)) is not None
        for track_id in playlist.track_ids
    }
    ready = set()
    for track_id in state.ready_tracks & members:
        if cancelled():
            return
        track = state.tracks[track_id]
        if track.duration_ms > 0 and validate(track):
            ready.add(track_id)
    available = frozenset(ready)
    cursors: dict[str, QueuePosition | None] = {}
    conditional = False
    for occurrence in occurrences:
        if cancelled():
            return
        active = current if current is not None and current.occurrence == occurrence else None
        if occurrence.ends_at <= now or occurrence in retired:
            continue
        yield ForecastRow(occurrence)
        key = occurrence.slot.playlist_id
        playlist = state.playlists.get(key)
        if playlist is None:
            continue
        start = max(now, occurrence.starts_at)
        end = occurrence.ends_at - MEDIA_GUARD
        cursor = cursors.get(key, saved_cursor(playlist)) if playlist.resume else None
        if active is not None:
            conditional = active.paused
            start = active.estimate_from
            remaining = min(active.remaining_ms, milliseconds(end - start))
            yield ForecastRow(
                occurrence,
                active.track,
                active.observed_at or start,
                active.position_ms + remaining,
                current=True,
                observed=active.observed_at is not None,
                conditional=conditional,
            )
            start += timedelta(milliseconds=remaining)
            cursor = active.cursor or cursor
        eligible = available - failed if active is not None else available
        if active is not None and active.track.id not in eligible:
            # The next runtime pulse will retire the invalid active generation.
            eligible = frozenset()
        while start < min(end, occurrence.fades_at):
            before = start
            candidates = available_candidates(playlist, cursor, eligible)
            for candidate in candidates:
                if cancelled():
                    return
                track = state.tracks[candidate.track]
                play_ms = min(track.duration_ms, milliseconds(end - start))
                if play_ms <= 0:
                    break
                yield ForecastRow(occurrence, track, start, play_ms, conditional=conditional)
                start += timedelta(milliseconds=play_ms)
                cursor = candidate
                if start >= min(end, occurrence.fades_at):
                    break
            else:
                if start == before:
                    break
                continue
            break
        if playlist.resume:
            cursors[key] = cursor
