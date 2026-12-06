"""Determine automation readiness from the current validated configuration."""

import json
from collections.abc import Set
from dataclasses import asdict, dataclass
from datetime import datetime
from functools import lru_cache
from hashlib import sha256

from zap_radio.core.safety import SafetySnapshot
from zap_radio.scheduler.evaluator import ScheduleEvaluator
from zap_radio.scheduler.timetable import Timetable


def _key(value: object) -> str:
    encoded = json.dumps(value, default=str, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return sha256(encoded).hexdigest()


def output_check_key(identifier: bytes, percent: int) -> str:
    return _key((identifier.hex(), percent))


@lru_cache(maxsize=2)
def _configuration_key(stop_key: str, normalization_key: str, timetable: Timetable) -> str:
    return _key((stop_key, normalization_key, asdict(timetable)))


def scheduled_playlists(timetable: Timetable | None) -> frozenset[str]:
    if timetable is None:
        return frozenset()
    days = (*timetable.weekdays, *(exception.slots for exception in timetable.exceptions))
    return frozenset(slot.playlist_id for day in days for slot in day if slot.enabled)


@dataclass(frozen=True, slots=True)
class CommissioningState:
    output: bool
    normalization: bool
    timetable: bool
    calibration: bool
    stop_check: bool
    key: str | None = None


def check_commissioning(
    *,
    safety: SafetySnapshot,
    output: bytes | None,
    percent: int,
    timetable: Timetable | None,
    ready_playlists: Set[str],
    normalization_key: str | None,
    evaluator: ScheduleEvaluator,
    now: datetime | None,
) -> CommissioningState:
    calibration = output is not None and 1 <= percent <= 10
    stop_check = (
        output is not None
        and calibration
        and safety.stop_check_key == output_check_key(output, percent)
    )
    normalized = normalization_key is not None and bool(ready_playlists)
    assigned = scheduled_playlists(timetable)
    valid_plan = False
    if now is not None and timetable is not None and assigned and assigned <= ready_playlists:
        try:
            today = evaluator.local_time(now).date()
            for day in {today, *(item.day for item in timetable.exceptions if item.day >= today)}:
                for _ in evaluator.occurrences(timetable, day):
                    pass
        except (OverflowError, TypeError, ValueError):
            pass
        else:
            valid_plan = True
    key = None
    if (
        valid_plan
        and stop_check
        and not safety.inhibited
        and timetable is not None
        and normalization_key is not None
        and safety.stop_check_key is not None
    ):
        key = _configuration_key(safety.stop_check_key, normalization_key, timetable)
    return CommissioningState(
        output is not None, normalized, valid_plan, calibration, stop_check, key
    )
