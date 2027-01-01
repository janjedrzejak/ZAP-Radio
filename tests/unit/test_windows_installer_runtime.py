from pathlib import Path
from runpy import run_path

import pytest

ROOT = Path(__file__).resolve().parents[2]
is_application_local_runtime = run_path(str(ROOT / "installer" / "windows_runtime.py"))[
    "is_application_local_runtime"
]


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("PySide6/MSVCP140_2.dll", True),
        (r"shiboken6\VCRUNTIME140_1.DLL", True),
        ("ucrtbase.dll", True),
        ("api-ms-win-crt-runtime-l1-1-0.dll", True),
        ("ext-ms-win-something.dll", True),
        ("Qt6Multimedia.dll", False),
        ("tools/ffmpeg/avformat-62.dll", False),
        ("python312.dll", False),
        ("ucrtbase.dll.sha256", False),
    ],
)
def test_system_runtime_is_excluded_without_removing_application_dependencies(path, expected):
    assert is_application_local_runtime(path) is expected
