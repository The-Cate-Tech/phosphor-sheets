#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""The pictures in the template window: src/phosphor_sheets/assets/templates/NAME.png.

    PYTHONPATH=src PSHEETS_ENGINE=... QT_QPA_PLATFORM=offscreen python3 tools/make-template-pictures.py [WORDS...]

Each is the real sheet, painted by the real grid. Run it after changing how a template looks; with
words, only for the templates whose names hold them.
"""

import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
for name in ("CONFIG", "STATE", "DATA", "RUNTIME"):
    os.environ[f"XDG_{name}_{'DIR' if name == 'RUNTIME' else 'HOME'}"] = tempfile.mkdtemp(prefix="psheets-shots-")

from PIL import Image  # noqa: E402  (pip install pillow; only this tool needs it)
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QFontDatabase, QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from phosphor_sheets import templates  # noqa: E402
from phosphor_sheets.engine import lok  # noqa: E402
from phosphor_sheets.ui import dialogs, theme  # noqa: E402
from phosphor_sheets.ui.main_window import MainWindow  # noqa: E402

app = QApplication(sys.argv)
for folder in (lok.FONT_DIR, lok.engine_fonts()):
    for font in sorted(folder.glob("*.[to]tf")):
        QFontDatabase.addApplicationFont(str(font))
app.setStyleSheet(theme.stylesheet() + dialogs.style())
lok.start()
w = MainWindow()
w.show()
w.start_blank()
templates.PICTURES.mkdir(parents=True, exist_ok=True)
asked = [a.lower() for a in sys.argv[1:]]
for t in templates.ordered():
    if asked and not any(a in t.name.lower() for a in asked):
        continue
    w._modified = False
    w._drop_book()
    from phosphor_sheets.book import Book
    w._set_book(Book(templates.open_document(t.name)))
    wide = sum(x * 0.2 + 0.15 for x in t.sheets()[0].widths) * 37.8 + 50      # the first sheet's width in pixels at 100%
    width = int(min(1000, max(620, wide)))
    w.resize(width + 12, int(width * 0.66) + 210)
    w.canvas.go("A1")
    end = time.time() + 0.5
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)
    w.canvas.cursor = None                                                      # no cursor in the picture
    w.canvas._fill_handle = None
    shot = w.canvas.viewport().grab().toImage().copy(0, 0, width, int(width * 0.66))
    shot = shot.scaledToWidth(880, Qt.SmoothTransformation).convertToFormat(QImage.Format_RGB888)
    shot.save(str(templates.picture(t)), "PNG")
    with Image.open(templates.picture(t)) as full:                              # 64 colours of its own: a quarter of the size
        small = full.quantize(64, dither=Image.Dither.NONE)
    small.save(templates.picture(t), optimize=True)
    print(t.name, templates.picture(t).stat().st_size // 1024, "KB")
os._exit(0)
