from pathlib import Path
import runpy

root = Path(SPECPATH).parent
source = root / "src" / "zap_radio"
data = [(str(source / "ui" / "qml"), "zap_radio/ui/qml")]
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
    analysis.binaries,
    analysis.datas,
    name="ZAP Radio",
    upx=False,
)
