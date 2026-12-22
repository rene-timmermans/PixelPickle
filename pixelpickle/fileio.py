"""Open and save: common formats via Pillow, layers via OpenRaster (.ora)."""
import io
import os
import platform
import zipfile
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageOps
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QColorSpace, QImage, QImageReader, QImageWriter, QPainter

from . import imageops as ops, metadata
from .document import BLEND_MODES, Document, Layer, new_image, ranges_active
from .i18n import tr

try:  # HEIC for Pillow; bundled on Windows, optional on Linux (where the Qt plugin can do the same)
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

OPEN_FILTER = ("Alle afbeeldingen (*.ora *.png *.jpg *.jpeg *.jpe *.bmp *.gif *.tif *.tiff *.webp "
               "*.tga *.pcx *.ico *.psd *.ppm *.pgm *.pbm *.xpm *.jp2 *.dds *.pspimage *.psp *.pspframe "
               "*.psptube *.pspmask *.tub *.msk);;"
               "OpenRaster met lagen (*.ora);;Alle bestanden (*)")
# OpenRaster (open standard) is the native layered format; .pspimage remains as an extra choice
SAVE_FILTER = ("OpenRaster met lagen (*.ora);;PNG (*.png);;JPEG (*.jpg *.jpeg);;TIFF (*.tif *.tiff);;BMP (*.bmp);;"
               "WebP (*.webp);;GIF (*.gif);;Targa (*.tga);;PspImage (*.pspimage)")
ORA_EXIF, ORA_ICC = "pixelpickle/exif", "pixelpickle/profile.icc"
LAYERED = {".ora", ".pspimage", ".psp"}
PSP_EXT = {".pspimage", ".psp", ".pspframe", ".psptube", ".pspmask", ".tub", ".msk"}
# Need a codec that is not present everywhere, so only offered when Pillow or a Qt plugin can handle them
CODEC_READ = (".heic", ".heif", ".avif", ".jxl")
CODEC_WRITE = (("HEIC", (".heic", ".heif")), ("AVIF", (".avif",)))
WRITABLE = {".pspimage", ".psp", ".ora", ".png", ".jpg", ".jpeg", ".jpe", ".tif", ".tiff", ".bmp", ".webp", ".gif", ".tga"}
WITH_QUALITY = {".jpg", ".jpeg", ".jpe", ".webp", ".heic", ".heif", ".avif"}


def _pillow_has(ext, handlers) -> bool:
    return Image.registered_extensions().get(ext) in handlers


def can_read(ext: str) -> bool:
    """Whether this system has a codec to open files with this extension."""
    return _pillow_has(ext, Image.OPEN) or ext[1:].encode() in {bytes(f) for f in QImageReader.supportedImageFormats()}


def can_write(ext: str) -> bool:
    """Whether files with this extension can be saved on this system."""
    return (ext in WRITABLE or _pillow_has(ext, Image.SAVE)
            or ext[1:].encode() in {bytes(f) for f in QImageWriter.supportedImageFormats()})


def codec_write_formats():
    """[(name, extensions)] of the codec formats that can be saved on this system."""
    return [(name, exts) for name, exts in CODEC_WRITE if can_write(exts[0])]


def writable(ext: str) -> bool:
    """Whether Save can write a file with this extension back in its own format."""
    return ext in WRITABLE or any(ext in exts for _, exts in codec_write_formats())


def _codec_packages(ext: str) -> str:
    """The packages that add support for this codec format on this Linux distribution; empty when unknown."""
    if os.path.abspath(__file__).startswith("/opt/pixelpickle/"):
        return ""  # Ubuntu 24.04: the bundled Qt does not load the plugins of the system
    try:
        info = platform.freedesktop_os_release()
    except OSError:
        return ""
    family = {info.get("ID", ""), *info.get("ID_LIKE", "").split()}
    if family & {"debian", "ubuntu"}:
        return "kimageformat6-plugins"
    if "fedora" in family:
        return "kf6-kimageformats" + (" + libheif-freeworld (RPM Fusion)" if ext in (".heic", ".heif") else "")
    if "arch" in family:
        return "kimageformats + libjxl" if ext == ".jxl" else "python-pillow-heif" if ext != ".avif" else "kimageformats"
    return ""


def _no_codec(ext: str) -> str:
    """Why a file in a codec format does not open here, and what to install."""
    name, packages = ext[1:].upper(), _codec_packages(ext)
    if packages:
        return tr("Dit systeem kan nog geen {}-bestanden openen. Installeer {} en start PixelPickle opnieuw.").format(name, packages)
    return tr("Dit systeem heeft geen ondersteuning voor {}-bestanden.").format(name)


def _codec_patterns() -> str:
    return "".join(f" *{ext}" for ext in CODEC_READ if can_read(ext))


def open_filter() -> str:
    """OPEN_FILTER in the chosen language, with the codec formats this system can read added to the first entry."""
    return tr(OPEN_FILTER).replace(")", _codec_patterns() + ")", 1)


def image_filter() -> str:
    """Filter for flat images: patterns, masks, selections and brushes."""
    return tr("Afbeeldingen") + f" (*.png *.jpg *.jpeg *.bmp *.gif *.tif *.tiff *.webp{_codec_patterns()})"


def save_filter() -> str:
    """SAVE_FILTER in the chosen language, with the codec formats this system can write after WebP."""
    webp = "WebP (*.webp)"
    extra = "".join(f";;{name} ({' '.join('*' + e for e in exts)})" for name, exts in codec_write_formats())
    return tr(SAVE_FILTER).replace(webp, webp + extra, 1)


class FileError(Exception):
    pass


def _png_bytes(img: QImage) -> bytes:
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    buf.close()
    return bytes(ba)


def _pil_to_qimage(im: Image.Image) -> QImage:
    return ops.rgba_to_qimage(np.asarray(im.convert("RGBA")))


def read_image(path: str) -> QImage:
    """A flat image through Pillow, otherwise through Qt; a null image if neither can read it."""
    return _read_image(path)[0]


def _read_image(path: str):
    """(image, exif, icc)"""
    try:
        with Image.open(path) as im:
            exif, icc = metadata.read(im)
            return _pil_to_qimage(ImageOps.exif_transpose(im)), exif, icc
    except Exception:
        reader = QImageReader(path)
        reader.setAutoTransform(True)  # upright: newer HEIC plugins leave the rotation of the phone to the program
        img = reader.read()
        if img.isNull():
            return img, None, None
        # Qt does not pass on the EXIF block
        return img.convertToFormat(ops.FMT), None, metadata.rgb_profile(bytes(img.colorSpace().iccProfile()))


def _save_with_qt(arr, path, ext, quality, icc=None):
    writer = QImageWriter(path, ext[1:].encode())
    writer.setQuality(quality)
    img = ops.rgba_to_qimage(arr)
    if arr[..., 3].min() == 255:
        img = img.convertToFormat(QImage.Format.Format_RGB32)
    if icc:
        img.setColorSpace(QColorSpace.fromIccProfile(icc))
    if not writer.write(img):
        raise OSError(writer.errorString())
    # some versions of libheif garble images with a side below 64 pixels: report that instead of keeping the file
    size = QImageReader(path, ext[1:].encode()).size()
    if size.isValid() and size != img.size():
        raise OSError(tr("Het opgeslagen bestand kon niet worden gecontroleerd."))


def load(path: str) -> Document:
    ext = os.path.splitext(path)[1].lower()
    if ext == ".ora":
        return load_ora(path)
    if ext in PSP_EXT:
        from . import psp
        try:
            return psp.load(path)
        except psp.PspError as e:
            raise FileError(str(e))
    img, exif, icc = _read_image(path)
    if img.isNull():
        if ext in CODEC_READ and not can_read(ext):
            raise FileError(_no_codec(ext))
        raise FileError(f"Kan {os.path.basename(path)} niet openen.")
    doc = Document(img.width(), img.height())
    doc.layers[0].image = img
    doc.exif, doc.icc = exif, icc
    doc.exif_unread = exif is None and metadata.unread(path, ext)
    if img.hasAlphaChannel() and ops.qimage_to_rgba(img)[..., 3].min() < 255:
        from .document import raster_name
        doc.layers[0].name = raster_name(1)
    doc.path = path
    return doc


def save(doc: Document, path: str, quality=90):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".ora":
        save_ora(doc, path)
        return []
    if ext in (".pspimage", ".psp"):
        from . import psp
        return psp.save(doc, path)
    flat = doc.flattened()
    arr = ops.qimage_to_rgba(flat)
    if ext == ".gif":
        save_gif(path, gif_image(arr))
        return
    im = Image.fromarray(arr, "RGBA")
    if ext in (".jpg", ".jpeg", ".jpe", ".bmp"):
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[3])
        im = bg
    kwargs = metadata.save_args(doc, ext)
    if ext in WITH_QUALITY:
        kwargs["quality"] = quality
    if ext in (".tif", ".tiff"):
        kwargs["compression"] = "tiff_lzw"
    if ext == ".png":  # compression from the file formats preferences
        from PySide6.QtCore import QSettings
        kwargs["compress_level"] = int(QSettings("PixelPickle", "PixelPickle").value("png_compress", 6))
    codec = ext in CODEC_READ
    if codec and arr[..., 3].min() == 255:  # no alpha plane when nothing is transparent
        im = im.convert("RGB")
    tmp = path + ".tmp"
    try:
        if codec and not _pillow_has(ext, Image.SAVE):
            if not can_write(ext):  # never write another format under this name
                raise FileError(f"Kan {os.path.basename(path)} niet opslaan: dit systeem heeft geen ondersteuning voor {ext}.")
            _save_with_qt(arr, tmp, ext, quality, kwargs.get("icc_profile"))
        else:
            fmt = Image.registered_extensions().get(ext, "PNG")
            try:
                im.save(tmp, format=fmt, **kwargs)
            except Exception:
                if "exif" not in kwargs:
                    raise
                del kwargs["exif"]  # the image matters more than its photo data
                im.save(tmp, format=fmt, **kwargs)
        os.replace(tmp, path)
    except Exception as e:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise FileError(str(e))


def save_ora(doc: Document, path: str):
    import json
    root = ET.Element("image", w=str(doc.w), h=str(doc.h), version="0.0.3")
    tmp = path + ".tmp"
    counter = [0]
    with zipfile.ZipFile(tmp, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "image/openraster", compress_type=zipfile.ZIP_STORED)

        def common(el, l):
            el.set("name", l.name)
            el.set("opacity", f"{l.opacity:.3f}")
            el.set("visibility", "visible" if l.visible else "hidden")
            el.set("composite-op", BLEND_MODES[l.mode][2])
            if l.lock_alpha:
                el.set("pixelpickle-lock-alpha", "1")
            if l.link_set:
                el.set("pixelpickle-link-set", str(l.link_set))
            if l.vector is not None:
                el.set("pixelpickle-vector", json.dumps(l.vector))
            if ranges_active(l.blend_ranges):
                el.set("pixelpickle-blend-ranges", json.dumps({k: [list(a), list(b)] for k, (a, b) in l.blend_ranges.items()}))

        def emit(parent, group):
            for l in reversed(doc.children(group)):  # OpenRaster: topmost first
                if l.kind == "group":
                    st = ET.SubElement(parent, "stack")
                    common(st, l)
                    if l.collapsed:
                        st.set("pixelpickle-collapsed", "1")
                    emit(st, l)
                    continue
                src = f"data/layer{counter[0]}.png"
                counter[0] += 1
                el = ET.SubElement(parent, "layer", src=src, x="0", y="0")
                common(el, l)
                if l.kind == "mask":
                    el.set("pixelpickle-mask", "1")
                if l.adjust is not None:
                    el.set("pixelpickle-adjust", json.dumps([l.adjust[0], l.adjust[1]]))
                z.writestr(src, _png_bytes(l.image), compress_type=zipfile.ZIP_STORED)
        emit(ET.SubElement(root, "stack"), None)
        # alpha channels: as a grayscale PNG next to the layers (other programs skip them)
        chans = []
        for i, (name, _) in enumerate(doc.channels):
            src = f"pixelpickle/channel{i}.png"
            arr = np.ascontiguousarray(doc.channel_mask(i))
            buf = io.BytesIO()
            Image.fromarray(arr, "L").save(buf, "PNG")
            z.writestr(src, buf.getvalue(), compress_type=zipfile.ZIP_STORED)
            chans.append({"name": name, "src": src})
        if chans:
            root.set("pixelpickle-channels", json.dumps(chans))
        z.writestr("stack.xml", ET.tostring(root, encoding="utf-8", xml_declaration=True),
                   compress_type=zipfile.ZIP_DEFLATED)
        for name, data in ((ORA_EXIF, metadata.exif_for(doc)), (ORA_ICC, doc.icc)):
            if data:
                z.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)
        flat = doc.flattened()
        z.writestr("mergedimage.png", _png_bytes(flat), compress_type=zipfile.ZIP_STORED)
        thumb = flat.scaled(256, 256, Qt.AspectRatioMode.KeepAspectRatio)
        z.writestr("Thumbnails/thumbnail.png", _png_bytes(thumb), compress_type=zipfile.ZIP_STORED)
    os.replace(tmp, path)


def _attr(el, name, default=None):
    """Custom OpenRaster attribute (pixelpickle-...)."""
    v = el.get("pixelpickle-" + name)
    return default if v is None else v


def load_ora(path: str) -> Document:
    import json
    ops_by_name = {m[2]: i for i, m in enumerate(BLEND_MODES)}
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("stack.xml"))
        w, h = int(root.get("w")), int(root.get("h"))
        doc = Document(w, h, None)
        names = z.namelist()
        doc.exif = z.read(ORA_EXIF) if ORA_EXIF in names else None
        doc.icc = metadata.rgb_profile(z.read(ORA_ICC)) if ORA_ICC in names else None
        layers = []  # top to bottom, as in the file

        def props(el, lay):
            lay.opacity = float(el.get("opacity", 1))
            lay.visible = el.get("visibility", "visible") != "hidden"
            lay.mode = ops_by_name.get(el.get("composite-op", "svg:src-over"), 0)
            lay.lock_alpha = _attr(el, "lock-alpha") == "1"
            lay.link_set = int(_attr(el, "link-set", 0))
            vec = _attr(el, "vector")
            if vec:
                try:
                    lay.vector = json.loads(vec)
                except ValueError:
                    lay.vector = None
            br = _attr(el, "blend-ranges")
            if br:
                try:
                    lay.blend_ranges = {k: (tuple(v[0]), tuple(v[1])) for k, v in json.loads(br).items()}
                except (ValueError, TypeError, IndexError):
                    lay.blend_ranges = None

        def walk(stack, group, dx=0, dy=0):
            for el in stack:
                if el.tag == "stack":
                    g = Layer(el.get("name", "Groep"), new_image(w, h))
                    g.kind = "group"
                    g.group = group
                    g.collapsed = _attr(el, "collapsed") == "1"
                    props(el, g)
                    layers.append(g)
                    walk(el, g, dx + int(float(el.get("x", 0))), dy + int(float(el.get("y", 0))))
                elif el.tag == "layer":
                    with Image.open(io.BytesIO(z.read(el.get("src")))) as im:
                        part = _pil_to_qimage(im)
                    img = new_image(w, h)
                    p = QPainter(img)
                    p.drawImage(dx + int(float(el.get("x", 0))), dy + int(float(el.get("y", 0))), part)
                    p.end()
                    lay = Layer(el.get("name", "Laag"), img)
                    props(el, lay)
                    lay.group = group
                    if _attr(el, "mask") == "1":
                        lay.kind = "mask"
                    if _attr(el, "adjust"):
                        cid, prm = json.loads(_attr(el, "adjust"))
                        lay.adjust = (cid, {k: (tuple(v) if isinstance(v, list) and len(v) == 3 and not isinstance(v[0], list) else v)
                                            for k, v in prm.items()})
                    layers.append(lay)
        walk(root.find("stack"), None)
        try:
            chans = json.loads(root.get("pixelpickle-channels") or "[]")
        except ValueError:
            chans = []
        for c in chans:
            try:
                with Image.open(io.BytesIO(z.read(c["src"]))) as im:
                    g = im.convert("L")
                    if g.size != (w, h):
                        g = g.resize((w, h))
                    doc.channels.append((str(c["name"]), Document._channel_image(np.asarray(g, np.uint8))))
            except (KeyError, OSError, TypeError):
                continue  # skip a damaged channel, the image itself loads fine
    if not any(l.kind != "group" for l in layers):
        raise FileError("Leeg OpenRaster bestand.")
    doc.layers = list(reversed(layers))
    doc.active = len(doc.layers) - 1
    doc.normalize()
    doc.active = len(doc.layers) - 1
    doc.raster_counter = len(doc.layers)
    doc.path = path
    return doc


# ---------------------------------------------------------------- GIF with transparency
def gif_image(rgba: np.ndarray, sel: np.ndarray | None = None, transparency=1, match_color=(255, 255, 255),
              match_tol=0, partial=0, threshold=128, blend_color=(255, 255, 255), colors=256, dither=True):
    """Build a P-mode Pillow image for GIF.
    transparency: 0 none, 1 existing transparency, 2 inside selection, 3 outside selection, 4 color.
    partial: 0 threshold, 1 blend with color (for half transparent pixels)."""
    a = rgba.astype(np.float32)
    alpha = a[..., 3]
    if partial == 1:
        k = alpha[..., None] / 255
        rgb = a[..., :3] * k + np.array(blend_color, np.float32) * (1 - k)
        if transparency == 1:
            transparent = alpha == 0
        else:
            transparent = np.zeros(alpha.shape, bool)
    else:
        rgb = a[..., :3]
        transparent = alpha < threshold if transparency == 1 else np.zeros(alpha.shape, bool)
        if transparency != 1:  # no transparency chosen: flatten onto the blend color
            k = alpha[..., None] / 255
            rgb = rgb * k + np.array(blend_color, np.float32) * (1 - k)
    if transparency == 2 and sel is not None:
        transparent = sel > 127
    elif transparency == 3 and sel is not None:
        transparent = sel <= 127
    elif transparency == 4:
        transparent = np.abs(rgb - np.array(match_color, np.float32)).max(axis=-1) <= match_tol * 1.275
    im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")
    want = max(2, min(256, colors)) - (1 if transparent.any() else 0)
    q = im.quantize(colors=want, method=Image.Quantize.MEDIANCUT,
                    dither=Image.Dither.FLOYDSTEINBERG if dither else Image.Dither.NONE)
    if transparent.any():
        idx = np.array(q)
        idx[transparent] = want
        pal = q.getpalette()[: want * 3] + [0, 0, 0]
        q = Image.fromarray(idx.astype(np.uint8), "P")
        q.putpalette(pal)
        q.info["transparency"] = want
    return q


def save_gif(path, q: Image.Image, interlace=False):
    tmp = path + ".tmp"
    kw = {"interlace": interlace}
    if "transparency" in q.info:
        kw["transparency"] = q.info["transparency"]
    q.save(tmp, format="GIF", **kw)
    os.replace(tmp, path)
