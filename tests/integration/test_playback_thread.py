import wave
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from threading import Event, get_ident
from time import monotonic

import pytest
from PySide6.QtCore import QObject, Signal

from zap_radio.audio import qt_thread
from zap_radio.audio.playback import GainSettings, PlaybackGrant
from zap_radio.audio.qt_thread import QtAudioThread
from zap_radio.scheduler.evaluator import Occurrence
from zap_radio.scheduler.runtime import PlaybackCommand
from zap_radio.scheduler.timetable import Slot


class RecordedTransport(QObject):
    outputsChanged = Signal()
    bindingLost = Signal()
    playbackStarted = Signal(int)
    playbackEnded = Signal(int, bool)

    def __init__(self):
        super().__init__()
        self.trace = []
        self.stopped = Event()

    def start_muted(self, generation, source):
        self.trace.append(("start", get_ident()))
        self.playbackStarted.emit(generation)

    def set_gain(self, gain):
        self.trace.append(("gain", gain))

    def stop_muted(self):
        self.trace.append(("stop", monotonic()))
        self.stopped.set()

    def silence_and_detach(self):
        self.trace.append(("detach", get_ident()))

    def require_output(self, identifier):
        assert identifier == b"selected"

    def playback_status(self):
        return None


def command(generation, cutoff):
    begins = datetime(2026, 12, 7, 8, tzinfo=UTC)
    ends = begins + timedelta(minutes=10)
    return PlaybackCommand(
        generation,
        Occurrence(
            begins.date(),
            Slot("Break", 540, 550, "test"),
            begins,
            ends,
            ends - timedelta(seconds=0.08),
        ),
        cutoff,
    )


def test_audio_cutoff_runs_while_gui_event_loop_is_blocked(qapp, tmp_path, monkeypatch):
    source = tmp_path / "verified.wav"
    source.touch()
    monkeypatch.setattr(qt_thread, "QtAudioBackend", RecordedTransport)
    audio = QtAudioThread(lambda playlist: source, lambda: GainSettings(0.9, 0.2, 0.0))
    backend = audio._worker.backend
    try:
        deadline = monotonic() + 0.5
        audio.start(command(1, deadline))
        # Wait on a plain Python event so the GUI thread dispatches no Qt events.
        assert backend.stopped.wait(1.5)
        assert backend.trace[0][0] == "start" and backend.trace[0][1] != get_ident()
        gains = [value for action, value in backend.trace if action == "gain"]
        assert gains and max(gains) == 0.2
        stop_at = next(value for action, value in backend.trace if action == "stop")
        assert stop_at < deadline
    finally:
        assert audio.close()


def test_explicit_stop_waits_for_the_media_thread_and_rejects_late_callback(
    qapp, tmp_path, monkeypatch
):
    source = tmp_path / "verified.wav"
    source.touch()
    monkeypatch.setattr(qt_thread, "QtAudioBackend", RecordedTransport)
    audio = QtAudioThread(lambda playlist: source, lambda: GainSettings(0.3, 0.2, 0.0))
    backend = audio._worker.backend
    try:
        audio.start(command(1, monotonic() + 2.0))
        audio.stop(1)
        assert backend.stopped.is_set()
        trace = backend.trace.copy()
        audio._call(backend.playbackStarted.emit, 1)
        audio._call(backend.playbackEnded.emit, 1, False)
        assert backend.trace == trace
    finally:
        assert audio.close()


def test_operator_grant_cuts_output_with_gui_loop_blocked(qapp, tmp_path, monkeypatch):
    source = tmp_path / "test.wav"
    source.touch()
    monkeypatch.setattr(qt_thread, "QtAudioBackend", RecordedTransport)
    audio = QtAudioThread(lambda playlist: None, GainSettings)
    backend = audio._worker.backend
    try:
        deadline = monotonic() + 0.6
        grant = PlaybackGrant(1, deadline, source, GainSettings(0.9, 0.06, 0.0), 0.15)
        audio.start_operator(b"selected", grant)
        assert backend.stopped.wait(1.5)
        gains = [value for action, value in backend.trace if action == "gain"]
        assert len(gains) >= 2 and max(gains) == 0.06 and gains[-1] < gains[0]
        assert next(value for action, value in backend.trace if action == "stop") < deadline
    finally:
        assert audio.close()


def test_native_qt_reopens_silent_pcm_at_captured_position(qapp, qtbot, tmp_path):
    source = tmp_path / "silent.wav"
    with wave.open(str(source), "wb") as stream:
        stream.setparams((2, 2, 48000, 0, "NONE", "not compressed"))
        stream.writeframes(b"\0" * (192000 * 5))
    audio = QtAudioThread(lambda playlist: source, lambda: GainSettings(0.06, 0.06, 0))
    try:
        outputs = audio.outputs()
        if not outputs:
            pytest.skip("No native Qt audio endpoint")
        audio.bind_muted(outputs[0].identifier)
        audio.set_master(1, True)
        deadline = monotonic() + 8
        with qtbot.waitSignal(audio.playbackStarted, timeout=4000):
            audio.start_source(replace(command(1, deadline), await_confirmation=True), source)
        audio.confirm_started(1)
        backend = audio._worker.backend

        def reached_offset():
            status = audio._call(backend.playback_status)
            return status is not None and status[1] >= 600

        qtbot.waitUntil(reached_offset, timeout=3000)
        position = audio.stop_with_position(1)
        assert position >= 600 and audio._call(backend.playback_status) is None
        with qtbot.waitSignal(audio.playbackStarted, timeout=4000):
            audio.start_source(
                replace(command(2, deadline), position_ms=position, await_confirmation=True),
                source,
            )
        audio.confirm_started(2)
        status = audio._call(backend.playback_status)
        assert status is not None and status[0] == 2 and position <= status[1] < position + 500
        assert audio._call(backend.effective_gain) == 0
        audio.stop(2)
        assert audio._call(backend.playback_status) is None
    finally:
        assert audio.close()
