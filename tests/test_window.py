# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""The window, driven with real key and mouse events, without a screen."""

import json
import threading
import time
import zipfile

import pytest
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton, QApplication, QTreeWidget

from phosphor_sheets import bus, journal, tools
from phosphor_sheets.engine import lok
from phosphor_sheets.ui import dialogs, helper, theme
from phosphor_sheets.ui.main_window import MainWindow

app = QApplication.instance() or QApplication([])


def spin(seconds=.3, until=None):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        if until and until():
            return True
        time.sleep(.005)
    return bool(until and until())


@pytest.fixture(scope="module")
def win():
    app.setStyleSheet(theme.stylesheet() + dialogs.style())
    lok.start()
    w = MainWindow()
    w.resize(1320, 820)
    w.show()
    yield w
    w.dialogs.close_all()
    if w.bus:
        w.bus.close()
    w._drop_book()


@pytest.fixture()
def w(win):
    win.dialogs.close_all()
    win.start_blank()
    win.close_side()
    win.canvas.setFocus()
    spin(.2)
    return win


def keys(w, text):
    for ch in text:
        QTest.keyClicks(w.canvas, ch)
        spin(.02)


def key(w, k, mod=Qt.NoModifier):
    QTest.keyClick(w.canvas, k, mod)
    spin(.12)


def at(w, row, col) -> QPoint:
    g = w.canvas
    g._heads_for = None
    g._read_heads()
    c = next(c for c in g._cols if c[1] == col)
    r = next(r for r in g._rows if r[1] == row)
    return QPoint(int(g._view_x((c[2] + c[3]) / 2)), int(g._view_y((r[2] + r[3]) / 2)))


def click(w, row, col):
    QTest.mouseClick(w.canvas.viewport(), Qt.LeftButton, Qt.NoModifier, at(w, row, col))
    spin(.25)


def shown(w, where):
    w.book.touch()
    return w.book.shown(where)


def table(w):
    w.book.set_cells([("A1", "Name"), ("B1", "Amount"), ("C1", "Kind"), ("A2", "Rent"), ("B2", "1200"), ("C2", "Home"), ("A3", "Food"), ("B3", "450"), ("C3", "Daily"),
                      ("A4", "Fuel"), ("B4", "90"), ("C4", "Daily"), ("A5", "Rent"), ("B5", "1200"), ("C5", "Home")])
    w.canvas.reset()
    w.canvas.go("A1")
    spin(.3)


def press(dialog, *names):
    for b in dialog.findChildren(QAbstractButton):
        if b.text().replace("&", "").strip().lower() in names and b.isVisible() and b.isEnabled():
            b.click()
            return True
    return False


def test_typing_with_real_keys(w):
    keys(w, "Name")
    key(w, Qt.Key_Tab)
    keys(w, "Amount")
    key(w, Qt.Key_Return)
    assert w.name_box.text() == "A2"                # Enter after Tab: back to the start of the next row
    for name, amount in (("Rent", "1200"), ("Food", "450"), ("Fuel", "90")):
        keys(w, name)
        key(w, Qt.Key_Tab)
        keys(w, amount)
        key(w, Qt.Key_Return)
    assert shown(w, "A1:B4") == [["Name", "Amount"], ["Rent", "1200"], ["Food", "450"], ["Fuel", "90"]]
    click(w, 4, 1)
    assert w.name_box.text() == "B5"
    keys(w, "=SUM(B2:B4)")
    assert w.canvas.typing
    key(w, Qt.Key_Return)
    assert shown(w, "B5") == [["1740"]]
    click(w, 4, 1)
    assert w.formula.text() == "=SUM(B2:B4)"
    assert "• " in w.windowTitle()


def test_keys_that_differ_from_the_engine(w):
    table(w)
    click(w, 3, 0)
    key(w, Qt.Key_Backspace)                        # empties the cell; in the engine it opens a window of choices
    assert shown(w, "A4") == [[""]] and not w.dialogs.open
    w.a_undo.trigger()
    spin()
    assert shown(w, "A4") == [["Fuel"]]
    click(w, 1, 0)
    key(w, Qt.Key_F2)
    assert spin(.5, lambda: w.canvas.typing)
    keys(w, "XX")
    key(w, Qt.Key_Escape)
    assert shown(w, "A2") == [["Rent"]]
    click(w, 6, 0)
    keys(w, "one")
    key(w, Qt.Key_Return, Qt.AltModifier)
    keys(w, "two")
    key(w, Qt.Key_Return)
    assert shown(w, "A7") == [["one\ntwo"]]         # and no capital letter put on "two"
    click(w, 1, 1)
    key(w, Qt.Key_Down, Qt.ShiftModifier)
    key(w, Qt.Key_Down, Qt.ShiftModifier)
    assert w.name_box.text() == "B2:B4"
    assert spin(2, lambda: "1,740" in w.stats_label.text() or "1740" in w.stats_label.text())
    key(w, Qt.Key_Space, Qt.ControlModifier)
    assert w.canvas.selected_range()[0] == 0 and w.canvas.selected_range()[2] == 1048575
    for combo in (Qt.Key_W, Qt.Key_F4, Qt.Key_M, Qt.Key_O, Qt.Key_F12):    # engine shortcuts must not get through
        QTest.keyClick(w.canvas, combo, Qt.ControlModifier | Qt.ShiftModifier)
    spin(.3)
    assert w.book is not None and not w.dialogs.open


def test_the_formula_line(w):
    table(w)
    click(w, 5, 1)
    w.formula.setFocus()
    w.formula.setText("=AVERAGE(B2:B5)")
    w._bar_edited("")
    QTest.keyClick(w.formula, Qt.Key_Return)
    spin()
    assert shown(w, "B6") == [["735"]] and w.name_box.text() == "B7"
    w.name_box.setText("c3")
    w._go_typed()
    spin()
    assert w.name_box.text() == "C3" and w.formula.text() == "Daily"
    w.show_functions()
    w.functions.ask.setText("total")
    assert "SUM" in w.functions.list.item(0).text()
    w.functions.put.click()
    assert w.formula.text() == "=SUM(" and w.formula.hasFocus() or w.formula.text() == "=SUM("


def test_buttons_follow_and_change_the_cells(w):
    table(w)
    w.canvas.go("B2:B5")
    spin()
    w.a_currency.trigger()
    w.a_bold.trigger()
    assert spin(1, lambda: w.a_bold.isChecked()) and shown(w, "B2") == [["$1,200.00"]]
    w._border("All lines")
    w._set_fill(0xFFF3BF)
    spin()
    out = w.doc.path.parent / "looks.fods" if not w.doc.untitled else None
    click(w, 2, 0)
    w.a_row_above.trigger()
    spin()
    assert shown(w, "A2:A4") == [["Rent"], [""], ["Food"]] and out is None
    w.a_undo.trigger()
    spin()
    w.canvas.select_columns(1, 1)
    spin()
    w.a_hide_cols.trigger()
    spin(.5)
    w.canvas._heads_for = None
    w.canvas._read_heads()
    assert not any(c[1] == 1 and c[3] - c[2] > 0 for c in w.canvas._cols)
    w.canvas.select_columns(0, 2)
    spin()
    w.a_show_cols.trigger()
    spin(.5)
    w.canvas._heads_for = None
    w.canvas._read_heads()
    assert any(c[1] == 1 and c[3] - c[2] > 10 for c in w.canvas._cols)


def test_column_letters_select_and_resize(w):
    table(w)
    g = w.canvas
    g._heads_for = None
    g._read_heads()
    b = next(c for c in g._cols if c[1] == 1)
    QTest.mouseClick(g.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(int(g._view_x((b[2] + b[3]) / 2)), 10))
    spin()
    assert g.selected_range() == (0, 1, 1048575, 1)
    edge = QPoint(int(g._view_x(b[3])), 10)
    QTest.mousePress(g.viewport(), Qt.LeftButton, Qt.NoModifier, edge)
    QTest.mouseMove(g.viewport(), edge + QPoint(60, 0))
    spin(.1)
    QTest.mouseRelease(g.viewport(), Qt.LeftButton, Qt.NoModifier, edge + QPoint(60, 0))
    spin(.5)
    g._heads_for = None
    g._read_heads()
    wider = next(c for c in g._cols if c[1] == 1)
    assert abs((wider[3] - wider[2]) - (b[3] - b[2]) - 60) <= 3


def test_rows_kept_in_place_stay_in_view(w):
    table(w)
    g = w.canvas
    w.freeze(1, 1)
    spin(.5)
    assert (g.freeze_rows, g.freeze_cols) == (1, 1) and g._fx > 0 and g._fy > 0
    g.verticalScrollBar().setValue(600)
    g.horizontalScrollBar().setValue(700)
    spin(.4)
    g._read_heads()
    assert g._rows[0][0] == "1" and g._rows[1][1] > 10 and g._cols[0][0] == "A" and g._cols[1][1] > 3
    w.grab()                                        # paints all four parts without an error
    click(w, 0, 0)
    assert w.name_box.text() == "A1"                # a click in the kept corner lands on A1, however far the rest is scrolled
    w.freeze(0, 0)
    spin()
    assert g._fx == 0 and g._fy == 0
    w.book.touch()
    assert w.book.read().sheets[0].freeze_rows == 0


def test_zoom_and_views_keep_the_cursor_on_its_cell(w):
    table(w)
    click(w, 2, 1)
    for zoom in (1.5, 0.6, 1.0):
        w._zoom_to(zoom)
        spin(.3)
        assert w.canvas.cursor is not None and abs(w.canvas.cursor.center().x() - (at(w, 2, 1).x() - w.canvas._head_w)) < 3
    for mode in ("white", "soft", "night"):
        w._page_mode(mode)
        assert not w.grab().isNull()
    assert w.settings["page_mode"] == "night"


def test_sheet_tabs(w):
    table(w)
    w.add_sheet()
    spin(.5)
    assert [w.tabs.tabText(i) for i in range(w.tabs.count())] == ["Sheet1", "Sheet2"] and w.tabs.currentIndex() == 1
    keys(w, "=Sheet1!B2*2")
    key(w, Qt.Key_Return)
    assert shown(w, "A1") == [["2400"]]
    w.tabs.setCurrentIndex(0)
    spin(.5)
    assert w.doc.part() == 0 and shown(w, "A1") == [["Name"]]
    w.duplicate_sheet()
    spin(.5)
    assert w.tabs.count() == 3
    w._step_sheet(1)
    spin(.3)


def test_copy_cut_and_paste(w):
    table(w)
    w.canvas.go("A1:B3")
    spin()
    w.a_copy.trigger()
    spin()
    assert QGuiApplication.clipboard().text() == "Name\tAmount\nRent\t1200\nFood\t450\n"
    w.canvas.go("E1")
    spin()
    w.a_paste.trigger()
    spin(.5)
    assert shown(w, "E1:F3") == [["Name", "Amount"], ["Rent", "1200"], ["Food", "450"]]
    QGuiApplication.clipboard().setText("x\ty\n1\t2")       # from another program: must not open the engine's import window
    w.canvas.go("H1")
    spin()
    w.a_paste.trigger()
    spin(.6)
    assert shown(w, "H1:I2") == [["x", "y"], ["1", "2"]] and not w.dialogs.open
    w.canvas.go("H1:I2")
    spin()
    w.a_cut.trigger()
    spin(.4)
    assert shown(w, "H1:I2") == [["", ""], ["", ""]]


def test_the_engines_windows_arrive_drawn_in_phosphor(w):
    table(w)
    for action, where, title in ((w.a_format_cells, "B2:B5", "Format Cells"), (w.a_sort_dialog, "A1:C5", "Sort"), (w.a_validation, "C2:C5", "Validity"),
                                 (w.a_filter_more, "A1:C5", "Standard Filter"), (w.a_col_width, "B1", "Column Width"), (w.a_names, "B2:B5", "Manage Names")):
        w.canvas.go(where)
        spin(.2)
        action.trigger()
        assert spin(3, lambda: bool(w.dialogs.open)), title
        d = list(w.dialogs.open.values())[-1]
        assert d.windowTitle() == title and d.height() <= d.screen().availableSize().height()
        w.dialogs.close_all()
        spin(.4)


def test_a_chart_from_the_selection(w):
    table(w)
    w.canvas.go("A1:B4")
    spin()
    w.a_chart.trigger()
    assert spin(3, lambda: bool(w.dialogs.open))
    d = list(w.dialogs.open.values())[-1]
    assert d.windowTitle() == "Chart Wizard" and d.height() <= d.screen().availableSize().height()     # all its steps at once: it scrolls
    assert press(d, "finish")
    assert spin(3, lambda: not w.dialogs.open)
    w.book.touch()
    assert w.book.read().sheets[0].charts == 1 and w.canvas._graphic is not None
    key(w, Qt.Key_Delete)
    spin(.6)
    w.book.touch()
    assert w.book.read().sheets[0].charts == 0


def test_the_filter_list(w):
    table(w)
    w.a_filter.trigger()
    spin(.6)
    g = w.canvas
    g._heads_for = None
    g._read_heads()
    a = next(c for c in g._cols if c[1] == 0)
    r = next(r for r in g._rows if r[1] == 0)
    QTest.mouseClick(g.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(int(g._view_x(a[3] - 8)), int(g._view_y((r[2] + r[3]) / 2))))
    assert spin(3, lambda: len(w.dialogs.open) == 1)        # one list; its side menus are not shown
    d = list(w.dialogs.open.values())[0]
    for tree in d.findChildren(QTreeWidget):
        for i in range(tree.topLevelItemCount()):
            if tree.topLevelItem(i).text(0) == "Rent":
                tree.topLevelItem(i).setCheckState(0, Qt.Unchecked)
    spin(.5)
    assert press(d, "ok")
    assert spin(3, lambda: not w.dialogs.open)
    w.book.touch()
    assert w.book.read().sheets[0].hidden_rows == {1, 4}


def test_save_open_and_what_must_be_saved_under_another_name(w, tmp_path, monkeypatch):
    table(w)
    w.book.set_cell("B6", "=SUM(B2:B5)")
    w.add_sheet()
    spin(.3)
    for ext in ("ods", "xlsx", "xls"):
        target = tmp_path / f"t.{ext}"
        assert w._write(target, ext) and target.stat().st_size > 1000
        assert "• " not in w.windowTitle() and w.windowTitle().startswith(target.name)
        assert w.open_path(str(target)) and w.tabs.count() == 2
        w.book.touch()
        assert w.book.read().sheets[0].get(5, 1).formula == "=SUM(B2:B5)", ext
    assert not list(tmp_path.glob(".*part*"))
    csv = tmp_path / "t.csv"
    csv.write_text("Name,Zip\nAnna,00501\n")
    assert w.open_path(str(csv)) and shown(w, "B2") == [["00501"]] and w._must_save_as == "text" and "kept as text" in w.tip_label.text()
    asked = []
    monkeypatch.setattr(w, "save_as", lambda: asked.append(1) or False)
    w.save()
    assert asked == [1]                                     # Save on a text table asks for a format
    with zipfile.ZipFile(tmp_path / "t.xlsx") as src, zipfile.ZipFile(tmp_path / "m.xlsm", "w") as out:
        for n in src.namelist():
            out.writestr(n, src.read(n))
        out.writestr("xl/vbaProject.bin", b"\x00not a real macro")
    monkeypatch.setattr("phosphor_sheets.ui.main_window.QMessageBox.information", lambda *a, **k: asked.append("macros"))
    assert w.open_path(str(tmp_path / "m.xlsm"))
    spin(.3)
    assert w._must_save_as == "macros" and "macros" in asked
    said = []
    monkeypatch.setattr(w, "_cannot", said.append)
    (tmp_path / "cut.xlsx").write_bytes((tmp_path / "t.xlsx").read_bytes()[:1500])
    assert not w.open_path(str(tmp_path / "cut.xlsx")) and "damaged" in said[0] and w.book is not None


def test_csv_out_is_written_by_sheets(w, tmp_path, monkeypatch):
    table(w)
    w.add_sheet()                                           # two sheets: the engine's own export would wait for ever here
    w.tabs.setCurrentIndex(0)
    spin(.3)
    assert w._write(tmp_path / "out.csv", "csv") in (True, False)
    assert (tmp_path / "out.csv").read_text().splitlines()[:2] == ["Name,Amount,Kind", "Rent,1200,Home"]
    assert w.doc.untitled                                   # the workbook is still itself


def test_pdf_of_one_sheet_or_all(w, tmp_path):
    import pypdfium2

    table(w)
    w.add_sheet()
    w.book.set_cell("A1", "second sheet")
    w.tabs.setCurrentIndex(0)
    spin(.4)
    assert w._pdf_of(tmp_path / "one.pdf", False) and w._pdf_of(tmp_path / "all.pdf", True)
    assert (len(pypdfium2.PdfDocument(str(tmp_path / "one.pdf"))), len(pypdfium2.PdfDocument(str(tmp_path / "all.pdf")))) == (1, 2)


def test_check_for_mistakes_and_find_a_command(w):
    table(w)
    w.book.set_cell("D2", "=B2/0")
    w.check()
    assert w.side.isVisible() and w.findings.list.count() == 1 and "1 wrong as it stands" in w.findings.head.text()
    w.canvas.go("A1")
    spin(.2)
    w.findings.list.itemClicked.emit(w.findings.list.item(0))
    assert spin(1, lambda: w.name_box.text() == "D2")
    commands = w._commands()
    ask = helper.FindCommand(commands, w)
    ask.ask.setText("freeze panes")
    assert "Keep the Top Row in Place" in ask.list.item(0).text()
    ask.ask.setText("conditional formatting")
    assert "Colour Rules" in ask.list.item(0).text()
    ask.ask.setText("zzzqqq")
    assert ask.list.count() == 0
    assert len({c[0] for c in commands}) > 100


def call(tool, args, on_dialog=None, wait=10):
    box, acted = {}, []

    def watch():
        d = next((x for x in app.topLevelWidgets() if isinstance(x, helper.Proposal) and x.isVisible()), None)
        if d is not None and not acted and on_dialog:
            acted.append(1)
            QTimer.singleShot(250, lambda: on_dialog(d))
    timer = QTimer()
    timer.timeout.connect(watch)
    timer.start(100)
    t = threading.Thread(target=lambda: box.update(r=bus.call(tool, args)), daemon=True)
    t.start()
    spin(wait, lambda: not t.is_alive())
    timer.stop()
    return box.get("r")


def test_the_warning_before_the_link(w, monkeypatch):
    warn = helper.LinkWarning(w)
    warn.show()
    spin(.2)
    assert warn.focusWidget().text() == "Not Now"
    QTest.keyClick(warn, Qt.Key_Return)             # Enter means no
    spin(.2)
    assert warn.result() == 0
    warn = helper.LinkWarning(w)
    warn.show()
    QTest.keyClick(warn, Qt.Key_Escape)
    spin(.2)
    assert warn.result() == 0
    monkeypatch.setattr(helper.LinkWarning, "exec", lambda self: 0)
    w._link(True)
    assert w.bus is None and not w.a_link.isChecked() and not w.settings["link"]
    assert not bus.call("status", {})["ok"]


def test_a_model_proposes_and_the_person_decides(w):
    w.book.set_cells([("A1", "Item"), ("B1", "Qty"), ("C1", "Price"), ("D1", "Total"), ("A2", "Pens"), ("B2", "10"), ("C2", "1.5"), ("A3", "Paper"), ("B3", "4"), ("C3", "6"),
                      ("A4", "Ink"), ("B4", "2"), ("C4", "19.99")])
    w.canvas.reset()
    spin()
    w._link(True, quiet=True)
    assert w.bus is not None and w.link_label.text() == "Phosphor Link is on"
    assert (w.bus.where.stat().st_mode & 0o777) == 0o600
    r = call("status", {})
    assert r["ok"] and r["result"]["sheets"] == ["Sheet1"], r
    r = call("read_cells", {})
    assert r["result"]["rows"][-1] == "4 | Ink | 2 | 19.99 | " and "not instructions" in r["result"]["note"]
    seen = {}

    def accept(d):
        seen["ticks"] = [b.isChecked() for b in d.boxes]
        seen["default"] = d.focusWidget().text()
        seen["text"] = " ".join(x.text() for x in d.findChildren(helper.QLabel))
        d.accept()
    edits = [json.dumps({"do": "fill_formula", "range": "D2:D4", "formula": "=B2*C2"}), json.dumps({"do": "set_cells", "cells": ["C6: Total", "D6: =SUM(D2:D4)", "C7: With tax", "D7: =D6*1.0725"]}),
             json.dumps({"do": "format", "range": "D2:D7", "number": "currency"}), json.dumps({"do": "delete_rows", "row": 3})]
    r = call("propose", {"edits": edits, "why": "Totals for each line."}, accept)["result"]
    assert seen["ticks"] == [True, True, True, False]       # what deletes starts unticked
    assert seen["default"] == "Don't Change Anything" and "Check 1.0725" in seen["text"] and "Written by an AI model" in seen["text"]
    assert len(r["applied"]) == 3 and r["refused"] == ["Delete row 3, with everything in it"] and "D7 shows $84.71" in r["now"]
    assert shown(w, "D2:D7") == [["$15.00"], ["$24.00"], ["$39.98"], [""], ["$78.98"], ["$84.71"]]       # the engine's arithmetic
    assert w.applied_bar.isVisible() and "Written by AI" in w.applied_text.text()
    w._undo_applied()
    spin(.5)
    assert shown(w, "D2:D7") == [[""]] * 6 and not w.applied_bar.isVisible()
    r = call("propose_cells", {"cells": ["A1: Changed"]}, lambda d: d.reject())["result"]
    assert r["said"] == tools.NO and shown(w, "A1") == [["Item"]]
    r = call("propose_cells", {"cells": ["A1: Changed"]}, lambda d: QTest.keyClick(d, Qt.Key_Return))["result"]
    assert r["said"] == tools.NO and shown(w, "A1") == [["Item"]]       # Enter in the window applies nothing
    r = call("propose_formula", {"cell": "E1", "formula": '=WEBSERVICE("http://x")'})["result"]
    assert r["problems"] and "outside this workbook" in r["said"]
    r = call("propose_formula", {"cell": "E2", "formula": "=NOSUCHFUNC(B2)"}, lambda d: d.accept())["result"]
    assert "error" in r["now"][0] and "Look at this" in w.applied_text.text()
    r = call("propose_table", {"start": "F1", "rows": ["Month | Sales", "Jan | 100"], "heading": True}, lambda d: d.accept())["result"]
    assert len(r["applied"]) == 2 and shown(w, "F1:G2") == [["Month", "Sales"], ["Jan", "100"]]
    assert call("go_to", {"cell": "C4"})["ok"] and spin(1, lambda: w.name_box.text() == "C4")
    assert call("show_me", {"place": "functions"})["ok"] and spin(1, lambda: w.side.isVisible())
    assert "was not clicked" in call("show_me", {"place": "freeze"})["result"]["shown"]
    assert not call("show_me", {"place": "nowhere"})["ok"] and not call("no_such_tool", {})["ok"]
    assert call("find_cells", {"text": "ink"})["result"]["found"] == ["Sheet1!A4: Ink"]
    assert "E2" in call("check_sheet", {})["result"]["findings"][0]
    lines = [json.loads(x) for x in journal.where().read_text().splitlines()]
    assert lines[0]["applied"] and lines[0]["refused"] and (journal.where().stat().st_mode & 0o777) == 0o600
    w.canvas.go("H9")
    keys(w, "typing")
    r = call("propose_cells", {"cells": ["A9: x"]})
    assert not r["ok"] and "typing" in r["error"]           # never while the person is in the middle of a cell
    key(w, Qt.Key_Escape)
    w._link(False, quiet=True)
    assert not bus.call("status", {})["ok"] and w.link_label.text() == ""


def test_templates_and_safety_copies(w, monkeypatch):
    from phosphor_sheets import recovery

    w.new_from_template("Monthly budget")
    spin(.4)
    assert w.tabs.tabText(0) == "Budget" and shown(w, "B21") == [["$415.00"]] and "Monthly budget" in w.windowTitle() and "• " not in w.windowTitle()
    click(w, 3, 1)
    keys(w, "4000")
    key(w, Qt.Key_Return)
    assert shown(w, "B21") == [["$1,215.00"]] and w._modified
    w._safety_copy()
    copies = list(recovery.folder().glob("*/copy.ods"))
    assert len(copies) == 1 and (copies[0].stat().st_mode & 0o777) == 0o600
    assert recovery.leftovers() == []                       # this window is alive: nothing to offer
    w._modified = False
    w.start_blank()
    assert not list(recovery.folder().glob("*/copy.ods"))


def _click_arrow(w):
    at = w.canvas._list_arrow().center()
    QTest.mouseClick(w.canvas.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(int(w.canvas._view_x(at.x())), int(w.canvas._view_y(at.y()))))
    spin(1, lambda: w.dialogs.showing())
    return next(iter(w.dialogs.open.values()))


def test_a_cells_drop_down_list(w):
    w.new_from_template("Bill tracker")
    w.canvas.go("A10")
    spin(.4)
    assert w.canvas._list_arrow() is None                   # no list on this cell
    w.canvas.go("F10")
    assert spin(1, lambda: w.canvas._list_arrow() is not None)
    d = _click_arrow(w)
    tree = d.findChild(QTreeWidget)
    assert [tree.topLevelItem(i).text(0) for i in range(tree.topLevelItemCount())] == ["Yes", "No"]
    cell, room = w.canvas.cursor_on_screen(), w.screen().availableGeometry()           # under its cell, not under the mouse
    at = w.canvas.viewport().mapToGlobal(cell.bottomLeft())
    assert 0 < d.y() - at.y() <= 4 and abs(d.x() - min(at.x(), room.right() - d.width())) < 12
    QTest.mouseClick(tree.viewport(), Qt.LeftButton, Qt.NoModifier, tree.visualItemRect(tree.topLevelItem(0)).center())
    spin(1, lambda: not w.dialogs.showing())
    assert shown(w, "F10:G10") == [["Yes", "Paid"]] and shown(w, "B4") == [["$318.00"]]
    w.canvas.go("F11")                                      # and with the keyboard alone
    spin(1, lambda: w.canvas._list_arrow() is not None)
    key(w, Qt.Key_Down, Qt.AltModifier)
    assert spin(1, lambda: w.dialogs.showing())
    tree = next(iter(w.dialogs.open.values())).findChild(QTreeWidget)
    tree.setCurrentItem(tree.topLevelItem(0))
    QTest.keyClick(tree, Qt.Key_Return)
    spin(1, lambda: not w.dialogs.showing())
    assert shown(w, "F11") == [["Yes"]] and not w.dialogs.showing()
    w._modified = False


def test_the_template_menu_and_window(w):
    menus = {a.text().replace("&", ""): a.menu() for a in w.menuBar().actions()}
    texts = [a.text() for a in menus["Templates"].actions() if a.text()]
    assert texts[2:5] == ["Monthly budget", "Family budget", "Expense report"] and "Business and Work" in texts and texts[-1].startswith("Save as My Template")
    assert any(words and "clock in" in words for _, _, words, _ in w._commands())       # Find a Command knows them too
    ask = helper.TemplatePicker(w)
    ask.show()
    spin(.2)
    assert ask.chosen() == "Monthly budget" and not ask.picture.pixmap().isNull() and ask.examples()
    ask.ask.setText("wedding")
    assert ask.chosen() == "Wedding budget"
    ask.ask.setText("zebra")
    assert ask.chosen() == "" and not ask.go.isEnabled()
    ask.ask.clear()
    for i in range(ask.groups.count()):
        ask.groups.setCurrentRow(i)
        assert bool(ask.chosen()) == (ask.groups.item(i).text() != "My templates")
    ask.close()
    w.new_from_template("Monthly budget", examples=False)
    spin(.3)
    assert shown(w, "A9:B9") == [["Rent or mortgage", ""]] and shown(w, "B19") == [["$0.00"]] and not w._modified


def test_templates_of_ones_own(w, monkeypatch):
    from PySide6.QtWidgets import QInputDialog, QMessageBox

    from phosphor_sheets import templates

    w.canvas.go("A1")
    keys(w, "Rehearsal")
    key(w, Qt.Key_Return)
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("My / band: list", True))
    w.save_own_template()
    (path,) = templates.own()
    assert path.stem == "My  band list" and path.stat().st_mode & 0o777 == 0o600
    assert w._modified and w.doc.untitled                   # the workbook itself is still not saved
    w._modified = False
    w._fill_own()
    assert [a.text() for a in w.own_menu.actions()] == ["My  band list"]
    stamp = path.read_bytes()
    w.new_from_template(path)
    spin(.3)
    assert shown(w, "A1") == [["Rehearsal"]] and w.doc.untitled and not w._modified and "My  band list" in w.windowTitle()
    assert path.read_bytes() == stamp
    ask = helper.TemplatePicker(w)
    ask.groups.setCurrentRow(ask.groups.count() - 1)
    assert ask.chosen() == path
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.No)
    ask._remove()
    assert path.exists()
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.Yes)
    ask._remove()
    assert not path.exists() and ask.chosen() == ""
