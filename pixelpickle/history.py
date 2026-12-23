"""Compact undo history.

Every entry of an undo or redo stack is a document snapshot. The top entry of a stack is always complete;
every entry below it only keeps the pixels that differ from the entry directly above it (a Patch). A brush
stroke then costs the size of the stroke instead of a whole layer. Popping the top entry turns the next one
back into a complete snapshot first, so the pixels are always restored exactly.
"""
import numpy as np
from PySide6.QtCore import QRect
from PySide6.QtGui import QImage

# Pixel data that the history may keep in its compressed entries; the oldest steps go first.
BUDGET = 1024 * 2 ** 20
# A change that covers more than this part of an image is kept as a whole image.
FULL_PART = 0.6


def _rows(img: QImage) -> np.ndarray:
    h, bpl = img.height(), img.bytesPerLine()
    return np.frombuffer(img.constBits(), np.uint8, count=h * bpl).reshape(h, bpl)


def diff_rect(a: QImage, b: QImage):
    """Bounding rect of the pixels in which a and b differ: None = not comparable, empty QRect = equal."""
    if a.size() != b.size() or a.format() != b.format() or a.depth() < 8 or a.depth() % 8:
        return None
    if a.cacheKey() == b.cacheKey():
        return QRect()
    w, bpp = a.width(), a.depth() // 8
    ra, rb = _rows(a)[:, : w * bpp], _rows(b)[:, : w * bpp]
    if bpp == 4:
        ra, rb = ra.view(np.uint32), rb.view(np.uint32)
    ne = ra != rb
    rows = np.flatnonzero(ne.any(axis=1))
    if not rows.size:
        return QRect()
    cols = np.flatnonzero(ne[rows[0]: rows[-1] + 1].any(axis=0))
    unit = 1 if bpp == 4 else bpp
    x0, x1 = cols[0] // unit, cols[-1] // unit
    return QRect(int(x0), int(rows[0]), int(x1 - x0 + 1), int(rows[-1] - rows[0] + 1))


class Patch:
    """An image that equals the image of base() except for rect, whose bytes are in data."""
    __slots__ = ("base", "rect", "data")

    def __init__(self, base, rect: QRect, data: np.ndarray):
        self.base, self.rect, self.data = base, rect, data

    @property
    def nbytes(self):
        return 0 if self.data is None else self.data.nbytes

    def image(self) -> QImage:
        base = self.base()
        if isinstance(base, Patch):
            base = base.image()
        if self.data is None:
            return QImage(base)  # same pixels: share them
        img = base.copy()
        bpp = img.depth() // 8
        h, bpl = img.height(), img.bytesPerLine()
        arr = np.frombuffer(img.bits(), np.uint8, count=h * bpl).reshape(h, bpl)
        r = self.rect
        arr[r.top(): r.bottom() + 1, r.left() * bpp: (r.right() + 1) * bpp] = self.data
        return img


def _shrink(img, base, get_base):
    """(what to keep instead of img, bytes it costs) given the corresponding image base of the entry above."""
    if not isinstance(img, QImage) or img.isNull():
        return img, 0
    if base is None or base.isNull():
        return img, img.sizeInBytes()
    r = diff_rect(img, base)
    if r is None:
        return img, img.sizeInBytes()
    if r.isEmpty():
        return QImage(base), 0  # share the pixels of the entry above
    bpp = img.depth() // 8
    if r.width() * r.height() * bpp > FULL_PART * img.width() * img.height() * bpp:
        return img, img.sizeInBytes()
    data = _rows(img)[r.top(): r.bottom() + 1, r.left() * bpp: (r.right() + 1) * bpp].copy()
    return Patch(get_base, r, data), data.nbytes


def _extra_bytes(snap: dict, upper: dict) -> int:
    """Pixels of alpha channels and Pick/Move sources that only this entry still holds. They are kept whole, but
    they do count for the budget."""
    def images(s):
        found = [img for _, img in s.get("channels", [])] + [l.source[0] for l in s["layers"] if l.source is not None]
        return {i.cacheKey(): i for i in found if isinstance(i, QImage)}
    above = images(upper).keys() | {l.image.cacheKey() for l in upper["layers"] if isinstance(l.image, QImage)}
    return sum(i.sizeInBytes() for key, i in images(snap).items() if key not in above)


def compress(snap: dict, upper: dict):
    """Keep in snap only what differs from upper, the complete snapshot that comes directly above it.
    Returns {cacheKey of a replaced image: function that gives the same pixels}."""
    by_uid = {}
    for u in upper["layers"]:
        by_uid.setdefault(u.uid, u)
    total, replaced = 0, {}
    for l in snap["layers"]:
        u = by_uid.get(l.uid)
        base = u.image if u is not None else None
        old = l.image
        l.image, n = _shrink(old, base, (lambda u=u: u.image))
        total += n
        if l.image is not old and isinstance(old, QImage):
            replaced[old.cacheKey()] = lambda l=l: l.image
    old = snap.get("sel")
    snap["sel"], n = _shrink(old, upper.get("sel"), lambda: upper["sel"])
    if snap["sel"] is not old and isinstance(old, QImage):
        replaced[old.cacheKey()] = lambda: snap["sel"]
    snap["_bytes"] = total + n + _extra_bytes(snap, upper)
    return replaced


def _unshare(stack: list, replaced: dict):
    """Older entries that still share pixels with an image that compress() replaced refer to that entry
    instead, so the old pixels can be freed."""
    for _, s in reversed(stack):
        found = False
        for l in s["layers"]:
            if isinstance(l.image, QImage) and l.image.cacheKey() in replaced:
                l.image = Patch(replaced[l.image.cacheKey()], QRect(), None)
                found = True
        sel = s.get("sel")
        if isinstance(sel, QImage) and sel.cacheKey() in replaced:
            s["sel"] = Patch(replaced[sel.cacheKey()], QRect(), None)
            found = True
        if not found:
            return


def materialize(snap: dict):
    """Make a compressed snapshot complete again (the entry above it must still be complete)."""
    for l in snap["layers"]:
        if isinstance(l.image, Patch):
            l.image = l.image.image()
    if isinstance(snap.get("sel"), Patch):
        snap["sel"] = snap["sel"].image()
    snap["_bytes"] = 0


def push(stack: list, entry):
    """Put (label, snapshot) on top of a stack; the previous top entry is compressed."""
    if stack:
        replaced = compress(stack[-1][1], entry[1])
        if replaced:
            _unshare(stack[:-1], replaced)
    stack.append(entry)


def pop(stack: list):
    """Take the top (label, snapshot) off a stack; the new top entry is made complete."""
    entry = stack.pop()
    if stack:
        materialize(stack[-1][1])
    return entry


def trim(stack: list, limit: int, budget: int = BUDGET):
    """Drop the oldest entries while there are more than limit or they hold more than budget bytes."""
    while len(stack) > limit:
        stack.pop(0)
    total = sum(s.get("_bytes", 0) for _, s in stack)
    while len(stack) > 1 and total > budget:
        _, s = stack.pop(0)
        total -= s.get("_bytes", 0)


def nbytes(stack: list) -> int:
    """Pixel bytes held by the compressed entries of a stack."""
    return sum(s.get("_bytes", 0) for _, s in stack)
