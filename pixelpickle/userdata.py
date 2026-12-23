"""The user's own brushes, shapes and picture frames, and the folders where they are stored
(File > Preferences > File locations). Default in ~/.local/share/PixelPickle/<kind>.

- brush: grayscale PNG; black (and opaque) is where the brush applies paint
- shape: JSON with outlines, normalized to 0..1 within the bounding box
- picture frame: PNG with a transparent center"""
import json
import os
import re
import sys

import numpy as np
from PySide6.QtCore import QSettings, QStandardPaths, Qt
from PySide6.QtGui import QImage, QPainterPath

from .paths import replacing

KINDS = {"brushes": "Penselen", "shapes": "Vormen", "frames": "Fotolijsten", "patterns": "Patronen"}


def default_folder(kind):
    if sys.platform == "win32":  # %LOCALAPPDATA%/PixelPickle/<kind>
        from .paths import data_home
        return os.path.join(data_home(), "PixelPickle", KINDS[kind])
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericDataLocation) or \
        os.path.expanduser("~/.local/share")
    return os.path.join(base, "PixelPickle", KINDS[kind])


def folder(kind, create=True):
    path = QSettings("PixelPickle", "PixelPickle").value(f"loc_{kind}", "") or default_folder(kind)
    if create:
        os.makedirs(path, exist_ok=True)
    return path


def set_folder(kind, path):
    QSettings("PixelPickle", "PixelPickle").setValue(f"loc_{kind}", path or "")


def safe_name(name):
    name = re.sub(r'[\\/:*?"<>|]+', "_", name.strip())
    return name or "naamloos"


EXT = {"brushes": ".png", "shapes": ".json", "frames": ".png"}


def path_for(kind, name):
    """The file in which a custom brush, shape or frame with this name is kept."""
    return os.path.join(folder(kind), safe_name(name) + EXT[kind])


def _save_image(img: QImage, path):
    with replacing(path) as tmp:
        if not img.save(tmp, "PNG"):
            raise OSError(path)
    return path


def _list(kind, ext):
    d = folder(kind, create=False)
    if not os.path.isdir(d):
        return []
    return sorted((os.path.splitext(f)[0], os.path.join(d, f)) for f in os.listdir(d) if f.lower().endswith(ext))


# ---------------------------------------------------------------- brushes
def brush_names():
    return [n for n, _ in _list("brushes", ".png")]


def save_brush(name, weight: np.ndarray):
    """weight: 0..1 (1 = full paint). Stored as a grayscale PNG (black = paint)."""
    g = np.clip(255 - weight * 255, 0, 255).astype(np.uint8)
    g = np.ascontiguousarray(g)
    img = QImage(g.data, g.shape[1], g.shape[0], g.strides[0], QImage.Format.Format_Grayscale8).copy()
    return _save_image(img, path_for("brushes", name))


def brush_weight_from_image(img: QImage) -> np.ndarray:
    """Brush tip from an image: the darker and more opaque, the more paint (0..1), cropped."""
    from . import imageops as ops
    a = ops.qimage_to_rgba(img.convertToFormat(ops.FMT)).astype(np.float32)
    lum = a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114
    w = (1 - lum / 255) * (a[..., 3] / 255)
    if not (a[..., 3] < 255).any() and w.max() < 0.05:  # entirely light and opaque: invert brightness
        w = lum / 255
    ys, xs = np.nonzero(w > 0.01)
    if len(xs):
        w = w[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return w


def load_brush(name) -> np.ndarray | None:
    path = dict(_list("brushes", ".png")).get(name)
    if not path:
        return None
    img = QImage(path).convertToFormat(QImage.Format.Format_Grayscale8)
    if img.isNull():
        return None
    w, h = img.width(), img.height()
    arr = np.frombuffer(img.constBits(), np.uint8, count=img.bytesPerLine() * h).reshape(h, img.bytesPerLine())[:, :w]
    return 1 - arr.astype(np.float32) / 255


# ---------------------------------------------------------------- shapes
def shape_names():
    return [n for n, _ in _list("shapes", ".json")]


def save_shape(name, objs):
    """Store vector objects as a custom shape (outlines normalized to the bounding box)."""
    from . import vectorlayer as V
    path_all = QPainterPath()
    for o in objs:
        path_all.addPath(V.qpath(o))
    r = path_all.boundingRect()
    w, h = max(r.width(), 1e-6), max(r.height(), 1e-6)

    def norm(q):
        return None if q is None else [(q[0] - r.x()) / w, (q[1] - r.y()) / h]
    contours = []
    for o in objs:
        for nodes, closed in V.contours(o):
            contours.append({"nodes": [[norm(n[0]), norm(n[1]), norm(n[2])] for n in nodes], "closed": closed})
    path = path_for("shapes", name)
    with replacing(path) as tmp:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"contours": contours, "aspect": w / h}, f)
    return path


def shape_path(name, x, y, w, h) -> QPainterPath | None:
    """The custom shape in the frame (x, y, w, h)."""
    from . import vectorlayer as V
    p = dict(_list("shapes", ".json")).get(name)
    if not p:
        return None
    path = QPainterPath()
    path.setFillRule(Qt.FillRule.OddEvenFill)
    try:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        for c in data.get("contours", []):
            nodes = [[None if q is None else [x + q[0] * w, y + q[1] * h] for q in n] for n in c["nodes"]]
            V._add_contour(path, nodes, c.get("closed", False))
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError):  # damaged file
        return None
    return path


# ---------------------------------------------------------------- picture frames
def frame_names():
    return [n for n, _ in _list("frames", ".png")]


def save_frame(name, img: QImage):
    return _save_image(img, path_for("frames", name))


def load_frame(name) -> QImage | None:
    p = dict(_list("frames", ".png")).get(name)
    img = QImage(p) if p else QImage()
    return None if img.isNull() else img
