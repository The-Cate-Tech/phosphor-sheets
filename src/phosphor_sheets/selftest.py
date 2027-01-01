# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""`phosphor-sheets --selftest`: is this installation whole? Makes a workbook, changes it through
the same edits a model may propose, saves it in every format and reads each file back. Uses a
throwaway profile; no window, no network."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path


def run() -> int:
    failed = 0

    def check(what: str, ok, seen="") -> None:
        nonlocal failed
        failed += not ok
        print(("ok    " if ok else "FAIL  ") + what + (f"\n      {seen}" if seen and not ok else ""), flush=True)

    from .engine import lok                 # before the folders are swapped: it knows where the engine is

    os.environ["PSHEETS_ENGINE"] = lok.find_engine()
    with tempfile.TemporaryDirectory(prefix="psheets-selftest-") as d:
        for name in ("CONFIG", "STATE", "DATA"):
            os.environ[f"XDG_{name}_HOME"] = str(Path(d, name))
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from . import checks, functions, opening, plan, templates, tools
        from .book import Book

        check("the window's libraries load", __import__("importlib").import_module("phosphor_sheets.ui.main_window"))
        lok.start(str(Path(d, "profile")))
        book = Book.new()
        check("a blank workbook", book.doc.is_spreadsheet() and book.sheet_names() == ["Sheet1"])
        book.set_cells([("A1", "Name"), ("B1", "Amount"), ("A2", "Rent"), ("B2", "1200"), ("A3", "Food"), ("B3", "450"), ("A4", "Fuel"), ("B4", "90")])
        edits = plan.tidy([{"do": "set_cells", "cells": ["A5: Total", "B5: =SUM(B2:B4)", "C1: Share"]}, {"do": "fill_formula", "range": "C2:C4", "formula": "=B2/$B$5"},
                           {"do": "format", "range": "B2:B5", "number": "currency"}, {"do": "format", "range": "C2:C4", "number": "percent", "decimals": 1},
                           {"do": "format", "range": "A1:C1", "bold": True, "fill": "light grey"}, {"do": "freeze", "rows": 1}, {"do": "column_width", "columns": "A:C"},
                           {"do": "add_sheet", "name": "Second"}, {"do": "set_cells", "sheet": "Second", "cells": ["A1: =Sheet1!B5*2"]}, {"do": "note", "sheet": "Sheet1", "cell": "B5", "text": "All three"}])
        check("edits are valid", not plan.validate(edits, book.sheet_names(), "Sheet1"), plan.validate(edits, book.sheet_names(), "Sheet1"))
        check("an edit that reaches the web is refused", plan.validate(plan.tidy([{"do": "set_cells", "cells": ['A9: =WEBSERVICE("http://x")']}]), ["Sheet1"], "Sheet1"))
        plan.apply(book, edits)
        content = book.read()
        first, second = content.sheets
        check("the engine did the arithmetic", first.show(4, 1) == "$1,740.00" and first.show(1, 2) == "69.0%" and second.show(0, 0) == "$3,480.00",
              (first.show(4, 1), first.show(1, 2), second.show(0, 0)))
        check("formulas read back as typed", first.get(4, 1).formula == "=SUM(B2:B4)" and second.get(0, 0).formula == "=Sheet1!B5*2", (first.get(4, 1).formula, second.get(0, 0).formula))
        check("top row kept in place, note kept", first.freeze_rows == 1 and first.notes.get((4, 1)) == "All three")
        check("nothing for Check for Mistakes to find", not checks.check(content), [f.text for f in checks.check(content)])
        book.set_cell("D2", "=B2/0", "Sheet1")
        check("Check for Mistakes finds a planted error", [f.cell for f in checks.check(book.read()) if f.level == "problem"] == ["D2"])
        book.clear("D2", "Sheet1")
        for ext in ("ods", "xlsx", "xls", "fods", "ots", "pdf"):
            out = Path(d, f"book.{ext}")
            check(f"save .{ext}", book.doc.save_as(out, ext) and out.stat().st_size > 1000)
        check("save .csv (written by Sheets)", book.write_csv(Path(d, "book.csv"), "Sheet1") and Path(d, "book.csv").read_text().startswith("Name,Amount,Share\nRent,"))
        book.doc.close()                    # one workbook at a time
        for ext in ("ods", "xlsx", "xls", "fods"):
            again = Book(lok.Document(Path(d, f"book.{ext}")))
            back = again.read()
            check(f"reopen .{ext}", back.names() == ["Sheet1", "Second"] and back.sheets[0].get(4, 1).formula == "=SUM(B2:B4)" and back.sheets[1].show(0, 0) == "$3,480.00",
                  (back.names(), back.sheets[1].show(0, 0)))
            again.doc.close()
        table = Path(d, "codes.csv")
        table.write_text("Name;Zip\nAnna;00501\n")
        ready = opening.check(table)
        try:
            opening.to_workbook(ready)
            again = Book(lok.Document(ready.load))
            check("a text table opens, zeros kept", again.read().sheets[0].show(1, 1) == "00501")
            again.doc.close()
        except opening.CannotOpen as e:
            check("a text table opens, zeros kept", False, str(e))
        ready.clean()
        wrong = []
        for name in templates.names():
            for examples in (True, False):
                made = Book(templates.open_document(name, examples))
                if not all(sheet.cells for sheet in made.read().sheets) or any(c.is_error for sheet in made.read().sheets for c in sheet.cells.values()):
                    wrong.append(name)
                if name == "Monthly budget" and examples and made.read().sheets[0].show(20, 1) != "$415.00":
                    wrong.append(name + " (its math)")
                made.doc.close()
        check(f"{len(templates.names())} templates, with and without examples", not wrong, ", ".join(wrong))
        check("tools and guide", len(tools.schema()) == 15 and "propose_formula" in tools.instructions() and len(functions.FUNCTIONS) > 90)
        check("no web access left open", "NO_PROXY" not in os.environ)
        print("All good." if not failed else f"{failed} failed.")
        sys.stdout.flush()
        os._exit(1 if failed else 0)        # the engine's own exit handlers crash inside another program
