"""Windows per-user startup registration and installer coordination."""

import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

STARTUP_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_VALUE = "ZAP Radio"
INSTALL_MUTEX = r"Local\ZAP-Radio-Installer"


class StartupRegistration:
    def __init__(self, executable: Path) -> None:
        self.command = f'"{executable}" --background'

    def state(self) -> str:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY) as key:
                value, kind = winreg.QueryValueEx(key, STARTUP_VALUE)
        except FileNotFoundError:
            return "off"
        if kind == winreg.REG_SZ and value.casefold() == self.command.casefold():
            return "on"
        return "another_installation"

    def set_enabled(self, enabled: bool) -> None:
        import winreg

        state = self.state()
        if state == "another_installation":
            raise OSError("Startup belongs to another installation")
        if enabled and state == "off":
            with winreg.CreateKeyEx(
                winreg.HKEY_CURRENT_USER, STARTUP_KEY, access=winreg.KEY_SET_VALUE
            ) as key:
                winreg.SetValueEx(key, STARTUP_VALUE, 0, winreg.REG_SZ, self.command)
        elif not enabled and state == "on":
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, STARTUP_KEY, access=winreg.KEY_SET_VALUE
            ) as key:
                winreg.DeleteValue(key, STARTUP_VALUE)


def startup_registration() -> StartupRegistration | None:
    if sys.platform == "win32" and getattr(sys, "frozen", False):
        return StartupRegistration(Path(sys.executable))
    return None


@contextmanager
def hold_installation_mutex() -> Iterator[None]:
    if sys.platform != "win32":
        yield
        return

    from ctypes import WinDLL, WinError, get_last_error, wintypes

    kernel = WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL
    handle = kernel.CreateMutexW(None, False, INSTALL_MUTEX)
    if not handle:
        raise WinError(get_last_error())
    try:
        yield
    finally:
        kernel.CloseHandle(handle)


def suppress_loader_dialogs() -> None:
    if sys.platform == "win32":
        from ctypes import WinDLL

        kernel = WinDLL("kernel32")
        # Child processes inherit SEM_FAILCRITICALERRORS and return loader errors.
        kernel.SetErrorMode(kernel.GetErrorMode() | 0x0001)
