"""Publish the day's projected playlist to a virtualized dashboard model."""

from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Event

from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt

from zap_radio.database.library import Track
from zap_radio.library.forecast import ForecastRow, OnAir, project_queue
from zap_radio.library.playlists import PlaylistPlayback
from zap_radio.library.service import LibrarySnapshot
from zap_radio.scheduler.evaluator import Clock, ScheduleEvaluator
from zap_radio.scheduler.runtime import RuntimeCoordinator
from zap_radio.scheduler.timetable import Timetable

ROW_ROLE = Qt.ItemDataRole.UserRole + 1
ROOT = QModelIndex()


class AirQueueModel(QAbstractListModel):
    def __init__(
        self,
        clock: Clock,
        evaluator: ScheduleEvaluator,
        read_timetable: Callable[[], Timetable | None],
        runtime: RuntimeCoordinator,
        music: PlaylistPlayback,
        read_status: Callable[[], dict],
    ) -> None:
        super().__init__()
        self._clock = clock
        self._evaluator = evaluator
        self._read_timetable = read_timetable
        self._runtime = runtime
        self._music = music
        self._read_status = read_status
        self._rows: tuple[ForecastRow, ...] = ()
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="Air queue")
        self._job: tuple[tuple, Event, Future[tuple[ForecastRow, ...]]] | None = None
        self._requested: tuple | None = None
        self._pause_anchor: tuple[int, datetime] | None = None
        self._closed = False

    def roleNames(self) -> dict[int, bytes]:
        return {ROW_ROLE: b"entry"}

    def rowCount(self, parent=ROOT) -> int:
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if role != ROW_ROLE or not index.isValid() or not 0 <= index.row() < len(self._rows):
            return None
        row = self._rows[index.row()]
        if row.track is None:
            return {
                "heading": True,
                "title": row.occurrence.slot.name,
                "start": self._local_time(row.occurrence.starts_at),
                "end": self._local_time(row.occurrence.ends_at),
            }
        return {
            "heading": False,
            "title": row.track.title,
            "artist": row.track.artist,
            "start": self._local_time(row.start),
            "duration": duration(row.track.duration_ms),
            "partial": duration(row.play_ms) if row.play_ms < row.track.duration_ms else "",
            "current": row.current,
            "observed": row.observed,
            "conditional": row.conditional,
        }

    def _local_time(self, instant: datetime) -> str:
        return self._evaluator.local_time(instant).strftime("%H:%M:%S")

    def _replace(self, rows: tuple[ForecastRow, ...]) -> None:
        if rows == self._rows:
            return
        if len(rows) == len(self._rows) and all(
            before.occurrence == after.occurrence and before.track == after.track
            for before, after in zip(self._rows, rows, strict=True)
        ):
            self._rows = rows
            self.dataChanged.emit(self.index(0), self.index(len(rows) - 1), [ROW_ROLE])
            return
        self.beginResetModel()
        self._rows = rows
        self.endResetModel()

    def _on_air(self, now: datetime) -> tuple[OnAir | None, tuple]:
        playing = self._music.playing
        if playing is None:
            self._pause_anchor = None
            return None, ()
        status = self._read_status()
        offset = status.get("positionMs", playing.position_ms)
        estimate_from = now
        track = playing
        if playing.announcement and playing.return_to is not None:
            track = playing.return_to
            offset = track.position_ms
            extra = max(0, playing.track.duration_ms - status.get("positionMs", 0))
            estimate_from += timedelta(milliseconds=extra)
        if track.paused:
            if self._pause_anchor is None or self._pause_anchor[0] != track.command.generation:
                self._pause_anchor = track.command.generation, estimate_from
            estimate_from = self._pause_anchor[1]
        else:
            self._pause_anchor = None
        observed = (
            datetime.fromtimestamp(track.observed_at, UTC)
            if track.observed_at is not None
            else None
        )
        current = OnAir(
            playing.command.occurrence,
            track.track,
            observed,
            max(0, track.track.duration_ms - offset),
            offset,
            track.queue_position,
            estimate_from,
            track.paused,
        )
        return current, (playing.command.generation, observed, track.paused)

    def _validated(self, state: LibrarySnapshot, track: Track) -> bool:
        record = state.records.get(state.settings.key(track.digest))
        return self._music.library.cache.path_if_current(track, state.settings, record) is not None

    def refresh(self) -> None:
        if self._closed:
            return
        table = self._read_timetable()
        try:
            instant = self._clock.now()
            day = self._evaluator.local_time(instant).date()
            now = instant.astimezone(UTC)
            occurrences = (
                tuple(self._evaluator.occurrences(table, day)) if table is not None else ()
            )
            current, media_key = self._on_air(now)
        except (OSError, OverflowError, TypeError, ValueError):
            now = None
            occurrences, current, media_key = (), None, ()
        state = self._music.library.snapshot
        retired = frozenset(item for item in occurrences if self._runtime.occurrence_retired(item))
        failed = self._music.failed_tracks
        structure = (
            occurrences,
            retired,
            id(state.playlists),
            id(state.ready_tracks),
            media_key,
            failed,
        )
        key = (structure, int(now.timestamp()) if now is not None else None)
        if self._job is not None:
            previous, cancelled, result = self._job
            if previous[0] != structure:
                cancelled.set()
            if not result.done():
                return
            self._job = None
            if not cancelled.is_set():
                try:
                    self._replace(result.result())
                except (OSError, ValueError):
                    self._replace(())
        if not occurrences or not state.loaded or state.error:
            self._replace(())
            return
        if key == self._requested:
            return
        self._requested = key
        cancel = Event()
        future = self._worker.submit(
            lambda: tuple(
                project_queue(
                    state,
                    occurrences,
                    now,
                    current,
                    retired=retired,
                    failed=failed,
                    validate=lambda track: self._validated(state, track),
                    cancelled=cancel.is_set,
                )
            )
        )
        self._job = key, cancel, future

    def close(self) -> None:
        self._closed = True
        if self._job is not None:
            self._job[1].set()
        self._worker.shutdown(wait=True, cancel_futures=True)


def duration(milliseconds: int) -> str:
    seconds = (milliseconds + 999) // 1000
    return f"{seconds // 60}:{seconds % 60:02d}"
