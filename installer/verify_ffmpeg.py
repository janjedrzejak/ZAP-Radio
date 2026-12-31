"""Verify the frozen Windows payload before signing and report its DLL imports."""

import json
import os
import sys
from hashlib import file_digest
from pathlib import Path

import pefile

PIN = Path(__file__).resolve().parents[1] / "packaging" / "ffmpeg-lock.json"
TOOLS = Path("_internal/zap_radio/tools/ffmpeg")


def verify(bundle: Path) -> None:
    pin = json.loads(PIN.read_text(encoding="utf-8"))
    directory = bundle / TOOLS
    expected = {Path(name).name: digest for name, digest in pin["files"].items()}
    actual = {file.name for file in directory.iterdir()}
    if expected.keys() != actual:
        raise ValueError(f"FFmpeg payload differs from the pin: {expected.keys() ^ actual}")
    imports = {}
    system = Path(os.environ["SYSTEMROOT"]) / "System32"
    for name, digest in expected.items():
        path = directory / name
        with path.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"Frozen FFmpeg bytes differ from upstream: {name}")
        if path.suffix not in {".exe", ".dll"}:
            continue
        with pefile.PE(str(path), fast_load=True) as image:
            if image.FILE_HEADER.Machine != 0x8664 or image.OPTIONAL_HEADER.Magic != 0x20B:
                raise ValueError(f"Expected Windows x64 PE: {name}")
            image.parse_data_directories(
                directories=[
                    pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
                    pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"],
                ]
            )
            required = {
                entry.dll.decode("ascii").lower()
                for kind in ("DIRECTORY_ENTRY_IMPORT", "DIRECTORY_ENTRY_DELAY_IMPORT")
                for entry in getattr(image, kind, ())
            }
        imports[name] = sorted(required)
        for dependency in required - actual:
            if (
                not dependency.startswith(("api-ms-win-", "ext-ms-win-"))
                and not (system / dependency).is_file()
            ):
                raise ValueError(f"{name} requires missing DLL {dependency}")
    report = {"provenance": pin, "pe_imports": imports}
    notices = bundle / "licenses"
    notices.mkdir(exist_ok=True)
    (notices / "ffmpeg-inventory.json").write_text(json.dumps(report, indent=2) + "\n", "utf-8")


if __name__ == "__main__":
    verify(Path(sys.argv[1]).resolve(strict=True))
