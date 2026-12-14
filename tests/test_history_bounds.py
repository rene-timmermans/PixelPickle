"""Compact undo history and compositing limited to layer content:
QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_history_bounds.py"""
import os
import sys
import tempfile
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np  # noqa: E402
from PySide6.QtCore import QRect  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)
from pixelpickle import document as D, history, imageops as ops  # noqa: E402
from pixelpickle.document import BLEND_MODES, Document, Layer, new_image  # noqa: E402
from pixelpickle.effects import REGISTRY, load_all, defaults  # noqa: E402

load_all()
rng = np.random.default_rng(7)
W, H = 700, 520


def blob(x, y, w, h, alpha=True):
    img = new_image(W, H)
    a = rng.integers(0, 256, (h, w, 4)).astype(np.uint8)
    if not alpha:
        a[..., 3] = 255
    p = QPainter(img)
    p.drawImage(x, y, ops.rgba_to_qimage(a))
    p.end()
    return img


def raw(img):
    return ops.qimage_to_rgba(img)


def reference(d, rect=None):
    """The same composite without content bounds (every layer over the whole area)."""
    orig = ops.content_rect
    ops.content_rect = lambda *a, **k: None
    try:
        return d.composite(rect)
    finally:
        ops.content_rect = orig


def same(d, rect=None, what=""):
    a, b = raw(d.composite(rect)), raw(reference(d, rect))
    assert a.shape == b.shape and np.array_equal(a, b), (what, int(np.abs(a.astype(int) - b).max()))


# ---- every blend mode, partly outside the canvas, with opacity
for m in range(len(BLEND_MODES)):
    d = Document(W, H)
    d.layers[0].image = blob(0, 0, W, H, alpha=False)
    l = Layer("x", blob(600, 400, 200, 200))
    l.mode, l.opacity = m, 0.7
    d.add_layer(l)
    same(d, None, BLEND_MODES[m][0])
    same(d, QRect(580, 380, 64, 64), BLEND_MODES[m][0] + " dab")

# ---- groups (with blend mode and ranges), masks, adjustment layers, blend ranges, hidden layers
d = Document(W, H)
d.layers[0].image = blob(0, 0, W, H, alpha=False)
a = Layer("a", blob(50, 60, 120, 90)); d.add_layer(a)
b = Layer("b", blob(300, 200, 150, 160)); d.add_layer(b)
d.active = d.layers.index(b); d.new_group()
g = b.group
g.mode, g.opacity = 3, 0.8  # hue
g.blend_ranges = {"Grijs": ((0, 0, 255, 255), (20, 60, 200, 240))}
mask = blob(320, 220, 60, 50)
p = QPainter(mask); p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOver)
p.fillRect(0, 0, W, H, QColor(255, 255, 255)); p.end()
mk = Layer("mask", mask); mk.kind = "mask"; mk.group = g
d.layers.insert(d.layers.index(b) + 1, mk); d.normalize()
same(d, None, "group + mask")
c = Layer("c", blob(400, 10, 100, 100)); c.blend_ranges = {"Rood": ((30, 80, 255, 255), (0, 0, 255, 255))}
d.add_layer(c)
cid = 0x82dc if 0x82dc in REGISTRY else next(iter(REGISTRY))
adj = Layer("adj", blob(100, 300, 200, 150)); adj.adjust = (cid, defaults(REGISTRY[cid]))
d.add_layer(adj)
hidden = Layer("h", blob(0, 0, 300, 300)); hidden.visible = False; d.add_layer(hidden)
empty = Layer("e", new_image(W, H)); d.add_layer(empty)
same(d, None, "everything")
same(d, QRect(290, 190, 200, 200), "everything, part")
assert ops.content_rect(empty.image) == QRect()
assert ops.content_rect(a.image) == QRect(50, 60, 120, 90)

# ---- history: exact pixels back after undo/redo/jumps, and much less memory
d = Document(1000, 800)
for i in range(3):
    d.add_layer(Layer(f"L{i}", new_image(1000, 800)))
states = []


def state(doc):
    return ([l.name for l in doc.layers], [raw(l.image).tobytes() for l in doc.layers],
            None if doc.sel is None else raw(doc.sel).tobytes())


for i in range(12):
    states.append(state(d))
    d.push_undo(f"stap {i}")
    l = d.layers[1 + i % 3]
    p = QPainter(l.image); p.fillRect(30 * i, 20 * i, 40, 30, QColor(10 * i, 200, 30, 255)); p.end()
    if i == 5:
        m = QImage(1000, 800, QImage.Format.Format_Alpha8); m.fill(QColor(0, 0, 0, 0))
        p = QPainter(m); p.fillRect(10, 10, 100, 100, QColor(0, 0, 0, 255)); p.end()
        d.sel = m
    if i == 7:
        p = QPainter(d.sel); p.fillRect(200, 200, 20, 20, QColor(0, 0, 0, 255)); p.end()
    if i == 8:
        d.layers.append(Layer("extra", blob(0, 0, 50, 50)))
states.append(state(d))
held = history.nbytes(d.undo_stack)
assert held < 200_000, held  # 12 small strokes, not 12 layers of 3.2 MB
assert any(isinstance(l.image, history.Patch) for _, s in d.undo_stack[:-1] for l in s["layers"])
for k in range(12, -1, -1):
    assert state(d) == states[k], k
    if k:
        d.undo()
for k in range(0, 13):
    assert state(d) == states[k], k
    if k < 12:
        d.redo()
base = len(d.undo_stack) - 12  # the steps that added the layers come first
for k in (3, 10, 0, 12, 7):
    d.jump_history(base + k); assert state(d) == states[k], k
d.jump_history(base + 12)
d.merge_history(base + 4, "samen")
assert len(d.undo_stack) == base + 5 and d.undo_stack[-1][0] == "samen"
d.undo(); assert state(d) == states[4]
d.undo(); assert state(d) == states[3]

# budget: the oldest steps go once the history holds too much
d = Document(400, 300)
d.add_layer(Layer("x", new_image(400, 300)))
for i in range(20):
    d.push_undo("x")
    d.layers[1].image = blob(0, 0, 400, 300)  # whole layer changes every time: 480 kB a step
history.trim(d.undo_stack, D.UNDO_LIMIT, budget=2_000_000)
assert history.nbytes(d.undo_stack) <= 2_000_000 and len(d.undo_stack) < 20
print("history and content bounds ok")
