"""Present the school clock and timetable independently of playback authorization."""

from collections.abc import Callable
from datetime import timedelta
from math import ceil

from PySide6.QtCore import Property, QObject, Signal

from zap_radio.scheduler.evaluator import Clock, ScheduleEvaluator
from zap_radio.scheduler.runtime import RuntimeCoordinator
from zap_radio.scheduler.timetable import Slot, Timetable


def wall_time(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def slot_row(slot: Slot, playlist_names: dict[str, str]) -> dict:
    return {
        "name": slot.name,
        "start": wall_time(slot.start_minute),
        "end": wall_time(slot.end_minute),
        "playlistId": slot.playlist_id,
        "playlist": playlist_names.get(slot.playlist_id, ""),
        "enabled": slot.enabled,
    }


class DashboardControls(QObject):
    changed = Signal()

    def __init__(
        self,
        clock: Clock,
        evaluator: ScheduleEvaluator,
        read_timetable: Callable[[], Timetable | None],
        playlist_names: Callable[[], dict[str, str]],
        runtime: RuntimeCoordinator | None = None,
    ) -> None:
        super().__init__()
        self._clock = clock
        self._evaluator = evaluator
        self._read_timetable = read_timetable
        self._playlist_names = playlist_names
        self._runtime = runtime
        self._data: dict = {}

    @Property("QVariantMap", notify=changed)
    def data(self) -> dict:
        return self._data

    def refresh(self) -> None:
        try:
            data = self._calendar()
            grant = self._runtime.active_countdown() if self._runtime is not None else None
            if grant is not None:
                mode, generation, milliseconds = grant
                data.update(activeMode=mode, generation=generation, activeMs=milliseconds)
        except (OSError, OverflowError, TypeError, ValueError):
            data = {"status": "clock_unavailable"}
        if data != self._data:
            self._data = data
            self.changed.emit()

    def _calendar(self) -> dict:
        now = self._clock.now()
        local = self._evaluator.local_time(now)
        day = local.date()
        data = {
            "date": day.isoformat(),
            "time": local.strftime("%H:%M:%S"),
            "zone": local.tzname() or "",
        }
        timetable = self._read_timetable()
        if timetable is None:
            return {**data, "status": "timetable_unavailable"}
        names = self._playlist_names()
        data["slots"] = [slot_row(slot, names) for slot in timetable.slots_for(day)]
        exception_days = {item.day for item in timetable.exceptions}
        data["exception"] = next(
            (item.kind.value for item in timetable.exceptions if item.day == day), ""
        )
        try:
            today = tuple(self._evaluator.occurrences(timetable, day))
        except (OverflowError, ValueError):
            return {**data, "status": "invalid_slot_time"}
        for occurrence in today:
            if occurrence.starts_at <= now < occurrence.ends_at:
                data["current"] = slot_row(occurrence.slot, names)
                data["secondsLeft"] = ceil((occurrence.ends_at - now).total_seconds())
            elif now < occurrence.starts_at:
                data["next"] = {**slot_row(occurrence.slot, names), "date": day.isoformat()}
                data["nextSeconds"] = ceil((occurrence.starts_at - now).total_seconds())
                return data

        # Each exception can replace one weekly candidate. Include future replacements
        # even when the weekly timetable is empty.
        candidates = {candidate for candidate in exception_days if candidate > day}
        if any(slot.enabled for slots in timetable.weekdays for slot in slots):
            for offset in range(1, 8 + 7 * len(exception_days)):
                candidates.add(day + timedelta(days=offset))
        for candidate in sorted(candidates):
            try:
                occurrences = tuple(self._evaluator.occurrences(timetable, candidate))
            except (OverflowError, ValueError):
                continue
            if occurrences:
                data["next"] = {
                    **slot_row(occurrences[0].slot, names),
                    "date": candidate.isoformat(),
                }
                data["nextSeconds"] = ceil((occurrences[0].starts_at - now).total_seconds())
                break
        return data
