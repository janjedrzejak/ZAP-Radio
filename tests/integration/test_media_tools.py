import errno
import shutil
import subprocess
import sys

import pytest

from zap_radio.audio.tools import MEDIA_TOOLS, MediaTools, ToolUnavailable
from zap_radio.windows import suppress_loader_dialogs


def test_both_pinned_tools_initialize(media_tools):
    assert media_tools.available
    assert [(result.tool, result.code) for result in media_tools.check_health()] == [
        ("ffmpeg", "ready"),
        ("ffprobe", "ready"),
    ]


def test_missing_tools_are_reported_without_searching_path(tmp_path):
    runner = MediaTools(tmp_path / "not-staged")
    assert not runner.available
    assert [(result.tool, result.code) for result in runner.check_health()] == [
        ("ffmpeg", "missing"),
        ("ffprobe", "missing"),
    ]
    with pytest.raises(ToolUnavailable, match="tool_missing"):
        runner.run("ffprobe", ["-version"], timeout=1)


@pytest.mark.parametrize(
    ("error", "winerror", "reason"),
    [
        (PermissionError(errno.EACCES, "access denied"), None, "access_denied"),
        (OSError("execution was disallowed"), 1260, "policy_blocked"),
        (OSError("signature could not be verified"), 577, "policy_blocked"),
        (OSError("a library was not found"), 126, "dependency_missing"),
        (OSError("bad architecture"), 216, "invalid_executable"),
        (OSError(errno.ENOEXEC, "invalid executable format"), None, "invalid_executable"),
        (OSError("unclassified process error"), 225, "start_failed"),
    ],
)
def test_start_failures_are_distinguished(monkeypatch, tmp_path, error, winerror, reason):
    if winerror is not None:
        error.winerror = winerror

    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(subprocess, "Popen", fail)
    results = MediaTools(tmp_path).check_health()
    assert [result.code for result in results] == [reason, reason]
    assert [result.native_code for result in results] == [winerror or error.errno] * 2


def test_timeout_kills_the_child_and_unexpected_exit_is_reported(monkeypatch, tmp_path):
    popen = subprocess.Popen
    children = []

    def launch(args, **kwargs):
        script = "import time; time.sleep(20)" if not children else "raise SystemExit(4)"
        child = popen([sys.executable, "-c", script], **kwargs)
        children.append(child)
        return child

    monkeypatch.setattr(subprocess, "Popen", launch)
    runner = MediaTools(tmp_path)
    with pytest.raises(ToolUnavailable, match="tool_timeout"):
        runner._run("ffmpeg", ["-version"], timeout=0.25, startup=True)
    assert children[0].poll() is not None
    with pytest.raises(ToolUnavailable, match="tool_unexpected_exit") as failure:
        runner._run("ffprobe", ["-version"], timeout=5, startup=True)
    assert failure.value.health.native_code == 4


@pytest.mark.skipif(sys.platform != "win32", reason="Needs the Windows PE loader")
def test_actual_windows_loader_reports_missing_dll(media_tools, tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", "")
    suppress_loader_dialogs()
    runner = MediaTools(tmp_path)
    for name in MEDIA_TOOLS:
        shutil.copyfile(media_tools.executable(name), runner.executable(name))
    assert runner.available
    health = runner.check_health()
    assert [item.code for item in health] == ["dependency_missing", "dependency_missing"]
