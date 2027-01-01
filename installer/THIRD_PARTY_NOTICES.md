# Windows package components

This package is a validation build. The adjacent `SHA256SUMS.txt` lists the
exact installed application payload. The installer places the DLLs and QML
plugins in replaceable files under `_internal`. Exit ZAP Radio before
replacing a library and use a build with compatible architecture and ABI.
Keep the original installer available to reverse the replacement.
The installed `ZAP-Radio-MIT.txt` and `ZAP-Radio-NOTICE.md` cover the original
project materials. See `CORRESPONDING_SOURCES.md` for component-specific
references and remaining distribution checks.

| Component | License and provenance |
| --- | --- |
| Python 3.12.13 | PSF and bundled components. The Python notice accompanies this package. [CPython source](https://github.com/python/cpython/tree/v3.12.13) |
| SQLite | Public domain, via CPython's Windows SQLite library. [Copyright](https://www.sqlite.org/copyright.html) |
| PyInstaller 6.19.0 | GPL-2.0-or-later with the bootloader exception. [License and source](https://github.com/pyinstaller/pyinstaller/tree/v6.19.0) |
| PySide6 and Shiboken6 6.10.3 | Used under their LGPL-3.0 option. [Qt for Python licensing](https://doc.qt.io/qtforpython-6/licenses.html) · [Qt for Python source](https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.10.3) |
| Qt 6.10.3 DLLs, QML and plugins | Used under their applicable open-source terms. The package inventories the actual runtime files. [Matching Qt sources and per-module notices](https://download.qt.io/official_releases/qt/6.10/6.10.3/submodules/) · [Qt licensing](https://doc.qt.io/qt-6/licensing.html) |
| Qt Multimedia FFmpeg DLLs | The linked library reports FFmpeg 7.1.3, LGPL-2.1-or-later and a shared MSVC build with zlib 1.3.1. See `qt-ffmpeg-build.txt` for the actual flags. [FFmpeg source](https://github.com/FFmpeg/FFmpeg/tree/n7.1.3) · [zlib source](https://github.com/madler/zlib/tree/v1.3.1) |
| Local FFmpeg/FFprobe tools | Shared Windows build `n8.1.4-54-gc9f829d653-20261231`, LGPL-3.0-or-later. See the upstream license, `ffmpeg-tools-build.txt` and `ffmpeg-inventory.json` for hashes, flags and imports. [Upstream package](https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/tag/autobuild-2026-12-31-12-43) · [Matching FFmpeg source](https://github.com/FFmpeg/FFmpeg/tree/c9f829d6537c35a5754b54464cc884e3ad4b69ac) · [Build recipes and inputs](https://github.com/FFmpeg-Builds/FFmpeg-Builds/tree/f9657781b2b015692f7de1cbb54cb5a8301eb323) |
| Microsoft Visual C++ runtime | System prerequisite installed separately from Microsoft. Setup requires x64 runtime version 14.44.35211.0 or later. [Microsoft download](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist) |
| tzdata 2026.6 | The wheel's license and Apache 2.0 notice accompany the package. [Source distribution](https://pypi.org/project/tzdata/2026.6/) |
| Inno Setup 6.4.3 | The pinned compiler creates the installer. The accompanying Inno Setup notice covers the installer and uninstaller stub. [Release and source](https://github.com/jrsoftware/issrc/releases/tag/is-6_4_3) |

Build-specific Qt, PySide6 and FFmpeg dependency notices and corresponding
source for the shipped binary set need review before public redistribution.
This includes the FFmpeg tools' third-party libraries and the Qt Multimedia
FFmpeg build instructions. The Windows build rejects app-local copies of the
Microsoft C++ runtime and Windows UCRT libraries.


The tools are separate child processes and the runtime DLLs are replaceable
files. The upstream Windows archive has no embedded Authenticode signature on
those files. A signed build may add a signature to the byte-verified upstream
input and records both hashes. Keep the upstream license text and copyright
notices, and permit debugging of compatible replacements as required by LGPL.
The FFmpeg build flags include statically linked auxiliary libraries.
The recipe links and configure flags are inputs to the remaining per-library
license and exact corresponding-source review for public redistribution.
