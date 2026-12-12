from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock, call

import pytest

from zap_radio.audio.playback import (
    CUTOFF_MARGIN_SECONDS,
    GainSettings,
    MediaTransport,
    PlaybackEngine,
)
from zap_radio.scheduler.evaluator import Occurrence
from zap_radio.scheduler.runtime import PlaybackBackendError, PlaybackCommand
from zap_radio.scheduler.timetable import Slot

START = datetime(2026, 12, 7, 8, tzinfo=UTC)
OCCURRENCE = Occurrence(
    START.date(),
    Slot("Break", 540, 550, "test"),
    START,
    START + timedelta(minutes=10),
    START + timedelta(minutes=10, seconds=-2),
)
COMMAND = PlaybackCommand(1, OCCURRENCE, 110.0)
LEVELS = GainSettings(0.7, 0.3, 1.0)


@pytest.fixture
def playback(tmp_path):
    source = tmp_path / "validated.wav"
    source.touch()
    transport = Mock(spec=MediaTransport)
    clock = Mock(return_value=100.0)
    finished = Mock()
    engine = PlaybackEngine(transport, clock, finished)
    return engine, transport, clock, finished, source


def test_gain_rises_to_cap_fades_and_mutes_at_guarded_deadline(playback):
    engine, transport, clock, finished, source = playback
    engine.start(COMMAND, source, LEVELS)
    transport.set_gain.assert_not_called()
    engine.started(1)
    clock.return_value = 100.5
    engine.tick()
    assert transport.set_gain.call_args.args[0] == pytest.approx(0.15)
    clock.return_value = 101.0
    engine.tick()
    assert transport.set_gain.call_args == call(0.3)

    guarded_cutoff = COMMAND.monotonic_deadline - CUTOFF_MARGIN_SECONDS
    clock.return_value = guarded_cutoff - 2
    engine.tick()
    clock.return_value = guarded_cutoff - 1
    engine.tick()
    assert transport.set_gain.call_args.args[0] == pytest.approx(0.15)
    clock.return_value = guarded_cutoff
    engine.tick()
    transport.stop_muted.assert_called_once()
    finished.assert_called_once_with(1, False)
    assert not engine.needs_service


def test_fade_requested_mid_ramp_never_increases_gain(playback):
    engine, transport, clock, _, source = playback
    engine.start(COMMAND, source, LEVELS)
    engine.started(1)
    clock.return_value = 100.2
    engine.tick()
    before_fade = transport.set_gain.call_args.args[0]
    engine.fade_out(COMMAND)
    clock.return_value = 100.4
    engine.tick()
    after_fade = transport.set_gain.call_args.args[0]
    assert 0 < after_fade < before_fade


def test_late_playing_callback_stays_silent_and_stops(playback):
    engine, transport, clock, finished, source = playback
    engine.start(COMMAND, source, LEVELS)
    clock.return_value = 111.0
    engine.started(1)
    transport.set_gain.assert_not_called()
    transport.stop_muted.assert_called_once()
    finished.assert_called_once_with(1, False)


def test_replacement_stops_previous_generation_before_loading_another(playback):
    engine, transport, clock, finished, source = playback
    engine.start(COMMAND, source, LEVELS)
    engine.started(1)
    second = replace(COMMAND, generation=2)
    engine.start(second, source, LEVELS)
    assert transport.method_calls == [
        call.start_muted(1, source),
        call.stop_muted(),
        call.start_muted(2, source),
    ]
    engine.ended(1)
    engine.started(1)
    engine.stop(1)
    assert engine.needs_service
    finished.assert_not_called()
    clock.return_value = 102
    engine.started(2)
    engine.stop(2)
    with pytest.raises(PlaybackBackendError, match="retired"):
        engine.start(second, source, LEVELS)
    assert not engine.needs_service


@pytest.mark.parametrize(
    "changed",
    [GainSettings(0.3, 0.0), GainSettings(0.3, float("nan")), GainSettings(1.2, 0.4)],
)
def test_invalid_or_uncalibrated_gain_never_loads_media(playback, changed):
    engine, transport, _, _, source = playback
    with pytest.raises(PlaybackBackendError, match="commissioned"):
        engine.start(COMMAND, source, changed)
    transport.start_muted.assert_not_called()


def test_missing_source_and_expired_grant_stay_silent(playback):
    engine, transport, clock, _, source = playback
    with pytest.raises(PlaybackBackendError, match="validated"):
        engine.start(COMMAND, None, LEVELS)
    clock.return_value = COMMAND.monotonic_deadline
    with pytest.raises(PlaybackBackendError, match="deadline"):
        engine.start(replace(COMMAND, generation=2), source, LEVELS)
    transport.start_muted.assert_not_called()


def test_clock_rewind_or_output_loss_retires_the_session(playback):
    engine, transport, clock, finished, source = playback
    engine.start(COMMAND, source, LEVELS)
    engine.started(1)
    clock.return_value = 98
    engine.tick()
    assert finished.call_args == call(1, True)

    clock.return_value = 101
    engine.start(replace(COMMAND, generation=2), source, LEVELS)
    engine.route_lost()
    assert transport.stop_muted.call_count == 2
    assert finished.call_args == call(2, True)
    assert not engine.needs_service


def test_unconfirmed_stop_is_retried_and_blocks_another_generation(playback):
    engine, transport, _, _, source = playback
    engine.start(COMMAND, source, LEVELS)
    transport.stop_muted.side_effect = RuntimeError
    with pytest.raises(PlaybackBackendError, match="shutdown"):
        engine.stop(1)
    with pytest.raises(PlaybackBackendError, match="shutdown"):
        engine.start(replace(COMMAND, generation=2), source, LEVELS)
    transport.start_muted.assert_called_once()
    assert engine.needs_service

    transport.stop_muted.side_effect = None
    engine.tick()
    assert not engine.needs_service


def test_master_multiplies_cap_and_fade_and_mute_does_not_restart(playback):
    engine, transport, clock, finished, source = playback
    engine.set_master(0.5, False)
    engine.start(COMMAND, source, LEVELS)
    engine.started(1)
    clock.return_value = 100.5
    engine.tick()
    assert transport.set_gain.call_args == call(pytest.approx(0.075))
    engine.set_master(0.5, True)
    assert transport.set_gain.call_args == call(0)
    transport.stop_muted.assert_not_called()
    clock.return_value = 101.0
    engine.set_master(0.5, False)
    assert transport.set_gain.call_args == call(pytest.approx(0.15))
    clock.return_value = COMMAND.monotonic_deadline - CUTOFF_MARGIN_SECONDS - 1
    engine.tick()
    before = transport.set_gain.call_args.args[0]
    engine.set_master(1, False)
    assert transport.set_gain.call_args.args[0] == before
    engine.set_master(0.25, False)
    assert transport.set_gain.call_args.args[0] == pytest.approx(before / 2)
    engine.set_master(0.25, True)
    clock.return_value = COMMAND.monotonic_deadline
    engine.tick()
    engine.set_master(1, False)
    engine.started(1)
    assert transport.set_gain.call_args == call(0)
    transport.start_muted.assert_called_once()
    transport.stop_muted.assert_called_once()
    finished.assert_called_once_with(1, False)


def test_limited_operator_trial_uses_its_own_cap_and_obeys_mute(playback):
    engine, transport, clock, _, source = playback
    engine.set_master(0, False)
    from zap_radio.audio.playback import PlaybackGrant

    engine.start_grant(PlaybackGrant(1, 104.0, source, LEVELS, 0.5))
    engine.started(1)
    clock.return_value = 101.0
    engine.tick()
    assert transport.set_gain.call_args == call(pytest.approx(0.3))
    engine.set_master(0, True)
    assert transport.set_gain.call_args == call(0)
    engine.stop(1)
    engine.set_master(1, False)
    assert transport.set_gain.call_args == call(0)
