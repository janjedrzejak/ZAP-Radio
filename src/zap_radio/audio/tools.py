"""Run pinned local FFmpeg commands with a deadline and cooperative cancellation."""

import os
import subprocess
import sys
from pathlib import Path
from threading import Event
from time import monotonic

WINDOWS_BUILD = "ffmpeg-n8.1.4-3-gdda796fddf-win64-lgpl-shared-8.1"


def tool_directory() -> Path:
    if getattr(sys, "frozen", False):
        return Path(__file__).resolve().parents[1] / "tools" / "ffmpeg"
    return Path(__file__).resolve().parents[3] / ".local" / "ffmpeg" / WINDOWS_BUILD / "bin"


class MediaToolError(RuntimeError):
    def __init__(self, code: str, *, retryable: bool = False) -> None:
        super().__init__(code)
        self.code = code
        self.retryable = retryable


class MediaTools:
    def __init__(self, directory: Path, cancelled: Event | None = None) -> None:
        self.directory = directory.resolve()
        self.cancelled = cancelled or Event()

    def executable(self, tool: str) -> Path:
        return self.directory / (tool + (".exe" if os.name == "nt" else ""))

    @property
    def available(self) -> bool:
        return all(self.executable(tool).is_file() for tool in ("ffmpeg", "ffprobe"))

    def run(self, tool: str, args: list[str], *, timeout: float) -> tuple[str, str]:
        if self.cancelled.is_set():
            raise MediaToolError("cancelled", retryable=True)
        executable = self.executable(tool)
        try:
            process = subprocess.Popen(
                [str(executable), *args],
                cwd=self.directory,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                creationflags=(
                    subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS
                    if os.name == "nt"
                    else 0
                ),
            )
        except OSError as error:
            raise MediaToolError("tools_unavailable", retryable=True) from error
        deadline = monotonic() + timeout
        with process:
            while True:
                try:
                    stdout, stderr = process.communicate(timeout=0.2)
                    break
                except subprocess.TimeoutExpired:
                    cancelled = self.cancelled.is_set()
                    if cancelled or monotonic() >= deadline:
                        process.kill()
                        process.communicate()
                        code = "cancelled" if cancelled else "timeout"
                        raise MediaToolError(code, retryable=True) from None
        errors = stderr.decode("utf-8", errors="replace")
        if process.returncode:
            disk_failed = "No space left on device" in errors or "Disk full" in errors
            raise MediaToolError(
                "write_failed" if disk_failed else "decode_failed", retryable=disk_failed
            )
        return stdout.decode("utf-8", errors="replace"), errors
