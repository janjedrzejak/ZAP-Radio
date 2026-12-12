from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta

import pytest

from zap_radio.core.safety import SafetySnapshot
from zap_radio.scheduler.evaluator import PlaybackReason, ScheduleEvaluator
from zap_radio.scheduler.timetable import CalendarException, ExceptionKind, Slot, Timetable, Weekday

MONDAY = date(2026, 12, 7)
BREAK = Slot("Morning break", 540, 550, "regular")
ARMED = SafetySnapshot(automation_configured=True, session_active=True)
READY = frozenset({"regular"})


@dataclass
class FixedClock:
    value: datetime

    def now(self) -> datetime:
        return self.value


def week_with(weekday: Weekday, *slots: Slot) -> Timetable:
    return Timetable(tuple(slots if day == weekday else () for day in Weekday))


@pytest.mark.parametrize(
    "instant, reason, authorized",
    [
        ("2026-12-07T07:59:59+00:00", PlaybackReason.OUTSIDE_SLOT, False),
        ("2026-12-07T08:00:00+00:00", PlaybackReason.SCHEDULED_PLAYBACK, True),
        ("2026-12-07T08:09:54+00:00", PlaybackReason.SCHEDULED_PLAYBACK, True),
        ("2026-12-07T08:09:55+00:00", PlaybackReason.SCHEDULED_FADE_OUT, True),
        ("2026-12-07T08:10:00+00:00", PlaybackReason.OUTSIDE_SLOT, False),
        ("2026-12-08T08:05:00+00:00", PlaybackReason.OUTSIDE_SLOT, False),
    ],
)
def test_authorizes_only_half_open_break_and_fade(instant, reason, authorized):
    evaluator = ScheduleEvaluator(FixedClock(datetime.fromisoformat(instant)))
    decision = evaluator.evaluate(week_with(Weekday.MONDAY, BREAK), ARMED, READY)
    assert decision.reason is reason
    assert decision.authorized is authorized
    if authorized:
        assert decision.occurrence.identity == (MONDAY, 540)
        assert decision.occurrence.ends_at == datetime(2026, 12, 7, 8, 10, tzinfo=UTC)


def test_adjacent_slot_starts_when_the_old_occurrence_ends():
    following = Slot("Second break", 550, 560, "regular")
    evaluator = ScheduleEvaluator(FixedClock(datetime(2026, 12, 7, 8, 10, tzinfo=UTC)))
    decision = evaluator.evaluate(week_with(Weekday.MONDAY, BREAK, following), ARMED, READY)
    assert decision.reason is PlaybackReason.SCHEDULED_PLAYBACK
    assert decision.occurrence.slot == following


def test_end_of_local_day_remains_exclusive():
    last = Slot("End of day", 1430, 1440, "regular")
    clock = FixedClock(datetime(2026, 12, 7, 22, 59, tzinfo=UTC))
    evaluator = ScheduleEvaluator(clock)
    timetable = week_with(Weekday.MONDAY, last)
    assert evaluator.evaluate(timetable, ARMED, READY).authorized
    clock.value += timedelta(minutes=1)
    assert not evaluator.evaluate(timetable, ARMED, READY).authorized


def test_fade_cannot_start_before_slot_start():
    evaluator = ScheduleEvaluator(
        FixedClock(datetime(2026, 12, 7, 8, tzinfo=UTC)), fade_duration=timedelta(days=1)
    )
    result = evaluator.evaluate(week_with(Weekday.MONDAY, BREAK), ARMED, READY)
    assert result.reason is PlaybackReason.SCHEDULED_FADE_OUT
    assert result.occurrence.fades_at == result.occurrence.starts_at


def test_closed_day_and_replacement_take_precedence_over_weekly_slots():
    clock = FixedClock(datetime(2026, 12, 7, 8, 5, tzinfo=UTC))
    evaluator = ScheduleEvaluator(clock)
    weekly = week_with(Weekday.MONDAY, BREAK)
    closed = replace(weekly, exceptions=(CalendarException(MONDAY, ExceptionKind.HOLIDAY),))
    special = Slot("Exam break", 600, 610, "regular")
    replacement = replace(
        weekly, exceptions=(CalendarException(MONDAY, ExceptionKind.EXAM, (special,)),)
    )
    assert evaluator.evaluate(closed, ARMED, READY).reason is PlaybackReason.OUTSIDE_SLOT
    assert evaluator.evaluate(replacement, ARMED, READY).reason is PlaybackReason.OUTSIDE_SLOT
    clock.value = datetime(2026, 12, 7, 9, 5, tzinfo=UTC)
    assert evaluator.evaluate(replacement, ARMED, READY).occurrence.slot == special


@pytest.mark.parametrize(
    "safety, reason",
    [
        (replace(ARMED, emergency_stop=True, recovery_required=True), PlaybackReason.STOP),
        (replace(ARMED, stop_pending=True), PlaybackReason.STOP),
        (replace(ARMED, recovery_required=True), PlaybackReason.SAFETY_INHIBIT),
        (replace(ARMED, storage_available=False), PlaybackReason.SAFETY_INHIBIT),
        (replace(ARMED, session_active=False), PlaybackReason.SAFETY_INHIBIT),
        (replace(ARMED, automation_configured=False), PlaybackReason.AUTOMATION_DISABLED),
    ],
)
def test_safety_has_priority_even_if_the_timetable_is_unavailable(safety, reason):
    evaluator = ScheduleEvaluator(FixedClock(datetime(2026, 12, 7, 8, 5, tzinfo=UTC)))
    assert evaluator.evaluate(None, safety, READY).reason is reason


def test_missing_timetable_disabled_slot_and_unready_playlist_remain_silent():
    evaluator = ScheduleEvaluator(FixedClock(datetime(2026, 12, 7, 8, 5, tzinfo=UTC)))
    assert evaluator.evaluate(None, ARMED, READY).reason is PlaybackReason.TIMETABLE_UNAVAILABLE
    disabled = week_with(Weekday.MONDAY, replace(BREAK, enabled=False))
    assert evaluator.evaluate(disabled, ARMED, READY).reason is PlaybackReason.OUTSIDE_SLOT
    no_tracks = evaluator.evaluate(week_with(Weekday.MONDAY, BREAK), ARMED, frozenset())
    assert no_tracks.reason is PlaybackReason.PLAYLIST_UNAVAILABLE
    assert not no_tracks.authorized


@pytest.mark.parametrize(
    "instant",
    [
        datetime(2026, 3, 29, 1, 15, tzinfo=UTC),
        datetime(2026, 10, 25, 0, 15, tzinfo=UTC),
        datetime(2026, 10, 25, 1, 15, tzinfo=UTC),
    ],
)
def test_warsaw_dst_gaps_and_folds_fail_closed(instant):
    evaluator = ScheduleEvaluator(FixedClock(instant))
    timetable = week_with(Weekday.SUNDAY, Slot("Uncertain break", 130, 140, "regular"))
    decision = evaluator.evaluate(timetable, ARMED, READY)
    assert decision.reason is PlaybackReason.INVALID_SLOT_TIME
    assert not decision.authorized


def test_unique_local_boundaries_on_dst_day_resolve_to_utc():
    evaluator = ScheduleEvaluator(FixedClock(datetime(2026, 3, 29, 1, 0, tzinfo=UTC)))
    timetable = week_with(Weekday.SUNDAY, Slot("After shift", 180, 190, "regular"))
    result = evaluator.evaluate(timetable, ARMED, READY)
    assert result.authorized
    assert result.occurrence.ends_at == datetime(2026, 3, 29, 1, 10, tzinfo=UTC)


def test_naive_clock_or_missing_time_zone_fails_closed():
    clock = FixedClock(datetime(2026, 12, 7, 8, 5))
    evaluator = ScheduleEvaluator(clock)
    timetable = week_with(Weekday.MONDAY, BREAK)
    assert evaluator.evaluate(timetable, ARMED, READY).reason is PlaybackReason.CLOCK_UNAVAILABLE
    evaluator = ScheduleEvaluator(clock, timezone_name="Invalid/Zone")
    assert (
        evaluator.evaluate(timetable, ARMED, READY).reason is PlaybackReason.TIME_ZONE_UNAVAILABLE
    )


def test_clock_io_failure_fails_closed():
    class UnavailableClock:
        def now(self) -> datetime:
            raise OSError("Time source unavailable")

    evaluator = ScheduleEvaluator(UnavailableClock())
    assert evaluator.evaluate(Timetable(), ARMED, READY).reason is PlaybackReason.CLOCK_UNAVAILABLE
