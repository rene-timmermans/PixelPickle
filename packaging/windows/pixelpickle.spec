# PyInstaller spec for the Windows program: one folder with PixelPickle.exe (no console window).
# Built by tools/build_windows.ps1, which also creates build/pixelpickle.ico first.
import os

from PyInstaller.utils.hooks import collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, "..", ".."))  # noqa: F821 (SPECPATH comes from PyInstaller)

a = Analysis(  # noqa: F821
    [os.path.join(SPECPATH, "launch.py")],  # noqa: F821
    pathex=[ROOT],
    datas=[(os.path.join(ROOT, "pixelpickle", "data"), os.path.join("pixelpickle", "data"))],
    # effects are loaded by name at runtime, so PyInstaller cannot see them on its own
    hiddenimports=collect_submodules("pixelpickle"),
    excludes=["tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="PixelPickle",
    console=False,
    icon=os.path.join(ROOT, "build", "pixelpickle.ico"),
    version=os.path.join(ROOT, "build", "version_info.txt"),
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="PixelPickle", upx=False)  # noqa: F821
