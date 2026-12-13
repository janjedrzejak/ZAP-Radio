"""Import and revalidate source files through an injectable media runner."""

from collections.abc import Callable, Iterable
from pathlib import Path

from zap_radio.audio.tools import MediaToolError
from zap_radio.database.library import LibraryStore
from zap_radio.library.sources import (
    FileStamp,
    ProcessRunner,
    inspect_source,
    source_paths,
)


class Catalog:
    def __init__(
        self,
        store: LibraryStore,
        runner: ProcessRunner,
        cancelled: Callable[[], bool],
        *,
        excluded_directory: Path | None = None,
    ) -> None:
        self.store = store
        self.runner = runner
        self.cancelled = cancelled
        self.excluded_directory = excluded_directory

    def inspect(self, path: Path) -> None:
        try:
            stamp = FileStamp.read(path)
            source = inspect_source(path, self.runner, cancelled=self.cancelled)
        except FileNotFoundError:
            self.store.register(path, None, "missing", "source_missing")
        except OSError:
            self.store.register(path, None, "unavailable", "source_unavailable")
        except MediaToolError as error:
            if error.code != "cancelled":
                status = "unavailable" if error.retryable else "invalid"
                self.store.register(path, None, status, error.code, failed_stamp=stamp)
        else:
            self.store.register(path, source, "verified")

    def import_paths(
        self,
        paths: Iterable[Path],
        progress: Callable[[], None],
        *,
        on_error: Callable[[OSError], None] = lambda _error: None,
    ) -> int:
        checked = 0
        for selection in paths:
            for path in source_paths(selection, on_error):
                if self.cancelled():
                    return checked
                if self.excluded_directory is not None and path.is_relative_to(
                    self.excluded_directory
                ):
                    continue
                self.inspect(path)
                checked += 1
                progress()
        return checked

    def refresh(self, *, retry_unavailable: bool = False) -> None:
        for track in self.store.tracks():
            if self.cancelled():
                return
            try:
                stamp = FileStamp.read(track.path)
            except OSError:
                if track.status != "missing":
                    self.store.register(track.path, None, "missing", "source_missing")
            else:
                if (
                    track.status == "missing"
                    or stamp != track.stamp
                    or (retry_unavailable and track.status in ("invalid", "unavailable"))
                ):
                    self.inspect(track.path)
