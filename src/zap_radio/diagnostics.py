"""Bounded local application events without track, device or path details."""

from contextlib import contextmanager
from logging import Formatter, Logger
from logging.handlers import RotatingFileHandler
from pathlib import Path
from time import gmtime

LOG_BYTES = 128 * 1024
LOG_BACKUPS = 3


class LocalLogHandler(RotatingFileHandler):
    failed = False

    def handleError(self, record) -> None:
        self.failed = True


class Diagnostics:
    def __init__(self, folder: Path, logger: Logger, handler: LocalLogHandler | None) -> None:
        self.folder = folder
        self._logger = logger
        self._handler = handler

    @property
    def available(self) -> bool:
        return self._handler is not None and not self._handler.failed

    def event(self, code: str) -> None:
        if self.available:
            self._logger.info(code)


@contextmanager
def local_diagnostics(profile: Path):
    folder = profile / "diagnostics"
    logger = Logger("zap_radio", level="INFO")
    try:
        folder.mkdir(exist_ok=True)
        handler = LocalLogHandler(
            folder / "radio.log", maxBytes=LOG_BYTES, backupCount=LOG_BACKUPS, encoding="utf-8"
        )
    except OSError:
        yield Diagnostics(folder, logger, None)
        return
    formatter = Formatter("%(asctime)sZ %(message)s", datefmt="%Y-%m-%dT%H:%M:%S")
    formatter.converter = gmtime
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    try:
        yield Diagnostics(folder, logger, handler)
    finally:
        logger.removeHandler(handler)
        handler.close()
