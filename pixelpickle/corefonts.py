"""Microsoft core fonts (Arial, Times New Roman, Courier New, Verdana, Georgia, Trebuchet MS, Comic Sans MS,
Impact, Webdings, Andale Mono): download and install into the user's own font folder.

They may not be shipped with PixelPickle, but users may fetch the original installation files from the source
themselves (as ttf-mscorefonts-installer does on Debian). Extraction uses cabextract or 7z;
afterwards the fonts are made available in PixelPickle immediately (no restart)."""
import glob
import hashlib
import os
import shutil
import subprocess
import tempfile
import threading
import urllib.request

# The files have not changed since 2002; anything else is refused before it is unpacked.
SHA256 = {
    "andale32": "0524fe42951adc3a7eb870e32f0920313c71f170c859b5f770d82b4ee111e970",
    "arial32": "85297a4d146e9c87ac6f74822734bdee5f4b2a722d7eaa584b7f2cbf76f478f6",
    "arialb32": "a425f0ffb6a1a5ede5b979ed6177f4f4f4fdef6ae7c302a7b7720ef332fec0a8",
    "comic32": "9c6df3feefde26d4e41d4a4fe5db2a89f9123a772594d7f59afd062625cd204e",
    "courie32": "bb511d861655dde879ae552eb86b134d6fae67cb58502e6ff73ec5d9151f3384",
    "georgi32": "2c2c7dcda6606ea5cf08918fb7cd3f3359e9e84338dc690013f20cd42e930301",
    "impact32": "6061ef3b7401d9642f5dfdb5f2b376aa14663f6275e60a51207ad4facf2fccfb",
    "times32": "db56595ec6ef5d3de5c24994f001f03b2a13e37cee27bc25c58f6f43e8f807ab",
    "trebuc32": "5a690d9bb8510be1b8b4fe49f1f2319651fe51bbe54775ddddd8ef0bd07fdac9",
    "verdan32": "c1cb61255e363166794e47664e2f21af8e3a26cb6346eb8d2ae2fa85dd5aad96",
    "webdin32": "64595b5abc1080fba8610c5c34fab5863408e806aafe84653ca8575bed17d75a",
}
FILES = list(SHA256)
MAX_SIZE = 2_000_000  # bytes; the largest file is 660 kB
URL = "https://downloads.sourceforge.net/corefonts/{}.exe"
FAMILIES = ["Arial", "Times New Roman", "Courier New", "Verdana", "Georgia", "Trebuchet MS", "Comic Sans MS",
            "Impact", "Webdings", "Andale Mono"]


def target_dir():
    from .paths import data_home
    return os.path.join(data_home(), "fonts", "msttcorefonts")


def installed():
    """Are the core fonts already available (anywhere on the system)?"""
    from PySide6.QtGui import QFontDatabase
    fams = set(QFontDatabase.families())
    return all(f in fams for f in ("Arial", "Times New Roman", "Courier New", "Verdana"))


def extractor():
    """Program to extract the installation files, or None."""
    for name in ("cabextract", "7z", "7za", "bsdtar"):
        if shutil.which(name):
            return name
    return None


def _extract(tool, exe, dest):
    if tool == "cabextract":
        cmd = ["cabextract", "-q", "-L", "-F", "*.ttf", "-d", dest, exe]
    elif tool in ("7z", "7za"):
        cmd = [tool, "e", "-y", f"-o{dest}", exe, "*.ttf", "*.TTF"]
    else:
        cmd = ["bsdtar", "-xf", exe, "-C", dest, "*.ttf"]
    subprocess.run(cmd, check=False, capture_output=True, timeout=120)


class Installer:
    """Download and install in the background. Follow progress with done, step, total, error and result."""

    def __init__(self):
        self.step, self.total = 0, len(FILES) + 1
        self.done, self.error, self.result = False, None, []
        self.cancel = False

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        tool = extractor()
        if tool is None:
            self.error = "noextractor"
            self.done = True
            return
        work = tempfile.mkdtemp(prefix="pixelpickle-fonts-")
        unpacked = os.path.join(work, "ttf")
        dest = target_dir()
        try:
            os.makedirs(unpacked)
            for name in FILES:
                if self.cancel:
                    self.error = "cancel"
                    return
                exe = os.path.join(work, name + ".exe")
                req = urllib.request.Request(URL.format(name), headers={"User-Agent": "PixelPickle"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    data = r.read(MAX_SIZE + 1)
                if hashlib.sha256(data).hexdigest() != SHA256[name]:
                    self.error = "checksum"
                    return
                with open(exe, "wb") as f:
                    f.write(data)
                _extract(tool, exe, unpacked)
                self.step += 1
            os.makedirs(dest, exist_ok=True)  # only now: a failed download leaves nothing behind
            for f in glob.glob(os.path.join(unpacked, "*.[Tt][Tt][Ff]")):  # lowercase, as is usual
                shutil.move(f, os.path.join(dest, os.path.basename(f)[:-4] + ".ttf"))
            if shutil.which("fc-cache"):
                subprocess.run(["fc-cache", "-f", dest], check=False, capture_output=True, timeout=120)
            self.result = sorted(glob.glob(os.path.join(dest, "*.ttf")))
            if not self.result:
                self.error = "empty"
            self.step = self.total
        except (OSError, subprocess.SubprocessError) as e:  # no internet, write error, extraction takes too long...
            self.error = str(e)
        finally:
            shutil.rmtree(work, ignore_errors=True)
            self.done = True


def register(paths):
    """Make new fonts available in PixelPickle immediately (no restart)."""
    from PySide6.QtGui import QFontDatabase
    n = 0
    for p in paths:
        if QFontDatabase.addApplicationFont(p) >= 0:
            n += 1
    return n
