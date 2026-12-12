# Windows package components

This package is a validation build. The adjacent `SHA256SUMS.txt` lists the
exact installed application payload. The installer places the DLLs and QML
plugins in replaceable files under `_internal`. Exit ZAP Radio before
replacing a library and use a build with compatible architecture and ABI.
Keep the original installer available to reverse the replacement.

The installed `_internal/zap_radio/LICENSE` contains the MIT grant for the
original ZAP Radio code and its documentation. The adjacent `NOTICE.md`
describes the separate status of the school's logo and other material.

| Component | License and provenance |
| --- | --- |
| Python 3.12.13 | PSF and bundled components. The Python notice accompanies this package. [CPython source](https://github.com/python/cpython/tree/v3.12.13) |
| SQLite | Public domain, via CPython's Windows SQLite library. [Copyright](https://www.sqlite.org/copyright.html) |
| PyInstaller 6.19.0 | GPL-2.0-or-later with the bootloader exception. [License and source](https://github.com/pyinstaller/pyinstaller/tree/v6.19.0) |
| PySide6 and Shiboken6 6.10.3 | Used under their LGPL-3.0 option. [Qt for Python licensing](https://doc.qt.io/qtforpython-6/licenses.html) · [Qt for Python source](https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.10.3) |
| Qt 6.10.3 DLLs, QML and plugins | Used under their applicable open-source terms. The package inventories the actual runtime files. [Matching Qt sources and per-module notices](https://download.qt.io/official_releases/qt/6.10/6.10.3/submodules/) · [Qt licensing](https://doc.qt.io/qt-6/licensing.html) |
| Qt Multimedia FFmpeg DLLs | The linked library reports FFmpeg 7.1.3, LGPL-2.1-or-later and a shared MSVC build with zlib 1.3.1. See `qt-ffmpeg-build.txt` for the actual flags. [FFmpeg source](https://github.com/FFmpeg/FFmpeg/tree/n7.1.3) · [zlib source](https://github.com/madler/zlib/tree/v1.3.1) |
| Local FFmpeg/FFprobe tools | Shared Windows build `n8.1.4-3-gdda796fddf-20261205`, LGPL-3.0. See the upstream license and `ffmpeg-tools-build.txt` for the actual flags. [Upstream package](https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/tag/autobuild-2026-12-05-12-43) · [Matching FFmpeg source](https://github.com/FFmpeg/FFmpeg/tree/dda796fddf41aaf3131fd154c56f367fed1d9cff) · [Build recipes and pinned inputs](https://github.com/FFmpeg-Builds/FFmpeg-Builds/tree/451e14d68f79cb7aa7916ff7f50961fc306ffb1f) |
| Microsoft Visual C++ runtime | Redistributable runtime files delivered with the Python and Qt distributions. [Microsoft redistribution terms](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files) |
| tzdata 2026.6 | The wheel's license and Apache 2.0 notice accompany the package. [Source distribution](https://pypi.org/project/tzdata/2026.6/) |
| Inno Setup 6.4.3 | The pinned compiler creates the installer. The accompanying Inno Setup notice covers the installer and uninstaller stub. [Release and source](https://github.com/jrsoftware/issrc/releases/tag/is-6_4_3) |

Development tools have their own licenses. uv and Ruff are offered under
MIT or Apache-2.0. Setuptools, pytest and pytest-qt use MIT. See the upstream
notices for the versions in [the locked environment](../uv.lock).
[uv](https://github.com/astral-sh/uv) · [Ruff](https://github.com/astral-sh/ruff) ·
[Setuptools](https://github.com/pypa/setuptools) · [pytest](https://github.com/pytest-dev/pytest) ·
[pytest-qt](https://github.com/pytest-dev/pytest-qt)

Build-specific Qt, PySide6 and FFmpeg dependency notices and corresponding
source for the shipped binary set need review before public redistribution.
This includes the FFmpeg tools' third-party libraries, the Qt Multimedia
FFmpeg build instructions and the Microsoft runtime redistribution rights.
