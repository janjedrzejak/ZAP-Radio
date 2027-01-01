"""Stage runtime notices and an inventory for the exact Windows installer payload."""

import ctypes
import json
import os
import shutil
import subprocess
import sys
from hashlib import file_digest
from importlib.metadata import distribution
from pathlib import Path

from windows_runtime import is_application_local_runtime


def copy_license(package: str, suffix: str, target: Path) -> None:
    metadata = distribution(package)
    license_path = next(entry for entry in metadata.files or () if str(entry).endswith(suffix))
    shutil.copyfile(metadata.locate_file(license_path), target)


def ffmpeg_notices(bundle: Path, notices: Path) -> None:
    tools = bundle / "_internal" / "zap_radio" / "tools" / "ffmpeg"
    shutil.copyfile(tools / "LICENSE.txt", notices / "ffmpeg-tools-LGPL-3.txt")
    versions = []
    pin = json.loads((notices / "ffmpeg-inventory.json").read_text("utf-8"))
    for name in ("ffmpeg", "ffprobe"):
        result = subprocess.run(
            [str(tools / f"{name}.exe"), "-version"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
        expected = pin["provenance"]["version"]
        if not result.stdout.startswith(f"{name} version {expected} "):
            raise ValueError(f"Unexpected {name} version")
        if "--enable-gpl" in result.stdout.split() or "--enable-nonfree" in result.stdout.split():
            raise ValueError(f"{name} advertised a GPL or nonfree build")
        versions.append(result.stdout)
    (notices / "ffmpeg-tools-build.txt").write_text("\n".join(versions), encoding="utf-8")

    qt = bundle / "_internal" / "PySide6"
    with os.add_dll_directory(str(qt)):
        avcodec = ctypes.CDLL(str(next(qt.glob("avcodec-*.dll"))))
        avutil = ctypes.CDLL(str(next(qt.glob("avutil-*.dll"))))
        avcodec.avcodec_configuration.restype = ctypes.c_char_p
        avcodec.avcodec_license.restype = ctypes.c_char_p
        avutil.av_version_info.restype = ctypes.c_char_p
        values = (
            avutil.av_version_info(),
            avcodec.avcodec_license(),
            avcodec.avcodec_configuration(),
        )
    (notices / "qt-ffmpeg-build.txt").write_text(
        "\n".join(value.decode("utf-8") for value in values) + "\n", encoding="utf-8"
    )


def prepare(bundle: Path, compiler: Path, license_texts: Path) -> None:
    if not (bundle / "ZAP Radio.exe").is_file():
        raise FileNotFoundError("The Windows one-folder bundle has not been built")
    runtime_files = sorted(
        path.relative_to(bundle).as_posix()
        for path in (bundle / "_internal").rglob("*")
        if path.is_file() and is_application_local_runtime(path.name)
    )
    if runtime_files:
        raise ValueError(f"Microsoft runtime files cannot be included: {', '.join(runtime_files)}")

    notices = bundle / "licenses"
    notices.mkdir(exist_ok=True)
    root = Path(__file__).resolve().parents[1]
    for source, target in (
        ("THIRD_PARTY_NOTICES.md", "NOTICE.md"),
        ("CORRESPONDING_SOURCES.md", "CORRESPONDING_SOURCES.md"),
    ):
        shutil.copyfile(Path(__file__).with_name(source), notices / target)
    shutil.copyfile(root / "LICENSE", notices / "ZAP-Radio-MIT.txt")
    shutil.copyfile(root / "NOTICE.md", notices / "ZAP-Radio-NOTICE.md")
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", notices / "Python.txt")
    shutil.copyfile(compiler / "license.txt", notices / "Inno-Setup.txt")
    for source, target in (
        ("LGPL-3.0-only.txt", "Qt-LGPL-3.txt"),
        ("GPL-3.0-only.txt", "GNU-GPL-3.txt"),
        ("COPYING.LGPLv2.1", "qt-ffmpeg-LGPL-2.1.txt"),
    ):
        shutil.copyfile(license_texts / source, notices / target)
    copy_license("PyInstaller", "licenses/COPYING.txt", notices / "PyInstaller.txt")
    copy_license("tzdata", "licenses/LICENSE", notices / "tzdata.txt")
    copy_license("tzdata", "licenses/LICENSE_APACHE", notices / "tzdata-Apache.txt")
    ffmpeg_notices(bundle, notices)

    package_metadata = {}
    for package in ("PySide6", "PySide6-Addons", "PySide6-Essentials", "Shiboken6"):
        metadata = distribution(package).metadata
        package_metadata[package] = {
            "version": metadata["Version"],
            "declared_license": metadata.get("License-Expression") or metadata.get("License"),
            "project_urls": metadata.get_all("Project-URL") or [],
        }
    (notices / "qt-package-metadata.json").write_text(
        json.dumps(package_metadata, indent=2) + "\n", encoding="utf-8"
    )

    files = [
        bundle / "ZAP Radio.exe",
        *[path for path in (bundle / "_internal").rglob("*") if path.is_file()],
        *[path for path in notices.rglob("*") if path.is_file()],
    ]
    with (bundle / "SHA256SUMS.txt").open("w", encoding="utf-8", newline="\n") as inventory:
        for path in sorted(files):
            with path.open("rb") as stream:
                sha256 = file_digest(stream, "sha256").hexdigest()
            print(f"{sha256}  {path.relative_to(bundle).as_posix()}", file=inventory)


if __name__ == "__main__":
    prepare(*(Path(argument).resolve(strict=True) for argument in sys.argv[1:]))
