"""Windows desktop entry point and application composition."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from PySide6.QtCore import QLocale, QLockFile, QStandardPaths, QTimer, QUrl
from PySide6.QtGui import QFont
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication, QMessageBox

from zap_radio import VERSION
from zap_radio.core.safety import SafetyService
from zap_radio.database.store import Database
from zap_radio.scheduler.evaluator import SCHOOL_TIME_ZONE
from zap_radio.ui.controller import ShellController

PACKAGE_DIR = Path(__file__).resolve().parent


def load_shell(controller: ShellController) -> QQmlApplicationEngine:
    QQuickStyle.setStyle("Basic")
    engine = QQmlApplicationEngine()
    logo_path = PACKAGE_DIR / "resources" / "branding" / "zst-logo.png"
    logo_url = QUrl.fromLocalFile(str(logo_path)) if logo_path.is_file() else QUrl()
    engine.setInitialProperties({"controller": controller, "schoolLogo": logo_url})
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
    safety = SafetyService(database)
    controller = ShellController(safety)
    engine = load_shell(controller)
    if not engine.rootObjects():
        return 1
    if smoke_test:
        if not controller.storageAvailable:
            return 3
        QTimer.singleShot(0, app.quit)
    exit_code = app.exec()
    if exit_code == 0:
        safety.finish()
    if smoke_test and not safety.snapshot.storage_available:
        return 3
    return exit_code
