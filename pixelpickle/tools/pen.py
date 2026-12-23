"""Pen tool for lines, Bezier curves and nodes."""
import contextlib
import math

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QInputDialog

from ..document import new_image
from ..i18n import tr
from .base import CTRL, LB, SHIFT, Tool, button, check, combo, draw_dashed, spin


class PenTool(Tool):
    snaps = True  # align points to grid and guides (when enabled)
    """Pen: lijnen, polylijnen, Bézier-krommen (punt tot punt) en vrije lijnen. De lijn blijft
    bewerkbaar (knooppunten en handvatten verslepen) tot Toepassen; dan wordt hij op de laag getekend.
    Rand: voorgrondmateriaal; gesloten paden worden gevuld met het achtergrondmateriaal."""
    cid, glyph = 0xd110, "✒"
    context_menu = True  # right-click: the Pen context menu (the right button does not draw)
    vector_ok = True  # may work on a vector layer without converting it first
    MODES = ["Bewerken", "Lijnen en polylijnen", "Punt tot punt (Bézier-krommen)", "Uit de vrije hand"]
    STYLES = ["Effen", "Streepjes", "Puntjes", "Streep-punt", "Streep-punt-punt"]
    JOINS = ["Verstek", "Rond", "Schuin"]
    TIPS = ["Versleep knooppunten en handvatten; Ctrl + slepen vanaf een knooppunt maakt er een kromme van. "
            "Delete verwijdert het gekozen knooppunt.",
            "Klik of sleep voor rechte lijnen; Shift: stappen van 45°.",
            "Bézier-krommen: klik voor een hoekpunt, houd ingedrukt en sleep voor een kromme. Klik op het eerste punt om te sluiten.",
            "Teken met ingedrukte muisknop; Tracking bepaalt hoe glad de lijn wordt."]
    HANDLE = 4

    def __init__(self, main):
        super().__init__(main)
        self.paths = []      # [{"nodes": [[point, in, out], ...], "closed": bool}]
        self.cur = None      # path currently being drawn
        self.doc = None
        self.drag = None
        self.sel = None      # (path, node) chosen in "Bewerken" (Edit) (the last one clicked)
        self.nsel = set()    # all selected nodes {(path, node)}
        self.free = None
        self.rubber = None
        self.target = None   # vector layer the picked-up objects came from
        self.picked = None   # (layer, original objects) to restore with Esc

    @property
    def tip(self):
        from ..i18n import tr
        return tr(self.TIPS[self.o["pen_mode"]]) + " " + tr("Enter of Toepassen: op de laag zetten; Esc: weggooien")

    def options(self):
        m = self.main
        return (button("✓ Toepassen", lambda: self.apply()) + combo(m, "pen_mode", "Modus:", self.MODES)
                + spin(m, "pen_tracking", "Tracking:", 0, 50)
                + check(m, "pen_connect", "Segmenten verbinden") + check(m, "pen_nodes", "Knooppunten tonen")
                + check(m, "pen_vector", "Op vector maken")
                + combo(m, "pen_style", "Lijnstijl:", self.STYLES) + spin(m, "line_width", "Breedte:", 0, 200)
                + check(m, "antialias", "Anti-alias") + combo(m, "pen_join", "Verbinding:", self.JOINS)
                + spin(m, "pen_miter", "Verstek:", 1, 50))

    # ---------------------------------------------------------------- path
    def _start(self, pt):
        self.cur = {"nodes": [[QPointF(pt), None, None]], "closed": False, "types": {}}
        self.paths.append(self.cur)

    def qpath(self, sub):
        n = sub["nodes"]
        path = QPainterPath(n[0][0])
        segs = list(zip(n, n[1:])) + ([(n[-1], n[0])] if sub["closed"] and len(n) > 2 else [])
        for a, b in segs:
            c1 = a[2] if a[2] is not None else a[0]
            c2 = b[1] if b[1] is not None else b[0]
            if a[2] is None and b[1] is None:
                path.lineTo(b[0])
            else:
                path.cubicTo(c1, c2, b[0])
        if sub["closed"] and len(n) > 2:
            path.closeSubpath()
        return path

    def _pen(self, span):
        o = self.o
        lw = o["line_width"]
        if lw <= 0 or self.main.fg_none:
            return QPen(Qt.PenStyle.NoPen)
        br = self.main.material_brush(True, span) or QBrush(self.main.fg)
        pen = QPen(br, lw)
        pen.setStyle([Qt.PenStyle.SolidLine, Qt.PenStyle.DashLine, Qt.PenStyle.DotLine, Qt.PenStyle.DashDotLine,
                      Qt.PenStyle.DashDotDotLine][o["pen_style"]])
        pen.setJoinStyle([Qt.PenJoinStyle.MiterJoin, Qt.PenJoinStyle.RoundJoin, Qt.PenJoinStyle.BevelJoin][o["pen_join"]])
        pen.setMiterLimit(o["pen_miter"])
        pen.setCapStyle(Qt.PenCapStyle.RoundCap if o["pen_join"] == 1 else Qt.PenCapStyle.FlatCap)
        return pen

    def _paint_paths(self, p):
        if getattr(self, "compound", False) and len(self.paths) > 1:  # compound: holes stay open
            path = QPainterPath()
            path.setFillRule(Qt.FillRule.OddEvenFill)
            for sub in self.paths:
                if len(sub["nodes"]) >= 2:
                    path.addPath(self.qpath(sub))
            span = path.boundingRect().toAlignedRect()
            fill = any(sub["closed"] for sub in self.paths) and not self.main.bg_none
            p.setBrush((self.main.material_brush(False, span) or QBrush(self.main.bg)) if fill else Qt.BrushStyle.NoBrush)
            p.setPen(self._pen(span))
            p.drawPath(path)
            return
        for sub in self.paths:
            if len(sub["nodes"]) < 2:
                continue
            path = self.qpath(sub)
            span = path.boundingRect().toAlignedRect()
            fill = sub["closed"] and not self.main.bg_none
            p.setBrush((self.main.material_brush(False, span) or QBrush(self.main.bg)) if fill else Qt.BrushStyle.NoBrush)
            p.setPen(self._pen(span))
            p.drawPath(path)

    def apply(self, cv=None):
        """Apply the path: on a vector layer as an editable object, otherwise as pixels on the layer."""
        from .. import vectorlayer as V
        d = self.doc
        drawn = [s_ for s_ in self.paths if len(s_["nodes"]) >= 2]
        target, picked = self.target, self.picked
        compound, keep = getattr(self, "compound", False), dict(getattr(self, "keep_props", {}))
        self.compound, self.keep_props = False, {}
        self.paths, self.cur, self.sel, self.drag, self.free, self.rubber = [], None, None, None, None, None
        self.nsel = set()
        self.target = self.picked = None
        cv = self.main.canvas()
        if d is None:
            return
        if not drawn and picked is None:
            if cv:
                cv.update()
            return
        layer = target if target is not None and target in d.layers else d.layer()
        if layer.kind == "group" or layer.adjust is not None:
            if cv:
                cv.update()
            return
        if picked is None:  # with picked-up objects, undo is already recorded
            d.push_undo(self.name)
        if layer.vector is None and self.o["pen_vector"]:
            layer = d.new_vector_layer(undo=False)
        if layer.vector is not None:
            o = self.o
            lw = o["line_width"]
            objs = [V.make_object(
                sub_["nodes"], sub_["closed"], V.color_list(self.main.fg, self.main.fg_none or lw <= 0),
                V.color_list(self.main.bg, self.main.bg_none), lw, o["pen_style"], o["pen_join"],
                o["pen_miter"], o["antialias"]) for sub_ in drawn]
            if compound and len(objs) > 1:  # one compound object again
                first = objs[0]
                first["more"] = [{"nodes": ob["nodes"], "closed": ob["closed"]} for ob in objs[1:]]
                objs = [first]
            for ob in objs:
                ob.update(keep)
            layer.vector.extend(objs)
            d.render_vector(layer)
        else:
            self.paths = drawn
            p = QPainter(layer.image)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, self.o["antialias"])
            if d.sel is not None:  # only within the selection
                tmp = new_image(d.w, d.h)
                q = QPainter(tmp)
                q.setRenderHint(QPainter.RenderHint.Antialiasing, self.o["antialias"])
                self._paint_paths(q)
                q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
                q.drawImage(0, 0, QImage(d.sel))
                q.end()
                p.drawImage(0, 0, tmp)
            else:
                self._paint_paths(p)
            p.end()
            self.paths = []
        d.changed.emit(QRect())
        d.structureChanged.emit()
        if cv:
            cv.update()

    def commit_pending(self):
        if self.paths or self.picked is not None:
            self.apply()

    @contextlib.contextmanager
    def put_back(self, doc):
        """While this runs, a picked-up object is on its layer again (for the recovery copy; editing goes on)."""
        if self.picked is None or self.doc is not doc:
            yield
            return
        layer, objs = self.picked
        image, before = layer.image, layer.vector
        layer.vector = before + objs
        try:
            doc.render_vector(layer)
            yield
        finally:
            layer.vector, layer.image = before, image

    def pick_up(self, cv, pt):
        """Edit: pick up an existing object on the active vector layer to edit it again."""
        from .. import vectorlayer as V
        d = cv.doc
        layer = d.layer()
        if layer.vector is None or self.paths:
            return False
        tol = 4 / cv.zoom
        for i in range(len(layer.vector) - 1, -1, -1):  # topmost object first
            obj = layer.vector[i]
            if V.hit(obj, pt, tol):
                d.push_undo("Vector bewerken")
                self.picked = (layer, [V.copy_vector(obj)])
                del layer.vector[i]
                d.render_vector(layer)
                d.changed.emit(QRect())
                self.target = layer
                self.paths = [{"nodes": [[V._pt(q[0]), V._pt(q[1]), V._pt(q[2])] for q in nodes],
                               "closed": closed, "types": {}} for nodes, closed in V.contours(obj)]
                self.nsel = set()
                # compound object (multiple contours) stays one object on apply; name and group stay
                self.compound = len(self.paths) > 1
                self.keep_props = {k: obj[k] for k in ("name", "group") if k in obj}
                self.cur = None
                # take over the colors and line settings of the object, so they can be adjusted
                m = self.main
                if obj.get("stroke") is not None:
                    m.set_color(QColor(*obj["stroke"]), True)
                m.set_none(True, obj.get("stroke") is None)
                if obj.get("fill") is not None:
                    m.set_color(QColor(*obj["fill"]), False)
                m.set_none(False, obj.get("fill") is None)
                m.opts.update(line_width=int(round(obj["width"])), pen_style=obj.get("style", 0),
                              pen_join=obj.get("join", 0), pen_miter=int(obj.get("miter", 15)),
                              antialias=obj.get("aa", True))
                if hasattr(m, "_build_options"):
                    m._build_options(self)  # update the option bar (without re-selecting the tool)
                return True
        return False

    def restore_picked(self):
        """Esc after picking up: restore the object unchanged."""
        layer, objs = self.picked
        layer.vector.extend(objs)
        self.doc.render_vector(layer)
        self.doc.changed.emit(QRect())
        self.picked = self.target = None

    def _ensure_doc(self, cv):
        if self.doc is not cv.doc:
            if self.paths or self.picked is not None:
                self.apply()
            self.doc = cv.doc

    # ---------------------------------------------------------------- mouse
    def _hit(self, cv, pt):
        """Node or handle under the mouse: (path, node, 0 point / 1 in / 2 out)."""
        tol = (self.HANDLE + 3) / cv.zoom
        for pi, sub in enumerate(self.paths):
            for ni, node in enumerate(sub["nodes"]):
                for k in (1, 2, 0):
                    q = node[k]
                    if q is not None and abs(q.x() - pt.x()) <= tol and abs(q.y() - pt.y()) <= tol:
                        return pi, ni, k
        return None

    def constrain(self, a, b, ev):
        if ev.modifiers() & SHIFT:
            ang = round(math.atan2(b.y() - a.y(), b.x() - a.x()) / (math.pi / 4)) * math.pi / 4
            ln = math.hypot(b.x() - a.x(), b.y() - a.y())
            return QPointF(a.x() + ln * math.cos(ang), a.y() + ln * math.sin(ang))
        return b

    def press(self, cv, pt, ev):
        if ev.button() != LB:
            return
        self._ensure_doc(cv)
        mode = self.o["pen_mode"]
        hit = self._hit(cv, pt)
        if mode == 0 and hit is None and not self.paths and self.pick_up(cv, pt):
            cv.update()
            return
        if mode == 0 or (hit is not None and hit[2] != 0):
            if hit is not None:
                key = (hit[0], hit[1])
                if hit[2] == 0 and ev.modifiers() & SHIFT:  # Shift: add or remove node
                    self.nsel ^= {key}
                    self.sel = key if key in self.nsel else None
                    cv.update()
                    return
                if key not in self.nsel:
                    self.nsel = {key}
                self.sel = key
                if hit[2] == 0 and ev.modifiers() & CTRL:
                    # Ctrl + drag from a node: pull handles out (corner point becomes a curve)
                    node = self.paths[hit[0]]["nodes"][hit[1]]
                    node[1] = node[2] = QPointF(node[0])
                    self.paths[hit[0]].setdefault("types", {})[hit[1]] = "sym"
                    self.drag = ("edit", (hit[0], hit[1], 2), QPointF(pt))
                else:
                    self.drag = ("edit", hit, QPointF(pt))
            elif mode == 0 and self.paths:
                # drag a frame to select nodes (Shift: add)
                if not ev.modifiers() & SHIFT:
                    self.sel, self.nsel = None, set()
                self.drag = ("rubber", QPointF(pt), QPointF(pt))
            else:
                self.sel, self.nsel = None, set()
            cv.update()
            return
        if mode == 2 and self.cur is not None and hit is not None and self.paths[hit[0]] is self.cur \
                and hit[1] == 0 and len(self.cur["nodes"]) > 2:
            self.cur["closed"] = True  # click on the first point: close the path
            self.cur = None
            cv.update()
            return
        connect = self.o["pen_connect"] and self.cur is not None and not self.cur["closed"]
        if mode == 1:
            if not connect:
                self._start(pt)
            start = self.cur["nodes"][-1][0]
            self.rubber = (start, QPointF(pt))
            self.drag = ("line", start)
        elif mode == 2:
            if not connect:
                self._start(pt)
            else:
                self.cur["nodes"].append([QPointF(pt), None, None])
            self.drag = ("curve", len(self.cur["nodes"]) - 1)
        else:
            self.free = [QPointF(pt)]
            self.drag = ("free",)
        cv.update()

    def move(self, cv, pt, ev):
        if not self.drag or not (ev.buttons() & LB):
            return
        kind = self.drag[0]
        if kind == "edit":
            (pi, ni, k), start = self.drag[1], self.drag[2]
            node = self.paths[pi]["nodes"][ni]
            d = pt - start
            if k == 0:  # move the node (and the other selected ones) along with handles
                for qi, qn in (self.nsel if (pi, ni) in self.nsel else {(pi, ni)}):
                    nd = self.paths[qi]["nodes"][qn]
                    for j in range(3):
                        if nd[j] is not None:
                            nd[j] = nd[j] + d
            else:  # handle: the other handle follows according to the node type
                from .. import penops
                penops.drag_handle(self.paths[pi], ni, k, node[k] + d)
            self.drag = ("edit", (pi, ni, k), QPointF(pt))
        elif kind == "rubber":
            self.drag = ("rubber", self.drag[1], QPointF(pt))
        elif kind == "line":
            self.rubber = (self.drag[1], self.constrain(self.drag[1], pt, ev))
        elif kind == "curve":
            node = self.cur["nodes"][self.drag[1]]
            node[2] = QPointF(pt)
            node[1] = node[0] * 2 - pt
        elif kind == "free":
            self.free.append(QPointF(pt))
        cv.update()

    def release(self, cv, pt, ev):
        if not self.drag:
            return
        kind = self.drag[0]
        if kind == "rubber":
            r = QRectF(self.drag[1], self.drag[2]).normalized()
            self.nsel |= {(pi, ni) for pi, sub in enumerate(self.paths) for ni, n in enumerate(sub["nodes"])
                          if r.contains(n[0])}
            self.sel = next(iter(self.nsel), None)
            self.drag = None
            cv.update()
            return
        if kind == "line":
            a, b = self.rubber
            if math.hypot(b.x() - a.x(), b.y() - a.y()) >= 1:
                self.cur["nodes"].append([QPointF(b), None, None])
            elif len(self.cur["nodes"]) == 1 and not self.o["pen_connect"]:
                pass  # only clicked: start point; the next click makes the line
            self.rubber = None
        elif kind == "curve":
            node = self.cur["nodes"][self.drag[1]]
            if node[2] is not None and math.hypot(node[2].x() - node[0].x(), node[2].y() - node[0].y()) < 2:
                node[1] = node[2] = None  # only clicked: corner point
        elif kind == "free" and self.free and len(self.free) > 1:
            pts = self._simplify(self.free, max(0.5, self.o["pen_tracking"] / 4))
            if self.o["pen_connect"] and self.cur is not None and not self.cur["closed"]:
                self.cur["nodes"] += [[q, None, None] for q in pts]
            else:
                self.cur = {"nodes": [[q, None, None] for q in pts], "closed": False}
                self.paths.append(self.cur)
            self.free = None
        self.drag = None
        cv.update()

    @staticmethod
    def _simplify(pts, tol):
        """Ramer-Douglas-Peucker: fewer points, same shape ("Tracking")."""
        if len(pts) < 3:
            return list(pts)
        a, b = pts[0], pts[-1]
        dx, dy = b.x() - a.x(), b.y() - a.y()
        ln = math.hypot(dx, dy) or 1e-9
        best, idx = -1.0, 0
        for i in range(1, len(pts) - 1):
            q = pts[i]
            dist = abs(dy * q.x() - dx * q.y() + b.x() * a.y() - b.y() * a.x()) / ln
            if dist > best:
                best, idx = dist, i
        if best <= tol:
            return [a, b]
        left = PenTool._simplify(pts[:idx + 1], tol)
        return left[:-1] + PenTool._simplify(pts[idx:], tol)

    def double_click(self, cv, pt, ev):
        # end the line: the next click starts a new path
        if self.o["pen_mode"] == 2 and self.cur is not None and len(self.cur["nodes"]) > 1:
            last = self.cur["nodes"][-1]
            prev = self.cur["nodes"][-2]
            if math.hypot(last[0].x() - prev[0].x(), last[0].y() - prev[0].y()) < 2:
                self.cur["nodes"].pop()  # double-click added an extra point
        self.cur = None
        cv.update()

    def key(self, cv, ev):
        k = ev.key()
        if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.apply()
            return True
        if k == Qt.Key.Key_Escape and (self.paths or self.picked is not None):
            self.paths, self.cur, self.sel, self.nsel = [], None, None, set()
            if self.picked is not None:
                self.restore_picked()
            cv.update()
            return True
        if k in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and not self.nsel and self.picked is not None:
            # picked-up object without a chosen node: delete the whole object
            layer = self.picked[0]
            self.paths, self.cur, self.picked, self.target = [], None, None, None
            self.doc.render_vector(layer)
            self.doc.changed.emit(QRect())
            self.doc.structureChanged.emit()
            cv.update()
            return True
        if k in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and self.nsel:
            self.delete_nodes()
            cv.update()
            return True
        return False

    # ---------------------------------------------------------------- context menu
    def delete_nodes(self):
        """Delete selected nodes; a path with fewer than two points disappears."""
        for pi in sorted({p for p, _ in self.nsel}, reverse=True):
            sub = self.paths[pi]
            for ni in sorted((n for p, n in self.nsel if p == pi), reverse=True):
                del sub["nodes"][ni]
            sub["types"] = {}
            if len(sub["nodes"]) < 2:
                self.paths.pop(pi)
        if self.cur is not None and self.cur not in self.paths:
            self.cur = None
        self.sel, self.nsel = None, set()

    def _sel_paths(self):
        """Paths with selected nodes (or all paths if nothing is selected)."""
        return sorted({p for p, _ in self.nsel}) or list(range(len(self.paths)))

    def _all_nodes(self):
        return {(pi, ni) for pi, sub in enumerate(self.paths) for ni in range(len(sub["nodes"]))}

    def _structure(self, new_paths):
        """After joining/breaking/connecting: new paths, selection empty."""
        if new_paths is None:
            self.main.statusBar().showMessage(tr("Kies twee eindpunten van open paden."), 4000)
            return
        self.paths = new_paths
        self.cur = None
        self.sel, self.nsel = None, set()

    def pen_command(self, name, cv=None):
        from .. import penops as O
        sel = sorted(self.nsel)
        if name == "cut":
            self.pen_command("copy")
            keep = set(self._sel_paths())
            self.paths = [p for i, p in enumerate(self.paths) if i not in keep]
            self.sel, self.nsel, self.cur = None, set(), None
        elif name == "copy":
            PenTool.clipboard = O.clone_paths([self.paths[i] for i in self._sel_paths()])
        elif name == "paste":
            if PenTool.clipboard:
                self.paths, new = O.duplicate(self.paths + O.clone_paths(PenTool.clipboard), [], QPointF(0, 0))
                start = len(self.paths) - len(PenTool.clipboard)
                self.nsel = {(pi, ni) for pi in range(start, len(self.paths)) for ni in range(len(self.paths[pi]["nodes"]))}
        elif name == "delete":
            self.delete_nodes()
        elif name == "select_all":
            self.nsel = self._all_nodes()
        elif name == "select_none":
            self.nsel, self.sel = set(), None
        elif name == "invert":
            self.nsel = self._all_nodes() - self.nsel
        elif name in ("join", "merge"):
            if len(sel) == 2:
                self._structure((O.join if name == "join" else O.merge)(self.paths, sel[0], sel[1]))
            else:
                self._structure(None)
        elif name == "break":
            for pi, ni in sorted(sel, reverse=True):
                self.paths = O.break_at(self.paths, pi, ni)
            self.sel, self.nsel, self.cur = None, set(), None
        elif name == "close":
            for pi in self._sel_paths():
                if len(self.paths[pi]["nodes"]) > 2:
                    self.paths[pi]["closed"] = True
        elif name == "reverse_contour":
            for pi in self._sel_paths():
                O.reverse_contour(self.paths[pi])
            self.nsel = set()
        elif name == "reverse_path":
            for p in self.paths:
                O.reverse_contour(p)
            self.paths.reverse()
            self.nsel = set()
        elif name in ("duplicate", "duplicate_offset"):
            off = QPointF(10, 10) if name == "duplicate_offset" else QPointF(0, 0)
            self.paths, new = O.duplicate(self.paths, self._sel_paths(), off)
            self.nsel = {(pi, ni) for pi in new for ni in range(len(self.paths[pi]["nodes"]))}
        elif name in O.TYPES:
            for pi, ni in sel:
                O.set_type(self.paths[pi], ni, name)
        elif name in ("to_line", "line_before", "line_after", "curve_before", "curve_after"):
            for pi, ni in sel:
                getattr(O, name)(self.paths[pi], ni)
        elif name in ("flip", "mirror", "contract", "expand"):
            O.transform_nodes(self.paths, sel, O.transforms()[name])
        elif name in ("rotate", "skew_x", "skew_y"):
            label = {"rotate": "Hoek (graden):", "skew_x": "Schuintrekken X (graden):",
                     "skew_y": "Schuintrekken Y (graden):"}[name]
            val, ok = QInputDialog.getDouble(self.main, tr({"rotate": "Roteren", "skew_x": "Schuintrekken X",
                                                            "skew_y": "Schuintrekken Y"}[name]), tr(label),
                                             15.0, -360.0, 360.0, 1)
            if ok:
                t = O.rotate(val) if name == "rotate" else O.skew(val, 0) if name == "skew_x" else O.skew(0, val)
                O.transform_nodes(self.paths, sel, t)
        self.sel = self.sel if self.sel in self.nsel else next(iter(self.nsel), None)
        (cv or self.main.canvas()).update()

    clipboard = []  # copied paths (shared between images)

    def command_state(self):
        """Which node commands are possible now: {name: bool}."""
        has, n = bool(self.paths), len(self.nsel)
        st = {k: has for k in ("cut", "copy", "select_all", "invert", "close", "reverse_contour", "reverse_path",
                               "duplicate_offset", "duplicate")}
        st.update(paste=bool(PenTool.clipboard), delete=n > 0, select_none=n > 0, join=n == 2, merge=n == 2,
                  **{k: n > 0 for k in ("break", "asym", "sym", "cusp", "smooth", "to_line", "line_before",
                                        "line_after", "curve_before", "curve_after")},
                  **{k: n > 1 for k in ("flip", "mirror", "rotate", "skew_x", "skew_y", "contract", "expand")})
        return st

    # context menu: same commands as Objecten > Bewerken, "Tekenpunttype" and "Geselecteerde tekenpunten
    # transformeren" (same words and translations)
    MENU = [("Be&werken", [0x1770, 0x1771, 0x1772, 0x1773, None, 0x1774, 0x1775, 0x1776, None, 0x1777, 0x1778,
                           0x1779, 0x177a, 0x177b, 0x177c, None, 0x177d, 0x177e]),
            ("&Tekenpunttype", [0x177f, 0x1780, 0x1781, 0x1782, None, 0x1783, 0x1784, 0x1785, None, 0x1786, 0x1787]),
            ("&Geselecteerde tekenpunten transformeren", [0x1788, 0x1789, 0x178a, 0x178b, 0x178c, None, 0x178d,
                                                          0x178e])]

    def build_context_menu(self, cv, m):
        """Context menu of the Pen. Only when there are lines (or something has been copied); otherwise the
        normal menu of the image."""
        if not self.paths and not PenTool.clipboard:
            return False
        self.main.update_node_actions()
        acts = self.main.actions_by_id
        for title, ids in self.MENU:
            sub = m.addMenu(tr(title))
            for cid in ids:
                if cid is None:
                    sub.addSeparator()
                elif cid in acts:
                    sub.addAction(acts[cid])
        m.addSeparator()
        m.addAction(tr("Pad toepassen"), lambda: self.main._run(self.apply)).setEnabled(bool(self.paths))
        return True

    def make_smooth(self, pi, ni):
        """Make a node smooth: handles in the direction of the neighbors (a third of the distance)."""
        sub = self.paths[pi]
        n = sub["nodes"]
        node = n[ni]
        prev = n[ni - 1] if ni > 0 or sub["closed"] else None
        nxt = n[(ni + 1) % len(n)] if ni < len(n) - 1 or sub["closed"] else None
        a = prev[0] if prev is not None else node[0]
        b = nxt[0] if nxt is not None else node[0]
        dx, dy = b.x() - a.x(), b.y() - a.y()
        ln = math.hypot(dx, dy) or 1.0
        ux, uy = dx / ln, dy / ln
        lin = math.hypot(node[0].x() - a.x(), node[0].y() - a.y()) / 3 or ln / 6
        lout = math.hypot(b.x() - node[0].x(), b.y() - node[0].y()) / 3 or ln / 6
        node[1] = QPointF(node[0].x() - ux * lin, node[0].y() - uy * lin)
        node[2] = QPointF(node[0].x() + ux * lout, node[0].y() + uy * lout)

    def make_corner(self, pi, ni):
        node = self.paths[pi]["nodes"][ni]
        node[1] = node[2] = None

    def context_actions(self, cv):
        acts = [("Pad toepassen", self.apply)] if self.paths else []
        if self.sel is not None:
            pi, ni = self.sel
            sub = self.paths[pi]
            acts.append(("Vloeiend knooppunt", lambda: (self.make_smooth(pi, ni), cv.update())))
            acts.append(("Hoekpunt", lambda: (self.make_corner(pi, ni), cv.update())))
            acts.append(("Pad openen" if sub["closed"] else "Pad sluiten",
                         lambda: (sub.__setitem__("closed", not sub["closed"]), cv.update())))
        return acts

    def hover_cursor(self, cv, pt):
        if self._hit(cv, pt) is not None:
            return Qt.CursorShape.SizeAllCursor
        layer = cv.doc.layer()
        if self.o["pen_mode"] == 0 and not self.paths and layer.vector:
            from .. import vectorlayer as V
            if any(V.hit(o, pt, 4 / cv.zoom) for o in layer.vector):
                return Qt.CursorShape.PointingHandCursor  # clicking picks up this object
        return None

    def overlay(self, cv, p):
        if cv.doc is not self.doc and self.doc is not None:
            return
        p.save()
        p.setTransform(cv.transform())
        p.setRenderHint(QPainter.RenderHint.Antialiasing, self.o["antialias"])
        self._paint_paths(p)  # preview as it will land on the layer
        p.restore()
        if self.rubber:
            a, b = (cv.to_widget(q) for q in self.rubber)
            pen = self._pen(QRect())
            if pen.style() != Qt.PenStyle.NoPen:
                pen.setWidthF(pen.widthF() * cv.zoom)
            p.setPen(pen)
            p.drawLine(a, b)
        if self.free and len(self.free) > 1:
            p.setPen(QPen(QColor(0, 0, 0), 1))
            p.drawPolyline(QPolygonF([cv.to_widget(q) for q in self.free]))
        if self.drag and self.drag[0] == "rubber":
            r = QRectF(cv.to_widget(self.drag[1]), cv.to_widget(self.drag[2])).normalized()
            path = QPainterPath()
            path.addRect(r)
            draw_dashed(p, path)
        if not self.o["pen_nodes"]:
            return
        h = self.HANDLE
        for pi, sub in enumerate(self.paths):
            for ni, (pt_, cin, cout) in enumerate(sub["nodes"]):
                c = cv.to_widget(pt_)
                for hnd in (cin, cout):
                    if hnd is not None:
                        q = cv.to_widget(hnd)
                        p.setPen(QPen(QColor(90, 140, 255), 1))
                        p.drawLine(c, q)
                        p.setBrush(QColor(90, 140, 255))
                        p.drawEllipse(q, 3, 3)
                chosen = (pi, ni) in self.nsel
                p.setPen(QPen(QColor(0, 0, 0), 1))
                p.setBrush(QColor(255, 80, 80) if chosen else (QColor(80, 220, 120) if ni == 0 else QColor(255, 255, 255)))
                p.drawRect(QRectF(c.x() - h, c.y() - h, 2 * h, 2 * h))

    def deactivate(self):
        # like the original: when switching tools the line is applied
        if self.paths or self.picked is not None:
            self.apply()
        self.drag = None
