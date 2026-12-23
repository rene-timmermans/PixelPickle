"""Autosave: stores modified images at regular intervals in a recovery folder so they can be restored after
a crash or power failure. The user's own files are never overwritten. The recovery copy disappears on a
normal exit, when saving, or when closing an image.

Each running PixelPickle uses its own folder (process number), so two windows side by side do not see each
other's copies as 'left behind'."""
import contextlib
import json
import os
import shutil
import uuid

from PySide6.QtCore import QObject, QTimer

from .i18n import tr
from .paths import data_home, pid_alive as _alive, replacing


def base_dir():
    return os.path.join(data_home(), "PixelPickle", "autosave")


def leftovers():
    """Recovery copies of a PixelPickle that is no longer running: [(folder, [info, ...])]."""
    out = []
    root = base_dir()
    if not os.path.isdir(root):
        return out
    for name in sorted(os.listdir(root)):
        d = os.path.join(root, name)
        if not os.path.isdir(d) or (name.isdigit() and int(name) != os.getpid() and _alive(int(name))):
            continue
        if name == str(os.getpid()):
            continue
        items = []
        for f in sorted(os.listdir(d)):
            if not f.endswith(".ora") or f.startswith("."):
                continue
            base = os.path.join(d, f[:-4])
            try:
                with open(base + ".json", encoding="utf-8") as h:
                    info = json.load(h)
                info = {"path": info["path"], "title": str(info["title"])}
            except (OSError, ValueError, KeyError, TypeError):  # the details are lost, the image is not
                info = {"path": None, "title": tr("Herstelde afbeelding")}
            info["file"] = base + ".ora"
            items.append(info)
        if items:
            out.append((d, items))
        else:
            shutil.rmtree(d, ignore_errors=True)
    return out


def discard(file):
    """Remove one recovery copy, and its folder when that is empty."""
    for f in (file, file[:-4] + ".json"):
        with contextlib.suppress(OSError):
            os.remove(f)
    with contextlib.suppress(OSError):
        os.rmdir(os.path.dirname(file))


class AutoSaver(QObject):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.dir = os.path.join(base_dir(), str(os.getpid()))
        self.saved = {}  # id(doc) -> (doc key, document)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.apply_settings()

    def enabled(self):
        return str(self.main.settings.value("autosave/enabled", "false")).lower() == "true"

    def minutes(self):
        try:
            return max(1, min(999, int(self.main.settings.value("autosave/minutes", 5))))
        except (TypeError, ValueError):
            return 5

    def apply_settings(self):
        self.timer.stop()
        if self.enabled():
            self.timer.start(self.minutes() * 60 * 1000)

    def _docs(self):
        out = {}
        for sw in self.main.mdi.subWindowList():
            d = sw.canvas.doc
            out[id(d)] = d
        return out

    def tick(self):
        """Store modified images; remove copies of saved or closed images."""
        docs = self._docs()
        for d in docs.values():
            if d.modified or d.layers_at_risk:
                self.store(d)
        self.cleanup(docs)

    def store(self, d):
        """Make or refresh the recovery copy of this image; returns whether that worked."""
        from . import fileio
        if not hasattr(d, "_autosave_key"):
            d._autosave_key = uuid.uuid4().hex[:12]
        base = os.path.join(self.dir, d._autosave_key)
        try:
            os.makedirs(self.dir, exist_ok=True)
            with contextlib.ExitStack() as stack:  # include objects that a tool has picked up at the moment
                for tool in self.main.tools.values():
                    if hasattr(tool, "put_back"):
                        stack.enter_context(tool.put_back(d))
                fileio.save_ora(d, base + ".ora")
            with replacing(base + ".json") as tmp:
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump({"path": d.path, "title": d.title().rstrip(" *")}, f)
        except Exception:  # saving to the recovery folder must never interrupt the work
            return False
        self.saved[id(d)] = (d._autosave_key, d)
        return True

    def cleanup(self, docs=None):
        docs = self._docs() if docs is None else docs
        for key, (k, d) in list(self.saved.items()):
            if key not in docs or docs[key] is not d or not (d.modified or d.layers_at_risk):
                self._remove(k)
                del self.saved[key]

    def _remove(self, k):
        for ext in (".ora", ".json"):
            try:
                os.remove(os.path.join(self.dir, k + ext))
            except OSError:
                pass

    def shutdown(self):
        """Normal exit: remove all recovery copies of this session."""
        self.timer.stop()
        shutil.rmtree(self.dir, ignore_errors=True)
        self.saved.clear()
