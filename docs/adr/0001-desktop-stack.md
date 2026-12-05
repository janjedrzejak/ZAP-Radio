# ADR 0001 · Desktop stack and packaging

**Status** Accepted for M0 and extended in M2-01. Distribution validation is due before M5.

Python 3.12, PySide6 and Qt Quick provide the desktop shell. Qt Multimedia
provides Windows output enumeration and selection. SQLite and scheduling rules live
outside Qt. The Windows preview uses Python 3.12.13, PySide6 6.10.3,
PyInstaller 6.19.0, pytest 8.4.2, pytest-qt 4.5.0 and Ruff 0.13.3. The uv lock
pins transitives; Python project metadata represents 0.1.0-dev as 0.1.0.dev0.

A one-folder bundle keeps individual Qt libraries inspectable and replaceable.
It also exposes plugin dependency errors before wrapping the distribution with
Inno Setup. Deployment uses the installer only after validating replaceability,
corresponding source and notices, QML imports, Qt Multimedia and external binaries
on a clean Windows host. Qt's Windows compatibility and the supported Python
range must be checked when updating dependencies.

- [Qt 6.10 supported platforms](https://doc.qt.io/qt-6.10/supported-platforms.html)
- [PySide6 6.10.3](https://pypi.org/project/PySide6/6.10.3/)
- [PyInstaller 6.19.0](https://pypi.org/project/pyinstaller/6.19.0/)

## Explicit Windows audio output

Monitor the output inventory with `QMediaDevices.audioOutputsChanged` and
match the selected endpoint by the opaque `QAudioDevice.id()`. Driver labels
are display data. A change to the Windows default leaves the existing binding
intact while the selected endpoint remains available. A device reinstalled
with a new ID must be chosen explicitly.

The adapter passes a concrete, non-null device to `QAudioOutput`. It attaches
the output to one `QMediaPlayer` after muting it and setting gain to zero.
An output loss or unexpected route change mutes, stops, detaches and clears
the source immediately in the Qt notification handler. A returning selected
endpoint can be bound again with an empty source and a muted output. The
preview has no playback authorization path into this player. The next audio
issue adds gain, deadline and generation controls.

The Windows packaging smoke checks Qt Multimedia initialization as well as
application startup. The full Qt Multimedia distribution review remains a
packaging gate.

[Qt device notifications](https://doc.qt.io/qtforpython-6/PySide6/QtMultimedia/QMediaDevices.html) ·
[Qt device identifier](https://doc.qt.io/qtforpython-6/PySide6/QtMultimedia/QAudioDevice.html) ·
[Qt player output attachment](https://doc.qt.io/qtforpython-6/PySide6/QtMultimedia/QMediaPlayer.html)
