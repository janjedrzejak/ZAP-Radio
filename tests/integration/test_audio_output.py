import sqlite3
from contextlib import closing
from unittest.mock import Mock, call

import pytest
from PySide6.QtCore import Q_ARG, QMetaObject, QObject, Signal
from PySide6.QtQuick import QQuickItem

from zap_radio.audio import qt_backend
from zap_radio.audio.qt_backend import QtAudioBackend
from zap_radio.audio.routing import OutputStorageError
from zap_radio.core.safety import SafetyService
from zap_radio.database.audio_output import AudioOutputStore
from zap_radio.database.recovery import ConfigurationRecovery
from zap_radio.database.store import MIGRATIONS, Database
from zap_radio.main import load_shell
from zap_radio.ui.audio_output import AudioOutputControls
from zap_radio.ui.controller import ShellController


class Device:
    def __init__(self, identifier: bytes, description: str):
        self._identifier = identifier
        self._description = description

    def id(self):
        return self._identifier

    def description(self):
        return self._description

    def isNull(self):
        return not self._identifier


class AudioOutput(QObject):
    deviceChanged = Signal()

    def __init__(self, device, parent=None):
        super().__init__(parent)
        self.current_device = device
        self.mute = Mock()
        self.setVolume = Mock()

    def device(self):
        return self.current_device

    def setMuted(self, muted):
        self.mute(muted)


def test_qt_selector_hotplug_stops_before_detaching_and_never_uses_default(
    qapp, qtbot, tmp_path, monkeypatch
):
    selected = Device(b"usb", "Selected USB output")
    other = Device(b"default", "Alternative default output")
    inventory = [other, selected]
    player = Mock()
    player.isAvailable.return_value = True
    monkeypatch.setattr(qt_backend, "QMediaPlayer", lambda parent: player)
    monkeypatch.setattr(qt_backend, "QAudioOutput", AudioOutput)
    backend = QtAudioBackend(lambda: inventory.copy())
    database = Database(tmp_path / "config.sqlite3")
    safety = SafetyService(database)
    repository = AudioOutputStore(database)
    controls = AudioOutputControls(backend, repository)
    engine = load_shell(ShellController(safety, audio_output=controls))
    (window,) = engine.rootObjects()
    try:
        window.setProperty("currentPage", 3)
        picker = window.findChild(QQuickItem, "audioOutputPicker")
        status = window.findChild(QObject, "audioOutputStatus")
        assert picker.isVisible()
        qtbot.waitUntil(lambda: picker.property("count") == 2)
        assert picker.property("currentIndex") == -1
        assert repository.read() is None
        player.setAudioOutput.assert_not_called()

        assert QMetaObject.invokeMethod(picker, "activated", Q_ARG(int, 1))
        qtbot.waitUntil(lambda: controls.state == "ready")
        assert picker.property("currentIndex") == 1
        assert repository.read() == selected.id()
        explicit_output = player.setAudioOutput.call_args.args[0]
        assert explicit_output.device() is selected
        explicit_output.mute.assert_called_once_with(True)
        explicit_output.setVolume.assert_called_once_with(0.0)

        trace = Mock()
        trace.attach_mock(explicit_output.mute, "mute")
        trace.attach_mock(player.stop, "stop")
        trace.attach_mock(player.setAudioOutput, "setAudioOutput")
        trace.attach_mock(player.setSource, "setSource")
        inventory[:] = [selected, other]
        backend._media_devices.audioOutputsChanged.emit()
        assert not trace.mock_calls

        inventory[:] = [other]
        backend._media_devices.audioOutputsChanged.emit()
        assert trace.mock_calls[:3] == [call.mute(True), call.stop(), call.setAudioOutput(None)]
        assert trace.mock_calls[3].args[0].isEmpty()
        assert controls.state == "missing"
        assert "odłączone" in status.property("text")
        assert picker.property("currentIndex") == -1

        inventory.append(selected)
        backend._media_devices.audioOutputsChanged.emit()
        assert controls.state == "ready"
        returned_output = player.setAudioOutput.call_args.args[0]
        assert returned_output.device() is selected
        returned_output.mute.assert_called_once_with(True)
        player.play.assert_not_called()

        returned_output.current_device = other
        returned_output.deviceChanged.emit()
        assert controls.state == "route_error"
        assert player.setAudioOutput.call_args == call(None)
        assert repository.read() == selected.id()
    finally:
        controls.close()
        window.close()
        safety.finish()


def test_schema_v3_migrates_without_selecting_an_output(tmp_path):
    database = Database(tmp_path / "profile.sqlite3")
    with closing(sqlite3.connect(database.path)) as connection, connection:
        for migration in MIGRATIONS[:3]:
            for statement in migration:
                connection.execute(statement)
        connection.execute("PRAGMA user_version = 3")
        connection.execute("UPDATE safety_state SET emergency_stop = 1")
    safety = SafetyService(database)
    try:
        assert AudioOutputStore(database).read() is None
        assert safety.snapshot.emergency_stop
    finally:
        safety.finish()


def test_current_backup_restores_opaque_audio_id_without_enabling_automation(tmp_path):
    database = Database(tmp_path / "config.sqlite3")
    database.initialize()
    repository = AudioOutputStore(database)
    recovery = ConfigurationRecovery(database)
    archive = tmp_path / "archive.sqlite3"
    original = b"usb\x00\xff"
    repository.save(original)
    repository.save_calibration(original, 7)
    recovery.backup(archive)
    repository.save(b"other")

    recovery.restore_offline(archive)

    safety = SafetyService(database)
    try:
        assert repository.read() == original
        assert repository.read_calibration(original) == 7
        assert safety.snapshot.recovery_required
        assert not safety.snapshot.automation_allowed
    finally:
        safety.finish()


def test_schema_v4_migrates_existing_output_without_calibrating_it(tmp_path):
    database = Database(tmp_path / "profile.sqlite3")
    with closing(sqlite3.connect(database.path)) as connection, connection:
        for migration in MIGRATIONS[:4]:
            for statement in migration:
                connection.execute(statement)
        connection.execute("PRAGMA user_version = 4")
        connection.execute("INSERT INTO audio_output_selection VALUES (1, ?)", (b"usb",))
    database.initialize()
    repository = AudioOutputStore(database)
    assert repository.read() == b"usb"
    assert repository.read_calibration(b"usb") is None


def test_calibration_is_bounded_and_only_applies_to_the_selected_output(tmp_path):
    database = Database(tmp_path / "config.sqlite3")
    database.initialize()
    repository = AudioOutputStore(database)
    repository.save(b"usb")
    with pytest.raises(OutputStorageError):
        repository.save_calibration(b"usb", 11)
    repository.save_calibration(b"usb", 3)
    repository.save(b"usb")
    assert repository.read_calibration(b"usb") == 3
    repository.save(b"other")
    with pytest.raises(OutputStorageError):
        repository.save_calibration(b"usb", 3)
    assert repository.read_calibration(b"other") is None
    repository.save(b"usb")
    assert repository.read_calibration(b"usb") is None
