"""Per-user folders and the process check (Linux and Windows):
QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_paths.py"""
import os
import subprocess
import sys
import tempfile
import time
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
os.environ["XDG_CACHE_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)
from pixelpickle import autosave, corefonts, paths, userdata  # noqa: E402
from pixelpickle.paths import native, same_file  # noqa: E402

# 1 an explicitly set XDG folder wins on every platform (the tests rely on it)
assert paths.data_home() == os.environ["XDG_DATA_HOME"]
assert paths.cache_home() == os.environ["XDG_CACHE_HOME"]
assert autosave.base_dir().startswith(os.environ["XDG_DATA_HOME"])
assert corefonts.target_dir().startswith(os.environ["XDG_DATA_HOME"])
assert paths.cache_dir().startswith(os.environ["XDG_CACHE_HOME"])
if paths.WINDOWS:
    assert userdata.default_folder("brushes").startswith(os.environ["XDG_DATA_HOME"])
saved = {k: os.environ.pop(k) for k in ("XDG_DATA_HOME", "XDG_CACHE_HOME")}
if paths.WINDOWS:
    assert paths.data_home() == os.environ["LOCALAPPDATA"]
    assert paths.cache_dir() == os.path.join(os.environ["LOCALAPPDATA"], "PixelPickle", "cache")
else:
    assert paths.data_home() == os.path.expanduser("~/.local/share")
    assert paths.cache_dir() == os.path.expanduser("~/.cache/PixelPickle")
os.environ.update(saved)
assert os.path.isdir(paths.pictures_dir())
assert not paths.frozen()
here = os.path.abspath(__file__)
assert same_file(here, os.path.join(os.path.dirname(here), ".", os.path.basename(here)))
if paths.WINDOWS:
    assert native(here.replace("\\", "/")) == here and same_file(here.upper(), here)
else:
    assert native("a/../b.png") == "a/../b.png", "Linux paths stay exactly as given"
print("1 folders: XDG override, platform defaults, the Pictures folder and path comparison")

# 2 pid_alive only looks: a running process stays running (os.kill(pid, 0) would end it on Windows)
assert paths.pid_alive(os.getpid())
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
try:
    for _ in range(3):
        assert paths.pid_alive(child.pid)
    time.sleep(0.5)
    assert child.poll() is None, "pid_alive ended the process"
finally:
    child.kill()
    child.wait()
deadline = time.time() + 5
while paths.pid_alive(child.pid) and time.time() < deadline:
    time.sleep(0.1)
assert not paths.pid_alive(child.pid)
assert not paths.pid_alive(0) and not paths.pid_alive(-1)
print("2 pid_alive: running, still running after the check, ended")

# 3 recovery copies of a running PixelPickle are not treated as left behind
d = os.path.join(autosave.base_dir(), str(os.getpid()))
os.makedirs(d, exist_ok=True)
assert all(folder != d for folder, _ in autosave.leftovers())
print("3 autosave: own folder is skipped")
# 4 generic font names become a real outline font on Windows; elsewhere they stay as they are
from pixelpickle import textlayer  # noqa: E402
real = sys.platform
try:
    sys.platform = "win32"
    assert textlayer.qfont("Sans Serif").family() == "Arial"
    assert textlayer.qfont("monospace").family() == "Courier New"
    assert textlayer.qfont("Georgia").family() == "Georgia"
    sys.platform = "linux"
    assert textlayer.qfont("Sans Serif").family() == "Sans Serif"
finally:
    sys.platform = real
print("4 fonts: generic names mapped on Windows only")
print("OK")
