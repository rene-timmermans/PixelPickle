"""Per-user folders and process checks that differ between Linux and Windows.

Linux follows the XDG base directories (~/.local/share, ~/.cache); Windows keeps both data and cache under
%LOCALAPPDATA%, which is not roamed and is the usual place for recovery copies and logs. An XDG variable that
is set explicitly is honored on Windows too (the tests use that to work in a throwaway folder)."""
import os
import sys

WINDOWS = sys.platform == "win32"


def _local_appdata():
    return os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")


def data_home():
    """Base folder for the user's application data (PixelPickle adds its own subfolder)."""
    if os.environ.get("XDG_DATA_HOME"):
        return os.environ["XDG_DATA_HOME"]
    return _local_appdata() if WINDOWS else os.path.expanduser("~/.local/share")


def cache_home():
    """Base folder for caches and logs (PixelPickle adds its own subfolder)."""
    if os.environ.get("XDG_CACHE_HOME"):
        return os.environ["XDG_CACHE_HOME"]
    return _local_appdata() if WINDOWS else os.path.expanduser("~/.cache")


def cache_dir():
    """Folder for the crash log. On Windows the cache shares %LOCALAPPDATA%\\PixelPickle with the data,
    so it gets its own subfolder there."""
    if WINDOWS:
        return os.path.join(cache_home(), "PixelPickle", "cache")
    return os.path.join(cache_home(), "PixelPickle")


def pictures_dir():
    """The user's Pictures folder (localized, e.g. ~/Afbeeldingen), or the home folder."""
    from PySide6.QtCore import QStandardPaths
    path = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)
    return path if path and os.path.isdir(path) else os.path.expanduser("~")


def native(path):
    """A path as Windows shows it (backslashes, absolute): Qt file dialogs and dropped files give forward
    slashes there. On Linux the path stays exactly as it was given."""
    return os.path.abspath(path) if WINDOWS and path else path


def same_file(a, b):
    """Do two paths name the same file? On Windows case and slash direction do not matter."""
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def pid_alive(pid):
    """Is a process with this number still running? Never disturbs the process.
    (On Windows os.kill(pid, 0) would terminate it, so that is not used there.)"""
    if pid <= 0:
        return False
    if WINDOWS:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        k32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
        k32.CloseHandle.argtypes = (wintypes.HANDLE,)
        PROCESS_QUERY_LIMITED_INFORMATION, STILL_ACTIVE, ERROR_ACCESS_DENIED = 0x1000, 259, 5
        h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not h:
            return ctypes.get_last_error() == ERROR_ACCESS_DENIED  # exists, but belongs to someone else
        try:
            code = wintypes.DWORD()
            return bool(k32.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == STILL_ACTIVE
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def psp_prefixes():
    """Roots under which a user's own Paint Shop Pro installation can live: Wine/Bottles prefixes on Linux,
    the system drive on Windows. Below each root: Program Files*/... and users/<name>/Documents/..."""
    import glob
    if WINDOWS:
        return [os.environ.get("SystemDrive", "C:") + "\\"]
    home = os.path.expanduser("~")
    return (glob.glob(f"{home}/.var/app/com.usebottles.bottles/data/bottles/bottles/*/drive_c")
            + glob.glob(f"{home}/.local/share/bottles/bottles/*/drive_c") + [f"{home}/.wine/drive_c"])


def frozen():
    """Running as the packaged Windows program (PyInstaller) instead of from Python?"""
    return bool(getattr(sys, "frozen", False))
