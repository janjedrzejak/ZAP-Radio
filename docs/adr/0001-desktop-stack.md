# ADR 0001 · Desktop stack and packaging

**Status** Accepted for M0, distribution validation due before M5.

Python 3.12, PySide6 and Qt Quick provide the desktop shell. Qt Multimedia is
the planned Windows playback adapter. SQLite and the scheduling rules live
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
