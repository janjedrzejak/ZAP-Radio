from datetime import UTC, datetime, timedelta
from threading import Event, get_ident
from time import monotonic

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
