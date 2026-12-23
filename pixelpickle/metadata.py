"""Photo data (EXIF) and color profile (ICC): read when opening, kept with the document, written when saving."""
import re

from PIL import Image

EXIF_IFD, GPS_IFD, INTEROP_IFD = 0x8769, 0x8825, 0xA005
WIDTH, HEIGHT, MAKER_NOTE = 0xA002, 0xA003, 0x927C
# What describes the photo. Tags about the storage of the original file (strips, thumbnail, orientation) are
# left out: they no longer apply, and the image is already upright after opening.
KEEP = (270, 271, 272, 282, 283, 296, 305, 306, 315, 316, 18246, 33432, 40091, 40092, 40093, 40094, 40095)
FORMATS = {".jpg", ".jpeg", ".jpe", ".png", ".webp", ".tif", ".tiff", ".heic", ".heif", ".avif"}
JPEG_MAX = 65500  # JPEG stores EXIF in one block of at most 64 kB
ALL, NO_LOCATION, NONE = range(3)


def mode() -> int:
    """The preference: keep everything, keep all but the location, or leave out."""
    from PySide6.QtCore import QSettings
    try:
        return int(QSettings("PixelPickle", "PixelPickle").value("exif_mode", ALL))
    except (TypeError, ValueError):
        return ALL


def rgb_profile(icc):
    """The profile if it describes RGB colors, otherwise None (the pixels are always RGB after opening)."""
    return bytes(icc) if icc and len(icc) > 128 and icc[16:20] == b"RGB " else None


def _pack(base, ifds) -> bytes:
    exif = Image.Exif()
    for tag, value in base.items():
        exif[tag] = value
    for ifd, values in ifds.items():
        if values:
            exif[ifd] = dict(values)
    return exif.tobytes() if len(exif) else b""


def _unpack(data):
    exif = Image.Exif()
    exif.load(data)
    return ({t: exif[t] for t in KEEP if t in exif},
            {i: {t: v for t, v in exif.get_ifd(i).items() if t != INTEROP_IFD} for i in (EXIF_IFD, GPS_IFD)})


def read(im):
    """(exif, icc) of an opened Pillow image, each None when absent. Damaged data never stops the opening."""
    try:
        src = im.getexif()
        base = {t: src[t] for t in KEEP if t in src}
        ifds = {i: {t: v for t, v in src.get_ifd(i).items() if t != INTEROP_IFD} for i in (EXIF_IFD, GPS_IFD)}
        exif = _pack(base, ifds) or None
    except Exception:
        exif = None
    return exif, rgb_profile(im.info.get("icc_profile"))


def unread(path, ext) -> bool:
    """Whether a file that gave no EXIF does contain it (read through Qt, which does not pass it on)."""
    try:
        with open(path, "rb") as f:
            if ext == ".jxl":
                return b"Exif" in f.read()
            if ext in (".heic", ".heif", ".avif"):  # an item of the type Exif in the index (some phones put it last)
                return re.search(rb"infe.{8}(..)?Exif", f.read(), re.S) is not None
    except OSError:
        pass
    return False


def lost(doc, saved) -> bool:
    """Whether the date or location of doc is missing in the saved file, apart from what the preference leaves out."""
    if mode() == NONE:
        return False
    if doc.exif_unread:
        return True
    expected = exif_for(doc)
    if not expected:
        return False

    def facts(data):
        base, ifds = _unpack(data)
        return {"date": 306 in base or 0x9003 in ifds[EXIF_IFD], "location": bool(ifds[GPS_IFD])}
    want, got = facts(expected), facts(saved.exif) if saved.exif else {}
    return any(present and not got.get(k) for k, present in want.items())


def exif_for(doc, ext=None):
    """The EXIF block to write for this document according to the preference, or None."""
    data, keep = getattr(doc, "exif", None), mode()
    if not data or keep == NONE:
        return None
    try:
        base, ifds = _unpack(data)
        if keep == NO_LOCATION:
            ifds.pop(GPS_IFD)
            ifds[EXIF_IFD].pop(MAKER_NOTE, None)  # some brands repeat the location in there
        for tag, size in ((WIDTH, doc.w), (HEIGHT, doc.h)):  # cropping and resizing change these
            if tag in ifds[EXIF_IFD]:
                ifds[EXIF_IFD][tag] = size
        if ext in (".tif", ".tiff"):  # libtiff (LZW) only takes the basic tags: camera, date, author
            ifds = {}
        out = _pack(base, ifds)
        if ext in (".jpg", ".jpeg", ".jpe") and len(out) > JPEG_MAX:
            ifds[EXIF_IFD].pop(MAKER_NOTE, None)
            out = _pack(base, ifds)
            if len(out) > JPEG_MAX:
                return None
        return out or None
    except Exception:  # never let the photo data get in the way of saving the image itself
        return None


def save_args(doc, ext) -> dict:
    """Arguments for Pillow's save() that write the photo data and color profile, for formats that hold them."""
    out = {}
    if ext in FORMATS:
        exif, icc = exif_for(doc, ext), getattr(doc, "icc", None)
        if exif:
            out["exif"] = exif
        if icc:
            out["icc_profile"] = icc
    return out


def copy(source, target):
    target.exif, target.icc = source.exif, source.icc
