from pathlib import Path, PurePosixPath
import json
import os
import runpy
from hashlib import file_digest

from PyInstaller.depend.bindepend import get_imports


root = Path(SPECPATH).parent
runtime = runpy.run_path(str(root / "installer" / "windows_runtime.py"))
is_application_local_runtime = runtime["is_application_local_runtime"]


def keep_bundle_asset(entry):
    if is_application_local_runtime(entry[0]):
        return False
    destination = PurePosixPath(entry[0].replace("\\", "/"))
    parts = destination.parts
    if not parts or parts[0] != "PySide6":
        return True
    if parts[1] == "qml":
        module = parts[2:]
        if module[0] == "QtQml":
            return True
        if module[:3] == ("Qt", "labs", "folderlistmodel"):
            return True
        if module[0] == "QtQuick":
            return len(module) == 2 or module[1] in {
                "Controls", "Dialogs", "Effects", "Layouts", "NativeStyle", "Shapes",
                "Templates", "Window", "tooling",
            }
        return False
    if parts[1] == "plugins":
        # The app opens audio and configuration files. Exclude the unused PDFium plugin.
        if destination.name.lower() == "qpdf.dll":
            return False
        return parts[2] in {"iconengines", "imageformats", "multimedia", "platforms", "styles"}
    return True


def qt_runtime_binaries(entries):
    candidates = [entry for entry in entries if keep_bundle_asset(entry)]
    qt_dlls = {
        PurePosixPath(entry[0].replace("\\", "/")).name.lower(): entry
        for entry in candidates
        if PurePosixPath(entry[0].replace("\\", "/")).name.lower().startswith("qt6")
        and entry[0].lower().endswith(".dll")
    }
    retained = [entry for entry in candidates if entry not in qt_dlls.values()]
    pending = [
        entry for entry in retained if entry[0].replace("\\", "/").startswith("PySide6/")
        and entry[0].lower().endswith((".dll", ".pyd"))
    ]
    while pending:
        entry = pending.pop()
        for name, _ in get_imports(entry[1]):
            library = qt_dlls.pop(name.lower(), None)
            if library is not None:
                retained.append(library)
                pending.append(library)
    return retained

source = root / "src" / "zap_radio"
data = [(str(source / "ui" / "qml"), "zap_radio/ui/qml")]
logo = source / "resources" / "branding" / "zst-logo.png"
if os.environ.get("ZAP_RADIO_INCLUDE_ZST_BRANDING") == "1":
    if not logo.is_file():
        raise FileNotFoundError("The authorized school build requires the ZST logo asset")
    data.append((str(logo), "zap_radio/resources/branding"))
tools = runpy.run_path(str(source / "audio" / "tools.py"))
ffmpeg = tools["tool_directory"]()
if os.name == "nt":
    pin = json.loads((root / "packaging" / "ffmpeg-lock.json").read_text(encoding="utf-8"))
    if tools["WINDOWS_BUILD"] != pin["build"]:
        raise ValueError("The normalization cache build ID must match the pinned FFmpeg build")
    for relative, expected in pin["files"].items():
        component = ffmpeg.parent / relative
        with component.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"Unverified FFmpeg component: {relative}")
        # Data entries are copied as files without PyInstaller binary processing.
        data.append((str(component), "zap_radio/tools/ffmpeg"))

analysis = Analysis(
    [str(source / "__main__.py")],
    pathex=[str(source.parent)],
    datas=data,
)
archive = PYZ(analysis.pure)
executable = EXE(
    archive,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="ZAP Radio",
    console=False,
    upx=False,
)
collection = COLLECT(
    executable,
    qt_runtime_binaries(analysis.binaries),
    [entry for entry in analysis.datas if keep_bundle_asset(entry)],
    name="ZAP Radio",
    upx=False,
)
