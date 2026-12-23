"""Vector layers: lines and shapes that stay editable as long as you are working on the image.

A vector layer has layer.vector = [object, ...]; layer.image is only the rendering and is redrawn after every
change (as with text layers). An object is a plain dict, so copying
(undo) and storing in .ora are simple:

    {"nodes": [[[x, y], [inx, iny] | None, [outx, outy] | None], ...],
     "closed": bool,
     "stroke": [r, g, b, a] | None,   # None = no stroke
     "fill": [r, g, b, a] | None,     # None = no fill (only closed paths are filled)
     "width": float, "style": int, "join": int, "miter": float, "aa": bool}
"""
import copy

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPainterPathStroker, QPen

PEN_STYLES = [Qt.PenStyle.SolidLine, Qt.PenStyle.DashLine, Qt.PenStyle.DotLine, Qt.PenStyle.DashDotLine,
              Qt.PenStyle.DashDotDotLine]
JOINS = [Qt.PenJoinStyle.MiterJoin, Qt.PenJoinStyle.RoundJoin, Qt.PenJoinStyle.BevelJoin]


def copy_vector(v):
    return copy.deepcopy(v) if v is not None else None


def clean_vector(data):
    """Vector objects from a file, or None when they are not valid (the layer then stays a normal picture)."""
    limit = 1e6

    def number(v, lo=-limit, hi=limit):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
            raise ValueError(v)
        return v

    def nodes(value):
        out = []
        for node in value:
            point, before, after = ([number(q[0]), number(q[1])] if q is not None else None for q in node)
            if point is None:
                raise ValueError(node)
            out.append([point, before, after])
        return out

    def color(value):
        return None if value is None else [int(number(c, 0, 255)) for c in (value[0], value[1], value[2], value[3])]
    try:
        out = []
        for ob in data:
            new = {"nodes": nodes(ob["nodes"]), "closed": bool(ob["closed"]), "stroke": color(ob.get("stroke")),
                   "fill": color(ob.get("fill")), "width": number(ob["width"], 0),
                   "style": int(number(ob.get("style", 0), 0, len(PEN_STYLES) - 1)),
                   "join": int(number(ob.get("join", 0), 0, len(JOINS) - 1)),
                   "miter": number(ob.get("miter", 15), 0), "aa": bool(ob.get("aa", True))}
            if ob.get("more"):
                new["more"] = [{"nodes": nodes(c["nodes"]), "closed": bool(c["closed"])} for c in ob["more"]]
            if ob.get("name") is not None:
                new["name"] = str(ob["name"])
            if ob.get("group") is not None:
                new["group"] = int(number(ob["group"]))
            out.append(new)
        return out
    except (TypeError, ValueError, KeyError, IndexError, AttributeError):
        return None


def _pt(p):
    return QPointF(p[0], p[1]) if p is not None else None


def _lst(q):
    return [q.x(), q.y()] if q is not None else None


def color_list(c, none=False):
    return None if none or c is None else list(QColor(c).getRgb())


def make_object(nodes, closed, stroke, fill, width, style=0, join=0, miter=15.0, aa=True):
    """nodes: [[QPointF, QPointF|None, QPointF|None], ...] (as the Pen uses them)."""
    return {"nodes": [[_lst(n[0]), _lst(n[1]), _lst(n[2])] for n in nodes], "closed": bool(closed),
            "stroke": stroke, "fill": fill, "width": float(width), "style": int(style), "join": int(join),
            "miter": float(miter), "aa": bool(aa)}


def qt_nodes(obj):
    return [[_pt(n[0]), _pt(n[1]), _pt(n[2])] for n in obj["nodes"]]


def contours(obj):
    """All contours of an object: [(nodes, closed)]. A compound object (for example a letter
    with a hole) has, besides the first contour, 'more': [{"nodes": ..., "closed": ...}, ...]."""
    return [(obj["nodes"], obj["closed"])] + [(c["nodes"], c["closed"]) for c in obj.get("more", [])]


def _add_contour(path, nodes, closed):
    n = [[_pt(q[0]), _pt(q[1]), _pt(q[2])] for q in nodes]
    if not n:
        return
    path.moveTo(n[0][0])
    segs = list(zip(n, n[1:])) + ([(n[-1], n[0])] if closed and len(n) > 2 else [])
    for a, b in segs:
        if a[2] is None and b[1] is None:
            path.lineTo(b[0])
        else:
            path.cubicTo(a[2] if a[2] is not None else a[0], b[1] if b[1] is not None else b[0], b[0])
    if closed and len(n) > 2:
        path.closeSubpath()


def qpath(obj):
    path = QPainterPath()
    path.setFillRule(Qt.FillRule.OddEvenFill)  # holes in compound objects stay open
    for nodes, closed in contours(obj):
        _add_contour(path, nodes, closed)
    return path


def is_closed(obj):
    return any(closed for _, closed in contours(obj))


def pen_for(obj):
    if obj.get("stroke") is None or obj["width"] <= 0:
        return QPen(Qt.PenStyle.NoPen)
    pen = QPen(QColor(*obj["stroke"]), obj["width"])
    pen.setStyle(PEN_STYLES[obj.get("style", 0)])
    pen.setJoinStyle(JOINS[obj.get("join", 0)])
    pen.setMiterLimit(obj.get("miter", 15))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap if obj.get("join", 0) == 1 else Qt.PenCapStyle.FlatCap)
    return pen


def paint(p: QPainter, objs):
    for obj in objs:
        if len(obj["nodes"]) < 2:
            continue
        p.setRenderHint(QPainter.RenderHint.Antialiasing, obj.get("aa", True))
        fill = is_closed(obj) and obj.get("fill") is not None
        p.setBrush(QBrush(QColor(*obj["fill"])) if fill else Qt.BrushStyle.NoBrush)
        p.setPen(pen_for(obj))
        p.drawPath(qpath(obj))


def render(objs, w, h):
    from .document import new_image
    img = new_image(w, h)
    p = QPainter(img)
    paint(p, objs)
    p.end()
    return img


def transform(objs, t):
    """Transform all points and handles by an (affine) transformation."""
    for obj in objs:
        for nodes, _ in contours(obj):
            for n in nodes:
                for k in range(3):
                    if n[k] is not None:
                        q = t.map(QPointF(n[k][0], n[k][1]))
                        n[k] = [q.x(), q.y()]
        # scale the line width along (average scale; 1 for moving, rotating and mirroring)
        s = (abs(t.m11() * t.m22() - t.m12() * t.m21())) ** 0.5
        obj["width"] = obj["width"] * s


def hit(obj, pt, tol):
    """Is pt on (the edge or fill of) this object?"""
    path = qpath(obj)
    st = QPainterPathStroker()
    st.setWidth(max(obj.get("width", 1), 1) + 2 * tol)
    if st.createStroke(path).contains(pt):
        return True
    return is_closed(obj) and obj.get("fill") is not None and path.contains(pt)


def bounds(objs):
    r = QRectF()
    for obj in objs:
        r = r.united(qpath(obj).boundingRect().adjusted(-obj["width"], -obj["width"], obj["width"], obj["width"]))
    return r


def path_to_nodes(path: QPainterPath):
    """Convert a QPainterPath (for example of a rectangle or oval) into nodes per subpath:
    [(nodes, closed), ...] with nodes as the Pen uses them."""
    out = []
    nodes = None
    i = 0
    count = path.elementCount()
    while i < count:
        e = path.elementAt(i)
        if e.type == QPainterPath.ElementType.MoveToElement:
            if nodes:
                out.append(nodes)
            nodes = [[QPointF(e.x, e.y), None, None]]
            i += 1
        elif e.type == QPainterPath.ElementType.LineToElement:
            nodes.append([QPointF(e.x, e.y), None, None])
            i += 1
        else:  # CurveTo + 2 x CurveToData
            c1 = QPointF(e.x, e.y)
            c2e, end = path.elementAt(i + 1), path.elementAt(i + 2)
            nodes[-1][2] = c1
            nodes.append([QPointF(end.x, end.y), QPointF(c2e.x, c2e.y), None])
            i += 3
    if nodes:
        out.append(nodes)
    result = []
    for n in out:
        closed = len(n) > 2 and abs(n[0][0].x() - n[-1][0].x()) < 1e-6 and abs(n[0][0].y() - n[-1][0].y()) < 1e-6
        if closed:  # last point coincides with the first: merge
            last = n.pop()
            n[0][1] = last[1]
        result.append((n, closed))
    return result


def object_from_path(path: QPainterPath, stroke, fill, width, **style):
    """Vector object from a QPainterPath (all subpaths as contours of one compound object)."""
    parts = path_to_nodes(path)
    if not parts:
        return None
    nodes, closed = parts[0]
    obj = make_object(nodes, closed, stroke, fill, width, **style)
    if len(parts) > 1:
        obj["more"] = [{"nodes": [[_lst(n[0]), _lst(n[1]), _lst(n[2])] for n in nd], "closed": cl}
                       for nd, cl in parts[1:]]
    return obj

