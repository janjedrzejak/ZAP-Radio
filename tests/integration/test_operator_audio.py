import wave
from array import array
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QCoreApplication, QMetaObject, QObject, Signal
from PySide6.QtGui import QColor
from PySide6.QtQuick import QQuickItem

from zap_radio.audio import qt_thread
from zap_radio.audio.playback import GainSettings
from zap_radio.audio.qt_thread import QtAudioThread
from zap_radio.audio.routing import OutputDevice, OutputRouteError
from zap_radio.audio.test_signal import SAMPLE_RATE, SOURCE_PEAK_PCM, SOURCE_SECONDS
from zap_radio.core.safety import SafetyService
from zap_radio.database.audio_output import AudioOutputStore
from zap_radio.database.store import Database
from zap_radio.main import load_shell
from zap_radio.scheduler.evaluator import PlaybackReason, ScheduleEvaluator
from zap_radio.scheduler.runtime import RuntimeCoordinator
from zap_radio.ui.audio_output import AudioOutputControls
from zap_radio.ui.controller import ShellController
from zap_radio.ui.operator_audio import OperatorAudioControls


class Clock:
    seconds = 0.0

    def now(self):
        return datetime(2026, 12, 7, 9, tzinfo=UTC) + timedelta(seconds=self.seconds)

    def monotonic(self):
        return self.seconds


class Transport(QObject):
    outputsChanged = Signal()
    bindingLost = Signal()
    playbackStarted = Signal(int)
    playbackEnded = Signal(int, bool)

    def __init__(self):
        super().__init__()
        self.selected = None
        self.inventory = (OutputDevice(b"selected", "Commissioned output"),)
        self.source = None
        self.gain = 0
        self.started = []

    def outputs(self):
        return self.inventory

    def playback_status(self):
        return None

    def require_output(self, identifier):
        if self.selected != identifier:
            raise OutputRouteError("The test device is not connected")

    def bind_muted(self, identifier):
        self.selected = identifier

    def start_muted(self, generation, source):
        self.source = source
        self.started.append(generation)
        self.playbackStarted.emit(generation)

    def set_gain(self, gain):
        self.gain = gain

    def stop_muted(self):
        self.gain = 0
        self.source = None

    def silence_and_detach(self):
        self.stop_muted()
        self.selected = None

    def unplug(self):
        self.inventory = (OutputDevice(b"other", "Default output"),)
        self.silence_and_detach()
        self.bindingLost.emit()
        self.outputsChanged.emit()


class OperatorScenario:
    def __init__(self, tmp_path, monkeypatch):
        self.database = Database(tmp_path / "state.sqlite3")
        self.safety = SafetyService(self.database)
        self.store = AudioOutputStore(self.database)
        self.store.save(b"selected")
        self.clock = Clock()
        monkeypatch.setattr(qt_thread, "QtAudioBackend", Transport)
        self.audio = QtAudioThread(lambda playlist: None, GainSettings, self.clock.monotonic)
        self.backend = self.audio._worker.backend
        self.output = AudioOutputControls(self.audio, self.store)
        self.runtime = RuntimeCoordinator(
            clock=self.clock,
            monotonic=self.clock.monotonic,
            evaluator=ScheduleEvaluator(self.clock),
            read_safety=lambda: self.safety.snapshot,
            read_timetable=lambda: None,
            ready_playlists=frozenset,
            audio=self.audio,
        )
        self.destination = tmp_path / "tone.wav"
        self.operator = OperatorAudioControls(
            self.runtime,
            self.output,
            self.store,
            self.audio.start_operator,
            lambda: self.safety.snapshot.inhibited,
            self.destination,
        )
        self.controller = ShellController(self.safety, self.runtime, self.output, self.operator)
        self.audio.playbackFinished.connect(self.controller.playback_finished)
        self.audio.targetGainReached.connect(self.operator.target_reached)

    def advance(self, seconds):
        deadline = self.clock.seconds + seconds
        while self.clock.seconds < deadline:
            self.clock.seconds = min(deadline, self.clock.seconds + 1)
            self.audio._call(self.audio._worker.tick)
            QCoreApplication.processEvents()
            self.controller.refresh_runtime()

    def close(self):
        assert self.controller.close_runtime()
        self.output.close()
        assert self.audio.close()
        self.safety.finish()


@pytest.fixture
def operator(qapp, tmp_path, monkeypatch):
    scenario = OperatorScenario(tmp_path, monkeypatch)
    try:
        yield scenario
    finally:
        scenario.close()


def test_qml_calibrates_and_runs_a_separate_bounded_manual_check(operator, qtbot):
    engine = load_shell(operator.controller)
    (window,) = engine.rootObjects()
    try:
        window.setProperty("currentPage", 3)
        calibration = window.findChild(QQuickItem, "startCalibrationButton")
        save = window.findChild(QQuickItem, "saveCalibrationButton")
        manual = window.findChild(QQuickItem, "startManualButton")
        assert calibration.isVisible() and calibration.property("enabled")
        assert not manual.property("enabled") and not save.property("enabled")
        operator.operator.startCalibration(11)
        operator.operator.startManual()
        assert operator.backend.started == []

        assert QMetaObject.invokeMethod(calibration, "clicked")
        assert operator.operator.mode == "calibration"
        assert operator.operator.remainingSeconds == 5
        assert operator.runtime.reason is PlaybackReason.CALIBRATION
        assert not save.property("enabled")
        operator.operator.startCalibration(5)
        assert operator.backend.started == [1]
        with wave.open(str(operator.destination), "rb") as stream:
            assert (stream.getnchannels(), stream.getsampwidth(), stream.getframerate()) == (
                1,
                2,
                SAMPLE_RATE,
            )
            samples = array("h", stream.readframes(stream.getnframes()))
        assert len(samples) == SOURCE_SECONDS * SAMPLE_RATE
        assert samples[0] == samples[-1] == 0
        assert max(abs(value) for value in samples) == SOURCE_PEAK_PCM
        operator.advance(1)
        assert operator.backend.gain == 0.03
        operator.advance(3.75)
        assert 0 < operator.backend.gain < 0.03
        operator.advance(0.25)
        qtbot.waitUntil(lambda: save.property("enabled"))
        assert operator.backend.gain == 0 and operator.backend.source is None
        assert operator.store.read_calibration(b"selected") is None
        assert QMetaObject.invokeMethod(save, "clicked")
        assert operator.store.read_calibration(b"selected") == 3
        assert manual.property("enabled")

        for dark, expected in ((False, "#F3F6FA"), (True, "#111E2E")):
            window.findChild(QObject, "themeSwitch").setProperty("checked", dark)
            qtbot.waitUntil(lambda expected=expected: window.color() == QColor(expected))
            label = calibration.property("contentItem")
            fill = calibration.property("background")
            assert label.property("color") != fill.property("color")

        assert QMetaObject.invokeMethod(manual, "clicked")
        assert operator.operator.mode == "manual"
        assert operator.operator.remainingSeconds == 10
        assert not operator.safety.snapshot.automation_allowed
        operator.advance(1)
        assert operator.backend.gain == 0.03
        operator.operator.cancel()
        assert operator.backend.gain == 0 and operator.backend.source is None
        assert operator.operator.message == "cancelled"
        assert operator.store.read_calibration(b"selected") == 3
    finally:
        window.close()


def test_stop_blocks_trials_across_restart_and_acknowledgement_keeps_automation_off(
    operator,
    monkeypatch,
):
    operator.operator.startCalibration(10)
    operator.advance(1)
    assert operator.backend.gain == 0.10
    persist = operator.database.engage_emergency_stop

    def check_stopped_before_persist(session_id):
        assert operator.backend.source is None and operator.backend.gain == 0
        return persist(session_id)

    monkeypatch.setattr(operator.database, "engage_emergency_stop", check_stopped_before_persist)
    operator.controller.requestStop()
    operator.operator.startCalibration(10)
    operator.operator.startManual()
    assert operator.backend.started == [1]
    assert not operator.operator.canSave
    operator.safety.finish()
    reopened = SafetyService(operator.database)
    assert reopened.snapshot.inhibited and reopened.snapshot.emergency_stop
    reopened.finish()


def test_release_stop_requires_an_explicit_action_and_does_not_arm_automation(operator):
    operator.controller.requestStop()
    assert operator.controller.canReleaseStop
    operator.controller.releaseStop()
    assert not operator.safety.snapshot.inhibited
    assert not operator.safety.snapshot.automation_allowed
    assert operator.backend.started == []
    operator.operator.startCalibration(3)
    assert operator.backend.started == [1]


def test_unplug_while_calibrating_stops_and_prevents_saving_or_fallback(operator, qtbot):
    operator.operator.startCalibration(10)
    operator.advance(1)
    assert operator.backend.gain == 0.10
    operator.audio._call(operator.backend.unplug)
    assert operator.backend.gain == 0 and operator.backend.source is None
    qtbot.waitUntil(lambda: operator.operator.mode == "" and operator.output.state == "missing")
    assert operator.operator.message == "interrupted"
    assert not operator.operator.canSave
    operator.operator.saveCalibration(10)
    assert operator.store.read_calibration(b"selected") is None
    assert operator.backend.selected is None
    assert operator.backend.started == [1]


def test_calibration_without_verified_gain_cannot_be_saved(operator, qtbot, monkeypatch):
    monkeypatch.setattr(operator.operator, "_start_audio", Mock())
    operator.operator.startCalibration(3)
    operator.controller.playback_finished(1, False)
    qtbot.waitUntil(lambda: operator.operator.mode == "")
    assert not operator.operator.canSave
    assert operator.operator.message == "interrupted"
