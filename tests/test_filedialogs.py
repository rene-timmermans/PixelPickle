"""File dialogs: title and file types appear in the chosen language, in every language:
QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_filedialogs.py"""
import json
import os
import re
import sys
import tempfile
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication, QFileDialog, QLineEdit  # noqa: E402

app = QApplication(sys.argv)
from pixelpickle import dialogs, fileio, i18n, materials  # noqa: E402
from pixelpickle.document import Document  # noqa: E402
from pixelpickle.mainwindow import MainWindow  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pixelpickle", "data")
calls = []


def fake(empty):
    return staticmethod(lambda parent, title="", folder="", *rest: (calls.append((title, *rest)), empty)[1])


QFileDialog.getOpenFileName = fake(("", ""))
QFileDialog.getOpenFileNames = fake(([], ""))
QFileDialog.getSaveFileName = fake(("", ""))
QFileDialog.getExistingDirectory = fake("")
dialogs.GifExportDialog.exec = lambda self: True  # its options come before the file dialog

w = MainWindow(); w.show()
doc = Document(40, 30); w.add_document(doc); app.processEvents()


def ask(what, *expected):
    """Run one command and compare the texts its file dialog got with the expected Dutch ones."""
    calls.clear(); what()
    assert len(calls) == 1, calls
    want = tuple(catalog.get(t, t) for t in expected)
    got = tuple(re.sub(r" \*\.(heic|heif|avif|jxl)|;;(HEIC|AVIF) \([^)]*\)", "", t) for t in calls[0])
    assert got[:len(want)] == want, (lang, got, want)
    return calls[0]


for lang, _ in i18n.LANGUAGES:
    i18n.load(lang)
    catalog = {}
    if lang != "nl":
        with open(os.path.join(DATA, f"lang_{lang}.json"), encoding="utf-8") as f:
            catalog = json.load(f)
        assert catalog["Openen"] != "Openen" and catalog[fileio.OPEN_FILTER] != fileio.OPEN_FILTER
    ask(w.file_open, "Openen", fileio.OPEN_FILTER)
    ask(lambda: w.save_doc(doc, ask=True), "Opslaan als", fileio.SAVE_FILTER)
    # the preselected file type must be one of the list, or Qt ignores it
    doc.layers.append(doc.layers[0])
    title, types, chosen = ask(lambda: w.save_doc(doc, ask=True), "Opslaan als", fileio.SAVE_FILTER)
    assert chosen in types.split(";;") and "*.ora" in chosen, (lang, chosen)
    doc.layers.pop()
    ask(w.export_gif, "GIF exporteren")
    images = catalog.get("Afbeeldingen", "Afbeeldingen") + " ("
    assert ask(w.load_mask, "Masker laden vanaf schijf")[1].startswith(images)
    assert ask(lambda: materials.MaterialDialog._pat_from_file(w), "Patroon laden")[1].startswith(images)
    batch = dialogs.BatchDialog(w)
    ask(batch._add, "Bestanden toevoegen", fileio.OPEN_FILTER)
    ask(batch._browse, "Map kiezen")
    same = "Zelfde map als het origineel"
    assert batch.outdir.placeholderText() == catalog.get(same, same)
    ask(dialogs.BatchRenameDialog(w)._add, "Bestanden toevoegen")
    ask(lambda: dialogs.FileLocationsDialog(w)._browse(QLineEdit()), "Map kiezen")
    print("ok", lang)
i18n.load("nl")
doc.set_modified(False)
print("ALL OK")
