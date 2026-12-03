"""Validated school timetable expressed in local wall time."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from enum import IntEnum, StrEnum
from itertools import pairwise

MINUTES_PER_DAY = 24 * 60


class ScheduleValidationError(ValueError):
    """The timetable contains inconsistent or invalid input."""


class Weekday(IntEnum):
    MONDAY = 0
    TUESDAY = 1
    WEDNESDAY = 2
    THURSDAY = 3
    FRIDAY = 4
    SATURDAY = 5
    SUNDAY = 6


class ExceptionKind(StrEnum):
    HOLIDAY = "holiday"
    SCHOOL_HOLIDAY = "school_holiday"
    EXAM = "exam"
    EVENT = "event"


@dataclass(frozen=True, slots=True)
class Slot:
    name: str
    start_minute: int
    end_minute: int
    playlist_id: str
    enabled: bool = True

    def __post_init__(self) -> None:
        if (
            type(self.start_minute) is not int
            or type(self.end_minute) is not int
            or not 0 <= self.start_minute < self.end_minute <= MINUTES_PER_DAY
        ):
            raise ScheduleValidationError("A slot must have a positive interval within one day")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ScheduleValidationError("A slot must have a name")
        if not isinstance(self.playlist_id, str) or not self.playlist_id.strip():
            raise ScheduleValidationError("A slot must have a playlist identifier")
        if not isinstance(self.enabled, bool):
            raise ScheduleValidationError("Slot status must be enabled or disabled")


def ordered_slots(slots: Iterable[Slot]) -> tuple[Slot, ...]:
    ordered = tuple(sorted(slots, key=lambda slot: slot.start_minute))
    if any(first.end_minute > second.start_minute for first, second in pairwise(ordered)):
        raise ScheduleValidationError("Schedule slots overlap")
    return ordered


@dataclass(frozen=True, slots=True)
class CalendarException:
    day: date
    kind: ExceptionKind
    slots: tuple[Slot, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.day, date) or isinstance(self.day, datetime):
            raise ScheduleValidationError("An exception must refer to a local calendar date")
        if not isinstance(self.kind, ExceptionKind):
            raise ScheduleValidationError("An exception must have a recognized category")
        object.__setattr__(self, "slots", ordered_slots(self.slots))


@dataclass(frozen=True, slots=True)
class Timetable:
    weekdays: tuple[tuple[Slot, ...], ...] = ((),) * len(Weekday)
    exceptions: tuple[CalendarException, ...] = ()

    def __post_init__(self) -> None:
        if len(self.weekdays) != len(Weekday):
            raise ScheduleValidationError("A week must contain seven days starting on Monday")
        if len({item.day for item in self.exceptions}) != len(self.exceptions):
            raise ScheduleValidationError("Each date may have only one calendar exception")
        object.__setattr__(self, "weekdays", tuple(map(ordered_slots, self.weekdays)))
        object.__setattr__(
            self, "exceptions", tuple(sorted(self.exceptions, key=lambda item: item.day))
        )

    def slots_for(self, day: date) -> tuple[Slot, ...]:
        for exception in self.exceptions:
            if exception.day == day:
                return exception.slots
        return self.weekdays[day.weekday()]
