#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""The pictures for the README and the store: docs/img/main.png, templates.png, approve.png, check.png.

    PSHEETS_ENGINE=... QT_QPA_PLATFORM=offscreen python3 tools/make-screenshots.py

Every picture is of the real window with believable content of Sheets' own (a template), in the
Modern look. Nothing in them belongs to anyone else.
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

from PySide6.QtGui import QFontDatabase  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from phosphor_sheets import plan  # noqa: E402
from phosphor_sheets.engine import lok  # noqa: E402
from phosphor_sheets.ui import dialogs, helper, theme  # noqa: E402
from phosphor_sheets.ui.main_window import MainWindow  # noqa: E402

app = QApplication(sys.argv)
for folder in (lok.FONT_DIR, lok.engine_fonts()):
    for font in sorted(folder.glob("*.[to]tf")):
        QFontDatabase.addApplicationFont(str(font))
app.setStyleSheet(theme.stylesheet() + dialogs.style())
lok.start()
w = MainWindow()
w.resize(1320, 820)
w.show()
OUT = ROOT / "docs" / "img"


def spin(seconds=0.4):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


w.start_blank()
w.new_from_template("Monthly budget")
w.canvas.go("B9:C18")
spin(1.0)
w.grab().save(str(OUT / "main.png"))

pick = helper.TemplatePicker(w)
pick.groups.setCurrentRow(2)
pick.list.setCurrentRow(4)
pick.show()
spin(0.6)
pick.grab().save(str(OUT / "templates.png"))
pick.reject()

edits = plan.tidy([{"do": "set_cells", "cells": ["F8: Share of spending"]}, {"do": "fill_formula", "range": "F9:F18", "formula": "=C9/$C$19"},
                   {"do": "format", "range": "F9:F18", "number": "percent", "decimals": 1},
                   {"do": "set_cells", "cells": ["A23: With sales tax", "B23: =C19*1.0725"]}, {"do": "delete_rows", "row": 16}])
ask = helper.Proposal(edits, w.book.read(), "Budget", "Phosphor Local AI", "Each expense as a share of the total, and the total with tax.", parent=w)
ask.show()
spin(0.6)
ask.grab().save(str(OUT / "approve.png"))
ask.reject()

w.book.set_cells([("D12", "20"), ("C21", "=C19/0")])
w.canvas.reset()
w.check()
w.canvas.go("D12")
spin(0.8)
w.grab().save(str(OUT / "check.png"))
os._exit(0)
