"""Regression tests for the security and data-loss review of 23 December 2026 (the names are its finding numbers):
QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_review.py"""
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import zipfile
import zlib
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from PySide6.QtCore import QEvent, QFile, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, Qt as GuiQt  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QLabel, QMessageBox  # noqa: E402

app = QApplication(sys.argv)
from pixelpickle import autosave, corefonts, dialogs, effectdialog, fileio, i18n, imageops as ops  # noqa: E402
from pixelpickle import paths, psp, selops, vectorlayer as V  # noqa: E402
from pixelpickle.document import Document  # noqa: E402
from pixelpickle.effects import common  # noqa: E402
from pixelpickle.mainwindow import MainWindow  # noqa: E402

B = QMessageBox.StandardButton
asked, answers = [], []


def answer(*a, **k):
    asked.append(a[2])
    return answers.pop(0) if answers else B.Discard


QMessageBox.question = staticmethod(answer)
for kind in ("information", "warning"):
    setattr(QMessageBox, kind, staticmethod(lambda *a, **k: asked.append(a[2])))
QInputDialog.getInt = staticmethod(lambda *a, **k: (90, True))
w = MainWindow(); w.show()


def fresh():
    """Close everything without questions."""
    answers.clear()
    for s in w.mdi.subWindowList():
        s.canvas.doc.set_modified(False)
        s.close()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete); app.processEvents()
    w.mdi.closeAllSubWindows(); app.processEvents()
    asked.clear()


def ora(path, stack, w_=20, h=10, files=None):
    """An OpenRaster file with this stack.xml content."""
    buf = io.BytesIO(); Image.new("RGBA", (w_, h), (255, 0, 0, 255)).save(buf, "PNG")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype", "image/openraster")
        z.writestr("stack.xml", f'<image w="{w_}" h="{h}"><stack>{stack}</stack></image>')
        z.writestr("data/a.png", buf.getvalue())
        for name, data in (files or {}).items():
            z.writestr(name, data)
    return path


def tmp(name=""):
    return os.path.join(tempfile.mkdtemp(), name)


def refused(path):
    try:
        fileio.load(path)
    except fileio.FileError:
        return True
    return False


def sec_1_no_imports_from_the_working_directory():
    if os.name == "nt":
        return
    d = tmp()
    for name in ("json", "numpy", "colorsys", "PySide6"):
        with open(os.path.join(d, name + ".py"), "w") as f:
            f.write("print('PLANTED', flush=True)\nraise SystemExit(9)\n")
    os.makedirs(os.path.join(d, "pixelpickle"))
    with open(os.path.join(d, "pixelpickle", "__init__.py"), "w") as f:
        f.write("print('PLANTED', flush=True)\nraise SystemExit(9)\n")
    with open(os.path.join(ROOT, "packaging", "pixelpickle-launcher.sh")) as f:
        launcher = f.read().replace("/usr/share/pixelpickle", ROOT)
    script = tmp("launcher.sh")
    with open(script, "w") as f:
        f.write(launcher)
    for cmd in (["sh", script], ["sh", os.path.join(ROOT, "pixelpickle.sh")]):
        r = subprocess.run(cmd + ["--selftest"], cwd=d, capture_output=True, text=True, timeout=120)
        assert "PLANTED" not in r.stdout, cmd


def sec_2_layer_name_is_plain_text():
    name = "&lt;b&gt;x&lt;/b&gt;&lt;img src='//host/a.png'&gt;"
    doc = fileio.load(ora(tmp("a.ora"), f'<layer name="{name}" src="data/a.png"/>'))
    w.add_document(doc); app.processEvents()
    labels = [x for x in w.findChildren(QLabel) if x.text() == doc.layers[0].name]
    assert labels and all(x.textFormat() == Qt.TextFormat.PlainText for x in labels)


def sec_3_core_fonts_are_verified():
    real = corefonts.urllib.request.urlopen, corefonts._extract, corefonts.extractor
    extracted = []
    corefonts.urllib.request.urlopen = lambda req, timeout=60: io.BytesIO(b"something else")
    corefonts._extract = lambda *a: extracted.append(a)
    corefonts.extractor = lambda: "cabextract"
    try:
        inst = corefonts.Installer(); inst._run()
    finally:
        corefonts.urllib.request.urlopen, corefonts._extract, corefonts.extractor = real
    assert inst.done and inst.error == "checksum" and not extracted
    assert len(corefonts.SHA256) == len(corefonts.FILES) == 11


def sec_4a_text_loop_stops():
    r = psp.Reader.__new__(psp.Reader)
    head = struct.pack("<IHI", 12, 0, 4) + b"\0\0"
    d = head + struct.pack("<IBII", 85, 0, 0, 0) + struct.pack("<9d", *[1.0] * 9)
    d += struct.pack("<II", 8, 0xffffffff) + struct.pack("<IH", 0, 1) + bytes(64)
    r.d = d
    out = []

    def work():
        try:
            out.append(r.vector_text(d))
        except Exception as e:  # noqa: BLE001
            out.append(e)
    r.vector_text = lambda data: r.text_shape(0, len(data))
    t = threading.Thread(target=work, daemon=True); t.start(); t.join(5)
    assert out, "the text parser does not return"


def sec_4b_canvas_and_layers_are_bounded():
    assert refused(ora(tmp("a.ora"), ""))  # empty
    big = tmp("big.ora")
    with zipfile.ZipFile(big, "w") as z:
        z.writestr("stack.xml", '<image w="2000000" h="2000000"><stack><stack/></stack></image>')
    assert refused(big)
    many = ora(tmp("many.ora"), '<layer src="data/a.png"/>' + "<stack/>" * 300, 4000, 3000)
    doc = fileio.load(many)
    groups = [x for x in doc.layers if x.kind == "group"]
    assert len(groups) == 300 and len({x.image.cacheKey() for x in groups}) == 1, "groups must share their empty pixels"
    real, paths.total_memory = getattr(paths, "total_memory", None), lambda: 2 ** 30
    try:
        assert refused(ora(tmp("l.ora"), '<layer src="data/a.png"/>' * 100, 4000, 3000))
    finally:
        paths.total_memory = real


def sec_4c_channel_data_is_bounded():
    r = psp.Reader.__new__(psp.Reader)
    raw = zlib.compress(bytes(50_000_000))
    assert len(r.decompress(raw, 2, 1000)) <= 1000
    data = bytes(range(200)) * 5
    assert bytes(r.decompress(zlib.compress(data), 2, 5000)) == data


def sec_4d_adjustment_values_are_checked():
    from html import escape
    prm = escape(json.dumps([0x8075, {"points": [[0, 0], [255, 255]], "channel": 99, "bogus": 1}]), True)
    doc = fileio.load(ora(tmp("a.ora"), f'<layer src="data/a.png" pixelpickle-adjust="{prm}"/><layer src="data/a.png"/>'))
    cid, got = [x for x in doc.layers if x.adjust][0].adjust
    assert "bogus" not in got and got["channel"] < 10
    doc.composite()
    for prm in ('[1]', '{"a":1}', '[32885, 5]', '["x", {}]'):
        doc = fileio.load(ora(tmp("a.ora"), f"<layer src='data/a.png' pixelpickle-adjust='{prm}'/><layer src='data/a.png'/>"))
        doc.composite()


def sec_4e_vector_data_is_checked():
    for vec in ('[{}]', '5', '[{"nodes": [[1]], "closed": true}]', '[{"nodes": 7}]', '[[1]]'):
        doc = fileio.load(ora(tmp("a.ora"), f"<layer src='data/a.png' pixelpickle-vector='{vec}'/>"))
        assert not doc.layers[0].vector, vec
    obj = V.make_object([[QPointF(1, 1), None, QPointF(2, 2)], [QPointF(9, 9), None, None]], False, [1, 2, 3, 255], None, 2)
    d = Document(20, 20); d.layers[0].vector = [dict(obj, name="lijn", group=3)]
    p = tmp("v.ora"); fileio.save(d, p); assert fileio.load(p).layers[0].vector == d.layers[0].vector


def sec_4f_numbers_are_bounded():
    doc = fileio.load(ora(tmp("a.ora"), "<layer src='data/a.png' opacity='nan' x='1e300' y='x' pixelpickle-link-set='q'/>"
                          "<layer src='data/a.png' opacity='99'/>"))
    assert all(0 <= x.opacity <= 1 for x in doc.layers) and all(x.link_set == 0 for x in doc.layers)


def sec_5_no_ghostscript():
    called = []
    from PIL import EpsImagePlugin
    real, EpsImagePlugin.Ghostscript = EpsImagePlugin.Ghostscript, lambda *a, **k: called.append(1)
    eps = b"%!PS-Adobe-3.0 EPSF-3.0\n%%BoundingBox: 0 0 20 10\n%%EndComments\nshowpage\n%%EOF\n"
    try:
        for name in ("foto.jpg", "foto.eps"):
            p = tmp(name)
            with open(p, "wb") as f:
                f.write(eps)
            assert refused(p), name
        try:
            fileio.load(ora(tmp("a.ora"), "<layer src='data/b.png'/>", files={"data/b.png": eps}))
        except Exception:  # noqa: BLE001
            pass
    finally:
        EpsImagePlugin.Ghostscript = real
    assert not called


def sec_6_save_does_not_follow_links():
    d = Document(10, 10)
    for ext in (".png", ".ora", ".gif", ".pspimage", ".jpg"):
        folder = tmp(); victim, path = os.path.join(folder, "victim"), os.path.join(folder, "a" + ext)
        with open(victim, "w") as f:
            f.write("mine")
        try:
            os.symlink(victim, path + ".tmp")
        except OSError:  # Windows without the right to make links
            with open(path + ".tmp", "w") as f:
                f.write("mine")
        fileio.save(d, path)
        with open(victim, "rb") as f:
            assert f.read() == b"mine", ext
        with open(path + ".tmp", "rb") as f:
            assert f.read() == b"mine", ext
        assert len(os.listdir(folder)) == 3, os.listdir(folder)


def sec_7_names_in_questions_are_plain_text():
    d = Document(10, 10); w.add_document(d); d.set_modified(True)
    d.path = "/x/<b>veilig</b><br>niets.png"
    w.maybe_save(d); assert not GuiQt.mightBeRichText(asked[-1]), asked[-1]
    assert not GuiQt.mightBeRichText(w._name_list([d.path]))
    w.image_info(); assert "<b>veilig" not in asked[-1]


def data_1_same_file():
    folder = tmp(); a, b = os.path.join(folder, "IMG.JPG"), os.path.join(folder, "IMG.jpg")
    fileio.save(Document(100, 50), a)
    os.link(a, b) if not os.path.exists(b) else None  # one file under two spellings, as on a memory card
    assert paths.same_file(a, b)
    if os.name != "nt":
        link = tmp("link"); os.symlink(folder, link)
        assert paths.same_file(a, os.path.join(link, "IMG.JPG"))
        gone, QFile.moveToTrash = [], staticmethod(lambda p: gone.append(p) or True)
        w._run_batch(dict(files=[a], ext=".jpg", quality=80, maxsize=20, outdir=link, overwrite=True, remove=True))
        assert not gone and os.path.exists(a), gone


def data_2_close_all_asks_with_two_windows():
    d = Document(10, 10); w.add_document(d); w.new_window(); d.set_modified(True)
    answers.extend([B.Cancel, B.Cancel]); w.mdi.closeAllSubWindows()
    assert len(asked) == 1, asked
    assert [s for s in w.mdi.subWindowList() if not s.isHidden()], "closed although Cancel was chosen"


def pen_document():
    d = Document(60, 60); w.add_document(d); layer = d.new_vector_layer()
    layer.vector.append(V.make_object([[QPointF(5, 5), None, None], [QPointF(50, 50), None, None]], False, [0, 0, 0, 255], None, 4))
    d.render_vector(layer); d.active = d.layers.index(layer)
    pen = [t for t in w.tools.values() if type(t).__name__ == "PenTool"][0]
    w.select_tool(pen); w.opts["pen_mode"] = 0; pen.doc = d
    return d, layer, pen


def data_3_picked_up_object_is_saved():
    d, layer, pen = pen_document()
    assert pen.pick_up(w.canvas(), QPointF(25, 25)) and not layer.vector
    base = os.path.join(autosave.base_dir(), "x"); os.makedirs(base, exist_ok=True)
    w.autosaver.tick()
    copies = [f for f in os.listdir(w.autosaver.dir) if f.endswith(".ora")]
    vec = [x.vector for x in fileio.load(os.path.join(w.autosaver.dir, copies[0])).layers if x.vector is not None]
    assert vec and len(vec[0]) == 1, "missing from the recovery copy"
    assert pen.picked is not None and not layer.vector, "autosave ended the edit"
    d.path = tmp("a.ora"); assert w.save_doc(d)
    vec = [x.vector for x in fileio.load(d.path).layers if x.vector is not None]
    assert vec and len(vec[0]) == 1, "missing from the saved file"
    os.rmdir(base)


def data_4_image_map_does_not_overwrite():
    folder = tmp(); png = os.path.join(folder, "photo.png")
    fileio.save(Document(30, 30, QColor(1, 2, 3)), png); w.open_path(png)
    with open(png, "rb") as f:
        before = f.read()
    dialogs.ImageMapDialog.exec = lambda self: 1
    QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (os.path.join(folder, "photo.html"), ""))
    w.doc().layers[0].image.fill(QColor(255, 0, 0))
    answers.append(B.No); w.export_image_map()
    with open(png, "rb") as f:
        assert f.read() == before
    assert os.listdir(folder) == ["photo.png"]
    answers.append(B.Yes); w.export_image_map()
    assert sorted(os.listdir(folder)) == ["photo.html", "photo.png"]


def crashed(name, *files):
    d = os.path.join(autosave.base_dir(), name); os.makedirs(d)
    for f, data in files:
        if data is None:
            fileio.save_ora(Document(12, 12), os.path.join(d, f))
        else:
            with open(os.path.join(d, f), "w") as h:
                h.write(data)
    return d


def data_5_recovery_copies_survive():
    d = crashed("999991", ("a.ora", None), ("a.json", ""))
    found = autosave.leftovers()
    assert os.path.exists(os.path.join(d, "a.ora")) and found and found[0][1][0]["title"], "copy without details is gone"
    answers.extend([B.No, B.No]); w.offer_recovery(); assert os.path.exists(os.path.join(d, "a.ora")), "No deleted it"
    answers.extend([B.No, B.Yes]); w.offer_recovery(); assert not os.path.exists(d)
    d = crashed("999992", ("a.ora", "broken"), ("a.json", '{"path": null, "title": "x"}'),
                ("b.ora", None), ("b.json", '{"path": null, "title": "goed"}'))
    n = len(w.mdi.subWindowList()); answers.append(B.Yes); w.offer_recovery()
    assert os.path.exists(os.path.join(d, "a.ora")) and not os.path.exists(os.path.join(d, "b.ora"))
    assert len(w.mdi.subWindowList()) == n + 1
    assert [f for f in os.listdir(w.autosaver.dir) if f.endswith(".ora")], "the recovered image has no copy"
    answers.extend([B.No, B.Yes]); w.offer_recovery()


def data_6_cancel_quit_keeps_modified():
    a, b = Document(10, 10), Document(10, 10)
    for d in (a, b):
        w.add_document(d); d.set_modified(True)
    w._restart = True
    answers.extend([B.Discard, B.Cancel]); w.close()
    assert a.modified and b.modified and w.isVisible() and not w._restart


def data_7_batch_rename():
    folder = tmp(); files = []
    for i in range(3):
        files.append(os.path.join(folder, f"f{i}.png")); fileio.save(Document(10 + i, 10), files[-1])
    dialogs.BatchRenameDialog.exec = lambda self: 1
    names = []
    dialogs.BatchRenameDialog.new_names = lambda self: names
    names[:] = [(files[0], os.path.join(folder, "n0.png")), (files[1], os.path.join(folder, "weg", "n1.png")),
                (files[2], os.path.join(folder, "n2.png"))]
    w.batch_rename(); assert sorted(os.listdir(folder)) == ["f0.png", "f1.png", "f2.png"], os.listdir(folder)
    w.open_path(files[0]); d = w.doc()
    names[:] = [(files[0], files[1]), (files[1], files[0]), (files[2], os.path.join(folder, "n2.png"))]
    w.batch_rename(); assert sorted(os.listdir(folder)) == ["f0.png", "f1.png", "n2.png"]
    assert d.path == files[1] and fileio.load(files[1]).w == 10


def data_8_new_images_with_content_are_modified():
    d = Document(10, 10); w.add_document(d); w.duplicate_image()
    assert w.doc() is not d and w.doc().modified
    QApplication.clipboard().setImage(QImage(5, 5, QImage.Format.Format_RGB32)); w.paste_new_image(); assert w.doc().modified
    assert w._new_doc_from(np.zeros((5, 5, 4), np.uint8), "x").modified


def data_10_duplicate_keeps_groups():
    d = Document(10, 10); w.add_document(d); d.add_mask("show_all")
    w.duplicate_image(); nd = w.doc()
    assert [x.group for x in nd.layers if x.group is not None] and all(x.group is None or x.group in nd.layers for x in nd.layers)


def data_10_load_mask_can_be_undone():
    d = Document(10, 10); w.add_document(d); d.add_mask("show_all"); assert d.layer().kind == "mask"
    n = len(d.undo_stack); p = tmp("m.png"); fileio.save(Document(10, 10, QColor(0, 0, 0)), p)
    QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (p, ""))
    w.load_mask(); assert len(d.undo_stack) == n + 1
    d.undo(); assert d.layer().image.pixelColor(3, 3).red() == 255


def data_10_failed_export_keeps_the_file():
    d = Document(10, 10); w.add_document(d); p = tmp("a.jpg"); fileio.save(d, p)
    with open(p, "rb") as f:
        before = f.read()
    dialogs.JpegExportDialog.exec = lambda self: 1
    QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (p, ""))
    real = Image.Image.save

    def broken(self, fp, *a, **k):
        with open(fp, "wb") as f:
            f.write(b"half")
        raise OSError("disk full")
    Image.Image.save = broken
    try:
        w.export_jpeg()
    finally:
        Image.Image.save = real
    with open(p, "rb") as f:
        assert f.read() == before
    assert "disk full" in asked[-1] and os.listdir(os.path.dirname(p)) == ["a.jpg"]


def cor_1_presets_work_in_english():
    d = Document(40, 40); w.add_document(d)
    i18n.load("en"); i18n.install(app)
    try:
        eff = [e for e in w.effects.values() if any(p["type"] == "int" for p in e.params)][0]
        dlg = effectdialog.EffectDialog(w, d, eff)
        key = [p for p in eff.params if p["type"] == "int"][0]
        start = dlg.params()[key["key"]]; other = key["lo"] if start != key["lo"] else key["hi"]
        w.settings.setValue(dlg._key(), json.dumps({"last": dict(dlg.params(), **{key["key"]: other}),
                                                    "Vervagen": dict(dlg.params(), **{key["key"]: other})}))
        dlg._fill_presets(); dlg.show(); app.processEvents()
        texts = [dlg.presets.itemText(i) for i in range(dlg.presets.count())]
        assert texts[:3] == ["Defaults", "Recently used", "Vervagen"], texts
        for i, want in ((1, other), (0, start), (2, other)):
            dlg._load_preset(i); assert dlg.params()[key["key"]] == want, texts[i]
        dlg.close(); dlg.deleteLater()
    finally:
        i18n.load("nl")


def cor_2_lasso_smoothing():
    pts = [(10, 10), (90, 10), (95, 50), (90, 90), (10, 90), (5, 50)]
    for amount in (1, 5, 40):
        out = ops.smooth_points(pts, amount); assert len(out) == len(pts), amount
        assert abs(np.mean([p[0] for p in out]) - np.mean([p[0] for p in pts])) < 1, amount
    circle = [(50 + 40 * np.cos(t), 50 + 40 * np.sin(t)) for t in np.linspace(0, 6.28, 200)]
    assert len(ops.smooth_points(circle, 5)) == 200


def cor_3_same_results_with_less_memory():
    rng = np.random.default_rng(3); a = rng.integers(0, 256, (300, 400, 4), np.uint8)
    p = np.pad(a[..., :3], ((2, 2), (2, 2), (0, 0)), mode="edge")
    want = np.median(np.stack([p[y:y + 300, x:x + 400] for y in range(5) for x in range(5)]), axis=0)
    assert np.array_equal(ops.adj_median(a, 2)[..., :3], want)
    yy, xx = common.grid(300, 400)
    for edge in ("clamp", "wrap", "mirror", "fill"):
        big = common.remap(a, xx * 1.3 - 40.3, yy * 1.2 - 20.6, edge, (10, 20, 30, 128))
        part = common.remap(a, (xx * 1.3 - 40.3)[50:60, 70:90], (yy * 1.2 - 20.6)[50:60, 70:90], edge, (10, 20, 30, 128))
        assert np.array_equal(big[50:60, 70:90], part), edge
    import tracemalloc
    big = np.zeros((3000, 4000, 4), np.uint8); big[..., 3] = 255
    for name, fn, limit in (("small remap", lambda: common.remap(big, xx[:50, :50], yy[:50, :50]), 5e6),
                            ("similar colors", lambda: selops.similar_colors(big, np.pad(np.full((9, 9), 255, np.uint8), ((0, 2991), (0, 3991))), 10), 5e8),
                            ("median", lambda: ops.adj_median(big[:1500], 3), 6e8)):
        tracemalloc.start(); fn(); peak = tracemalloc.get_traced_memory()[1]; tracemalloc.stop()
        assert peak < limit, f"{name}: {peak / 1e6:.0f} MB"


failed = []
only = sys.argv[1:]
for name, fn in list(globals().items()):
    if not name.startswith(("sec_", "data_", "cor_")) or (only and not any(name.startswith(o) for o in only)):
        continue
    start = time.time()
    try:
        fresh(); fn(); print(f"ok    {name} ({time.time() - start:.1f}s)", flush=True)
    except Exception as e:  # noqa: BLE001
        failed.append(name); print(f"FAIL  {name}: {type(e).__name__}: {str(e)[:160]}", flush=True)
        if os.environ.get("TRACE"):
            traceback.print_exc()
fresh()
print("ALL OK" if not failed else f"{len(failed)} failed")
sys.stdout.flush()
os._exit(1 if failed else 0)
