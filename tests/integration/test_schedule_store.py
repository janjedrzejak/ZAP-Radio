import sqlite3
from contextlib import closing
from datetime import date

import pytest

from zap_radio.core.safety import SafetyService
from zap_radio.database.schedule_store import ScheduleStorageError, ScheduleStore
from zap_radio.database.store import MIGRATIONS, Database
from zap_radio.scheduler.timetable import (
    CalendarException,
    ExceptionKind,
    ScheduleValidationError,
    Slot,
    Weekday,
)

MONDAY = date(2026, 12, 7)
TUESDAY = date(2026, 12, 8)
FIRST_BREAK = Slot("Morning break", 540, 550, "quiet")
NEXT_BREAK = Slot("Long break", 550, 570, "regular", enabled=False)
EVENT = Slot("School event", 600, 660, "event")


@pytest.fixture
def database(tmp_path):
    database = Database(tmp_path / "radio.sqlite3")
    database.initialize()
    return database


def test_adjacent_slots_and_disabled_state_survive_reopening(database):
    store = ScheduleStore(database)
    store.replace_weekday(Weekday.MONDAY, (NEXT_BREAK, FIRST_BREAK))
    reopened = ScheduleStore(Database(database.path)).read()
    assert reopened.slots_for(MONDAY) == (FIRST_BREAK, NEXT_BREAK)
    assert not reopened.slots_for(TUESDAY)


@pytest.mark.parametrize("start, end", [(540, 540), (550, 540), (-1, 10), (1380, 1441)])
def test_invalid_intervals_are_rejected(start, end):
    with pytest.raises(ScheduleValidationError):
        Slot("Invalid", start, end, "regular")


def test_overlapping_disabled_slot_leaves_the_original_day_intact(database):
    store = ScheduleStore(database)
    store.replace_weekday(Weekday.MONDAY, (FIRST_BREAK,))
    overlap = Slot("Disabled overlap", 545, 570, "regular", enabled=False)
    with pytest.raises(ScheduleValidationError, match="overlap"):
        store.replace_weekday(Weekday.MONDAY, (FIRST_BREAK, overlap))
    assert store.read().slots_for(MONDAY) == (FIRST_BREAK,)


def test_closures_replacements_and_removal_apply_to_one_date(database):
    store = ScheduleStore(database)
    store.replace_weekday(Weekday.MONDAY, (FIRST_BREAK,))
    store.copy_weekday(Weekday.MONDAY, Weekday.TUESDAY)
    store.copy_weekday(Weekday.MONDAY, Weekday.MONDAY)
    store.replace_exception(CalendarException(MONDAY, ExceptionKind.SCHOOL_HOLIDAY))
    store.replace_exception(CalendarException(TUESDAY, ExceptionKind.EVENT, (EVENT,)))
    timetable = store.read()
    assert timetable.slots_for(MONDAY) == ()
    assert timetable.slots_for(TUESDAY) == (EVENT,)
    assert timetable.slots_for(date(2026, 12, 14)) == (FIRST_BREAK,)
    store.remove_exception(TUESDAY)
    assert store.read().slots_for(TUESDAY) == (FIRST_BREAK,)


@pytest.mark.parametrize("is_exception", [False, True])
def test_failed_write_rolls_back_a_whole_replacement(database, is_exception):
    store = ScheduleStore(database)
    if is_exception:
        table = "exception_slots"
        store.replace_exception(CalendarException(MONDAY, ExceptionKind.EXAM, (FIRST_BREAK,)))
    else:
        table = "weekly_slots"
        store.replace_weekday(Weekday.MONDAY, (FIRST_BREAK,))
    with database.transaction() as conn:
        conn.execute(f"""CREATE TRIGGER reject_second_slot BEFORE INSERT ON {table}
            WHEN NEW.name = 'Rejected' BEGIN SELECT RAISE(ABORT, 'Test write failure'); END""")
    replacement = (EVENT, Slot("Rejected", 660, 670, "regular"))
    with pytest.raises(ScheduleStorageError):
        if is_exception:
            store.replace_exception(CalendarException(MONDAY, ExceptionKind.EVENT, replacement))
        else:
            store.replace_weekday(Weekday.MONDAY, replacement)
    assert store.read().slots_for(MONDAY) == (FIRST_BREAK,)
    if is_exception:
        assert store.read().exceptions[0].kind is ExceptionKind.EXAM


@pytest.mark.parametrize("table, scope", [("weekly_slots", 0), ("exception_slots", "2026-12-07")])
def test_database_rejects_direct_overlap_on_insert_and_update(database, table, scope):
    store = ScheduleStore(database)
    store.replace_weekday(Weekday.MONDAY, (FIRST_BREAK, NEXT_BREAK))
    store.replace_exception(
        CalendarException(MONDAY, ExceptionKind.EVENT, (FIRST_BREAK, NEXT_BREAK))
    )
    with database.transaction() as conn:
        with pytest.raises(sqlite3.IntegrityError, match="Overlapping schedule slots"):
            conn.execute(f"INSERT INTO {table} VALUES (?, 545, 548, 'Overlap', 'a', 1)", (scope,))
        with pytest.raises(sqlite3.IntegrityError, match="Overlapping schedule slots"):
            conn.execute(f"UPDATE {table} SET end_minute = 551 WHERE start_minute = 540")


def test_corrupt_calendar_date_is_rejected(database):
    with database.transaction() as conn:
        conn.execute("INSERT INTO calendar_exceptions VALUES ('2026-02-31', 'exam')")
    with pytest.raises(ScheduleStorageError, match="could not be validated"):
        ScheduleStore(database).read()


def test_upgrade_from_v2_keeps_emergency_stop_and_defaults_to_empty_timetable(tmp_path):
    database = Database(tmp_path / "radio.sqlite3")
    with closing(sqlite3.connect(database.path)) as conn, conn:
        for migration in MIGRATIONS[:2]:
            for statement in migration:
                conn.execute(statement)
        conn.execute("UPDATE safety_state SET emergency_stop = 1")
        conn.execute("PRAGMA user_version = 2")
    safety = SafetyService(database)
    assert safety.snapshot.emergency_stop
    assert not safety.snapshot.automation_allowed
    assert not ScheduleStore(database).read().slots_for(MONDAY)
    safety.finish()
