"""Windows desktop entry point and application composition."""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from PySide6.QtCore import QLocale, QLockFile, QStandardPaths, QTimer, QUrl
from PySide6.QtGui import QFont
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication, QMessageBox

from zap_radio import VERSION
from zap_radio.audio.qt_thread import QtAudioThread
from zap_radio.audio.tools import MediaToolError, MediaTools, tool_directory
from zap_radio.core.safety import SafetyService
from zap_radio.database.audio_output import AudioOutputStore
from zap_radio.database.recovery import ConfigurationRecovery
from zap_radio.database.schedule_store import ScheduleStore
from zap_radio.database.store import Database
from zap_radio.library.playlists import PlaylistPlayback
from zap_radio.library.service import LibraryService
from zap_radio.scheduler.evaluator import SCHOOL_TIME_ZONE, ScheduleEvaluator, SystemClock
from zap_radio.scheduler.runtime import RuntimeCoordinator
from zap_radio.ui.audio_output import AudioOutputControls
from zap_radio.ui.commissioning import CommissioningControls
from zap_radio.ui.controller import ShellController
from zap_radio.ui.dashboard import DashboardControls
from zap_radio.ui.library import LibraryControls
from zap_radio.ui.operator_audio import OperatorAudioControls
from zap_radio.ui.recovery import RecoveryControls
from zap_radio.ui.schedule import ScheduleControls

PACKAGE_DIR = Path(__file__).resolve().parent


def load_shell(
    controller: ShellController, recovery: RecoveryControls | None = None
) -> QQmlApplicationEngine:
    QQuickStyle.setStyle("Basic")
    engine = QQmlApplicationEngine()
    logo_path = PACKAGE_DIR / "resources" / "branding" / "zst-logo.png"
    logo_url = QUrl.fromLocalFile(str(logo_path)) if logo_path.is_file() else QUrl()
    engine.setInitialProperties(
        {"controller": controller, "recovery": recovery, "schoolLogo": logo_url}
    )
    engine.load(QUrl.fromLocalFile(str(PACKAGE_DIR / "ui" / "qml" / "Main.qml")))
    return engine


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    smoke_test = args == ["--smoke-test"]
    app = QApplication(["zap-radio"])
    app.setApplicationName("ZAP Radio")
    app.setApplicationVersion(VERSION)
    app.setFont(QFont("Segoe UI", 11))
    QLocale.setDefault(QLocale("pl_PL"))

    if smoke_test:
        try:
            ZoneInfo(SCHOOL_TIME_ZONE)
        except ZoneInfoNotFoundError:
            return 4
        with TemporaryDirectory(prefix="zap-radio-smoke-") as temporary:
            return run_instance(app, Path(temporary), smoke_test=True)

    location = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    if not location:
        QMessageBox.critical(None, "ZAP Radio", "Brak dostępu do lokalnego katalogu danych.")
        return 2
    return run_instance(app, Path(location))


def run_instance(app: QApplication, directory: Path, *, smoke_test: bool = False) -> int:
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError:
        if not smoke_test:
            QMessageBox.critical(None, "ZAP Radio", "Nie można utworzyć lokalnego katalogu danych.")
        return 2

    lock = QLockFile(str(directory / "instance.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        if not smoke_test:
            QMessageBox.warning(
                None, "ZAP Radio", "Aplikacja już działa lub katalog danych jest zajęty."
            )
        return 2
    try:
        return run_shell(app, Database(directory / "radio.sqlite3"), smoke_test=smoke_test)
    finally:
        lock.unlock()


def run_shell(app: QApplication, database: Database, *, smoke_test: bool = False) -> int:
    with TemporaryDirectory(prefix="zap-radio-audio-") as directory:
        return _run_shell(app, database, Path(directory) / "test.wav", smoke_test=smoke_test)


def _run_shell(
    app: QApplication, database: Database, tone_path: Path, *, smoke_test: bool = False
) -> int:
    safety = SafetyService(database)
    store = ScheduleStore(database)
    audio_store = AudioOutputStore(database)
    audio_backend = QtAudioThread(
        resolve_source=lambda _playlist_id: None, read_gain=lambda: operator_audio.scheduled_gain()
    )
    audio_output = AudioOutputControls(audio_backend, audio_store)
    library = LibraryService(database, tool_directory())

    def output_ready() -> bool:
        return audio_output.ready_identifier() is not None and operator_audio.calibratedPercent > 0

    music = PlaylistPlayback(library, audio_backend, output_ready)

    clock = SystemClock()
    evaluator = ScheduleEvaluator(clock)
    schedule = ScheduleControls(store, evaluator, lambda: library_controls.playlist_names())
    runtime = RuntimeCoordinator(
        clock=clock,
        monotonic=monotonic,
        evaluator=evaluator,
        read_safety=lambda: commissioning.runtime_safety(),
        read_timetable=lambda: schedule.current,
        ready_playlists=lambda: library.ready_playlists if output_ready() else frozenset(),
        audio=music,
        continue_track=music.ended,
        current_track_valid=music.current_track_valid,
    )
    operator_audio = OperatorAudioControls(
        runtime,
        audio_output,
        audio_store,
        audio_backend.start_operator,
        lambda: safety.snapshot.inhibited,
        tone_path,
    )
    library_controls = LibraryControls(library, music)
    dashboard = DashboardControls(
        clock, evaluator, lambda: schedule.current, library_controls.playlist_names
    )
    commissioning = CommissioningControls(
        safety, runtime, clock, evaluator, schedule, audio_output, operator_audio, library
    )
    controller = ShellController(
        safety,
        runtime,
        audio_output,
        operator_audio,
        library_controls,
        dashboard,
        schedule,
        commissioning,
    )
    schedule.edited.connect(controller.refresh_runtime)
    library_controls.playlistsChanged.connect(schedule.refresh_playlists)
    audio_backend.playbackStarted.connect(controller.playback_started)
    audio_backend.playbackFinished.connect(controller.playback_finished)
    audio_backend.playbackStatus.connect(library_controls.playback_status)
    audio_backend.targetGainReached.connect(operator_audio.target_reached)
    recovery = RecoveryControls(ConfigurationRecovery(database))
    recovery.restoreRequested.connect(app.quit)
    engine = load_shell(controller, recovery)
    if not engine.rootObjects():
        audio_output.close()
        audio_backend.close()
        return 1
    if smoke_test:
        if (
            not controller.storageAvailable
            or not audio_backend.is_available()
            or not _verify_smoke_tools()
        ):
            audio_output.close()
            audio_backend.close()
            return 3
        QTimer.singleShot(0, app.quit)
    library_running = not smoke_test and controller.storageAvailable
    if library_running:
        library.start()
    controller.refresh_runtime()
    try:
        exit_code = app.exec()
    finally:
        output_stopped = controller.close_runtime()
        try:
            audio_output.close()
        finally:
            output_stopped = audio_backend.close() and output_stopped
            if library_running:
                library.close()
            recovery.finish_backup()
    if exit_code == 0 and output_stopped:
        safety.finish()
    if exit_code == 0 and recovery.restore_source is not None:
        engine.rootObjects()[0].setProperty("visible", False)
        return recovery.finish_restore(output_stopped=output_stopped)
    if smoke_test and (not output_stopped or not safety.snapshot.storage_available):
        return 3
    return exit_code


def _verify_smoke_tools() -> bool:
    if not getattr(sys, "frozen", False) and os.environ.get("ZAP_RADIO_REQUIRE_FFMPEG") != "1":
        return True
    tools = MediaTools(tool_directory())
    try:
        for name in ("ffmpeg", "ffprobe"):
            tools.run(name, ["-version"], timeout=5)
    except MediaToolError:
        return False
    return True
