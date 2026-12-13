"""Connect the dashboard and one MIDI input to the same announcement action."""

import sqlite3
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from time import monotonic

from PySide6.QtCore import Property, QObject, Qt, QTimer, Signal, Slot
from PySide6.QtWidgets import QFileDialog

from zap_radio.core.midi import MidiInput, MidiPoll, MidiTrigger
from zap_radio.database.broadcast import MidiBinding
from zap_radio.database.store import SchemaError
from zap_radio.library.playlists import PlaylistPlayback
from zap_radio.scheduler.runtime import RuntimeCoordinator


class BroadcastControls(QObject):
    changed = Signal()

    def __init__(
        self,
        runtime: RuntimeCoordinator,
        music: PlaylistPlayback,
        midi: MidiInput,
        inhibit: Callable[[], None],
    ) -> None:
        super().__init__()
        self._runtime = runtime
        self._music = music
        self._midi = midi
        self._inhibit = inhibit
        self._store = music.library.broadcast
        self._selected: str | None = None
        self._configured = False
        self._poll = MidiPoll()
        self._controls = MidiTrigger(self._save_binding, self.sendAnnouncement)
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="MIDI input")
        self._midi_revision = 0
        self._job: tuple[int, float, Future[MidiPoll]] | None = None
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._poll_midi)
        self._data: dict = {}
        self._edit_result = ""
        self._action_result = ""
        self._action_expires = 0.0
        self._announcing = False
        self._midi_suppress_through = float("-inf")
        self._file_picker: QFileDialog | None = None

    def start(self) -> None:
        self._timer.start()

    def close(self) -> None:
        if self._file_picker is not None:
            self._file_picker.reject()
        self._timer.stop()
        self._worker.submit(self._midi.close)
        self._worker.shutdown(wait=True)

    @Property("QVariantMap", notify=changed)
    def data(self) -> dict:
        return self._data

    def refresh(self) -> None:
        state = self._music.library.snapshot
        if state.loaded and not self._configured:
            self._configured = True
            self._selected = state.broadcast.device_id
            self._midi_revision += 1
            self._controls.reset(state.broadcast.binding)
        playing = self._music.playing
        announcing = bool(playing and playing.announcement)
        if self._announcing and not announcing:
            # A packet queued while the announcement was on air stays suppressed
            # even if the announcement finishes before the next MIDI poll.
            self._midi_suppress_through = monotonic()
        self._announcing = announcing
        track = state.tracks.get(state.broadcast.track_id)
        binding = self._controls.binding
        poll = self._poll
        status = self._music.announcement_status(self._runtime)
        if state.error:
            status = "storage_error"
        elif state.notice == "announcement_import_failed":
            status = "import_failed"
        if self._edit_result == "preparing" and state.notice in (
            "announcement_assigned",
            "announcement_import_failed",
        ):
            self._edit_result = "" if state.notice == "announcement_assigned" else "import_failed"
        data = {
            "paused": bool(playing and playing.paused),
            "pauseEnabled": bool(
                playing
                and playing.started
                and not playing.announcement
                and self._runtime.transition_seconds() > 0
            ),
            "announcement": track.title if track is not None else "",
            "announcementStatus": status,
            "actionResult": self._action_result if monotonic() < self._action_expires else "",
            "editResult": self._edit_result,
            "devices": [{"key": device.identifier, "name": device.name} for device in poll.devices],
            "device": self._selected or "",
            "midiStatus": (
                "error"
                if poll.error
                else "off"
                if not self._selected
                else "missing"
                if poll.session is None
                else "connected"
            ),
            "learning": self._controls.learning,
            "armed": self._controls.armed,
            "binding": (
                {
                    "channel": binding.channel + 1,
                    "control": binding.control,
                    "family": "note" if binding.family == 0x90 else "cc",
                }
                if binding is not None
                else {}
            ),
            "configured": self._configured and not state.error,
        }
        if data != self._data:
            self._data = data
            self.changed.emit()

    @Slot()
    def togglePause(self) -> None:
        self._action_result = "" if self._music.toggle_pause(self._runtime) else "switch_failed"
        self._action_expires = monotonic() + 3
        self.refresh()

    @Slot()
    def sendAnnouncement(self) -> None:
        result = self._music.announce(self._runtime)
        self._action_result = "" if result in ("ready", "busy") else result
        self._action_expires = monotonic() + 3
        self.refresh()

    @Slot()
    def chooseAnnouncement(self) -> None:
        if self._file_picker is not None:
            self._file_picker.raise_()
            self._file_picker.activateWindow()
            return
        picker = QFileDialog()
        picker.setOption(QFileDialog.Option.DontUseNativeDialog)
        picker.setOption(QFileDialog.Option.ReadOnly)
        picker.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)
        picker.setWindowModality(Qt.WindowModality.NonModal)
        picker.setWindowTitle("Wybierz nagrany komunikat")
        picker.setFileMode(QFileDialog.FileMode.ExistingFile)
        picker.setNameFilter("Nagrania MP3 i WAV (*.mp3 *.wav)")
        picker.setLabelText(QFileDialog.DialogLabel.Accept, "Przygotuj")
        picker.setLabelText(QFileDialog.DialogLabel.Reject, "Anuluj")
        picker.accepted.connect(self._import_selected_announcement)
        picker.finished.connect(self._release_file_picker)
        self._file_picker = picker
        picker.show()

    @Slot()
    def _import_selected_announcement(self) -> None:
        if self._file_picker is None:
            return
        selected = self._file_picker.selectedFiles()
        accepted = len(selected) == 1 and self._music.library.import_announcement(Path(selected[0]))
        self._edit_result = "preparing" if accepted else "import_failed"
        self.refresh()

    @Slot()
    def _release_file_picker(self) -> None:
        if self._file_picker is not None:
            self._file_picker.deleteLater()
            self._file_picker = None

    @Slot()
    def clearAnnouncement(self) -> None:
        self._edit_result = "" if self._music.library.assign_announcement(None) else "queue_full"
        self.refresh()

    @Slot(str)
    def selectDevice(self, identifier: str) -> None:
        selected = identifier or None
        if (
            selected == self._selected
            or not self._configured
            or (
                selected is not None
                and not any(device.identifier == selected for device in self._poll.devices)
            )
        ):
            return
        try:
            self._store.select_device(selected)
        except (OSError, SchemaError, sqlite3.Error):
            self._edit_result = "storage_error"
            self._inhibit()
        else:
            self._selected = selected
            self._midi_revision += 1
            self._controls.reset()
            self._poll = MidiPoll(self._poll.devices)
            self._edit_result = ""
        self.refresh()

    @Slot()
    def learnButton(self) -> None:
        if self._controls.session is not None:
            self._controls.learning = not self._controls.learning
            self._controls.armed = False
            self._edit_result = ""
            self.refresh()

    def _save_binding(self, binding: MidiBinding) -> bool:
        if self._selected is None:
            return False
        try:
            self._store.bind(self._selected, binding)
        except (OSError, SchemaError, sqlite3.Error):
            self._edit_result = "storage_error"
            self._inhibit()
            return False
        self._edit_result = "binding_saved"
        return True

    def _poll_midi(self) -> None:
        if self._job is not None:
            revision, submitted, result = self._job
            if not result.done():
                if monotonic() - submitted > 0.5 and not self._poll.error:
                    self._poll = MidiPoll(self._poll.devices, error=True)
                    self._controls.receive(self._poll)
                    self.refresh()
                return
            if revision == self._midi_revision:
                previous = self._poll
                try:
                    poll = result.result()
                    self._poll = (
                        poll
                        if monotonic() - submitted <= 0.5
                        else MidiPoll(poll.devices, error=True)
                    )
                except (OSError, RuntimeError, ValueError):
                    self._poll = MidiPoll(error=True)
                self._controls.receive(self._poll, suppress_through=self._midi_suppress_through)
                if self._poll != previous or self._poll.messages:
                    self.refresh()
        self._job = (
            self._midi_revision,
            monotonic(),
            self._worker.submit(self._midi.poll, self._selected),
        )
