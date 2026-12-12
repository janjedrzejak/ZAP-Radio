import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from zap_radio.core.safety import SafetySnapshot
from zap_radio.scheduler.evaluator import PlaybackReason, ScheduleEvaluator
from zap_radio.scheduler.runtime import PlaybackBackendError, PlaybackCommand, RuntimeCoordinator
from zap_radio.scheduler.timetable import Slot, Timetable

ARMED = SafetySnapshot(automation_configured=True, session_active=True)
FIRST = Slot("Morning break", 540, 541, "regular")
SECOND = Slot("Next break", 541, 542, "regular")


@dataclass
class SimulationClock:
    utc: datetime
    seconds: float = 0.0

    def now(self) -> datetime:
        return self.utc

    def monotonic(self) -> float:
        return self.seconds

    def advance(self, seconds: float, *, wall_seconds: float | None = None) -> None:
        self.seconds += seconds
        self.utc += timedelta(seconds=seconds if wall_seconds is None else wall_seconds)


class RecordingPlayback:
    def __init__(self, clock: SimulationClock) -> None:
        self.clock = clock
        self.commands: list[PlaybackCommand] = []
        self.events: list[list[str | int]] = []
        self.stop_fails = False
        self.active: PlaybackCommand | None = None

    def start(self, command: PlaybackCommand) -> None:
        assert self.active is None
        assert self.clock.monotonic() < command.monotonic_deadline
        self.active = command
        self.commands.append(command)
        self.events.append([self.clock.utc.isoformat(), "start", command.generation])

    def fade_out(self, command: PlaybackCommand) -> None:
        assert self.active == command
        self.events.append([self.clock.utc.isoformat(), "fade", command.generation])

    def stop(self, generation: int) -> None:
        if self.stop_fails:
            raise PlaybackBackendError("Test failure")
        assert self.active is not None and self.active.generation == generation
        self.active = None
        self.events.append([self.clock.utc.isoformat(), "stop", generation])

    @property
    def audible(self) -> bool:
        return self.active is not None and self.clock.monotonic() < self.active.monotonic_deadline


class Scenario:
    def __init__(self, instant: datetime, *slots: Slot) -> None:
        self.clock = SimulationClock(instant)
        self.backend = RecordingPlayback(self.clock)
        self.ready = frozenset({"regular"})
        self.timetable: Timetable | None = Timetable((slots, (), (), (), (), (), ()))
        self.runtime = RuntimeCoordinator(
            clock=self.clock,
            monotonic=self.clock.monotonic,
            evaluator=ScheduleEvaluator(self.clock),
            read_safety=lambda: ARMED,
            read_timetable=self.read_timetable,
            ready_playlists=lambda: self.ready,
            audio=self.backend,
        )

    def read_timetable(self) -> Timetable | None:
        return self.timetable

    def advance(self, seconds: float, *, wall_seconds: float | None = None) -> PlaybackReason:
        self.clock.advance(seconds, wall_seconds=wall_seconds)
        return self.runtime.tick()


def at(hour: int, minute: int, second: int = 0) -> datetime:
    return datetime(2026, 12, 7, hour, minute, second, tzinfo=UTC)


def test_full_school_day_matches_timestamped_trace():
    scenario = Scenario(
        at(7, 59, 58),
        Slot("Morning", 540, 545, "regular"),
        Slot("Long break", 630, 640, "regular"),
        Slot("Afternoon", 835, 840, "regular"),
        Slot("After STOP", 850, 855, "regular"),
    )
    assert scenario.runtime.tick() is PlaybackReason.OUTSIDE_SLOT
    while scenario.clock.utc < at(13, 16):
        scenario.advance(1.0)
        if scenario.clock.utc == at(12, 57):
            scenario.runtime.request_stop()
    expected = Path(__file__).parents[1] / "fixtures" / "school_day_trace.json"
    assert scenario.backend.events == json.loads(expected.read_text(encoding="utf-8"))
    assert scenario.runtime.reason is PlaybackReason.STOP


def test_restart_inside_a_break_and_duplicate_ticks_start_once():
    scenario = Scenario(at(8, 0, 20), FIRST)
    assert scenario.runtime.tick() is PlaybackReason.SCHEDULED_PLAYBACK
    for _ in range(3):
        assert scenario.runtime.tick() is PlaybackReason.SCHEDULED_PLAYBACK
    (command,) = scenario.backend.commands
    assert command.monotonic_deadline == 40


def test_deadline_is_sent_to_output_and_missed_end_tick_stops_on_return():
    scenario = Scenario(at(8, 0, 58), FIRST)
    assert scenario.runtime.tick() is PlaybackReason.SCHEDULED_FADE_OUT
    scenario.advance(1.9)
    assert scenario.runtime.next_delay_ms() < 250
    scenario.clock.advance(0.1)
    assert not scenario.backend.audible
    scenario.clock.advance(0.2)
    assert scenario.runtime.tick() is PlaybackReason.OUTSIDE_SLOT
    assert [event[1] for event in scenario.backend.events] == ["start", "fade", "stop"]


def test_receives_adjacent_occurrence_after_stopping_and_ignores_stale_callback():
    scenario = Scenario(at(8, 0, 59), FIRST, SECOND)
    scenario.runtime.tick()
    (first,) = scenario.backend.commands
    assert scenario.advance(1) is PlaybackReason.SCHEDULED_PLAYBACK
    second = scenario.backend.commands[-1]
    assert second.generation > first.generation
    assert [event[1] for event in scenario.backend.events] == ["start", "fade", "stop", "start"]
    scenario.runtime.playback_ended(first.generation)
    assert scenario.backend.active == second
    scenario.runtime.playback_ended(second.generation)
    assert scenario.runtime.tick() is PlaybackReason.OCCURRENCE_RETIRED


@pytest.mark.parametrize("monotonic, wall", [(0.25, 30), (0.25, -5), (10, 10), (0.25, 10)])
def test_clock_jump_or_suspension_revokes_and_never_replays_current_occurrence(monotonic, wall):
    scenario = Scenario(at(8, 0, 15), FIRST)
    scenario.runtime.tick()
    assert scenario.advance(monotonic, wall_seconds=wall) is PlaybackReason.CLOCK_DISCONTINUITY
    assert scenario.advance(0.25) is PlaybackReason.OCCURRENCE_RETIRED
    assert [event[1] for event in scenario.backend.events] == ["start", "stop"]


def test_explicit_resume_stops_old_generation_before_evaluating_new_break():
    scenario = Scenario(at(8, 0, 10), FIRST, SECOND)
    scenario.runtime.tick()
    scenario.clock.advance(60)
    scenario.runtime.resume()
    assert scenario.backend.active is None
    assert scenario.runtime.tick() is PlaybackReason.SCHEDULED_PLAYBACK
    assert scenario.backend.active.occurrence.slot == SECOND


def test_unready_playlist_or_unavailable_timetable_cuts_output():
    scenario = Scenario(at(8, 0, 10), FIRST)
    scenario.runtime.tick()
    scenario.ready = frozenset()
    assert scenario.advance(0.25) is PlaybackReason.PLAYLIST_UNAVAILABLE
    assert not scenario.backend.audible
    scenario.timetable = None
    assert scenario.advance(0.25) is PlaybackReason.TIMETABLE_UNAVAILABLE


def test_stop_recovery_waits_until_previous_output_can_be_silenced():
    scenario = Scenario(at(8, 0, 59), FIRST, SECOND)
    scenario.runtime.tick()
    scenario.backend.stop_fails = True
    assert scenario.advance(1) is PlaybackReason.OUTPUT_STOP_FAILED
    assert scenario.advance(0.25) is PlaybackReason.OUTPUT_STOP_FAILED
    assert len(scenario.backend.commands) == 1
    scenario.backend.stop_fails = False
    assert scenario.advance(0.25) is PlaybackReason.OUTPUT_UNAVAILABLE
    assert scenario.advance(0.25) is PlaybackReason.SCHEDULED_PLAYBACK


def test_stop_wins_before_reading_timetable_and_after_resume():
    scenario = Scenario(at(8, 0, 10), FIRST, SECOND)
    scenario.runtime.tick()
    scenario.runtime.request_stop()
    scenario.runtime.resume()
    assert scenario.advance(60) is PlaybackReason.STOP
    assert [event[1] for event in scenario.backend.events] == ["start", "stop"]


def test_rechecks_time_after_loading_a_slow_timetable():
    start = at(8, 0, 59)
    clock = SimulationClock(start)
    backend = RecordingPlayback(clock)

    def delayed_read():
        clock.advance(1)
        return Timetable(((FIRST,), (), (), (), (), (), ()))

    runtime = RuntimeCoordinator(
        clock=clock,
        monotonic=clock.monotonic,
        evaluator=ScheduleEvaluator(clock),
        read_safety=lambda: ARMED,
        read_timetable=delayed_read,
        ready_playlists=lambda: frozenset({"regular"}),
        audio=backend,
    )
    assert runtime.tick() is PlaybackReason.OUTSIDE_SLOT
    assert not backend.commands


def test_shutdown_silences_and_rejects_later_ticks():
    scenario = Scenario(at(8, 0, 10), FIRST)
    scenario.runtime.tick()
    assert scenario.runtime.shutdown()
    assert scenario.advance(0.25) is PlaybackReason.SHUTDOWN
    assert [event[1] for event in scenario.backend.events] == ["start", "stop"]


def test_broadcast_countdown_observes_grants_and_cannot_restart_a_retired_slot():
    scenario = Scenario(at(8, 0, 20), FIRST, SECOND)
    runtime = scenario.runtime
    assert runtime.active_countdown() is None
    assert runtime.validate_active_output()
    assert not scenario.backend.commands
    runtime.tick()
    assert runtime.active_countdown() == ("scheduled", 1, 40000)
    scenario.clock.advance(1.25)
    assert runtime.active_countdown() == ("scheduled", 1, 38750)
    assert runtime.validate_active_output()
    scenario.clock.advance(0.25, wall_seconds=40)
    assert runtime.validate_active_output()
    assert runtime.active_countdown() is None
    assert scenario.backend.active is None
    assert len(scenario.backend.commands) == 1


def test_broadcast_countdown_clamps_at_zero_for_a_timed_calibration():
    scenario = Scenario(at(8, 0, 0))
    runtime = scenario.runtime
    assert runtime.start_operator(PlaybackReason.CALIBRATION, lambda _session: None)
    assert runtime.active_countdown() == ("calibration", 1, 5000)
    scenario.clock.advance(6)
    assert runtime.active_countdown() == ("calibration", 1, 0)
