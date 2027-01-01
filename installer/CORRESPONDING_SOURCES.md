# Source references for the Windows validation build

The installed `SHA256SUMS.txt`, FFmpeg inventory and build flags identify
the files conveyed with this installer. These references identify upstream
sources and build inputs for the corresponding-source review. Complete
that review for the exact shipped payload before public binary distribution.

| Component | Source and build inputs |
| --- | --- |
| ZAP Radio | Versioned original application code, installer configuration, FFmpeg lock and Python lock are maintained in the [project repository](https://github.com/janjedrzejak/ZAP-Radio). The original project materials use the included MIT license and project notice. |
| Qt 6.10.3 and Qt for Python 6.10.3 | Use the [versioned Qt submodule source archives](https://download.qt.io/official_releases/qt/6.10/6.10.3/submodules/) and the [PySide6 and Shiboken6 tag](https://github.com/pyside/pyside-setup/tree/v6.10.3). Match the module, plugin, QML, platform build and third-party notices to the exact Windows wheels and installed inventory. |
| FFmpeg tools | Match `ffmpeg-inventory.json` against the [FFmpeg source revision](https://github.com/FFmpeg/FFmpeg/tree/c9f829d6537c35a5754b54464cc884e3ad4b69ac) and [upstream recipes and patches](https://github.com/FFmpeg-Builds/FFmpeg-Builds/tree/f9657781b2b015692f7de1cbb54cb5a8301eb323). The Windows shared build has external libraries compiled into its DLLs. Include their exact source revisions, patches, licenses and notices as applicable. |
| Qt Multimedia FFmpeg | Use the separate [FFmpeg 7.1.3 source](https://github.com/FFmpeg/FFmpeg/tree/n7.1.3), [zlib 1.3.1 source](https://github.com/madler/zlib/tree/v1.3.1), [Windows MSVC recipe](https://github.com/qt/qt5/blob/v6.10.3/coin/provisioning/common/windows/install-ffmpeg.ps1) and [Qt configure options](https://github.com/qt/qt5/blob/v6.10.3/coin/provisioning/common/shared/ffmpeg_config_options.txt). Cross-check the configuration with `qt-ffmpeg-build.txt` from the exact installer. |
| Python, PyInstaller, Inno Setup and tzdata | Use the pinned versions and license notices listed in `NOTICE.md` in the installed license directory. |

The default installer carries replaceable Qt and FFmpeg libraries. Keep the
license texts, copyright notices and practical instructions for using
compatible replacement libraries. Give recipients reliable access to the
complete corresponding source under the terms of the applicable licenses.

The Microsoft Visual C++ runtime is installed separately using the official
Microsoft package. The UCRT is supplied by the supported Windows operating
system. Verify the complete corresponding source and notices for all included
libraries before public download. Keep the installer checksum and source links
with the approved distribution.
