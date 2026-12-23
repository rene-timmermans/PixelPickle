"""Per-job printer choices and image corrections for the WYSIWYG print view."""
from dataclasses import dataclass
import json
from pathlib import Path
import sys

from PIL import Image, ImageEnhance
import numpy as np
from PySide6.QtCore import QProcess, QTimer, Signal
from PySide6.QtPrintSupport import QPrintEngine
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QLabel,
                               QSpinBox, QVBoxLayout)

from . import i18n, imageops
from .i18n import tr
from .printdriver import media_key, option_kind


@dataclass(frozen=True)
class PrintColors:
    grayscale: bool = False
    brightness: int = 0
    contrast: int = 0
    saturation: int = 0

    def apply(self, image):
        if self == PrintColors():
            return image
        rgba = imageops.qimage_to_rgba(image)
        # Work in strips to bound the temporary memory for full-resolution photos.
        for top in range(0, len(rgba), 128):
            strip = rgba[top:top + 128]
            if self.grayscale:
                strip[:] = imageops.adj_grayscale(strip)
            elif self.saturation:
                rgb = Image.fromarray(strip[:, :, :3])
                strip[:, :, :3] = np.asarray(ImageEnhance.Color(rgb).enhance(1 + self.saturation / 100))
            if self.brightness or self.contrast:
                strip[:] = imageops.adj_brightness_contrast(strip, self.brightness, self.contrast)
        return imageops.rgba_to_qimage(rgba)


def apply_driver_options(printer, options):
    """Apply choices only to this job. Fail visibly if a backend rejects the CUPS options."""
    if options.get("qt-resolution"):
        dpi = int(options["qt-resolution"])
        printer.setResolution(dpi)
        if printer.resolution() != dpi:
            return False
    cups = {k: v for k, v in options.items() if k != "qt-resolution"}
    if not cups:
        return True
    # Qt 6 qcups_p.h: the same job property used by Qt's Unix print dialog.
    key = QPrintEngine.PrintEnginePropertyKey(0xfe00)
    engine = printer.printEngine()
    existing = engine.property(key) or []
    merged = dict(zip(existing[::2], existing[1::2]))
    merged.update(cups)
    values = [value for pair in merged.items() for value in pair]
    engine.setProperty(key, values)
    return engine.property(key) == values


def media_modes(choices):
    """Split a combined driver preset only if its labels and IDs agree on the media groups."""
    groups = {}
    prefixes = {}
    for label, value in choices:
        paper, dash, quality = label.rpartition("-")
        prefix, sep, suffix = value.replace("-", "_").rpartition("_")
        paper, quality = paper.strip(), quality.strip()
        if not (paper and dash and quality and prefix and sep and suffix):
            return {}
        if prefixes.setdefault(paper, prefix) != prefix:
            return {}
        grades = groups.setdefault(paper, {})
        if quality in grades:
            return {}
        grades[quality] = value
    if len(set(prefixes.values())) != len(groups) or not any(len(modes) > 1 for modes in groups.values()):
        return {}
    return groups


def paper_label(label):
    standard = {"auto": "Automatisch", "stationery": "Gewoon papier", "photographic": "Fotopapier",
                "photographicglossy": "Glanzend fotopapier", "photopaperglossy": "Glanzend fotopapier",
                "photographicmatte": "Mat fotopapier", "photographicsemigloss": "Halfglanzend fotopapier",
                "photographicsatin": "Satijnglans fotopapier", "envelope": "Envelop"}
    name = standard.get(media_key(label))
    return tr(name) if name else label


class AdvancedPrintDialog(QDialog):
    colorsChanged = Signal(object)

    def __init__(self, parent, setup, colors, options, monochrome):
        super().__init__(parent)
        self.setWindowTitle(tr("Geavanceerde instellingen"))
        self.saved_options = options
        self.options_loaded = False
        self.boxes = {}
        self.edited = set()
        group = QGroupBox(tr("Papier en kwaliteit"))
        self.driver = QFormLayout(group)
        self.driver.addRow(tr("Printer:"), QLabel(setup.printer_name or tr("Opslaan als PDF")))
        self.status = QLabel()
        form = QFormLayout()
        self.gray = QCheckBox(tr("Grijswaarden"))
        self.gray.setChecked(colors.grayscale)
        self.gray.setEnabled(not monochrome)
        form.addRow(self.gray)
        self.fields = []
        for label, value in ((tr("Helderheid"), colors.brightness), (tr("Contrast"), colors.contrast),
                             (tr("Verzadiging"), colors.saturation)):
            field = QSpinBox()
            field.setRange(-100, 100)
            field.setValue(value)
            field.setKeyboardTracking(False)
            field.valueChanged.connect(self._colors_changed)
            self.fields.append(field)
            form.addRow(label, field)
        self.gray.toggled.connect(self._colors_changed)
        self.fields[-1].setEnabled(not colors.grayscale)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        self.driver.addRow(self.status)
        layout.addWidget(group)
        layout.addLayout(form)
        layout.addWidget(buttons)
        self.setMinimumWidth(390)
        self.status.setWordWrap(True)
        self.status.hide()
        self.resolutions = []
        self.system_properties = None
        if setup.info is None:
            self.status.setText(tr("Kies een printer in de afdrukweergave om de papiersoort en afdrukkwaliteit in te stellen."))
            self.status.show()
            return
        self.resolutions = sorted(set(d for d in setup.info.supportedResolutions() if d > 0))
        if sys.platform.startswith("linux"):
            self.status.setText(tr("Printeropties ophalen…"))
            self.status.show()
            self.lookup = QProcess(self)
            self.lookup.finished.connect(self._loaded)
            self.lookup.errorOccurred.connect(self._lookup_error)
            self.timeout = QTimer(self, singleShot=True)
            self.timeout.timeout.connect(self.lookup.kill)
            self.timeout.start(5000)
            self.lookup.start(sys.executable, ["-I", str(Path(__file__).with_name("printdriver.py")),
                                               setup.printer_name, i18n.language()])
        else:
            self._show_options([])
            if sys.platform == "win32":
                self.system_properties = QCheckBox(tr("Papiersoort en kwaliteit kiezen bij het afdrukken"))
                self.system_properties.setChecked(bool(options.get("system-properties")))
                self.driver.addRow(self.system_properties)
                self.status.setText(tr("Via Printereigenschappen in het Windows-afdrukvenster kies je de papiersoort en kwaliteitsstand."))
                self.status.show()

    def done(self, result):
        if hasattr(self, "lookup") and self.lookup.state() != QProcess.ProcessState.NotRunning:
            self.timeout.stop()
            self.lookup.finished.disconnect(self._loaded)
            self.lookup.kill()
            self.lookup.waitForFinished(500)
        super().done(result)

    def _loaded(self, code, status):
        self.timeout.stop()
        try:
            options = json.loads(bytes(self.lookup.readAllStandardOutput())) if code == 0 else []
        except ValueError:
            options = []
        self._show_options(options)

    def _lookup_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.timeout.stop()
            self._show_options([])

    def _show_options(self, options):
        self.options_loaded = True
        split = {key: media_modes(choices) for key, _, choices, _ in options if option_kind(key) == "media-type"}
        if not any(option_kind(key) == "printer-resolution" for key, _, _, _ in options) and self.resolutions:
            choices = [(f"{d} dpi", str(d)) for d in self.resolutions]
            options = [*options, ("qt-resolution", tr("Afdrukresolutie"), choices, None)]
        self.status.setVisible(not options)
        if not options:
            self.status.setText(tr("De printer gebruikt zijn standaardkwaliteit."))
        order = {"media-type": 0, "print-quality": 1, "printer-resolution": 2}
        for key, label, choices, default in sorted(options, key=lambda opt: order[option_kind(opt[0])]):
            if split.get(key):
                self._combined(key, split[key], default)
                continue
            if key == "print-quality" and any(split.values()) and len(choices) == 1:
                continue  # CUPS often reports only "normal" in addition to the driver's actual presets.
            kind = option_kind(key)
            if kind == "print-quality":
                label = tr("Afdrukkwaliteit")
                if key == "print-quality":
                    names = {"3": tr("Conceptkwaliteit"), "4": tr("Normaal"), "5": tr("Hoog")}
                    choices = [(names.get(value, text), value) for text, value in choices]
                elif key == "cupsPrintQuality":  # CUPS names these in English only.
                    names = {"Draft": tr("Conceptkwaliteit"), "Normal": tr("Normaal"), "High": tr("Hoog")}
                    choices = [(names.get(value, text) if text == value else text, value) for text, value in choices]
            elif kind == "media-type":
                label = tr("Papiersoort")
                choices = [(paper_label(text), value) for text, value in choices]
            else:
                label = tr("Afdrukresolutie")
                if key == "printer-resolution":
                    choices = [(text.replace("x", " × ").replace("dpi", " dpi").replace("dpcm", " dpcm"), value)
                               for text, value in choices]
            box = QComboBox()
            if len(choices) > 1:
                box.addItem(tr("Printerstandaard"), None)
            for text, value in choices:
                box.addItem(text, value)
            box.setCurrentIndex(max(0, box.findData(self.saved_options.get(key, default))))
            box.setEnabled(len(choices) > 1)
            box.currentIndexChanged.connect(lambda _, k=key: self.edited.add(k))
            self.driver.addRow(label, box)
            self.boxes[key] = box
        self.adjustSize()

    def _combined(self, key, groups, default):
        paper, quality = QComboBox(), QComboBox()
        self.media_box = paper
        self.boxes[key] = quality
        paper.addItem(tr("Printerstandaard"), None)
        selected = self.saved_options.get(key, default)
        for name, grades in groups.items():
            paper.addItem(paper_label(name), name)
            if selected in grades.values():
                paper.setCurrentIndex(paper.count() - 1)

        def fill_quality():
            previous = quality.currentText()
            quality.clear()
            grades = groups.get(paper.currentData(), {})
            for grade, value in grades.items():
                quality.addItem(grade, value)
            if grades:
                quality.setCurrentIndex(max(0, quality.findText(previous)))
            else:
                quality.addItem(tr("Printerstandaard"), None)
            quality.setEnabled(len(grades) > 1)

        fill_quality()
        idx = quality.findData(selected)
        if idx >= 0:
            quality.setCurrentIndex(idx)
        paper.currentIndexChanged.connect(fill_quality)
        paper.currentIndexChanged.connect(lambda: self.edited.add(key))
        quality.currentIndexChanged.connect(lambda: self.edited.add(key))
        self.driver.addRow(tr("Papiersoort"), paper)
        self.driver.addRow(tr("Afdrukkwaliteit"), quality)

    def options(self):
        if not self.options_loaded:
            return self.saved_options.copy()
        selected = {key: box.currentData() for key, box in self.boxes.items()
                    if (key in self.saved_options or key in self.edited) and box.currentData() is not None}
        if self.system_properties is not None and self.system_properties.isChecked():
            selected["system-properties"] = True
        return selected

    def colors(self):
        return PrintColors(self.gray.isChecked(), *(f.value() for f in self.fields))

    def _colors_changed(self):
        self.fields[-1].setEnabled(not self.gray.isChecked())
        self.colorsChanged.emit(self.colors())
