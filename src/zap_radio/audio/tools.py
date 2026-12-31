"""Run pinned local FFmpeg commands with a deadline and cooperative cancellation."""

import errno
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from threading import Event
from time import monotonic

WINDOWS_BUILD = "ffmpeg-n8.1.4-54-gc9f829d653-win64-lgpl-shared-8.1"
MEDIA_TOOLS = ("ffmpeg", "ffprobe")

WINDOWS_START_ERRORS = {
    5: "access_denied",
    126: "dependency_missing",
    127: "dependency_missing",
    182: "invalid_executable",
    191: "invalid_executable",
    192: "invalid_executable",
    193: "invalid_executable",
    216: "invalid_executable",
    577: "policy_blocked",
    1157: "dependency_missing",
    1260: "policy_blocked",
}
WINDOWS_EXIT_ERRORS = {
    0xC0000022: "access_denied",
    0xC000007B: "invalid_executable",
    0xC0000135: "dependency_missing",
    0xC0000138: "dependency_missing",
    0xC0000139: "dependency_missing",
    0xC0000428: "policy_blocked",
}


def tool_directory() -> Path:
    if getattr(sys, "frozen", False):
        return Path(__file__).resolve().parents[1] / "tools" / "ffmpeg"
    return Path(__file__).resolve().parents[3] / ".local" / "ffmpeg" / WINDOWS_BUILD / "bin"


class MediaToolError(RuntimeError):
    def __init__(self, code: str, *, retryable: bool = False) -> None:
        super().__init__(code)
        self.code = code
        self.retryable = retryable


@dataclass(frozen=True, slots=True)
class ToolHealth:
    code: str
    tool: str = ""
    native_code: int | None = None

    @property
    def ready(self) -> bool:
        return self.code == "ready"


class ToolUnavailable(MediaToolError):
    def __init__(self, health: ToolHealth) -> None:
        super().__init__(f"tool_{health.code}", retryable=True)
        self.health = health


class MediaTools:
    def __init__(self, directory: Path, cancelled: Event | None = None) -> None:
        self.directory = directory.resolve()
        self.cancelled = cancelled or Event()
        self.health = ToolHealth("checking")

    def executable(self, tool: str) -> Path:
        return self.directory / (tool + (".exe" if os.name == "nt" else ""))

    @property
    def available(self) -> bool:
        return all(self.executable(tool).is_file() for tool in MEDIA_TOOLS)

    def check_health(self) -> tuple[ToolHealth, ...]:
        """Run on the owning worker. Retry both tools after an explicit request."""
        results = []
        for tool in MEDIA_TOOLS:
            try:
                self._run(tool, ["-version"], timeout=5, startup=True)
            except ToolUnavailable as error:
                results.append(error.health)
            else:
                results.append(ToolHealth("ready", tool))
        self.health = next((result for result in results if not result.ready), ToolHealth("ready"))
        return tuple(results)

    def run(self, tool: str, args: list[str], *, timeout: float) -> tuple[str, str]:
        if self.health.code not in ("checking", "ready"):
            raise ToolUnavailable(self.health)
        try:
            return self._run(tool, args, timeout=timeout)
        except ToolUnavailable as error:
            self.health = error.health
            raise
        except MediaToolError as error:
            if error.code == "timeout":
                self.check_health()
                if not self.health.ready:
                    raise ToolUnavailable(self.health) from error
            raise

    def _run(
        self, tool: str, args: list[str], *, timeout: float, startup: bool = False
    ) -> tuple[str, str]:
        if self.cancelled.is_set():
            if startup:
                raise ToolUnavailable(ToolHealth("cancelled", tool))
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
            native = getattr(error, "winerror", None)
            code = WINDOWS_START_ERRORS.get(native)
            if code is None:
                if isinstance(error, FileNotFoundError):
                    code = "dependency_missing" if executable.is_file() else "missing"
                elif isinstance(error, PermissionError):
                    code = "access_denied"
                elif error.errno == errno.ENOEXEC:
                    code = "invalid_executable"
                else:
                    code = "start_failed"
            raise ToolUnavailable(ToolHealth(code, tool, native or error.errno)) from error
        deadline = monotonic() + timeout
        with process:
            while True:
                try:
                    stdout, stderr = process.communicate(
                        timeout=min(0.2, max(0, deadline - monotonic()))
                    )
                    break
                except subprocess.TimeoutExpired:
                    cancelled = self.cancelled.is_set()
                    if cancelled or monotonic() >= deadline:
                        process.kill()
                        process.communicate()
                        code = "cancelled" if cancelled else "timeout"
                        if startup:
                            raise ToolUnavailable(ToolHealth(code, tool)) from None
                        raise MediaToolError(code, retryable=True) from None
        output = stdout.decode("utf-8", errors="replace")
        errors = stderr.decode("utf-8", errors="replace")
        if process.returncode:
            status = process.returncode & 0xFFFFFFFF
            code = WINDOWS_EXIT_ERRORS.get(status) if os.name == "nt" else None
            if code or startup or process.returncode < 0 or status >= 0x80000000:
                raise ToolUnavailable(ToolHealth(code or "unexpected_exit", tool, status))
            disk_failed = "No space left on device" in errors or "Disk full" in errors
            raise MediaToolError(
                "write_failed" if disk_failed else "decode_failed", retryable=disk_failed
            )
        if startup and not output.startswith(f"{tool} version "):
            raise ToolUnavailable(ToolHealth("unexpected_exit", tool, 0))
        return output, errors
