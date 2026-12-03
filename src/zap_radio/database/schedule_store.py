"""Atomic timetable changes and consistent SQLite snapshots."""

import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import date

from zap_radio.database.store import Database, SchemaError
from zap_radio.scheduler.timetable import (
    CalendarException,
    ExceptionKind,
    ScheduleValidationError,
    Slot,
    Timetable,
    Weekday,
    ordered_slots,
)

_SLOT_FIELDS = "start_minute, end_minute, name, playlist_id, enabled"


class ScheduleStorageError(RuntimeError):
    """The timetable could not be safely read or changed."""


def _read_slot(row: tuple) -> Slot:
    start, end, name, playlist_id, enabled = row
    if enabled not in (0, 1):
        raise ScheduleValidationError("Invalid stored slot status")
    return Slot(name, start, end, playlist_id, bool(enabled))


def _slot_values(slots: Iterable[Slot], scope: int | str) -> Iterator[tuple]:
    for slot in slots:
        yield (scope, slot.start_minute, slot.end_minute, slot.name, slot.playlist_id, slot.enabled)


class ScheduleStore:
    def __init__(self, database: Database) -> None:
        self._database = database

    def read(self) -> Timetable:
        try:
            with self._database.connect() as conn, conn:
                conn.execute("BEGIN")
                self._database.require_current_schema(conn)
                week: list[list[Slot]] = [[] for _ in Weekday]
                for weekday, *row in conn.execute(
                    f"SELECT weekday, {_SLOT_FIELDS} FROM weekly_slots"
                ):
                    week[Weekday(weekday)].append(_read_slot(tuple(row)))

                exceptions = dict(conn.execute("SELECT local_date, kind FROM calendar_exceptions"))
                replacements: dict[str, list[Slot]] = {day: [] for day in exceptions}
                for day, *row in conn.execute(
                    f"SELECT local_date, {_SLOT_FIELDS} FROM exception_slots"
                ):
                    if day not in replacements:
                        raise ScheduleValidationError(
                            "Replacement slots are missing their exception"
                        )
                    replacements[day].append(_read_slot(tuple(row)))

                calendar = []
                for raw_date, kind in exceptions.items():
                    day = date.fromisoformat(raw_date)
                    if day.isoformat() != raw_date:
                        raise ScheduleValidationError("Invalid stored calendar date")
                    calendar.append(
                        CalendarException(day, ExceptionKind(kind), tuple(replacements[raw_date]))
                    )
                return Timetable(tuple(map(tuple, week)), tuple(calendar))
        except (OSError, sqlite3.Error, SchemaError, ValueError) as error:
            raise ScheduleStorageError("The stored timetable could not be validated") from error

    @contextmanager
    def _edit(self) -> Iterator[sqlite3.Connection]:
        try:
            with self._database.transaction() as conn:
                self._database.require_current_schema(conn)
                yield conn
        except (OSError, sqlite3.Error, SchemaError) as error:
            raise ScheduleStorageError("The timetable change could not be saved") from error

    def replace_weekday(self, weekday: Weekday, slots: Iterable[Slot]) -> None:
        weekday = Weekday(weekday)
        slots = ordered_slots(slots)
        with self._edit() as conn:
            conn.execute("DELETE FROM weekly_slots WHERE weekday = ?", (weekday,))
            conn.executemany(
                f"INSERT INTO weekly_slots (weekday, {_SLOT_FIELDS}) VALUES (?, ?, ?, ?, ?, ?)",
                _slot_values(slots, weekday),
            )

    def copy_weekday(self, source: Weekday, target: Weekday) -> None:
        source, target = Weekday(source), Weekday(target)
        if source == target:
            return
        with self._edit() as conn:
            conn.execute("DELETE FROM weekly_slots WHERE weekday = ?", (target,))
            conn.execute(
                f"""INSERT INTO weekly_slots (weekday, {_SLOT_FIELDS})
                    SELECT ?, {_SLOT_FIELDS} FROM weekly_slots WHERE weekday = ?""",
                (target, source),
            )

    def replace_exception(self, exception: CalendarException) -> None:
        day = exception.day.isoformat()
        with self._edit() as conn:
            conn.execute("DELETE FROM calendar_exceptions WHERE local_date = ?", (day,))
            conn.execute("INSERT INTO calendar_exceptions VALUES (?, ?)", (day, exception.kind))
            conn.executemany(
                f"INSERT INTO exception_slots (local_date, {_SLOT_FIELDS}) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                _slot_values(exception.slots, day),
            )

    def remove_exception(self, day: date) -> None:
        with self._edit() as conn:
            conn.execute("DELETE FROM calendar_exceptions WHERE local_date = ?", (day.isoformat(),))
