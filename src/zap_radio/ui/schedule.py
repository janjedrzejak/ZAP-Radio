"""Translate operator timetable edits into atomic changes to the timetable."""

import re
from collections.abc import Callable
from datetime import date

from PySide6.QtCore import Property, QObject, Signal
from PySide6.QtCore import Slot as QtSlot

from zap_radio.database.schedule_store import ScheduleStorageError, ScheduleStore
from zap_radio.scheduler.evaluator import ScheduleEvaluator
from zap_radio.scheduler.timetable import (
    CalendarException,
    ExceptionKind,
    Slot,
    Timetable,
    Weekday,
)
from zap_radio.ui.dashboard import slot_row


def _minutes(value: str) -> int:
    if not re.fullmatch(r"[0-9]{2}:[0-5][0-9]", value):
        raise ValueError("Invalid wall time")
    hour, minute = map(int, value.split(":"))
    return hour * 60 + minute


def _date(value: str) -> date:
    day = date.fromisoformat(value)
    if day.isoformat() != value:
        raise ValueError("Expected an ISO calendar date")
    return day


class ScheduleControls(QObject):
    changed = Signal()
    edited = Signal()

    def __init__(
        self,
        store: ScheduleStore,
        evaluator: ScheduleEvaluator,
        playlist_names: Callable[[], dict[str, str]],
    ) -> None:
        super().__init__()
        self._store = store
        self._evaluator = evaluator
        self._playlist_names = playlist_names
        self._timetable: Timetable | None = None
        self._message = ""
        self._write_failed = False
        self.read()

    def read(self) -> Timetable | None:
        try:
            timetable = self._store.read()
        except ScheduleStorageError:
            timetable = None
            self._set_message("storage_error")
        previous, self._timetable = self._timetable, timetable
        if timetable != previous:
            self.changed.emit()
        return self.current

    @property
    def current(self) -> Timetable | None:
        return None if self._write_failed else self._timetable

    @Property(str, notify=changed)
    def message(self) -> str:
        return self._message

    @Property("QVariantList", notify=changed)
    def week(self) -> list:
        names = self._playlist_names()
        timetable = self._timetable or Timetable()
        return [[slot_row(slot, names) for slot in slots] for slots in timetable.weekdays]

    @Property("QVariantList", notify=changed)
    def exceptions(self) -> list[dict]:
        names = self._playlist_names()
        timetable = self._timetable or Timetable()
        return [
            {
                "date": item.day.isoformat(),
                "kind": item.kind.value,
                "slots": [slot_row(slot, names) for slot in item.slots],
            }
            for item in timetable.exceptions
        ]

    @QtSlot()
    def refresh_playlists(self) -> None:
        self.changed.emit()

    def _set_message(self, message: str) -> None:
        if message != self._message:
            self._message = message
            self.changed.emit()

    def _edit(self, action: Callable[[Timetable], None]) -> bool:
        self.read()
        timetable = self._timetable
        if timetable is None:
            return False
        try:
            action(timetable)
        except ScheduleStorageError:
            self._write_failed = True
            self._set_message("storage_error")
            self.edited.emit()
            return False
        except (OverflowError, ValueError):
            self._set_message("invalid_edit")
            return False
        self._write_failed = False
        if self.read() is None:
            self._write_failed = True
            self.edited.emit()
            return False
        self._set_message("saved")
        self.edited.emit()
        return True

    def _write_slots(
        self,
        timetable: Timetable,
        weekday: int,
        date_text: str,
        edit: Callable[[list[Slot]], None],
    ) -> None:
        if date_text:
            day = _date(date_text)
            exception = next((item for item in timetable.exceptions if item.day == day), None)
            if exception is None:
                raise ValueError("An existing exception is required")
            slots = list(exception.slots)
            edit(slots)
            self._save_exception(CalendarException(day, exception.kind, tuple(slots)))
        else:
            day_of_week = Weekday(weekday)
            slots = list(timetable.weekdays[day_of_week])
            edit(slots)
            self._store.replace_weekday(day_of_week, slots)

    def _save_exception(self, exception: CalendarException) -> None:
        single_day = Timetable(exceptions=(exception,))
        tuple(self._evaluator.occurrences(single_day, exception.day))
        self._store.replace_exception(exception)

    @QtSlot(int, str, int, str, str, str, str, bool, result=bool)
    def saveSlot(
        self,
        weekday: int,
        date_text: str,
        index: int,
        name: str,
        start: str,
        end: str,
        playlist: str,
        enabled: bool,
    ) -> bool:
        def edit(slots: list[Slot]) -> None:
            if playlist not in self._playlist_names():
                raise ValueError("A known playlist is required")
            slot = Slot(name.strip(), _minutes(start), _minutes(end), playlist, enabled)
            if index == -1:
                slots.append(slot)
            elif 0 <= index < len(slots):
                slots[index] = slot
            else:
                raise ValueError("The selected slot is unavailable")

        return self._edit(lambda timetable: self._write_slots(timetable, weekday, date_text, edit))

    @QtSlot(int, str, int, result=bool)
    def removeSlot(self, weekday: int, date_text: str, index: int) -> bool:
        def edit(slots: list[Slot]) -> None:
            if not 0 <= index < len(slots):
                raise ValueError("The selected slot is unavailable")
            slots.pop(index)

        return self._edit(lambda timetable: self._write_slots(timetable, weekday, date_text, edit))

    @QtSlot(int, int, result=bool)
    def copyDay(self, source: int, target: int) -> bool:
        def apply(timetable: Timetable) -> None:
            source_day, target_day = Weekday(source), Weekday(target)
            names = self._playlist_names()
            if source_day == target_day or any(
                slot.enabled and slot.playlist_id not in names
                for slot in timetable.weekdays[source_day]
            ):
                raise ValueError("The source day cannot be copied")
            self._store.copy_weekday(source_day, target_day)

        return self._edit(apply)

    @QtSlot(str, str, bool, result=bool)
    def saveException(self, value: str, kind: str, close_day: bool) -> bool:
        def apply(timetable: Timetable) -> None:
            day = _date(value)
            previous = next((item for item in timetable.exceptions if item.day == day), None)
            slots = previous.slots if previous is not None and not close_day else ()
            self._save_exception(CalendarException(day, ExceptionKind(kind), slots))

        return self._edit(apply)

    @QtSlot(str, result=bool)
    def removeException(self, value: str) -> bool:
        return self._edit(lambda _timetable: self._store.remove_exception(_date(value)))
