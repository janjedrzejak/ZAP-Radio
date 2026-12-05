import os

import pytest

from zap_radio.audio.tools import MediaTools, tool_directory

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")


@pytest.fixture(scope="session")
def media_tools():
    tools = MediaTools(tool_directory())
    if not tools.available:
        if os.environ.get("ZAP_RADIO_REQUIRE_FFMPEG") == "1":
            pytest.fail("Pinned FFmpeg tools are required for this run")
        pytest.skip("Pinned FFmpeg tools are not staged")
    return tools
