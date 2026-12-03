from pathlib import Path

root = Path(SPECPATH).parent
source = root / "src" / "zap_radio"
data = [(str(source / "ui" / "qml"), "zap_radio/ui/qml")]
logo = source / "resources" / "branding" / "zst-logo.png"
if logo.is_file():
    data.append((str(logo), "zap_radio/resources/branding"))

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
