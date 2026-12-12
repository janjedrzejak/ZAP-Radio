from pathlib import Path, PurePosixPath
import runpy

from PyInstaller.depend.bindepend import get_imports


def keep_qt_assets(entry):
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
        return parts[2] in {"iconengines", "imageformats", "multimedia", "platforms", "styles"}
    return True


def qt_runtime_binaries(entries):
    candidates = [entry for entry in entries if keep_qt_assets(entry)]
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

root = Path(SPECPATH).parent
source = root / "src" / "zap_radio"
data = [
    (str(source / "ui" / "qml"), "zap_radio/ui/qml"),
    (str(root / "LICENSE"), "zap_radio"),
    (str(root / "NOTICE.md"), "zap_radio"),
]
logo = source / "resources" / "branding" / "zst-logo.png"
if logo.is_file():
    data.append((str(logo), "zap_radio/resources/branding"))
tools = runpy.run_path(str(source / "audio" / "tools.py"))
ffmpeg = tools["tool_directory"]()
if (ffmpeg / "ffmpeg.exe").is_file() and (ffmpeg / "ffprobe.exe").is_file():
    for binary in (*ffmpeg.glob("*.dll"), ffmpeg / "ffmpeg.exe", ffmpeg / "ffprobe.exe"):
        data.append((str(binary), "zap_radio/tools/ffmpeg"))
    for notice in ffmpeg.parent.iterdir():
        if notice.is_file() and notice.name.upper().startswith(("LICENSE", "COPYING", "README")):
            data.append((str(notice), "zap_radio/tools/ffmpeg"))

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
    [entry for entry in analysis.datas if keep_qt_assets(entry)],
    name="ZAP Radio",
    upx=False,
)
