from datetime import UTC, datetime
from unittest.mock import Mock, PropertyMock

import pytest
from PySide6.QtCore import QMetaObject
from PySide6.QtQuick import QQuickItem

from zap_radio.core.safety import SafetyService, SafetyStorageError
from zap_radio.database.audio_output import AudioOutputStore
from zap_radio.database.recovery import ConfigurationRecovery
from zap_radio.database.schedule_store import ScheduleStore
from zap_radio.database.store import MIGRATIONS, Database
from zap_radio.library.normalization import Loudness
from zap_radio.library.service import LibraryService
from zap_radio.library.sources import FileStamp, Source, fingerprint
from zap_radio.main import load_shell
from zap_radio.scheduler.evaluator import Clock, ScheduleEvaluator
from zap_radio.scheduler.runtime import PlaybackPort, RuntimeCoordinator
from zap_radio.scheduler.timetable import Slot, Weekday
from zap_radio.ui.commissioning import CommissioningControls
from zap_radio.ui.controller import ShellController
from zap_radio.ui.operator_audio import OperatorAudioControls
from zap_radio.ui.schedule import ScheduleControls


class Scenario:
    def __init__(self, path, monkeypatch):
        self.database = Database(path / "profile.sqlite3")
        self.safety = SafetyService(self.database)
        self.clock = Mock(spec=Clock)
        self.clock.now.return_value = datetime(2026, 12, 7, 8, 2, tzinfo=UTC)
        self.evaluator = ScheduleEvaluator(self.clock)
        self.library = LibraryService(self.database, path / "tools")
        monkeypatch.setattr(LibraryService, "tools_available", PropertyMock(return_value=True))
        self.library.cache.recover()
        self.store = ScheduleStore(self.database)
        self.schedule = ScheduleControls(self.store, self.evaluator, lambda: {})
        self.backend = Mock(spec=PlaybackPort)
        self.runtime = RuntimeCoordinator(
            clock=self.clock,
            monotonic=lambda: 100.0,
            evaluator=self.evaluator,
            read_safety=lambda: self.setup.runtime_safety(),
            read_timetable=lambda: self.schedule.current,
            ready_playlists=lambda: self.library.ready_playlists,
            audio=self.backend,
        )
        self.output = Mock()
        self.output.ready_identifier.return_value = None
        audio_store = AudioOutputStore(self.database)
        self.operator = OperatorAudioControls(
            self.runtime,
            self.output,
            audio_store,
            Mock(),
            lambda: self.safety.snapshot.inhibited,
            path / "tone.wav",
        )
        self.setup = CommissioningControls(
            self.safety,
            self.runtime,
            self.clock,
            self.evaluator,
            self.schedule,
            self.output,
            self.operator,
            self.library,
        )
        self.controller = ShellController(
            self.safety, self.runtime, operator_audio=self.operator, commissioning=self.setup
        )

    def prepare(self, path):
        audio_store = AudioOutputStore(self.database)
        audio_store.save(b"selected")
        audio_store.save_calibration(b"selected", 3)
        self.output.ready_identifier.return_value = b"selected"
        self.operator.output_changed()
        source = path / "source.wav"
        source.write_bytes(b"synthetic source")
        self.library.tracks.register(
            source,
            Source(source, FileStamp.read(source), fingerprint(source), "Track", "", 1000),
            "verified",
        )
        (track,) = self.library.tracks.tracks()
        settings = self.library.normalization.settings()
        key = settings.key(track.digest)
        self.artifact = self.library.cache.directory / f"{key}.wav"
        self.artifact.write_bytes(b"synthetic validated artifact")
        assert self.library.normalization.claim(key, 100)
        assert self.library.normalization.publish(
            key,
            FileStamp.read(self.artifact),
            Loudness(-18, -2, 1, -28, 0),
            track.id,
            track.digest,
            settings,
            100,
        )
        self.playlist = self.library.playlists.create("Poranek")
        self.library.playlists.add(self.playlist, track.id)
        self.library._publish()
        self.store.replace_weekday(Weekday.MONDAY, (Slot("Przerwa", 540, 550, self.playlist),))
        self.schedule.read()
        self.controller.refresh_runtime()

    def check_stop(self, *, gain_reached):
        self.operator.startManual()
        session = self.runtime.operator_session
        assert session is not None
        if gain_reached:
            self.operator.target_reached(session.generation)
        self.controller.requestStop()
        self.backend.stop.assert_called_with(session.generation)
        assert self.safety.snapshot.emergency_stop
        self.controller.releaseStop()
        assert not self.safety.snapshot.automation_allowed

    def close(self):
        self.controller.close_runtime()
        self.safety.finish()


def open_commissioning(window):
    entry = window.findChild(QQuickItem, "openCommissioning")
    assert entry.isVisible()
    assert QMetaObject.invokeMethod(entry, "clicked")


@pytest.mark.parametrize("loss", ["output", "cache", "schedule", "persistence"])
def test_automation_requires_deliberate_consent_and_revokes_it_on_loss(
    qapp, tmp_path, monkeypatch, loss
):
    scenario = Scenario(tmp_path, monkeypatch)
    setup = scenario.setup
    try:
        scenario.controller.refresh_runtime()
        setup.enable(True)
        assert not setup.checks["ready"]
        scenario.prepare(tmp_path)
        assert setup.checks["timetable"]
        scenario.check_stop(gain_reached=False)
        assert not setup.checks["stopCheck"]
        scenario.check_stop(gain_reached=True)
        assert setup.checks["ready"]
        setup.enable(False)
        assert not scenario.safety.snapshot.automation_allowed

        engine = load_shell(scenario.controller)
        (window,) = engine.rootObjects()
        try:
            open_commissioning(window)
            enable = window.findChild(QQuickItem, "enableAutomation")
            consent = window.findChild(QQuickItem, "commissioningConsent")
            assert enable.isVisible() and not enable.isEnabled()
            consent.setProperty("checked", True)
            assert enable.isEnabled()
            assert QMetaObject.invokeMethod(enable, "clicked")
            scenario.controller.refresh_runtime()
            assert setup.checks["enabled"]
            scenario.backend.start.assert_called_once()

            if loss == "output":
                scenario.output.ready_identifier.return_value = None
                scenario.operator.output_changed()
            elif loss == "cache":
                scenario.artifact.unlink()
                scenario.library._publish()
            else:
                scenario.store.replace_weekday(Weekday.MONDAY, ())
                if loss == "persistence":
                    monkeypatch.setattr(
                        scenario.database,
                        "configure_automation",
                        Mock(side_effect=SafetyStorageError),
                    )
            scenario.controller.refresh_runtime()
            assert not scenario.safety.snapshot.automation_allowed
            assert not setup.checks["enabled"]
            assert scenario.safety.snapshot.storage_available is (loss != "persistence")
            scenario.backend.stop.assert_called_with(
                scenario.backend.start.call_args.args[0].generation
            )
        finally:
            window.close()
    finally:
        scenario.close()


@pytest.mark.parametrize("enabled", [False, True], ids=["paused", "enabled"])
def test_clean_restart_uses_saved_checks_and_restore_removes_evidence(
    qapp, tmp_path, monkeypatch, enabled
):
    scenario = Scenario(tmp_path, monkeypatch)
    scenario.prepare(tmp_path)
    scenario.check_stop(gain_reached=True)
    scenario.setup.enable(True)
    assert scenario.safety.snapshot.automation_allowed
    if not enabled:
        scenario.setup.pause()
    key = scenario.safety.snapshot.commissioning_key
    stop_key = scenario.safety.snapshot.stop_check_key
    assert bool(key) is enabled
    assert stop_key
    scenario.close()

    backup = tmp_path / "backup.sqlite3"
    ConfigurationRecovery(scenario.database).backup(backup)
    archived = SafetyService(Database(backup))
    assert archived.snapshot.recovery_required
    assert not archived.snapshot.automation_allowed
    assert archived.snapshot.commissioning_key is archived.snapshot.stop_check_key is None
    archived.finish()
    restarted = Scenario(tmp_path, monkeypatch)
    restarted.output.ready_identifier.return_value = b"selected"
    restarted.operator.output_changed()
    restarted.library._publish()
    restarted.controller.refresh_runtime()
    engine = load_shell(restarted.controller)
    (window,) = engine.rootObjects()
    try:
        assert window.property("currentPage") == 0
        assert not window.property("setupOpen")
        assert window.findChild(QQuickItem, "commissioningInstruction") is None
        assert restarted.safety.snapshot.commissioning_key == key
        assert restarted.safety.snapshot.stop_check_key == stop_key
        assert restarted.operator.calibratedPercent == 3
        assert restarted.setup.checks["stopCheck"]
        assert restarted.setup.checks["enabled"] is enabled
        assert restarted.runtime.operator_session is None
        if enabled:
            restarted.backend.start.assert_called_once()
        else:
            restarted.backend.start.assert_not_called()
            open_commissioning(window)
            assert window.findChild(QQuickItem, "commissioningConsent").isVisible()
            assert not window.findChild(QQuickItem, "commissioningManualTest").isVisible()

        interrupted = SafetyService(scenario.database)
        try:
            assert interrupted.snapshot.recovery_required
            assert not interrupted.snapshot.automation_allowed
            assert interrupted.snapshot.commissioning_key is None
            assert interrupted.snapshot.stop_check_key is None
        finally:
            interrupted.finish()
    finally:
        window.close()
        restarted.close()


def test_fresh_profile_suggestions_are_optional_and_independently_accessible(
    qapp, tmp_path, monkeypatch
):
    scenario = Scenario(tmp_path, monkeypatch)
    scenario.controller.refresh_runtime()
    engine = load_shell(scenario.controller)
    (window,) = engine.rootObjects()
    try:
        assert window.property("currentPage") == 0
        assert not window.property("setupOpen")
        assert window.findChild(QQuickItem, "commissioningInstruction") is None
        scenario.backend.start.assert_not_called()

        open_commissioning(window)
        instruction = window.findChild(QQuickItem, "commissioningInstruction")
        assert instruction.isVisible()
        assert "brakujące ustawienia" in instruction.property("text")
        for name, page in (
            ("suggestCalibration", 3),
            ("suggestSchedule", 1),
            ("suggestMusicLibrary", 2),
            ("suggestAudioOutput", 3),
        ):
            link = window.findChild(QQuickItem, name)
            assert link.isVisible() and link.isEnabled()
            assert QMetaObject.invokeMethod(link, "clicked")
            assert window.property("currentPage") == page
            open_commissioning(window)

        assert not window.findChild(QQuickItem, "commissioningManualTest").isEnabled()
        assert not window.findChild(QQuickItem, "enableAutomation").isEnabled()
        collapse = window.findChild(QQuickItem, "collapseCommissioning")
        assert QMetaObject.invokeMethod(collapse, "clicked")
        assert not window.property("setupOpen")
        assert not scenario.controller.automationAllowed
        assert scenario.runtime.operator_session is None
    finally:
        window.close()
        scenario.close()


def test_stop_suggestion_is_available_without_schedule_and_keeps_activation_gated(
    qapp, tmp_path, monkeypatch
):
    scenario = Scenario(tmp_path, monkeypatch)
    scenario.prepare(tmp_path)
    scenario.store.replace_weekday(Weekday.MONDAY, ())
    scenario.schedule.read()
    scenario.controller.refresh_runtime()
    engine = load_shell(scenario.controller)
    (window,) = engine.rootObjects()
    try:
        open_commissioning(window)
        start = window.findChild(QQuickItem, "commissioningManualTest")
        stop = window.findChild(QQuickItem, "emergencyStopButton")
        instruction = window.findChild(QQuickItem, "commissioningInstruction")
        enable = window.findChild(QQuickItem, "enableAutomation")
        schedule = window.findChild(QQuickItem, "suggestSchedule")
        assert schedule.isVisible() and schedule.isEnabled()
        assert start.isVisible() and start.isEnabled()
        assert enable.isVisible() and not enable.isEnabled()
        assert QMetaObject.invokeMethod(start, "clicked")
        assert "Przygotowywanie sygnału" in instruction.property("text")
        assert QMetaObject.invokeMethod(stop, "clicked")
        assert "Emisja jest zablokowana" in instruction.property("text")
        scenario.controller.releaseStop()
        assert "Próba STOP nie została zaliczona" in instruction.property("text")
        assert not scenario.safety.snapshot.stop_check_key and not enable.isEnabled()

        assert QMetaObject.invokeMethod(start, "clicked")
        scenario.operator.target_reached(scenario.runtime.operator_session.generation)
        scenario.controller.refresh_runtime()
        assert "naciśnij teraz STOP awaryjny" in instruction.property("text")
        assert QMetaObject.invokeMethod(stop, "clicked")
        assert "Próba STOP zaliczona" in instruction.property("text")
        scenario.controller.releaseStop()
        assert not start.isVisible()
        assert not enable.isEnabled()
        scenario.store.replace_weekday(
            Weekday.MONDAY, (Slot("Przerwa", 540, 550, scenario.playlist),)
        )
        scenario.schedule.read()
        scenario.controller.refresh_runtime()
        assert not schedule.isVisible()
        consent = window.findChild(QQuickItem, "commissioningConsent")
        assert consent.isVisible() and consent.isEnabled()
        assert not enable.isEnabled()
        consent.setProperty("checked", True)
        assert enable.isEnabled()
        assert not scenario.controller.automationAllowed
    finally:
        window.close()
        scenario.close()


def test_upgrade_from_v8_disarms_legacy_opt_in(tmp_path):
    database = Database(tmp_path / "legacy.sqlite3")
    with database.transaction() as connection:
        for migration in MIGRATIONS[:8]:
            for statement in migration:
                connection.execute(statement)
        connection.execute("PRAGMA user_version = 8")
        connection.execute("UPDATE safety_state SET automation_enabled = 1")
    migrated = SafetyService(database)
    assert migrated.snapshot.storage_available
    assert not migrated.snapshot.automation_allowed
    assert migrated.snapshot.commissioning_key is None
    migrated.finish()


def test_tutorial_points_to_consent_without_granting_it(qapp, tmp_path, monkeypatch):
    scenario = Scenario(tmp_path, monkeypatch)
    scenario.prepare(tmp_path)
    scenario.check_stop(gain_reached=True)
    scenario.backend.start.reset_mock()
    engine = load_shell(scenario.controller)
    (window,) = engine.rootObjects()
    try:
        entry = window.findChild(QQuickItem, "openTutorialButton")
        proceed = window.findChild(QQuickItem, "tutorialNext")
        assert QMetaObject.invokeMethod(entry, "clicked")
        for _ in range(8):
            assert QMetaObject.invokeMethod(proceed, "clicked")

        consent = window.findChild(QQuickItem, "commissioningConsent")
        guide = window.findChild(QQuickItem, "tutorialCard")
        assert guide.property("activeTarget") == consent
        assert consent.isEnabled() and not consent.property("checked")
        assert not window.findChild(QQuickItem, "enableAutomation").isEnabled()
        assert QMetaObject.invokeMethod(proceed, "clicked")
        assert not scenario.safety.snapshot.automation_allowed
        assert scenario.runtime.operator_session is None
        scenario.backend.start.assert_not_called()
    finally:
        window.close()
        scenario.close()
