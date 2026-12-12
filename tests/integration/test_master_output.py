import sqlite3
from contextlib import closing
from threading import Event
from unittest.mock import Mock, call

import pytest
from PySide6.QtCore import QMetaObject, QObject, QPoint, QPointF, Qt
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest

from zap_radio.core.safety import SafetyService, SafetyStorageError
from zap_radio.database.master import MasterState, MasterStore
from zap_radio.database.recovery import ConfigurationRecovery
from zap_radio.database.store import MIGRATIONS, Database
from zap_radio.main import load_shell
from zap_radio.ui.audio_output import AudioOutputControls
from zap_radio.ui.controller import ShellController
from zap_radio.ui.master import MasterControls


def test_master_upgrade_and_restore_disarm_with_no_unexpected_gain(tmp_path):
    profile = Database(tmp_path / "profile.sqlite3")
    with closing(sqlite3.connect(profile.path)) as connection, connection:
        for version in MIGRATIONS[:9]:
            for statement in version:
                connection.execute(statement)
        connection.execute("PRAGMA user_version = 9")
        connection.execute("UPDATE safety_state SET emergency_stop = 1")
    safety = SafetyService(profile)
    store = MasterStore(profile)
    assert store.read() == MasterState(100, True)
    assert safety.snapshot.emergency_stop
    store.save(MasterState(25, False))
    safety.finish()

    recovery = ConfigurationRecovery(profile)
    copy = tmp_path / "saved.sqlite3"
    recovery.backup(copy)
    assert MasterStore(Database(copy)).read() == MasterState(25, True)
    store.save(MasterState(50, False))
    rescue = recovery.restore_offline(copy)
    assert MasterStore(Database(rescue)).read() == MasterState(50, False)
    assert store.read() == MasterState(25, True)
    restored = SafetyService(profile)
    assert restored.snapshot.emergency_stop and restored.snapshot.recovery_required
    assert not restored.snapshot.automation_allowed
    restored.finish()


@pytest.mark.parametrize(
    ("percent", "db"), [(0, "−∞"), (25, "−12,0"), (50, "−6,0"), (75, "−2,5"), (100, "0,0")]
)
def test_master_uses_amplitude_decibels(qapp, tmp_path, percent, db):
    database = Database(tmp_path / "test.sqlite3")
    database.initialize()
    store = MasterStore(database)
    store.save(MasterState(percent, False))
    apply = Mock()
    controls = MasterControls(store, apply, Mock(), Mock())
    try:
        assert controls.decibels == db
        assert controls.percent == percent
        apply.assert_called_once_with(percent / 100, False)
    finally:
        controls.finish()


def test_master_coalesces_writes_and_never_acknowledges_stale_unmute(qtbot):
    store = Mock(spec=MasterStore)
    store.read.return_value = MasterState(100, True)
    began = Event()
    proceed = Event()

    def save(state):
        if not state.muted:
            began.set()
            assert proceed.wait(3)

    store.save.side_effect = save
    apply, mute, fault = Mock(), Mock(), Mock()
    controls = MasterControls(store, apply, mute, fault)
    try:
        controls.toggleMute()
        qtbot.waitUntil(began.is_set)
        for percent in range(100):
            controls.setPercent(percent)
        controls.setPercent(42)
        controls.toggleMute()
        assert controls.muted
        assert controls.percent == 100
        assert mute.call_count == 1
        proceed.set()
        qtbot.waitUntil(lambda: not controls.pending)
        assert controls.percent == 42 and controls.muted
        assert store.save.call_args_list == [
            call(MasterState(100, False)),
            call(MasterState(42, True)),
        ]
        assert all(state.args[1] for state in apply.call_args_list)
        fault.assert_not_called()
    finally:
        proceed.set()
        controls.finish()


def test_mute_precedes_failed_persistence_and_next_start_requires_recovery(qtbot, tmp_path):
    profile = Database(tmp_path / "radio.sqlite3")
    safety = SafetyService(profile)
    store = Mock(spec=MasterStore)
    store.read.return_value = MasterState(50, False)
    apply = Mock()

    def fail(_state):
        assert apply.call_args == call(0.5, True)
        raise SafetyStorageError("Commit failed")

    store.save.side_effect = fail
    controls = MasterControls(store, apply, Mock(), safety.inhibit_after_storage_failure)
    try:
        controls.toggleMute()
        assert controls.muted
        qtbot.waitUntil(lambda: controls.failed)
        assert safety.snapshot.inhibited
        controls.toggleMute()
        assert controls.muted
    finally:
        controls.finish()
        safety.finish()
    restarted = SafetyService(profile)
    assert restarted.snapshot.recovery_required
    assert not restarted.snapshot.automation_allowed
    restarted.finish()


def test_fader_keyboard_and_mute_use_same_state_in_dashboard_and_audio(qapp, qtbot, tmp_path):
    profile = Database(tmp_path / "radio.sqlite3")
    safety = SafetyService(profile)
    store = MasterStore(profile)
    controller = ShellController(
        safety, master=(controls := MasterControls(store, Mock(), Mock(), Mock()))
    )
    engine = load_shell(controller)
    (window,) = engine.rootObjects()
    try:
        fader = window.findChild(QObject, "masterFader")
        fader.forceActiveFocus()
        QTest.keyClick(window, Qt.Key.Key_Down)
        qtbot.waitUntil(lambda: controls.percent == 99)
        button = window.findChild(QObject, "masterMute")
        assert QMetaObject.invokeMethod(button, "clicked")
        qtbot.waitUntil(lambda: not controls.muted)
        assert store.read() == MasterState(99, False)
        assert [item.property("value") for item in window.findChildren(QObject, "masterFader")] == [
            99,
            99,
        ]
        controller.requestStop()
        assert safety.snapshot.emergency_stop
        assert not safety.snapshot.automation_allowed
    finally:
        controls.finish()
        safety.finish()
        window.close()


@pytest.mark.parametrize("page", [0, 3], ids=["dashboard", "sound-settings"])
def test_fader_drag_keeps_grab_offset_and_tracks_mouse_while_saving(qapp, qtbot, tmp_path, page):
    profile = Database(tmp_path / "radio.sqlite3")
    safety = SafetyService(profile)
    persisted = MasterStore(profile)
    persisted.save(MasterState(60, True))
    store = Mock(spec=MasterStore, wraps=persisted)
    writing = Event()
    proceed = Event()

    def save(state):
        writing.set()
        assert proceed.wait(5)
        persisted.save(state)

    store.save.side_effect = save
    backend = Mock()
    backend.outputs.return_value = ()
    configuration = Mock()
    configuration.read.return_value = None
    output = AudioOutputControls(backend, configuration)
    apply = Mock()
    controls = MasterControls(store, apply, Mock(), Mock())
    controller = ShellController(safety, audio_output=output, master=controls)
    engine = load_shell(controller)
    (window,) = engine.rootObjects()
    try:
        window.setProperty("currentPage", page)
        faders = window.findChildren(QQuickItem, "masterFader")
        qtbot.waitUntil(lambda: any(item.isVisible() and item.height() > 0 for item in faders))
        fader = next(item for item in faders if item.isVisible())
        handle = fader.property("handle")
        grab = QPointF(handle.width() / 2, handle.height() - 3)
        qtbot.wait(80)
        start = handle.mapToScene(grab).toPoint()
        travel = fader.property("availableHeight")
        button = Qt.MouseButton.LeftButton
        modifier = Qt.KeyboardModifier.NoModifier

        QTest.mousePress(window, button, modifier, start)
        assert fader.property("value") == 60
        assert not controls.pending
        for delta in (4, 9, 17):
            QTest.mouseMove(window, start + QPoint(0, delta))
            assert fader.property("value") == pytest.approx(60 - 100 * delta / travel, abs=1)
            assert handle.mapToScene(grab).y() == pytest.approx(start.y() + delta, abs=2)
        qtbot.waitUntil(writing.is_set)

        for delta in (31, 16, -24):
            destination = start + QPoint(-55, delta)
            QTest.mouseMove(window, destination)
            assert fader.property("value") == pytest.approx(60 - 100 * delta / travel, abs=1)
        final_percent = round(fader.property("value"))
        QTest.mouseRelease(window, button, modifier, destination)
        assert all(item.property("value") == final_percent for item in faders)
        assert controls.percent == persisted.read().percent == 60
        apply.assert_called_once_with(0.6, True)

        proceed.set()
        qtbot.waitUntil(lambda: not controls.pending)
        assert controls.percent == final_percent
        assert persisted.read() == MasterState(final_percent, True)
        assert all(item.property("value") == final_percent for item in faders)
        assert apply.call_args_list == [call(0.6, True), call(final_percent / 100, True)]
    finally:
        proceed.set()
        controls.finish()
        output.close()
        safety.finish()
        window.close()
