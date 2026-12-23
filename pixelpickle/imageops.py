"""Pixel operations with NumPy: conversions, fill areas, masks and adjustments."""

import numpy as np
from PySide6.QtCore import QLineF, QRect
from PySide6.QtGui import QImage

FMT = QImage.Format.Format_ARGB32_Premultiplied


def qimage_to_rgba(img: QImage) -> np.ndarray:
    """QImage to (h, w, 4) uint8 RGBA, not premultiplied. Always a copy."""
    im = img.convertToFormat(QImage.Format.Format_RGBA8888)
    w, h, bpl = im.width(), im.height(), im.bytesPerLine()
    buf = np.frombuffer(im.constBits(), np.uint8, count=bpl * h)
    return buf.reshape(h, bpl)[:, : w * 4].reshape(h, w, 4).copy()


def rgba_to_qimage(arr: np.ndarray) -> QImage:
    arr = np.ascontiguousarray(arr, dtype=np.uint8)
    h, w = arr.shape[:2]
    im = QImage(arr.data, w, h, w * 4, QImage.Format.Format_RGBA8888)
    return im.convertToFormat(FMT)  # makes its own copy


def qimage_to_mask(img: QImage) -> np.ndarray:
    """Alpha8 QImage to (h, w) uint8."""
    if img.format() != QImage.Format.Format_Alpha8:
        img = img.convertToFormat(QImage.Format.Format_Alpha8)
    w, h, bpl = img.width(), img.height(), img.bytesPerLine()
    buf = np.frombuffer(img.constBits(), np.uint8, count=bpl * h)
    return buf.reshape(h, bpl)[:, :w].copy()


def mask_to_qimage(m: np.ndarray) -> QImage:
    m = np.ascontiguousarray(m, dtype=np.uint8)
    h, w = m.shape
    return QImage(m.data, w, h, w, QImage.Format.Format_Alpha8).copy()


def mask_bbox(m: np.ndarray):
    rows = np.flatnonzero(m.any(axis=1))
    if rows.size == 0:
        return QRect()
    cols = np.flatnonzero(m.any(axis=0))
    return QRect(int(cols[0]), int(rows[0]), int(cols[-1] - cols[0] + 1), int(rows[-1] - rows[0] + 1))


def _runs(e: np.ndarray):
    """Contiguous True runs per row: (row, start, end)."""
    pad = np.zeros((e.shape[0], e.shape[1] + 2), np.int8)
    pad[:, 1:-1] = e
    d = np.diff(pad, axis=1)
    r, s = np.nonzero(d == 1)
    _, t = np.nonzero(d == -1)
    return r, s, t


MAX_EDGES = 150_000


def mask_edges(m: np.ndarray):
    """Outline of a selection mask as line segments (for the marching ants).
    For extremely ragged selections only the bounding box is shown."""
    sel = m > 127
    h, w = sel.shape
    lines = []
    p = np.zeros((h + 2, w), bool)
    p[1:-1] = sel
    hor = p[1:] != p[:-1]
    if np.count_nonzero(np.diff(hor, axis=1)) > 2 * MAX_EDGES:
        b = mask_bbox(sel)
        x0, y0, x1, y1 = b.x(), b.y(), b.x() + b.width(), b.y() + b.height()
        return [QLineF(x0, y0, x1, y0), QLineF(x1, y0, x1, y1), QLineF(x1, y1, x0, y1), QLineF(x0, y1, x0, y0)]
    r, s, t = _runs(hor)
    lines += [QLineF(a, y, b, y) for y, a, b in zip(r.tolist(), s.tolist(), t.tolist())]
    p2 = np.zeros((h, w + 2), bool)
    p2[:, 1:-1] = sel
    r, s, t = _runs((p2[:, 1:] != p2[:, :-1]).T)
    lines += [QLineF(x, a, x, b) for x, a, b in zip(r.tolist(), s.tolist(), t.tolist())]
    return lines


def similar(rgba: np.ndarray, x: int, y: int, tol: int) -> np.ndarray:
    seed = rgba[y, x].astype(np.int16)
    d = np.abs(rgba.astype(np.int16) - seed).max(axis=2)
    return d <= tol


def run_labels(r, s, e, h, w) -> np.ndarray:
    """Component number of every horizontal run (row r, columns s up to e, as from _runs) of a mask of h by w;
    runs that touch vertically belong together. Only arrays, so even noise with millions of runs fits in memory."""
    width = w + 1
    row = r.astype(np.int64) * width
    first = np.searchsorted(row + e, row + width + s, "right")  # runs one row down that end after this one starts
    count = np.searchsorted(row + s, row + width + e, "left") - first  # ... and start before it ends
    a = np.repeat(np.arange(len(r)), count)
    b = np.arange(len(a)) + np.repeat(first - (np.cumsum(count) - count), count)
    label = np.arange(len(r))
    while len(a):
        la, lb = label[a], label[b]
        open_ = la != lb
        a, b, la, lb = a[open_], b[open_], la[open_], lb[open_]
        label[np.maximum(la, lb)] = np.minimum(la, lb)
        while True:  # follow the references to the end
            up = label[label]
            if np.array_equal(up, label):
                break
            label = up
    return label


def connected(sim: np.ndarray, x: int, y: int) -> np.ndarray:
    """Fill area (4 neighbors) from (x, y) within the boolean mask sim."""
    h, w = sim.shape
    if not sim[y, x]:
        return np.zeros((h, w), bool)
    r, s, e = _runs(sim)
    label = run_labels(r, s, e, h, w)
    k = np.flatnonzero((r == y) & (s <= x) & (e > x))[0]
    idx = np.flatnonzero(label == label[k])
    acc = np.zeros((h, w + 1), np.int32)
    np.add.at(acc, (r[idx], s[idx]), 1)
    np.add.at(acc, (r[idx], e[idx]), -1)
    return np.cumsum(acc, axis=1, dtype=np.int32)[:, :w] > 0


def region_mask(rgba, x, y, tol, contiguous=True) -> np.ndarray:
    sim = similar(rgba, x, y, tol)
    return connected(sim, x, y) if contiguous else sim


def _box_blur_take(a: np.ndarray, radius: int, passes: int = 3) -> np.ndarray:
    """box_blur via index arrays; also works when the window is wider than the image."""
    if radius < 1:
        return a
    out = a.astype(np.float32)
    for _ in range(passes):
        for axis in (0, 1):
            n = out.shape[axis]
            c = np.cumsum(out, axis=axis, dtype=np.float32)
            pad_shape = list(out.shape)
            pad_shape[axis] = 1
            c = np.concatenate([np.zeros(pad_shape, np.float32), c], axis=axis)
            idx = np.arange(n)
            hi = np.minimum(idx + radius + 1, n)
            lo = np.maximum(idx - radius, 0)
            cnt = (hi - lo).astype(np.float32)
            shape = [1] * out.ndim
            shape[axis] = n
            out = (np.take(c, hi, axis=axis) - np.take(c, lo, axis=axis)) / cnt.reshape(shape)
    return out


def _box_axis(x: np.ndarray, r: int, axis: int):
    """One box pass of radius r along axis 0 or 1, the window shrinking at the edges (average of what is
    inside). Uses a running sum and plain slices only. None when the axis is too short."""
    n = x.shape[axis]
    if n <= 2 * r + 1:
        return None

    def sl(a, b):
        return (slice(None),) * axis + (slice(a, b),)
    shape = list(x.shape)
    shape[axis] = n + 1
    c = np.empty(shape, np.float32)
    c[sl(0, 1)] = 0
    np.cumsum(x, axis=axis, dtype=np.float32, out=c[sl(1, n + 1)])
    out = np.empty_like(x, dtype=np.float32)
    mid = out[sl(r, n - r)]
    np.subtract(c[sl(2 * r + 1, n + 1)], c[sl(0, n - 2 * r)], out=mid)
    mid *= np.float32(1 / (2 * r + 1))
    for i in range(r):  # the edges: fewer pixels in the window
        out[sl(i, i + 1)] = (c[sl(i + r + 1, i + r + 2)] - c[sl(0, 1)]) / np.float32(i + r + 1)
        j = n - 1 - i
        out[sl(j, j + 1)] = (c[sl(n, n + 1)] - c[sl(j - r, j - r + 1)]) / np.float32(n - j + r)
    return out


def box_blur(a: np.ndarray, radius: int, passes: int = 3) -> np.ndarray:
    """Fast approximation of gaussian blur (2D or 3D float array)."""
    radius = int(radius)
    if radius < 1:
        return a
    out = a.astype(np.float32)
    for _ in range(passes):
        for axis in (0, 1):
            res = _box_axis(out, radius, axis)
            if res is None:  # image narrower than the window
                return _box_blur_take(a, radius, passes)
            out = res
    return out


# ---------------------------------------------------------------- adjustments

def adj_brightness_contrast(a, brightness=0, contrast=0):
    rgb = a[..., :3].astype(np.float32)
    c = contrast * 2.55
    f = (259 * (c + 255)) / (255 * (259 - c))
    rgb = (rgb - 128) * f + 128 + brightness * 2.55
    out = a.copy()
    out[..., :3] = np.clip(np.rint(rgb), 0, 255)
    return out


def adj_invert(a):
    out = a.copy()
    out[..., :3] = 255 - out[..., :3]
    return out


def adj_grayscale(a):
    out = a.copy()
    y = a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114
    out[..., 0] = out[..., 1] = out[..., 2] = np.clip(np.rint(y), 0, 255)
    return out


def adj_blur(a, radius=2):
    out = a.copy()
    alpha = a[..., 3:4].astype(np.float32) / 255
    pm = a[..., :3].astype(np.float32) * alpha  # blur in premultiplied space
    pm = box_blur(pm, int(radius))
    al = box_blur(alpha[..., 0], int(radius))[..., None]
    rgb = np.where(al > 1e-6, pm / np.maximum(al, 1e-6), 0)
    out[..., :3] = np.clip(np.rint(rgb), 0, 255)
    out[..., 3] = np.clip(np.rint(al[..., 0] * 255), 0, 255)
    return out


def adj_sharpen(a, radius=2, amount=100):
    blur = box_blur(a[..., :3].astype(np.float32), int(radius))
    rgb = a[..., :3] + (a[..., :3] - blur) * (amount / 100)
    out = a.copy()
    out[..., :3] = np.clip(np.rint(rgb), 0, 255)
    return out


# ---------------------------------------------------------------- color spaces

def rgb_to_hsl(rgb):
    """rgb float 0..255 (..., 3) to h (0..1), s, l (0..1)."""
    c = rgb / 255.0
    mx, mn = c.max(axis=-1), c.min(axis=-1)
    l = (mx + mn) / 2
    d = mx - mn
    s = np.where(d < 1e-6, 0, d / np.maximum(1e-6, 1 - np.abs(2 * l - 1)))
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    dd = np.where(d < 1e-6, 1, d)
    h = np.where(mx == r, ((g - b) / dd) % 6, np.where(mx == g, (b - r) / dd + 2, (r - g) / dd + 4)) / 6
    h = np.where(d < 1e-6, 0, h)
    return h, np.clip(s, 0, 1), l


def hsl_to_rgb(h, s, l):
    c = (1 - np.abs(2 * l - 1)) * s
    hp = (h % 1.0) * 6
    x = c * (1 - np.abs(hp % 2 - 1))
    z = np.zeros_like(h)
    i = np.floor(hp).astype(int) % 6
    r = np.choose(i, [c, x, z, z, x, c])
    g = np.choose(i, [x, c, c, x, z, z])
    b = np.choose(i, [z, z, x, c, c, x])
    m = l - c / 2
    return np.stack([r + m, g + m, b + m], axis=-1) * 255


def adj_hsl(a, hue=0, saturation=0, lightness=0):
    rgb = a[..., :3].astype(np.float32)
    h, s, l = rgb_to_hsl(rgb)
    h = h + hue / 360
    s = np.clip(s * (1 + saturation / 100), 0, 1) if saturation <= 0 else np.clip(s + (1 - s) * saturation / 100, 0, 1)
    l = np.clip(l + (lightness / 100) * (1 - l if lightness > 0 else l), 0, 1)
    out = a.copy()
    out[..., :3] = np.clip(np.rint(hsl_to_rgb(h, s, l)), 0, 255)
    return out


def adj_colorize(a, hue=0, saturation=50):
    rgb = a[..., :3].astype(np.float32)
    _, _, l = rgb_to_hsl(rgb)
    out = a.copy()
    out[..., :3] = np.clip(np.rint(hsl_to_rgb(np.full_like(l, hue / 360), np.full_like(l, saturation / 100), l)), 0, 255)
    return out


def adj_rgb(a, red=0, green=0, blue=0):
    out = a.astype(np.float32)
    for i, v in enumerate((red, green, blue)):
        out[..., i] = out[..., i] * (1 + v / 100) if v < 0 else out[..., i] + (255 - out[..., i]) * v / 100
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def adj_levels(a, black=0, white=255, gamma=100):
    rgb = a[..., :3].astype(np.float32)
    rgb = np.clip((rgb - black) / max(1, white - black), 0, 1) ** (100 / max(1, gamma))
    out = a.copy()
    out[..., :3] = np.rint(rgb * 255)
    return out


def adj_threshold(a, level=128):
    y = a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114
    out = a.copy()
    v = np.where(y >= level, 255, 0)
    out[..., 0] = out[..., 1] = out[..., 2] = v
    return out


def adj_posterize(a, levels=4):
    n = max(2, int(levels))
    out = a.copy()
    rgb = a[..., :3].astype(np.float32)
    out[..., :3] = np.round(np.round(rgb / 255 * (n - 1)) * 255 / (n - 1))
    return out


def adj_solarize(a, threshold=128):
    out = a.copy()
    rgb = out[..., :3]
    out[..., :3] = np.where(rgb > threshold, 255 - rgb, rgb)
    return out


def adj_noise(a, amount=10, mono=0):
    rgb = a[..., :3].astype(np.float32)
    shape = rgb.shape[:2] + ((1,) if mono else (3,))
    rgb = rgb + np.random.normal(0, amount * 2.55, shape).astype(np.float32)
    out = a.copy()
    out[..., :3] = np.clip(np.rint(rgb), 0, 255)
    return out


def adj_unsharp(a, radius=2, amount=100, clip=0):
    blur = box_blur(a[..., :3].astype(np.float32), int(radius))
    diff = a[..., :3] - blur
    diff = np.where(np.abs(diff) >= clip, diff, 0)
    out = a.copy()
    out[..., :3] = np.clip(np.rint(a[..., :3] + diff * amount / 100), 0, 255)
    return out


def adj_emboss(a):
    y = (a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114).astype(np.float32)
    p = np.pad(y, 1, mode='edge')
    e = 128 + (p[2:, 2:] - p[:-2, :-2])
    out = a.copy()
    out[..., 0] = out[..., 1] = out[..., 2] = np.clip(np.rint(e), 0, 255)
    return out


def adj_median(a, radius=1):
    """Median filter (small radius)."""
    from .effects.adjust import _median  # works in bands of rows, so a large photo fits in memory
    out = a.copy()
    out[..., :3] = _median(a[..., :3], radius)
    return out


# ---------------------------------------------------------------- similarity (tolerance: 0 to 200)
MATCH_MODES = ["Geen", "RGB-waarde", "Kleur", "Helderheid", "Perceptueel", "Traditioneel", "Alles dekkend", "Dekking"]


def rgb_to_lab(rgb):
    c = rgb / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    x = (c[..., 0] * 0.4124 + c[..., 1] * 0.3576 + c[..., 2] * 0.1805) / 0.95047
    y = c[..., 0] * 0.2126 + c[..., 1] * 0.7152 + c[..., 2] * 0.0722
    z = (c[..., 0] * 0.0193 + c[..., 1] * 0.1192 + c[..., 2] * 0.9505) / 1.08883
    f = lambda t: np.where(t > 0.008856, np.cbrt(t), 7.787 * t + 16 / 116)  # noqa: E731
    fx, fy, fz = f(x), f(y), f(z)
    return np.stack([116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)], axis=-1)


def match_distance(rgba: np.ndarray, x: int, y: int, mode: int) -> np.ndarray:
    """Distance (0..255) of each pixel to the pixel at (x, y) according to the similarity mode."""
    a = rgba.astype(np.float32)
    s = a[y, x]
    if mode in (0, 6):
        return np.zeros(a.shape[:2], np.float32)
    if mode == 1:  # RGB value
        return np.sqrt(((a[..., :3] - s[:3]) ** 2).sum(axis=-1) / 3)
    if mode == 5:  # traditional: largest difference per channel
        return np.abs(a[..., :3] - s[:3]).max(axis=-1)
    if mode == 7:  # opacity
        return np.abs(a[..., 3] - s[3])
    if mode == 4:  # perceptual: Lab color distance
        lab = rgb_to_lab(a[..., :3])
        return np.sqrt(((lab - rgb_to_lab(s[None, None, :3])) ** 2).sum(axis=-1)) * 2.55
    Y = a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114
    sY = s[0] * 0.299 + s[1] * 0.587 + s[2] * 0.114
    if mode == 3:  # brightness
        return np.abs(Y - sY)
    cb, cr = a[..., 2] - Y, a[..., 0] - Y  # color: mostly chroma
    return np.sqrt((cb - (s[2] - sY)) ** 2 + (cr - (s[0] - sY)) ** 2) * 0.9 + np.abs(Y - sY) * 0.25


def region_mask2(rgba, x, y, tol, contiguous=True, mode=1) -> np.ndarray:
    """Fill area with tolerance (0 to 200)."""
    if mode == 6:  # everything opaque
        sim = rgba[..., 3] > 0
    elif mode == 0 or tol >= 200:
        sim = np.ones(rgba.shape[:2], bool)
    else:
        sim = match_distance(rgba, x, y, mode) <= tol * 1.275
    return connected(sim, x, y) if contiguous else sim


def antialias_mask(m: np.ndarray, where="outside") -> np.ndarray:
    """m: bool mask. Returns uint8 with a soft edge inside or outside the selection."""
    f = m.astype(np.float32) * 255
    b = box_blur(f, 1, passes=1)
    return np.clip(np.maximum(f, b) if where == "outside" else np.minimum(f, b), 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- snapping along edges
def edge_map(rgba: np.ndarray) -> np.ndarray:
    y = (rgba[..., 0] * 0.299 + rgba[..., 1] * 0.587 + rgba[..., 2] * 0.114).astype(np.float32)
    y = box_blur(y, 1, passes=1)
    p = np.pad(y, 1, mode="edge")
    gx = (p[1:-1, 2:] - p[1:-1, :-2]) * 2 + (p[:-2, 2:] - p[:-2, :-2]) + (p[2:, 2:] - p[2:, :-2])
    gy = (p[2:, 1:-1] - p[:-2, 1:-1]) * 2 + (p[2:, :-2] - p[:-2, :-2]) + (p[2:, 2:] - p[:-2, 2:])
    g = np.hypot(gx, gy)
    mx = np.percentile(g, 99.5) or 1
    return np.clip(g / mx, 0, 1)


def snap_segment(G: np.ndarray, a, b, rng: int, stiffness=0.15):
    """Find between a and b the path with the strongest edges within a band of +-rng pixels
    (dynamic programming). Start and end point are fixed. Returns a list (x, y)."""
    ax, ay = a
    bx, by = b
    L = float(np.hypot(bx - ax, by - ay))
    if L < 2 or rng < 1:
        return [(ax, ay), (bx, by)]
    n = int(L) + 1
    t = np.linspace(0, 1, n)
    nx, ny = -(by - ay) / L, (bx - ax) / L
    offs = np.arange(-rng, rng + 1, dtype=np.float32)
    X = ax + t[:, None] * (bx - ax) + offs[None, :] * nx
    Y = ay + t[:, None] * (by - ay) + offs[None, :] * ny
    h, w = G.shape
    xi = np.clip(np.rint(X).astype(int), 0, w - 1)
    yi = np.clip(np.rint(Y).astype(int), 0, h - 1)
    cost = 1.0 - G[yi, xi]
    idx = np.arange(n)
    limit = np.minimum(idx, n - 1 - idx)[:, None]
    cost = np.where(np.abs(offs)[None, :] > limit, np.inf, cost)
    M = len(offs)
    acc = cost[0].copy()
    back = np.zeros((n, M), np.int8)
    inf = np.full(1, np.inf, np.float32)
    for i in range(1, n):
        up = np.concatenate([inf, acc[:-1]]) + stiffness
        dn = np.concatenate([acc[1:], inf]) + stiffness
        stack = np.stack([acc, up, dn])
        k = np.argmin(stack, axis=0)
        acc = stack[k, np.arange(M)] + cost[i]
        back[i] = k
    j = rng
    path = []
    for i in range(n - 1, -1, -1):
        path.append((float(X[i, j]), float(Y[i, j])))
        k = back[i, j]
        j = j - 1 if k == 1 else (j + 1 if k == 2 else j)
    path.reverse()
    return path


def smooth_points(pts, amount):
    if amount <= 0 or len(pts) < 5:
        return pts
    a = np.array(pts, np.float32)
    k = min(int(amount) * 2 + 1, (len(pts) - 1) // 2 * 2 + 1)  # odd, and no more than there are points
    pad = np.concatenate([a[-k:], a, a[:k]])  # closed shape
    ker = np.ones(k, np.float32) / k
    sx = np.convolve(pad[:, 0], ker, mode="same")[k:-k]
    sy = np.convolve(pad[:, 1], ker, mode="same")[k:-k]
    return list(zip(sx.tolist(), sy.tolist()))


def snap_point(G: np.ndarray, x, y, rng: int):
    """Move a clicked point to the strongest edge nearby (nearby weighs more)."""
    h, w = G.shape
    x0, x1 = max(0, int(x) - rng), min(w, int(x) + rng + 1)
    y0, y1 = max(0, int(y) - rng), min(h, int(y) + rng + 1)
    if x1 <= x0 or y1 <= y0:
        return x, y
    win = G[y0:y1, x0:x1]
    yy, xx = np.mgrid[y0:y1, x0:x1]
    dist = np.hypot(xx - x, yy - y) / max(rng, 1)
    score = win - dist * 0.35
    score[dist > 1] = -1
    if win.max() < 0.15:
        return x, y
    j = np.unravel_index(np.argmax(score), score.shape)
    return float(xx[j]) + 0.5, float(yy[j]) + 0.5


def snap_path(G: np.ndarray, a, b, rng: int, depth=3):
    """snap_segment, but splits the segment if the path runs against the edge of the range,
    so that strongly curved edges are followed as well."""
    path = snap_segment(G, a, b, rng)
    if depth <= 0 or len(path) < 8:
        return path
    ax, ay = a
    bx, by = b
    L = float(np.hypot(bx - ax, by - ay))
    nx, ny = -(by - ay) / L, (bx - ax) / L
    offs = [abs((x - ax) * nx + (y - ay) * ny) for x, y in path]
    if max(offs) < rng - 1.5:
        return path
    # split point: search perpendicular to the chord (from the middle) for the strongest edge
    mx, my = (ax + bx) / 2, (ay + by) / 2
    reach = int(min(L / 2, rng * 4))
    ts = np.arange(-reach, reach + 1, dtype=np.float32)
    h, w = G.shape
    xs = np.clip(np.rint(mx + ts * nx).astype(int), 0, w - 1)
    ys = np.clip(np.rint(my + ts * ny).astype(int), 0, h - 1)
    score = G[ys, xs] - np.abs(ts) / max(reach, 1) * 0.3
    k = int(np.argmax(score))
    mid = (float(xs[k]) + 0.5, float(ys[k]) + 0.5)
    left = snap_path(G, a, mid, rng, depth - 1)
    right = snap_path(G, mid, b, rng, depth - 1)
    return left + right[1:]


# ---------------------------------------------------------------- content bounds
_RECTS = {}


def content_rect(img: QImage, kind="alpha", compute=True):
    """Bounding rect of the pixels that have an effect, cached per image version (cacheKey):
    alpha  = not transparent (raster layers),
    mask   = not opaque white (mask layers: white lets everything through),
    weight = not transparent and not black (masks of adjustment layers).
    Returns None when not known (compute=False and not cached, or another pixel format)."""
    key = (img.cacheKey(), kind)
    r = _RECTS.get(key)
    if r is not None or not compute:
        return r
    w, h = img.width(), img.height()
    if img.format() != FMT or w == 0 or h == 0:
        return None
    a = np.frombuffer(img.constBits(), np.uint32, count=h * img.bytesPerLine() // 4)
    a = a.reshape(h, img.bytesPerLine() // 4)[:, :w]
    if kind == "alpha":
        nz = a != 0  # premultiplied: transparent pixels are all zero
    elif kind == "mask":
        nz = a != 0xFFFFFFFF
    else:
        nz = (a & 0x00FFFFFF) != 0
    rows = np.flatnonzero(nz.any(axis=1))
    if not rows.size:
        r = QRect()
    else:
        cols = np.flatnonzero(nz[rows[0]: rows[-1] + 1].any(axis=0))
        r = QRect(int(cols[0]), int(rows[0]), int(cols[-1] - cols[0] + 1), int(rows[-1] - rows[0] + 1))
    if len(_RECTS) > 2048:
        _RECTS.clear()
    _RECTS[key] = r
    return r
