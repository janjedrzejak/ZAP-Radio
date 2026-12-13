"""Connect screen and MIDI controls to the scheduled source switches."""

import sqlite3
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from time import perf_counter

from PySide6.QtCore import Property, QObject, Qt, QTimer, Signal, Slot
from PySide6.QtWidgets import QFileDialog

from zap_radio.core.midi import MidiInput, MidiPoll, MidiTrigger
from zap_radio.database.broadcast import MidiBinding, MidiMapping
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
        self._mappings: dict[int, MidiMapping] = {}
        self._learning: tuple[int, str, str, int | None] | None = None
        self._poll = MidiPoll()
        self._controls = MidiTrigger(self._save_learned, self._trigger)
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
        self._announcement_name = ""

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

    def _configure_midi(self) -> None:
        self._midi_revision += 1
        self._controls.configure(self._mappings.values(), after=perf_counter())

    def refresh(self) -> None:
        state = self._music.library.snapshot
        settings = state.broadcast
        announcements = {item.id: item for item in settings.announcements}
        if state.loaded and not self._configured:
            self._configured = True
            self._selected = settings.device_id
            self._mappings = {item.id: item for item in settings.mappings}
            self._configure_midi()
        if state.loaded and any(
            item.announcement_id is not None and item.announcement_id not in announcements
            for item in self._mappings.values()
        ):
            self._mappings = {
                key: item
                for key, item in self._mappings.items()
                if item.announcement_id is None or item.announcement_id in announcements
            }
            self._configure_midi()

        playing = self._music.playing
        announcing = bool(playing and playing.announcement)
        if self._announcing and not announcing:
            self._midi_suppress_through = perf_counter()
        self._announcing = announcing
        quick = settings.announcement()
        status = "storage_error" if state.error else self._music.announcement_status(self._runtime)
        if self._edit_result == "preparing" and state.notice in (
            "announcement_assigned",
            "announcement_import_failed",
        ):
            self._edit_result = "" if state.notice == "announcement_assigned" else "import_failed"
        devices = {device.identifier: device.name for device in self._poll.devices}
        for item in self._mappings.values():
            devices.setdefault(item.device, item.device.split(":", 2)[-1])
        if self._selected:
            devices.setdefault(self._selected, self._selected.split(":", 2)[-1])
        recordings = []
        recipe = state.settings.for_announcement()
        for item in announcements.values():
            track = state.tracks.get(item.track_id)
            status_label = "unavailable"
            if track is not None and track.status == "verified":
                record = state.records.get(recipe.key(track.digest))
                status_label = record.status if record is not None else "pending"
            recordings.append({"id": item.id, "name": item.name, "status": status_label})
        data = {
            "paused": bool(playing and playing.paused),
            "pauseEnabled": bool(
                playing
                and playing.started
                and not playing.announcement
                and self._runtime.transition_seconds() > 0
            ),
            "announcement": quick.name if quick is not None else "",
            "announcementStatus": status,
            "quickId": settings.quick_id or 0,
            "announcements": recordings,
            "actionResult": self._action_result if perf_counter() < self._action_expires else "",
            "editResult": self._edit_result,
            "devices": [{"key": key, "name": name} for key, name in devices.items()],
            "device": self._selected or "",
            "midiStatus": (
                "error"
                if self._poll.error
                else "off"
                if not self._selected
                else "missing"
                if self._selected not in self._controls.sessions
                else "connected"
            ),
            "learning": self._controls.learning is not None,
            "mappings": [
                {
                    "id": item.id,
                    "device": item.device,
                    "deviceName": devices[item.device],
                    "family": item.binding.family,
                    "channel": item.binding.channel + 1,
                    "number": item.binding.control,
                    "action": item.action,
                    "target": item.announcement_id or 0,
                }
                for item in self._mappings.values()
            ],
            "configured": self._configured and not state.error,
        }
        if data != self._data:
            self._data = data
            self.changed.emit()

    def _dispatch(self, action: str, target: int | None = None) -> None:
        if self._music.library.snapshot.error:
            self._action_result = "storage_error"
        elif action == "announce":
            result = self._music.announce(self._runtime, target)
            self._action_result = "" if result in ("ready", "busy") else result
        else:
            changed = self._music.set_paused(self._runtime, action == "pause")
            self._action_result = "" if changed else "switch_failed"
        self._action_expires = perf_counter() + 3
        self.refresh()

    def _trigger(self, item: MidiMapping) -> None:
        self._dispatch(item.action, item.announcement_id)

    @Slot()
    def togglePause(self) -> None:
        self._midi_suppress_through = perf_counter()
        self._dispatch("resume" if self._music.playing and self._music.playing.paused else "pause")

    @Slot()
    def sendAnnouncement(self) -> None:
        self.sendSelectedAnnouncement(0)

    @Slot(int)
    def sendSelectedAnnouncement(self, identifier: int) -> None:
        self._midi_suppress_through = perf_counter()
        self._dispatch("announce", identifier or None)

    @Slot(str)
    def chooseAnnouncement(self, name: str) -> None:
        if self._file_picker is not None:
            self._file_picker.raise_()
            self._file_picker.activateWindow()
            return
        if not self._data.get("configured") or self._edit_result == "preparing":
            return
        self._announcement_name = name.strip()[:240]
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
        accepted = len(selected) == 1 and self._music.library.import_announcement(
            Path(selected[0]), self._announcement_name
        )
        self._edit_result = "preparing" if accepted else "queue_full"
        self.refresh()

    @Slot()
    def _release_file_picker(self) -> None:
        if self._file_picker is not None:
            self._file_picker.deleteLater()
            self._file_picker = None

    @Slot(int)
    def setQuick(self, identifier: int) -> None:
        self._queue_edit(lambda: self._store.set_quick(identifier or None))

    @Slot(int, str)
    def renameAnnouncement(self, identifier: int, name: str) -> None:
        name = name.strip()
        if 0 < len(name) <= 240:
            self._queue_edit(lambda: self._store.rename_announcement(identifier, name))

    @Slot(int)
    def removeAnnouncement(self, identifier: int) -> None:
        self._queue_edit(lambda: self._store.remove_announcement(identifier))

    def _queue_edit(self, edit: Callable[[], None]) -> None:
        if self._data.get("configured") and self._edit_result != "preparing":
            self._edit_result = "" if self._music.library.submit(edit) else "queue_full"
            self.refresh()

    @Slot(str)
    def selectDevice(self, identifier: str) -> None:
        selected = identifier or None
        if selected == self._selected or not self._data.get("configured"):
            return
        try:
            self._store.select_device(selected)
        except (OSError, SchemaError, sqlite3.Error):
            self._storage_fault()
        else:
            self._selected = selected
            self._cancel_learning()
            self._configure_midi()
            self._edit_result = ""
        self.refresh()

    @Slot(int, str, str, int)
    def learnMapping(self, identifier: int, device: str, action: str, target: int) -> None:
        if self._controls.learning is not None:
            self._cancel_learning()
        elif device in self._controls.sessions and self._valid_target(device, action, target):
            self._learning = identifier, device, action, target or None
            self._controls.learn(device, after=perf_counter())
            self._edit_result = ""
        self.refresh()

    def _cancel_learning(self) -> None:
        self._learning = None
        self._controls.learn(None, after=perf_counter())

    def _save_learned(self, binding: MidiBinding) -> None:
        edit, self._learning = self._learning, None
        if edit is not None:
            identifier, device, action, target = edit
            if self._valid_target(device, action, target or 0):
                self._save_mapping(MidiMapping(identifier, device, binding, action, target))

    @Slot(int, str, int, int, int, str, int, result=bool)
    def saveMapping(
        self,
        identifier: int,
        device: str,
        family: int,
        channel: int,
        number: int,
        action: str,
        target: int,
    ) -> bool:
        if not (
            family in (0x90, 0xB0)
            and 1 <= channel <= 16
            and 0 <= number <= 127
            and self._valid_target(device, action, target)
            and self._controls.learning is None
        ):
            return False
        return self._save_mapping(
            MidiMapping(
                identifier, device, MidiBinding(family, channel - 1, number), action, target or None
            )
        )

    def _valid_target(self, device: str, action: str, target: int) -> bool:
        return bool(
            self._data.get("configured")
            and device
            and action in ("announce", "pause", "resume")
            and (
                not target
                or (
                    action == "announce"
                    and self._music.library.snapshot.broadcast.announcement(target)
                )
            )
        )

    def _save_mapping(self, mapping: MidiMapping) -> bool:
        saved = None
        try:
            if any(
                item.id != mapping.id
                and item.device == mapping.device
                and item.binding == mapping.binding
                for item in self._mappings.values()
            ):
                self._edit_result = "duplicate_mapping"
            else:
                saved = self._store.save_mapping(mapping)
                self._edit_result = "mapping_changed" if saved is None else "binding_saved"
                if saved is not None:
                    self._mappings[saved.id] = saved
                    self._configure_midi()
        except (OSError, SchemaError, sqlite3.Error):
            self._storage_fault()
        self.refresh()
        return saved is not None

    @Slot(int)
    def removeMapping(self, identifier: int) -> None:
        if not self._data.get("configured") or identifier not in self._mappings:
            return
        try:
            self._store.remove_mapping(identifier)
        except (OSError, SchemaError, sqlite3.Error):
            self._storage_fault()
        else:
            del self._mappings[identifier]
            self._cancel_learning()
            self._configure_midi()
            self._edit_result = ""
        self.refresh()

    def _storage_fault(self) -> None:
        self._edit_result = "storage_error"
        self._cancel_learning()
        self._inhibit()

    def _poll_midi(self) -> None:
        if self._job is not None:
            revision, submitted, result = self._job
            if not result.done():
                if perf_counter() - submitted > 0.5 and not self._poll.error:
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
                        if perf_counter() - submitted <= 0.5
                        else MidiPoll(poll.devices, error=True)
                    )
                except (OSError, RuntimeError, ValueError):
                    self._poll = MidiPoll(error=True)
                self._controls.receive(self._poll, suppress_through=self._midi_suppress_through)
                if self._poll != previous or any(port.messages for port in self._poll.ports):
                    self.refresh()
        wanted = {item.device for item in self._mappings.values()}
        if self._selected:
            wanted.add(self._selected)
        self._job = (
            self._midi_revision,
            perf_counter(),
            self._worker.submit(self._midi.poll, frozenset(wanted)),
        )
