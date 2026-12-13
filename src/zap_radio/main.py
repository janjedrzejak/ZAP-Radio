"""Windows desktop entry point and application composition."""

import os
import sys
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from PySide6.QtCore import QLocale, QLockFile, QStandardPaths, QTimer, QUrl
from PySide6.QtGui import QFont, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication, QMessageBox

from zap_radio import VERSION
from zap_radio.audio.qt_thread import QtAudioThread
from zap_radio.audio.tools import MediaToolError, MediaTools, tool_directory
from zap_radio.core.safety import SafetyService
from zap_radio.database.audio_output import AudioOutputStore
from zap_radio.database.master import MasterStore
from zap_radio.database.recovery import ConfigurationRecovery
from zap_radio.database.schedule_store import ScheduleStore
from zap_radio.database.store import Database
from zap_radio.diagnostics import Diagnostics, local_diagnostics
from zap_radio.library.playlists import PlaylistPlayback
from zap_radio.library.service import LibraryService
from zap_radio.midi_windows import WindowsMidiInput
from zap_radio.scheduler.evaluator import SCHOOL_TIME_ZONE, ScheduleEvaluator, SystemClock
from zap_radio.scheduler.runtime import PlaybackBackendError, RuntimeCoordinator
from zap_radio.ui.air_queue import AirQueueModel
from zap_radio.ui.audio_output import AudioOutputControls
from zap_radio.ui.broadcast import BroadcastControls
from zap_radio.ui.commissioning import CommissioningControls
from zap_radio.ui.controller import ShellController
from zap_radio.ui.dashboard import DashboardControls
from zap_radio.ui.desktop import DesktopControls
from zap_radio.ui.library import LibraryControls
from zap_radio.ui.master import MasterControls
from zap_radio.ui.operator_audio import OperatorAudioControls
from zap_radio.ui.recovery import RecoveryControls
from zap_radio.ui.schedule import ScheduleControls
from zap_radio.ui.waveform import WaveformControls
from zap_radio.windows import hold_installation_mutex, startup_registration

PACKAGE_DIR = Path(__file__).resolve().parent
LOGO = PACKAGE_DIR / "resources" / "branding" / "zst-logo.png"


def load_shell(
    controller: ShellController,
    recovery: RecoveryControls | None = None,
    desktop: DesktopControls | None = None,
) -> QQmlApplicationEngine:
    if QQuickStyle.name() != "Basic":
        QQuickStyle.setStyle("Basic")
    engine = QQmlApplicationEngine()
    logo_url = QUrl.fromLocalFile(str(LOGO)) if LOGO.is_file() else QUrl()
    engine.setInitialProperties(
        {"controller": controller, "recovery": recovery, "schoolLogo": logo_url, "desktop": desktop}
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
    return run_instance(app, Path(location), background=args == ["--background"])


def run_instance(
    app: QApplication, directory: Path, *, smoke_test: bool = False, background: bool = False
) -> int:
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
    with ExitStack() as stack:
        stack.callback(lock.unlock)
        if not smoke_test:
            try:
                stack.enter_context(hold_installation_mutex())
            except OSError:
                QMessageBox.critical(None, "ZAP Radio", "Nie można zabezpieczyć uruchomienia.")
                return 2
        return run_shell(
            app, Database(directory / "radio.sqlite3"), smoke_test=smoke_test, background=background
        )


def run_shell(
    app: QApplication, database: Database, *, smoke_test: bool = False, background: bool = False
) -> int:
    with (
        TemporaryDirectory(prefix="zap-radio-audio-") as directory,
        local_diagnostics(database.path.parent) as diagnostics,
    ):
        return _run_shell(
            app,
            database,
            Path(directory) / "test.wav",
            diagnostics,
            smoke_test=smoke_test,
            background=background,
        )


def _run_shell(
    app: QApplication,
    database: Database,
    tone_path: Path,
    diagnostics: Diagnostics,
    *,
    smoke_test: bool,
    background: bool,
) -> int:
    diagnostics.event("background_start" if background else "session_start")
    safety = SafetyService(database)
    store = ScheduleStore(database)
    audio_store = AudioOutputStore(database)
    audio_backend = QtAudioThread(
        resolve_source=lambda _playlist_id: None, read_gain=lambda: operator_audio.scheduled_gain()
    )
    audio_output = AudioOutputControls(audio_backend, audio_store)
    library = LibraryService(database, tool_directory())

    def output_identity() -> tuple[bytes, int] | None:
        endpoint = audio_output.ready_identifier()
        limit = operator_audio.calibratedPercent
        return (endpoint, limit) if endpoint is not None and limit > 0 else None

    def output_ready() -> bool:
        return output_identity() is not None

    clock = SystemClock()
    evaluator = ScheduleEvaluator(clock)
    schedule = ScheduleControls(store, evaluator, lambda: library_controls.playlist_names())
    controller: ShellController | None = None

    def on_storage_fault() -> None:
        safety.inhibit_after_storage_failure()
        runtime.tick()
        if controller is not None:
            controller.stateChanged.emit()

    music = PlaylistPlayback(
        library,
        audio_backend,
        output_ready,
        now=lambda: clock.now().timestamp(),
        confirm_started=audio_backend.confirm_started,
        allow_started=lambda generation: runtime.accepts_start(generation),
        storage_fault=on_storage_fault,
        output_identity=output_identity,
    )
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
        complete_overlay=lambda generation, failed: music.complete_announcement(
            runtime, generation, failed
        ),
    )
    operator_audio = OperatorAudioControls(
        runtime,
        audio_output,
        audio_store,
        audio_backend.start_operator,
        lambda: safety.snapshot.inhibited or master.muted,
        tone_path,
    )
    waveform = WaveformControls(music)
    library_controls = LibraryControls(library, music, waveform)
    dashboard = DashboardControls(
        clock, evaluator, lambda: schedule.current, library_controls.playlist_names, runtime
    )
    commissioning = CommissioningControls(
        safety, runtime, clock, evaluator, schedule, audio_output, operator_audio, library
    )

    def on_master_muted() -> None:
        if runtime.operator_session is not None:
            operator_audio.cancel()

    def apply_master(gain: float, muted: bool) -> None:
        if not muted and not runtime.validate_active_output():
            raise PlaybackBackendError("The previous audio output could not be stopped")
        audio_backend.set_master(gain, muted)

    master = MasterControls(MasterStore(database), apply_master, on_master_muted, on_storage_fault)
    broadcast = BroadcastControls(runtime, music, WindowsMidiInput(), on_storage_fault)
    air_queue = AirQueueModel(
        clock,
        evaluator,
        lambda: schedule.current,
        runtime,
        music,
        lambda: library_controls.nowPlaying,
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
        master,
        broadcast,
        air_queue,
    )
    schedule.edited.connect(controller.refresh_runtime)
    library_controls.playlistsChanged.connect(schedule.refresh_playlists)
    audio_backend.playbackStarted.connect(controller.playback_started)
    audio_backend.playbackFinished.connect(controller.playback_finished)
    audio_backend.playbackStatus.connect(library_controls.playback_status)
    audio_backend.targetGainReached.connect(operator_audio.target_reached)
    recovery = RecoveryControls(ConfigurationRecovery(database))
    desktop = (
        None
        if smoke_test
        else DesktopControls(
            app, QIcon(str(LOGO)), controller.requestStop, startup_registration(), diagnostics
        )
    )
    recovery.restoreRequested.connect(app.quit if desktop is None else desktop.requestExit)
    engine = load_shell(controller, recovery, desktop)
    if not engine.rootObjects():
        diagnostics.event("interface_load_failed")
        waveform.close()
        broadcast.close()
        air_queue.close()
        master.finish()
        audio_output.close()
        audio_backend.close()
        return 1
    if smoke_test:
        if (
            not controller.storageAvailable
            or not audio_backend.is_available()
            or not _verify_smoke_tools()
        ):
            waveform.close()
            broadcast.close()
            air_queue.close()
            master.finish()
            audio_output.close()
            audio_backend.close()
            return 3
        QTimer.singleShot(0, app.quit)
    elif desktop is not None:
        desktop.bind_window(engine.rootObjects()[0], background=background)

    def handle_logout(_manager) -> None:
        diagnostics.event("windows_session_ending")
        controller.close_runtime()
        if desktop is not None:
            desktop.requestExit()

    app.commitDataRequest.connect(handle_logout)

    previous_reason = None
    previous_output = None

    def record_state() -> None:
        nonlocal previous_reason, previous_output
        reason = controller.scheduleReason
        if reason != previous_reason:
            diagnostics.event(f"runtime_{reason}")
            previous_reason = reason
        route = audio_output.state
        if route != previous_output:
            diagnostics.event(f"output_{route}")
            previous_output = route
        if desktop is not None:
            if not controller.storageAvailable:
                status = "Błąd danych bezpieczeństwa"
            elif controller.stopActive:
                status = "Blokada aktywna"
            elif controller.automationAllowed:
                status = "Automatyzacja włączona"
            else:
                status = "Automatyzacja wyłączona"
            desktop.set_status(status)

    controller.stateChanged.connect(record_state)
    audio_output.stateChanged.connect(record_state)
    library_running = not smoke_test and controller.storageAvailable
    if library_running:
        library.start()
        broadcast.start()
    controller.refresh_runtime()
    record_state()
    try:
        exit_code = app.exec()
    finally:
        output_stopped = controller.close_runtime()
        broadcast.close()
        air_queue.close()
        master.finish()
        waveform.close()
        app.commitDataRequest.disconnect(handle_logout)
        try:
            audio_output.close()
        finally:
            output_stopped = audio_backend.close() and output_stopped
            if desktop is not None:
                desktop.close()
            library_controls.close_file_picker()
            if library_running:
                library.close()
            recovery.finish_backup()
    if exit_code == 0 and output_stopped:
        safety.finish()
    diagnostics.event(
        "session_end_confirmed"
        if exit_code == 0 and output_stopped and safety.snapshot.storage_available
        else "session_end_unconfirmed"
    )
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
