"""Deterministic authorization of scheduled playback, with no audio side effects."""

from collections.abc import Set
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from typing import Protocol
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from zap_radio.core.safety import SafetySnapshot
from zap_radio.scheduler.timetable import Slot, Timetable

SCHOOL_TIME_ZONE = "Europe/Warsaw"


class Clock(Protocol):
    def now(self) -> datetime: ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class PlaybackReason(StrEnum):
    STOP = "stop"
    SAFETY_INHIBIT = "safety_inhibit"
    AUTOMATION_DISABLED = "automation_disabled"
    TIMETABLE_UNAVAILABLE = "timetable_unavailable"
    TIME_ZONE_UNAVAILABLE = "time_zone_unavailable"
    CLOCK_UNAVAILABLE = "clock_unavailable"
    INVALID_SLOT_TIME = "invalid_slot_time"
    OUTSIDE_SLOT = "outside_slot"
    PLAYLIST_UNAVAILABLE = "playlist_unavailable"
    SCHEDULED_PLAYBACK = "scheduled_playback"
    SCHEDULED_FADE_OUT = "scheduled_fade_out"
    CLOCK_DISCONTINUITY = "clock_discontinuity"
    OCCURRENCE_RETIRED = "occurrence_retired"
    OUTPUT_ENDED = "output_ended"
    OUTPUT_UNAVAILABLE = "output_unavailable"
    OUTPUT_STOP_FAILED = "output_stop_failed"
    MANUAL = "manual"
    CALIBRATION = "calibration"
    SHUTDOWN = "shutdown"


@dataclass(frozen=True, slots=True)
class Occurrence:
    local_date: date
    slot: Slot
    starts_at: datetime
    ends_at: datetime
    fades_at: datetime

    @property
    def identity(self) -> tuple[date, int]:
        return self.local_date, self.slot.start_minute


@dataclass(frozen=True, slots=True)
class PlaybackDecision:
    reason: PlaybackReason
    occurrence: Occurrence | None = None
    recheck_at: datetime | None = None

    @property
    def authorized(self) -> bool:
        return self.reason in (PlaybackReason.SCHEDULED_PLAYBACK, PlaybackReason.SCHEDULED_FADE_OUT)


def _resolve_boundary(day: date, minute: int, zone: ZoneInfo) -> datetime | None:
    wall = datetime.combine(day, time.min) + timedelta(minutes=minute)
    candidates = set()
    for fold in (0, 1):
        instant = wall.replace(tzinfo=zone, fold=fold).astimezone(UTC)
        if instant.astimezone(zone).replace(tzinfo=None) == wall:
            candidates.add(instant)
    return candidates.pop() if len(candidates) == 1 else None


class ScheduleEvaluator:
    def __init__(
        self,
        clock: Clock,
        *,
        timezone_name: str = SCHOOL_TIME_ZONE,
        fade_duration: timedelta = timedelta(seconds=5),
    ) -> None:
        if fade_duration < timedelta():
            raise ValueError("Fade duration must not be negative")
        self._clock = clock
        self._fade_duration = fade_duration
        try:
            self._timezone: ZoneInfo | None = ZoneInfo(timezone_name)
        except (TypeError, ValueError, ZoneInfoNotFoundError):
            self._timezone = None

    def evaluate(
        self,
        timetable: Timetable | None,
        safety: SafetySnapshot,
        ready_playlists: Set[str],
        *,
        observed_at: datetime | None = None,
    ) -> PlaybackDecision:
        if safety.emergency_stop or safety.stop_pending:
            return PlaybackDecision(PlaybackReason.STOP)
        if safety.inhibited:
            return PlaybackDecision(PlaybackReason.SAFETY_INHIBIT)
        if not safety.automation_allowed:
            return PlaybackDecision(PlaybackReason.AUTOMATION_DISABLED)
        if timetable is None:
            return PlaybackDecision(PlaybackReason.TIMETABLE_UNAVAILABLE)
        zone = self._timezone
        if zone is None:
            return PlaybackDecision(PlaybackReason.TIME_ZONE_UNAVAILABLE)

        try:
            now = self._clock.now() if observed_at is None else observed_at
            if not isinstance(now, datetime) or now.utcoffset() is None:
                return PlaybackDecision(PlaybackReason.CLOCK_UNAVAILABLE)
            instant = now.astimezone(UTC)
            local_date = instant.astimezone(zone).date()
        except (OSError, OverflowError, TypeError, ValueError):
            return PlaybackDecision(PlaybackReason.CLOCK_UNAVAILABLE)

        active = None
        next_start = None
        try:
            for slot in timetable.slots_for(local_date):
                if not slot.enabled:
                    continue
                start = _resolve_boundary(local_date, slot.start_minute, zone)
                end = _resolve_boundary(local_date, slot.end_minute, zone)
                if start is None or end is None or start >= end:
                    return PlaybackDecision(PlaybackReason.INVALID_SLOT_TIME)
                if start <= instant < end:
                    fade = end - min(self._fade_duration, end - start)
                    active = Occurrence(local_date, slot, start, end, fade)
                elif instant < start and (next_start is None or start < next_start):
                    next_start = start
        except (OverflowError, ValueError):
            return PlaybackDecision(PlaybackReason.INVALID_SLOT_TIME)

        if active is None:
            return PlaybackDecision(PlaybackReason.OUTSIDE_SLOT, recheck_at=next_start)
        if active.slot.playlist_id not in ready_playlists:
            return PlaybackDecision(PlaybackReason.PLAYLIST_UNAVAILABLE, active)
        if instant >= active.fades_at:
            return PlaybackDecision(PlaybackReason.SCHEDULED_FADE_OUT, active, active.ends_at)
        return PlaybackDecision(PlaybackReason.SCHEDULED_PLAYBACK, active, active.fades_at)
