# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""The main window: the grid in the middle, the formula line above it, the sheet tabs below, and
one panel on the right that is only there when it's needed."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import qtawesome as qta
from PySide6.QtCore import QObject, QSize, QStandardPaths, QStringListModel, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QActionGroup, QColor, QDesktopServices, QFont, QFontDatabase, QIcon, QKeySequence, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListView, QMainWindow, QMenu, QMessageBox,
    QPlainTextEdit, QPushButton, QSlider, QSplitter, QStackedWidget, QTabBar, QToolBar, QToolButton, QVBoxLayout, QWidget, QWidgetAction,
)

from .. import __version__, bus, cells, checks, instances, journal, opening, plan, recovery, settings, stuck, templates, tools, updates
from ..book import Book
from ..engine import lok
from ..places import PLACES
from . import helper, theme, windows
from .canvas import Grid
from .dialogs import DialogHost
from .find import FindBar

APP_NAME = "Phosphor Sheets"
ISSUES = "https://github.com/The-Cate-Tech/phosphor-sheets/issues"

OPEN_FILTER = ("Spreadsheets and tables (*.ods *.ots *.fods *.xlsx *.xlsm *.xltx *.xltm *.xls *.xlt *.csv *.tsv *.tab *.txt *.dif *.slk *.wk1 *.wks *.123 *.wb2 *.sxc *.uos *.numbers);;"
               "OpenDocument (*.ods *.ots *.fods);;Excel files (*.xlsx *.xlsm *.xltx *.xltm *.xls *.xlt);;Tables of text (*.csv *.tsv *.tab *.txt);;All files (*)")
SAVE_FILTERS = {
    "OpenDocument Spreadsheet (*.ods)": "ods",
    "Excel 2007 and later (*.xlsx)": "xlsx",
    "Excel 97-2003 (*.xls)": "xls",
    "Values of this sheet, separated by commas (*.csv)": "csv",
    "OpenDocument template (*.ots)": "ots",
    "Flat OpenDocument, readable as text (*.fods)": "fods",
}
PICTURES = "Pictures (*.png *.jpg *.jpeg *.svg *.webp *.gif *.bmp *.tif *.tiff)"
PICTURE_ENDS = (".png", ".jpg", ".jpeg", ".svg", ".webp", ".gif", ".bmp", ".tif", ".tiff")
SIZES = ["8", "9", "10", "11", "12", "14", "16", "18", "20", "24", "28", "36", "48", "72"]
COLOURS = [
    ("Black", "000000"), ("Dark grey", "444444"), ("Grey", "808080"), ("Light grey", "D9D9D9"), ("White", "FFFFFF"),
    ("Dark red", "9C1C1C"), ("Red", "E03131"), ("Orange", "E8730C"), ("Gold", "C99700"), ("Brown", "7A4B1E"),
    ("Dark green", "1B6E3A"), ("Green", "2F9E44"), ("Teal", "0B7285"), ("Light blue", "339AF0"), ("Blue", "1864AB"),
    ("Light red", "FFC9C9"), ("Light orange", "FFD8A8"), ("Light yellow", "FFF3BF"), ("Light green", "B2F2BB"), ("Pale blue", "A5D8FF"),
]
BORDERS = {      # name -> (left, right, top, bottom, inner horizontal, inner vertical)
    "All lines": (1, 1, 1, 1, 1, 1), "Box around": (1, 1, 1, 1, 0, 0), "Line below": (0, 0, 0, 1, 0, 0), "Line above": (0, 0, 1, 0, 0, 0),
    "Line above and below": (0, 0, 1, 1, 0, 0), "No lines": (0, 0, 0, 0, 0, 0),
}
MACROS = ("This workbook contains macros: small programs that travel inside the file.\n\n"
          "Sheets doesn't run macros in this version, so buttons and automatic steps in it won't work. Its numbers and formulas do.\n\n"
          "If you save it from Sheets, the macros are left out of what is saved. Use Save As with a new name, so the original stays as it is.")


def _args(**values) -> str:
    """Engine arguments; the type follows from the value, and __ stands for a dot."""
    kinds = {bool: "boolean", int: "long", str: "string"}
    return json.dumps({k.replace("__", "."): {"type": kinds[type(v)], "value": str(v).lower() if isinstance(v, bool) else str(v)}
                       for k, v in values.items()})


class FontList(QStringListModel):
    """Font names, each drawn in its own letters when it comes into view."""

    def data(self, index, role=Qt.DisplayRole):
        if role == Qt.FontRole:
            name = super().data(index, Qt.DisplayRole)
            # A symbol font can't spell its own name; those stay in the interface font.
            if name and QFontDatabase.WritingSystem.Latin in QFontDatabase.writingSystems(name):
                return QFont(name, 12)
            return None
        return super().data(index, role)


class FontBox(QComboBox):
    """A plain drop-down: click anywhere on it for the list. With the list open, typing the
    first letters jumps to a font."""

    def __init__(self):
        super().__init__()
        # The buttons' pictures come from icon fonts loaded into this program; not for writing.
        icons = {name for name in qta._instance().fontname.values()}
        self.setModel(FontList(sorted(
            (f for f in QFontDatabase.families() if f not in icons and not QFontDatabase.isPrivateFamily(f)), key=str.lower), self))
        self.setMaxVisibleItems(16)
        view = QListView()
        view.setUniformItemSizes(True)          # or every font is loaded just to measure it
        view.setMinimumWidth(300)
        self.setView(view)

    def show_font(self, name: str) -> None:
        """Show what the cell uses, also when that font isn't installed here."""
        self.setPlaceholderText(name)
        self.setCurrentIndex(self.findText(name, Qt.MatchFixedString))


class FormulaLine(QLineEdit):
    """What the cell under the cursor holds. Enter puts it in the cell, Escape leaves it alone."""

    committed = Signal(str)
    abandoned = Signal()

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.committed.emit(self.text())
        elif event.key() == Qt.Key_Escape:
            self.abandoned.emit()
        else:
            super().keyPressEvent(event)


class _Ask(QObject):
    """Carries a request from the link's thread into the window's."""

    arrived = Signal(object)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.book: Book | None = None
        self.settings = settings.load()
        self._password: str | None = None       # of the protected file that is open
        self._safety: recovery.SafetyCopy | None = None
        self._unsaved_since_copy = False
        self._modified = False
        self._syncing = False
        self._busy = 0
        self._ready: opening.Ready | None = None
        self._must_save_as = ""                 # why Save can't write over the file that was opened
        self._bar_cell = ""                     # the cell the formula line is editing
        self._applied: tuple[int, float] | None = None
        self.presence = instances.Presence(self._come_forward)
        self.setWindowIcon(QIcon(str(Path(__file__).resolve().parent.parent / "assets" / "phosphor-sheets.svg")))
        self.resize(1320, 860)
        self._build_middle()
        self._build_actions()
        self._build_menus()
        self._build_toolbar()
        self._build_status()
        self._on_state(".uno:SpellOnline", str(self.settings["spelling"]).lower())
        self._safety_timer = QTimer(self, timeout=self._safety_copy)
        self._start_safety_timer()
        self._tab_timer = QTimer(self, interval=120, singleShot=True, timeout=self._refresh_tabs)
        self._ask = _Ask()
        self._ask.arrived.connect(self._serve)
        self.bus: bus.Bus | None = None
        if self.settings["link"]:
            self._link(True, quiet=True)
        self.a_link.setChecked(self.bus is not None)

    # ---- construction ---------------------------------------------------------------

    def _build_middle(self) -> None:
        self.canvas = Grid(self)
        self.canvas.set_page_mode(self.settings["page_mode"])
        self.canvas.state_changed.connect(self._on_state)
        self.canvas.engine_event.connect(self._on_engine)
        self.canvas.modified.connect(self._on_modified)
        self.canvas.address_changed.connect(self._on_address)
        self.canvas.formula_changed.connect(self._on_formula)
        self.canvas.typing_changed.connect(self._on_typing)
        self.canvas.sheet_changed.connect(lambda: self._tab_timer.start())
        self.canvas.files_dropped.connect(self._dropped)
        self.canvas.menu_wanted.connect(self._context_menu)
        self.canvas.zoom_changed = self._show_zoom
        self.dialogs = DialogHost(self, on_close=self.canvas.setFocus)
        self.canvas.dialog_message.connect(self.dialogs.handle)

        # The formula line: where you are, and what that cell holds.
        self.name_box = QLineEdit("A1")
        self.name_box.setFixedWidth(120)
        self.name_box.setToolTip("The cell the cursor is on. Type a cell or a range here and press Enter to go there  (Ctrl+G)")
        self.name_box.setAccessibleName("Cell")
        self.name_box.returnPressed.connect(self._go_typed)
        self.fx = QToolButton()
        self.fx.setText("fx")
        self.fx.setToolTip("Functions in plain words")
        self.fx.clicked.connect(lambda: self.show_functions())
        self.formula = FormulaLine()
        self.formula.setAccessibleName("What the cell holds")
        self.formula.setPlaceholderText("Type a value, or = to start a formula")
        self.formula.setFont(QFont("monospace", 10))
        self.formula.committed.connect(self._commit_formula)
        self.formula.abandoned.connect(self._abandon_formula)
        self.formula.textEdited.connect(self._bar_edited)
        line = QWidget()
        line.setObjectName("formulaLine")
        row = QHBoxLayout(line)
        row.setContentsMargins(8, 5, 8, 5)
        row.setSpacing(6)
        for w in (self.name_box, self.fx):
            row.addWidget(w)
        row.addWidget(self.formula, 1)

        # After a model's changes went in: what came of them, and one click to take them back.
        self.applied_bar = QWidget()
        bar = QHBoxLayout(self.applied_bar)
        bar.setContentsMargins(10, 5, 10, 5)
        self.applied_text = QLabel("")
        self.applied_text.setWordWrap(True)
        self.applied_text.setTextFormat(Qt.PlainText)
        undo_all = QPushButton("Undo All of It")
        undo_all.clicked.connect(self._undo_applied)
        close = QToolButton()
        close.setIcon(qta.icon("ph.x", color=theme.LABEL))
        close.setToolTip("Keep the changes and close this line")
        close.clicked.connect(self._close_applied)
        bar.addWidget(self.applied_text, 1)
        bar.addWidget(undo_all)
        bar.addWidget(close)
        self.applied_bar.setStyleSheet(f"background: {theme.PANEL_FACE}; border-bottom: 1px solid {theme.PANEL_EDGE};")
        self.applied_bar.hide()

        self.find_bar = FindBar(self)
        self.find_bar.hide()

        # Sheet tabs.
        self.tabs = QTabBar()
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tabs.customContextMenuRequested.connect(self._tab_menu)
        self.tabs.currentChanged.connect(self._tab_picked)
        self.tabs.tabBarDoubleClicked.connect(lambda _i: self.rename_sheet())
        self.tabs.setAccessibleName("Sheets")
        add = QToolButton()
        add.setIcon(qta.icon("ph.plus", color=theme.LABEL, color_active=theme.HOVER_FG))
        add.setToolTip("Add a sheet")
        add.setAccessibleName("Add a sheet")
        add.clicked.connect(lambda: self.add_sheet())
        tab_row = QWidget()
        tabs = QHBoxLayout(tab_row)
        tabs.setContentsMargins(8, 0, 8, 0)
        tabs.setSpacing(4)
        tabs.addWidget(add)
        tabs.addWidget(self.tabs, 1)

        left = QWidget()
        col = QVBoxLayout(left)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        for w in (line, self.applied_bar):
            col.addWidget(w)
        col.addWidget(self.canvas, 1)
        col.addWidget(self.find_bar)
        col.addWidget(tab_row)

        # The side panel: functions, or what Check for Mistakes found.
        self.side = QWidget()
        side = QVBoxLayout(self.side)
        side.setContentsMargins(0, 0, 0, 0)
        side.setSpacing(0)
        head = QHBoxLayout()
        head.setContentsMargins(12, 8, 8, 4)
        self.side_title = QLabel("")
        self.side_title.setObjectName("value")
        shut = QToolButton()
        shut.setIcon(qta.icon("ph.x", color=theme.LABEL))
        shut.setToolTip("Close this panel")
        shut.clicked.connect(self.close_side)
        head.addWidget(self.side_title, 1)
        head.addWidget(shut)
        side.addLayout(head)
        self.side_stack = QStackedWidget()
        self.functions = helper.Functions()
        self.functions.insert.connect(self._insert_function)
        self.findings = helper.Findings()
        self.findings.go_to.connect(self._go_to_finding)
        self.side_stack.addWidget(self.functions)
        self.side_stack.addWidget(self.findings)
        side.addWidget(self.side_stack, 1)
        self.side.setMinimumWidth(300)
        self.side.hide()

        split = QSplitter(Qt.Horizontal)
        split.addWidget(left)
        split.addWidget(self.side)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 0)
        split.setSizes([960, 360])
        split.setChildrenCollapsible(False)
        self.setCentralWidget(split)

    def _act(self, text, icon=None, shortcut=None, slot=None, uno=None, checkable=False, tip=None):
        a = QAction(text, self)
        if icon:
            a.setIcon(qta.icon(icon, color=theme.LABEL, color_active=theme.HOVER_FG, color_disabled=theme.DISABLED))
        if shortcut:
            a.setShortcuts([QKeySequence(s) for s in shortcut] if isinstance(shortcut, (list, tuple)) else [QKeySequence(shortcut)])
            a.setShortcutContext(Qt.WindowShortcut)
        a.setCheckable(checkable)
        keys = a.shortcut().toString(QKeySequence.NativeText)
        a.setToolTip(f"{tip or text.rstrip('…')}" + (f"  ({keys})" if keys else ""))
        if uno:
            a.setData(uno)
            a.triggered.connect(lambda _=False, u=uno: self._uno(u))
        elif slot:
            a.triggered.connect(slot)
        return a

    def _on_canvas(self, slot):
        """Run a grid action from a menu, button or shortcut. With the cursor in the formula line
        or another text box, the keys mean that box's own cut, copy and paste."""
        def run(_=False):
            box = QApplication.focusWidget()
            if isinstance(box, QLineEdit) and box is not self.canvas:
                name = slot.__name__
                return {"cut": box.cut, "copy": box.copy, "paste": box.paste, "paste_plain": box.paste}.get(name, lambda: None)()
            slot()
            self.canvas.setFocus()
        return run

    def _build_actions(self):
        A = self._act
        g = self.canvas
        # File
        self.a_new = A("New", "ph.file-plus", "Ctrl+N", self.new_window, tip="A new, empty workbook in a window of its own")
        self.a_template = A("New from a Template…", "ph.squares-four", "Ctrl+Shift+N", lambda: self.new_from_template(), tip="Ready-made sheets with the math filled in")
        self.a_own_template = A("Save as My Template…", None, None, self.save_own_template, tip="Keep this workbook as a starting point for new ones")
        self.a_open = A("Open…", "ph.folder-open", "Ctrl+O", self.open_dialog)
        self.a_save = A("Save", "ph.floppy-disk", "Ctrl+S", self.save)
        self.a_save_as = A("Save As…", None, "Ctrl+Shift+S", self.save_as)
        self.a_pdf = A("Export as PDF…", "ph.file-pdf", None, self.export_pdf)
        self.a_print = A("Print…", "ph.printer", "Ctrl+P", self.print_book)
        self.a_page = A("Page Setup…", None, None, uno=".uno:PageFormatDialog", tip="Paper, margins, headers and footers for printing")
        self.a_settings = A("Settings…", "ph.gear", None, self.open_settings)
        self.a_close = A("Close", None, "Ctrl+W", self.close)
        self.a_quit = A("Quit", None, "Ctrl+Q", self.close)
        # Edit
        self.a_undo = A("Undo", "ph.arrow-counter-clockwise", "Ctrl+Z", uno=".uno:Undo")
        self.a_redo = A("Redo", "ph.arrow-clockwise", ["Ctrl+Y", "Ctrl+Shift+Z"], uno=".uno:Redo")
        self.a_cut = A("Cut", "ph.scissors", "Ctrl+X", self._on_canvas(g.cut))
        self.a_copy = A("Copy", "ph.copy", "Ctrl+C", self._on_canvas(g.copy))
        self.a_paste = A("Paste", "ph.clipboard", "Ctrl+V", self._on_canvas(g.paste))
        self.a_paste_plain = A("Paste Values Only", None, "Ctrl+Shift+V", self._on_canvas(g.paste_plain), tip="What was copied, without its formats and formulas")
        self.a_fill_down = A("Fill Down", None, "Ctrl+D", uno=".uno:FillDown", tip="Copy the top cell of the selection into the cells below it")
        self.a_fill_right = A("Fill Right", None, "Ctrl+R", uno=".uno:FillRight", tip="Copy the first cell of the selection into the cells to its right")
        self.a_clear = A("Empty the Cells", "ph.eraser", None, uno=".uno:ClearContents", tip="Remove what the selected cells hold, keeping their look  (Delete)")
        self.a_clear_format = A("Clear Formatting", None, "Ctrl+M", uno=".uno:ResetAttributes", tip="Back to the plain look, keeping what the cells hold")
        self.a_select_all = A("Select All", None, "Ctrl+A", self._select_all)
        self.a_find = A("Find…", "ph.magnifying-glass", "Ctrl+F", lambda: self.find_bar.open())
        self.a_replace = A("Find and Replace…", None, "Ctrl+H", lambda: self.find_bar.open(replace=True))
        self.a_find_next = A("Find Next", None, "F3", lambda: self.find_bar.find())
        self.a_find_prev = A("Find Previous", None, "Shift+F3", lambda: self.find_bar.find(True))
        self.a_goto = A("Go to a Cell…", None, "Ctrl+G", self._focus_name_box)
        # View
        self.a_night = A("Night Sheet", None, None, lambda: self._page_mode("night"), checkable=True, tip="Dark sheet, light writing. The file itself is unchanged")
        self.a_soft = A("Soft Paper", None, None, lambda: self._page_mode("soft"), checkable=True, tip="The true colours, a little less bright")
        self.a_white = A("True White", None, None, lambda: self._page_mode("white"), checkable=True, tip="Exactly what a printer or another program shows")
        self.view_group = QActionGroup(self)
        for a, mode in ((self.a_night, "night"), (self.a_soft, "soft"), (self.a_white, "white")):
            self.view_group.addAction(a)
            a.setChecked(self.settings["page_mode"] == mode)
        self.a_zoom_in = A("Zoom In", "ph.magnifying-glass-plus", ["Ctrl+=", "Ctrl++"], lambda: self._zoom_to(self.canvas.zoom + 0.1))
        self.a_zoom_out = A("Zoom Out", "ph.magnifying-glass-minus", "Ctrl+-", lambda: self._zoom_to(self.canvas.zoom - 0.1))
        self.a_zoom_100 = A("Actual Size", None, "Ctrl+0", lambda: self._zoom_to(1.0))
        self.a_freeze_top = A("Keep the Top Row in Place", "ph.rows", None, lambda: self.freeze(1, 0), tip="The heading row stays in view while you scroll down")
        self.a_freeze_first = A("Keep the First Column in Place", "ph.columns", None, lambda: self.freeze(0, 1))
        self.a_freeze_here = A("Keep Everything Above and Left of the Cursor in Place", None, None, self.freeze_here)
        self.a_unfreeze = A("Let Everything Scroll", None, None, lambda: self.freeze(0, 0))
        self.a_show_formulas = A("Show Formulas", None, "Ctrl+`", uno=".uno:ToggleFormula", checkable=True, tip="Show the formulas in the cells in place of their results")
        self.a_grid_lines = A("Grid Lines", None, None, uno=".uno:ToggleSheetGrid", checkable=True)
        self.a_grid_lines.setChecked(True)
        self.a_full = A("Full Screen", None, "F11", self._full_screen, checkable=True)
        # Insert
        self.a_row_above = A("Row Above", "mdi6.table-row-plus-before", None, uno=".uno:InsertRowsBefore")
        self.a_row_below = A("Row Below", "mdi6.table-row-plus-after", None, uno=".uno:InsertRowsAfter")
        self.a_col_left = A("Column to the Left", "mdi6.table-column-plus-before", None, uno=".uno:InsertColumnsBefore")
        self.a_col_right = A("Column to the Right", "mdi6.table-column-plus-after", None, uno=".uno:InsertColumnsAfter")
        self.a_del_rows = A("Delete Rows", "mdi6.table-row-remove", None, uno=".uno:DeleteRows")
        self.a_del_cols = A("Delete Columns", "mdi6.table-column-remove", None, uno=".uno:DeleteColumns")
        self.a_chart = A("Chart…", "ph.chart-bar", None, self.insert_chart, tip="Turn the selected cells into a chart")
        self.a_pivot = A("Pivot Table…", "mdi6.table-pivot", None, lambda: self._not_yet(
            "Pivot tables", "A pivot table that is already in a workbook shows, and Data, Recalculate brings it up to date. Making a new one comes with version 0.2.\n\n"
            "Until then, SUMIF and COUNTIF summarise a table by category: click fx and type “total by category”."), tip="Summarise a long table by category")
        self.a_picture = A("Picture…", "ph.image", None, self.insert_picture)
        self.a_comment = A("Comment…", "ph.chat-text", "Ctrl+Alt+C", self.add_comment, tip="Attach a note to this cell")
        self.a_del_comment = A("Delete Comment", None, None, uno=".uno:DeleteNote")
        self.a_hyperlink = A("Link…", "ph.link", "Ctrl+K", uno=".uno:HyperlinkDialog")
        self.a_functions = A("Function…", "mdi6.function-variant", None, lambda: self.show_functions(), tip="Functions in plain words")
        self.a_sum = A("Sum", "mdi6.sigma", "Alt+=", uno=".uno:AutoSum", tip="Add up the numbers above or beside the cursor")
        self.a_date = A("Today's Date", None, "Ctrl+;", uno=".uno:InsertCurrentDate")
        self.a_time = A("Time Now", None, "Ctrl+Shift+;", uno=".uno:InsertCurrentTime")
        self.a_symbol = A("Special Character…", None, None, uno=".uno:InsertSymbol")
        self.a_names = A("Named Ranges…", None, None, uno=".uno:DefineName", tip="Give a range a name to use in formulas")
        # Format
        self.a_format_cells = A("Cells…", "ph.sliders", "Ctrl+1", uno=".uno:FormatCellDialog", tip="Number format, font, borders, alignment and protection")
        self.a_bold = A("Bold", "ph.text-bolder", "Ctrl+B", uno=".uno:Bold", checkable=True)
        self.a_italic = A("Italic", "ph.text-italic", "Ctrl+I", uno=".uno:Italic", checkable=True)
        self.a_under = A("Underline", "ph.text-underline", "Ctrl+U", uno=".uno:Underline", checkable=True)
        self.a_strike = A("Strikethrough", "ph.text-strikethrough", None, uno=".uno:Strikeout", checkable=True)
        self.a_left = A("Align Left", "ph.text-align-left", "Ctrl+L", uno=".uno:AlignLeft", checkable=True)
        self.a_centre = A("Center", "ph.text-align-center", "Ctrl+E", uno=".uno:AlignHorizontalCenter", checkable=True)
        self.a_right = A("Align Right", "ph.text-align-right", "Ctrl+Shift+R", uno=".uno:AlignRight", checkable=True)
        self.a_top = A("Top", None, None, uno=".uno:AlignTop")
        self.a_middle = A("Middle", None, None, uno=".uno:AlignVCenter")
        self.a_bottom = A("Bottom", None, None, uno=".uno:AlignBottom")
        self.a_wrap = A("Wrap Text", "mdi6.wrap", None, uno=".uno:WrapText", checkable=True, tip="Let long text use several lines inside its cell")
        self.a_merge = A("Merge and Center", "mdi6.table-merge-cells", None, uno=".uno:ToggleMergeCells", checkable=True, tip="Make the selected cells into one")
        self.a_general = A("General", None, "Ctrl+Shift+6", lambda: self._number(0), tip="Plain numbers, as typed")
        self.a_number = A("Number  1,234.50", None, "Ctrl+Shift+1", lambda: self._number(4))
        self.a_currency = A("Currency  $1,234.50", "ph.currency-dollar", "Ctrl+Shift+4", lambda: self._number(21), tip="Show as money")
        self.a_percent = A("Percent  12%", "ph.percent", "Ctrl+Shift+5", lambda: self._number(10), tip="Show as percent")
        self.a_date_format = A("Date  12/31/2026", None, "Ctrl+Shift+3", lambda: self._number(36))
        self.a_time_format = A("Time  18:00", None, None, lambda: self._number(60))
        self.a_scientific = A("Scientific  1.23E+03", None, None, uno=".uno:NumberFormatScientific")
        self.a_text_format = A("Text, Kept Exactly as Typed", None, None, lambda: self._number(100), tip="For codes: ZIP codes, phone and card numbers keep their zeros")
        self.a_more_decimals = A("More Decimal Places", "mdi6.decimal-increase", None, uno=".uno:NumberFormatIncDecimals")
        self.a_fewer_decimals = A("Fewer Decimal Places", "mdi6.decimal-decrease", None, uno=".uno:NumberFormatDecDecimals")
        self.a_fit_columns = A("Fit Columns to Their Contents", "ph.arrows-out-line-horizontal", None, uno=".uno:SetOptimalColumnWidthDirect")
        self.a_col_width = A("Column Width…", None, None, uno=".uno:ColumnWidth")
        self.a_row_height = A("Row Height…", None, None, uno=".uno:RowHeight")
        self.a_hide_rows = A("Hide Rows", None, None, uno=".uno:HideRow")
        self.a_show_rows = A("Show Hidden Rows", None, None, uno=".uno:ShowRow", tip="Select the rows around the hidden ones first")
        self.a_hide_cols = A("Hide Columns", None, None, uno=".uno:HideColumn")
        self.a_show_cols = A("Show Hidden Columns", None, None, uno=".uno:ShowColumn", tip="Select the columns around the hidden ones first")
        self.a_conditional = A("Colour Rules in This Sheet…", "ph.paint-brush-household", None, uno=".uno:ConditionalFormatManagerDialog",
                               tip="Conditional formatting: see and remove the rules that colour cells by what they hold")
        self.a_painter = A("Copy the Look", "ph.paint-roller", None, uno=".uno:FormatPaintbrush", checkable=True, tip="Format painter: click this, then the cells that should look the same")
        # Data
        self.a_sort_up = A("Sort Smallest First (A to Z)", "ph.sort-ascending", None, uno=".uno:SortAscending", tip="Sort the table by the cursor's column, smallest first")
        self.a_sort_down = A("Sort Largest First (Z to A)", "ph.sort-descending", None, uno=".uno:SortDescending", tip="Sort the table by the cursor's column, largest first")
        self.a_sort_dialog = A("Sort…", None, None, uno=".uno:DataSort", tip="Sort by one or more columns")
        self.a_filter = A("Filter", "ph.funnel", "Ctrl+Shift+L", uno=".uno:DataFilterAutoFilter", checkable=True, tip="Arrows on the headings, to show only the rows you pick")
        self.a_filter_more = A("Filter by Conditions…", None, None, uno=".uno:DataFilterStandardFilter")
        self.a_filter_clear = A("Show All Rows Again", None, None, uno=".uno:DataFilterRemoveFilter")
        self.a_validation = A("Allowed Values and Drop-Down Lists…", "mdi6.form-dropdown", None, uno=".uno:Validation", tip="Data validation: allow only certain values, or offer a list")
        self.a_split = A("Split Text into Columns…", None, None, uno=".uno:TextToColumns")
        self.a_duplicates = A("Find Duplicate Rows…", None, None, self.find_duplicates)
        self.a_group = A("Group", None, None, uno=".uno:Group")
        self.a_ungroup = A("Ungroup", None, None, uno=".uno:Ungroup")
        self.a_recalc = A("Recalculate", None, "F9", uno=".uno:Calculate")
        # Sheet
        self.a_sheet_add = A("Add a Sheet", "ph.plus", "Shift+F11", lambda: self.add_sheet())
        self.a_sheet_rename = A("Rename…", None, None, self.rename_sheet)
        self.a_sheet_copy = A("Duplicate", None, None, self.duplicate_sheet)
        self.a_sheet_delete = A("Delete…", None, None, self.delete_sheet)
        self.a_sheet_next = A("Next Sheet", None, "Ctrl+PgDown", lambda: self._step_sheet(1))
        self.a_sheet_prev = A("Previous Sheet", None, "Ctrl+PgUp", lambda: self._step_sheet(-1))
        self.a_protect = A("Protect This Sheet…", "ph.lock", None, uno=".uno:Protect", tip="Stop cells from being changed by accident")
        # Tools
        self.a_spell_dialog = A("Spelling…", None, "F7", uno=".uno:SpellDialog")
        self.a_spell = A("Check Spelling as You Type", None, None, uno=".uno:SpellOnline", checkable=True)
        self.a_check = A("Check for Mistakes", "ph.checks", "Ctrl+Shift+K", self.check, tip="Look for the slips that make a sheet quietly wrong")
        self.a_link = A("Phosphor Link", "mdi6.connection", None, lambda on: self._link(on), checkable=True,
                        tip="Let Phosphor Local AI on this computer read this workbook and suggest changes that you approve")
        self.a_journal = A("What Models Suggested…", None, None, self.show_journal)
        self.a_command = A("Find a Command…", "ph.compass", "Ctrl+/", self.find_command, tip="Type what you want to do")
        # Help
        self.a_keys = A("Keyboard Shortcuts", None, None, self.show_keys)
        self.a_howto = A("Using a Local AI", None, None, self.show_howto)
        self.a_guide = A("Guide", None, "F1", self.show_guide)
        self.a_updates = A("Check for Updates…", None, None, self.check_updates)
        self.a_report = A("Report a Problem…", None, None, lambda: QDesktopServices.openUrl(QUrl(ISSUES)))
        self.a_about = A(f"About {APP_NAME}", None, None, self.about)

    @staticmethod
    def _put(menu, actions) -> None:
        for a in actions:
            menu.addAction(a) if a is not None else menu.addSeparator()

    def _build_template_menu(self, m: QMenu) -> None:
        """The most wanted templates at the top, the rest by what they're for."""
        def add(menu, t):
            a = menu.addAction(t.name.replace("&", "&&"), lambda n=t.name: self.new_from_template(n))
            a.setToolTip(t.about)
            a.setStatusTip(t.about)
            a.setProperty("words", t.words)
        m.setToolTipsVisible(True)
        self._put(m, [self.a_template])
        m.addSection("Most wanted")
        for t in templates.most_wanted():
            add(m, t)
        m.addSection("By what it's for")
        for key, label in templates.GROUPS.items():
            sub = m.addMenu(label)
            sub.setToolTipsVisible(True)
            for t in templates.ordered(key):
                add(sub, t)
        self.own_menu = m.addMenu("My Templates")
        self.own_menu.aboutToShow.connect(self._fill_own)
        self._fill_own()
        m.addSeparator()
        m.addAction(self.a_own_template)

    def _fill_own(self) -> None:
        self.own_menu.clear()
        for path in templates.own():
            self.own_menu.addAction(path.stem.replace("&", "&&"), lambda p=path: self.new_from_template(p))
        if self.own_menu.isEmpty():
            self.own_menu.addAction("None yet: open or make a workbook, then Save as My Template").setEnabled(False)

    def save_own_template(self) -> None:
        if not self.book:
            return
        self.book.finish()
        first = (self._recovered or "") if self.doc.untitled else self.doc.path.stem
        name, ok = QInputDialog.getText(self, "Save as my template", "A name for it. Everything in the workbook is kept, the numbers too, so clear what you don't want to start with.", text=first)
        if not ok:
            return
        try:
            path = templates.own_path(name)
        except ValueError as e:
            QMessageBox.warning(self, APP_NAME, str(e))
            return
        if path.exists() and QMessageBox.question(self, APP_NAME, f"You already have a template called “{path.stem}”. Replace it?") != QMessageBox.Yes:
            return
        fresh = path.with_name(f".{path.stem}.{os.getpid()}.part.ods")
        try:
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            if not self.doc.save_as(fresh, "ods"):
                raise OSError("The engine could not write it.")
            os.chmod(fresh, 0o600)
            os.replace(fresh, path)
        except OSError as e:
            fresh.unlink(missing_ok=True)
            QMessageBox.warning(self, APP_NAME, f"The template could not be saved.\n\n{e}")
            return
        self.tip_label.setText(f"Saved as a template. It's under Templates, My Templates: {path.stem}.")

    def _build_menus(self):
        bar = self.menuBar()
        m = bar.addMenu("&File")
        self._put(m, [self.a_new, self.a_template, self.a_open])
        self.recent_menu = m.addMenu("Open Recent")
        self.recent_menu.aboutToShow.connect(self._fill_recent)
        self._put(m, [None, self.a_save, self.a_save_as, self.a_own_template, self.a_pdf, None, self.a_print, self.a_page, None, self.a_settings, None, self.a_close, self.a_quit])
        self._build_template_menu(bar.addMenu("Tem&plates"))
        m = bar.addMenu("&Edit")
        self._put(m, [self.a_undo, self.a_redo, None, self.a_cut, self.a_copy, self.a_paste, self.a_paste_plain, None, self.a_fill_down, self.a_fill_right,
                      self.a_clear, self.a_clear_format, None, self.a_select_all, self.a_goto, None, self.a_find, self.a_replace, self.a_find_next, self.a_find_prev])
        m = bar.addMenu("&View")
        self._put(m, [self.a_night, self.a_soft, self.a_white, None, self.a_zoom_in, self.a_zoom_out, self.a_zoom_100, None,
                      self.a_freeze_top, self.a_freeze_first, self.a_freeze_here, self.a_unfreeze, None, self.a_show_formulas, self.a_grid_lines, None, self.a_full])
        m = bar.addMenu("&Insert")
        self._put(m, [self.a_row_above, self.a_row_below, self.a_col_left, self.a_col_right, None, self.a_chart, self.a_picture, None,
                      self.a_functions, self.a_sum, self.a_date, self.a_time, None, self.a_comment, self.a_hyperlink, self.a_symbol, self.a_names])
        m = bar.addMenu("F&ormat")
        self._put(m, [self.a_format_cells, None, self.a_bold, self.a_italic, self.a_under, self.a_strike, None])
        n = m.addMenu("Number")
        self._put(n, [self.a_general, self.a_number, self.a_currency, self.a_percent, self.a_date_format, self.a_time_format, self.a_scientific, self.a_text_format, None,
                      self.a_more_decimals, self.a_fewer_decimals])
        n = m.addMenu("Align")
        self._put(n, [self.a_left, self.a_centre, self.a_right, None, self.a_top, self.a_middle, self.a_bottom])
        self.border_menu = m.addMenu("Borders")
        for name in BORDERS:
            self.border_menu.addAction(name, lambda n=name: self._border(n))
        self._put(m, [self.a_wrap, self.a_merge, None])
        n = m.addMenu("Rows and Columns")
        self._put(n, [self.a_fit_columns, self.a_col_width, self.a_row_height, None, self.a_hide_rows, self.a_show_rows, self.a_hide_cols, self.a_show_cols, None,
                      self.a_del_rows, self.a_del_cols])
        self._put(m, [None, self.a_conditional, self.a_painter, self.a_clear_format])
        m = bar.addMenu("&Data")
        self._put(m, [self.a_sort_up, self.a_sort_down, self.a_sort_dialog, None, self.a_filter, self.a_filter_more, self.a_filter_clear, None,
                      self.a_validation, self.a_split, self.a_duplicates, None, self.a_group, self.a_ungroup, None, self.a_recalc])
        m = bar.addMenu("&Sheet")
        self._put(m, [self.a_sheet_add, self.a_sheet_rename, self.a_sheet_copy, self.a_sheet_delete, None, self.a_sheet_next, self.a_sheet_prev, None, self.a_protect])
        m = bar.addMenu("&Tools")
        self._put(m, [self.a_check, self.a_spell_dialog, self.a_spell, None, self.a_link, self.a_journal, None, self.a_command])
        m = bar.addMenu("&Help")
        self._put(m, [self.a_guide, self.a_keys, self.a_howto, None, self.a_updates, self.a_report, None, self.a_about])

    def _colour_picker(self, menu: QMenu, colours, none: str, choose) -> QMenu:
        body = QWidget()
        grid = QGridLayout(body)
        grid.setContentsMargins(8, 6, 8, 6)
        grid.setSpacing(4)
        for i, (name, rgb) in enumerate(colours):
            b = QPushButton()
            b.setFixedSize(24, 24)
            b.setToolTip(name)
            b.setAccessibleName(name)
            b.setStyleSheet(f"background: #{rgb}; border: 1px solid {theme.BTN_EDGE}; border-radius: 4px; padding: 0;")
            b.clicked.connect(lambda _=False, v=rgb: (self._close_menus(), choose(int(v, 16))))
            grid.addWidget(b, i // 5, i % 5)
        menu.addAction(none, lambda: choose(-1))
        act = QWidgetAction(menu)
        act.setDefaultWidget(body)
        menu.addAction(act)
        menu.addAction("More…", lambda: self._uno(".uno:FormatCellDialog"))
        return menu

    @staticmethod
    def _close_menus() -> None:
        while QApplication.activePopupWidget():
            QApplication.activePopupWidget().close()

    def _colour_button(self, icon: str, tip: str, menu: QMenu, attr: str, repeat) -> QToolButton:
        """Click to use the last colour again, the arrow to pick another."""
        b = QToolButton()
        b.setPopupMode(QToolButton.MenuButtonPopup)
        b.setMenu(menu)
        b.setToolTip(tip)
        b.setAccessibleName(tip)
        b.clicked.connect(repeat)
        setattr(self, attr, b)
        b.icon_name = icon
        return b

    def _tint(self, button: QToolButton, rgb: int) -> None:
        pm = QPixmap(36, 36)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        qta.icon(button.icon_name, color=theme.LABEL).paint(p, 4, 0, 28, 28)
        p.fillRect(4, 29, 28, 6, QColor(rgb) if rgb >= 0 else QColor(theme.DIM))
        p.end()
        button.setIcon(QIcon(pm))

    def _row(self, name: str) -> QToolBar:
        tb = QToolBar(name, self)
        tb.setMovable(False)
        tb.setIconSize(QSize(18, 18))
        tb.setContextMenuPolicy(Qt.PreventContextMenu)
        self.addToolBar(tb)
        return tb

    def _menu_button(self, icon: str, tip: str, menu: QMenu) -> QToolButton:
        b = QToolButton()
        b.setIcon(qta.icon(icon, color=theme.LABEL, color_active=theme.HOVER_FG))
        b.setPopupMode(QToolButton.InstantPopup)
        b.setMenu(menu)
        b.setToolTip(tip)
        b.setAccessibleName(tip)
        return b

    def _build_toolbar(self):
        def put(tb, actions):
            for a in actions:
                tb.addAction(a) if a is not None else tb.addSeparator()
        tb = self._row("Main")
        put(tb, [self.a_new])
        b = QToolButton()
        b.setDefaultAction(self.a_template)
        b.setText("Templates")
        b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        tb.addWidget(b)
        put(tb, [self.a_open, self.a_save, self.a_print, None, self.a_undo, self.a_redo, None, self.a_cut, self.a_copy, self.a_paste, self.a_painter, None])
        self.font_box = FontBox()
        self.font_box.setFixedWidth(170)
        self.font_box.setToolTip("Font")
        self.font_box.setAccessibleName("Font")
        self.font_box.activated.connect(self._apply_font)
        tb.addWidget(self.font_box)
        self.size_box = QComboBox()
        self.size_box.setEditable(True)
        self.size_box.addItems(SIZES)
        self.size_box.setFixedWidth(62)
        self.size_box.setToolTip("Font size")
        self.size_box.setAccessibleName("Font size")
        self.size_box.activated.connect(self._apply_size)
        self.size_box.lineEdit().returnPressed.connect(self._apply_size)
        tb.addWidget(self.size_box)
        tb.addSeparator()
        put(tb, [self.a_bold, self.a_italic, self.a_under])
        self._ink, self._fill = 0xE03131, 0xFFF3BF
        inks = self._colour_picker(QMenu(self), COLOURS, "Automatic", self._set_ink)
        tb.addWidget(self._colour_button("mdi6.format-color-text", "Text colour", inks, "ink_button", lambda: self._set_ink(self._ink)))
        self._tint(self.ink_button, self._ink)
        fills = self._colour_picker(QMenu(self), COLOURS, "None", self._set_fill)
        tb.addWidget(self._colour_button("ph.paint-bucket", "Background colour of the cells", fills, "fill_button", lambda: self._set_fill(self._fill)))
        self._tint(self.fill_button, self._fill)
        tb.addWidget(self._menu_button("mdi6.border-all", "Borders", self.border_menu))

        self.addToolBarBreak()
        tb = self._row("Cells")
        put(tb, [self.a_left, self.a_centre, self.a_right, self.a_wrap, self.a_merge, None,
                 self.a_currency, self.a_percent, self.a_more_decimals, self.a_fewer_decimals, None,
                 self.a_row_above, self.a_col_left, self.a_del_rows, self.a_del_cols, self.a_fit_columns, None,
                 self.a_sum, self.a_functions, None, self.a_sort_up, self.a_sort_down, self.a_filter, self.a_freeze_top, None,
                 self.a_chart, self.a_validation, self.a_comment, None, self.a_check, self.a_command])
        gap = QWidget()
        gap.setSizePolicy(gap.sizePolicy().Policy.Expanding, gap.sizePolicy().Policy.Preferred)
        gap.setStyleSheet("background: transparent;")
        tb.addWidget(gap)
        tb.addAction(self.a_link)
        for w in (self.font_box, self.size_box):
            w.setFocusPolicy(Qt.ClickFocus)

    def _build_status(self):
        sb = self.statusBar()
        sb.setSizeGripEnabled(False)
        self.tip_label = QLabel("")
        self.tip_label.setTextFormat(Qt.PlainText)
        sb.addWidget(self.tip_label, 1)
        self.stats_label = QLabel("")
        self.stats_label.setToolTip("Of the selected cells")
        sb.addPermanentWidget(self.stats_label)
        self.link_label = QLabel("")
        self.link_label.setStyleSheet(f"color: {theme.GREEN};")
        sb.addPermanentWidget(self.link_label)
        self.zoom_label = QLabel("100%")
        self.zoom_slider = QSlider(Qt.Horizontal)
        self.zoom_slider.setRange(30, 300)
        self.zoom_slider.setValue(100)
        self.zoom_slider.setFixedWidth(110)
        self.zoom_slider.setFocusPolicy(Qt.NoFocus)
        self.zoom_slider.setAccessibleName("Zoom")
        self.zoom_slider.valueChanged.connect(lambda v: self._zoom_to(v / 100))
        sb.addPermanentWidget(self.zoom_slider)
        sb.addPermanentWidget(self.zoom_label)
        by = QLabel(f"{APP_NAME} {__version__}  ·  By Dennis Godowsky, a.k.a. Cate-Tech")
        by.setObjectName("dim")
        sb.addPermanentWidget(by)

    # ---- engine commands ------------------------------------------------------------

    @property
    def doc(self) -> lok.Document | None:
        return self.book.doc if self.book else None

    def _uno(self, command: str, args: str | None = None) -> None:
        if self.book and not self._syncing:
            self._close_applied()
            self.doc.command(command, args)
            self.book.touch()
            self.canvas.setFocus()

    def _apply_font(self) -> None:
        self._uno(".uno:CharFontName", json.dumps({"CharFontName.FamilyName": {"type": "string", "value": self.font_box.currentText()}}))

    def _apply_size(self) -> None:
        try:
            size = float(self.size_box.currentText().replace(",", "."))
        except ValueError:
            return
        if 1 <= size <= 400:
            self._uno(".uno:FontHeight", json.dumps({"FontHeight.Height": {"type": "float", "value": f"{size:g}"}}))

    def _set_ink(self, rgb: int) -> None:
        if rgb >= 0:
            self._ink = rgb
            self._tint(self.ink_button, rgb)
        self._uno(".uno:Color", _args(Color__Color=rgb))

    def _set_fill(self, rgb: int) -> None:
        if rgb >= 0:
            self._fill = rgb
            self._tint(self.fill_button, rgb)
        self._uno(".uno:BackgroundColor", _args(BackgroundColor=rgb))

    def _number(self, key: int) -> None:
        self._uno(".uno:NumberFormatValue", _args(NumberFormatValue=key))

    def _border(self, name: str) -> None:
        left, right, top, bottom, inner_h, inner_v = BORDERS[name]

        def line(on: int) -> dict:
            # colour, inner width, outer width, distance, style, width: a thin solid line, or none
            return {"type": "[]any", "value": [{"type": "com.sun.star.table.BorderLine2", "value": {
                "Color": {"type": "com.sun.star.util.Color", "value": 0}, "InnerLineWidth": {"type": "short", "value": 0},
                "OuterLineWidth": {"type": "short", "value": 18 if on else 0}, "LineDistance": {"type": "short", "value": 0},
                "LineStyle": {"type": "short", "value": 0 if on else 32767}, "LineWidth": {"type": "unsigned long", "value": 18 if on else 0}}}]}
        # The engine's own toolbar sends borders the same way: one line per side.
        args = {"OuterBorder": {"type": "[]any", "value": [line(left)["value"][0], line(right)["value"][0], line(top)["value"][0], line(bottom)["value"][0],
                                                           {"type": "long", "value": 0}]},
                "InnerBorder": {"type": "[]any", "value": [line(inner_h)["value"][0], line(inner_v)["value"][0], {"type": "short", "value": 127}, {"type": "long", "value": 0}]}}
        self._uno(".uno:SetBorderStyle", json.dumps(args))

    def _not_yet(self, what: str, said: str) -> None:
        QMessageBox.information(self, what, said)

    def _select_all(self) -> None:
        box = QApplication.focusWidget()
        if isinstance(box, QLineEdit):
            return box.selectAll()
        self._uno(".uno:SelectAll")

    def work(self, job, said: str = ""):
        """Run a job that takes several engine steps: the grid holds still meanwhile."""
        if not self.book:
            return None
        self._safety_copy()                 # several engine steps in a row: never risk unsaved work on them
        self.canvas.pause()
        self._busy += 1
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            return job()
        except (RuntimeError, OSError, ValueError) as e:
            QApplication.restoreOverrideCursor()
            QApplication.setOverrideCursor(Qt.ArrowCursor)
            QMessageBox.warning(self, APP_NAME, (said + "\n\n" if said else "") + str(e))
            return None
        finally:
            self.book.finish()
            self._busy -= 1
            QApplication.restoreOverrideCursor()
            self._modified = True
            self._touched()
            self.canvas.reset()
            self.canvas.resume()
            self._refresh_tabs()
            self._retitle()

    # ---- the formula line and the name box ------------------------------------------

    def _on_address(self, address: str) -> None:
        if not self.name_box.hasFocus():
            self.name_box.setText(address)

    def _on_formula(self, text: str) -> None:
        if not self.formula.hasFocus():
            self.formula.setText(text)

    def _on_typing(self, on: bool) -> None:
        self.tip_label.setText("Enter keeps what you typed, Escape leaves the cell as it was. Alt+Enter starts a new line in the cell." if on else "")

    def _bar_edited(self, _text: str) -> None:
        if not self._bar_cell:
            self._bar_cell = cells.name(*self.canvas.cell)

    def _commit_formula(self, text: str) -> None:
        if not self.book:
            return
        where = self._bar_cell or cells.name(*self.canvas.cell)
        self._bar_cell = ""
        self._close_applied()
        self.canvas.go(where)
        self.doc.do(".uno:EnterString", _args(StringName=text))
        self.book.touch()
        self.canvas.setFocus()
        self.doc.key(0, 1024)               # down one cell, as Enter does in the grid

    def _abandon_formula(self) -> None:
        self._bar_cell = ""
        self.canvas.setFocus()
        if self.doc:
            self.canvas.go(cells.name(*self.canvas.cell))       # the engine says again what the cell holds

    def _focus_name_box(self) -> None:
        self.name_box.setFocus()
        self.name_box.selectAll()

    def _go_typed(self) -> None:
        text = self.name_box.text().strip()
        if not text or not self.book:
            return
        sheet, where = cells.split_sheet(text)
        try:
            if sheet:
                self.book.show_sheet(sheet)
                self._refresh_tabs()
                self.canvas.reset()
            cells.parse_range(where)
            self.canvas.go(where.upper() if where.replace(":", "").replace("$", "").isalnum() else where)
        except ValueError:
            self.canvas.go(text)            # a named range, perhaps: the engine knows
        self.canvas.setFocus()

    def _insert_function(self, start: str) -> None:
        """Start a formula in the formula line, ready for what goes between the brackets."""
        self._bar_cell = cells.name(*self.canvas.cell)
        self.formula.setText(start)
        self.formula.setFocus()
        self.formula.setCursorPosition(len(start))
        self.tip_label.setText("Click cells or type what goes between the brackets, close the bracket, then press Enter.")

    # ---- sheets ---------------------------------------------------------------------

    def _refresh_tabs(self) -> None:
        if not self.book:
            return
        names, now = self.book.sheet_names(), self.doc.part()
        self.tabs.blockSignals(True)
        while self.tabs.count() > len(names):
            self.tabs.removeTab(self.tabs.count() - 1)
        for i, name in enumerate(names):
            if i < self.tabs.count():
                self.tabs.setTabText(i, name.replace("&", "&&"))
            else:
                self.tabs.addTab(name.replace("&", "&&"))
        self.tabs.setCurrentIndex(now)
        self.tabs.blockSignals(False)
        for a in (self.a_sheet_delete,):
            a.setEnabled(len(names) > 1)

    def _tab_picked(self, index: int) -> None:
        if not self.book or index < 0 or index == self.doc.part():
            return
        self.book.finish()
        self.doc.set_part(index)
        self.doc.settle()
        self.canvas.set_freeze(0, 0)
        self.canvas.reset()
        self._freeze_from_file()
        self.canvas.setFocus()

    def _freeze_from_file(self) -> None:
        """What is kept in place on this sheet, as the workbook has it."""
        try:
            s = self.book.read().sheets[self.doc.part()]
        except (RuntimeError, IndexError, OSError):
            return
        self.canvas.set_freeze(s.freeze_rows, s.freeze_cols)

    def _step_sheet(self, by: int) -> None:
        if self.book and self.tabs.count():
            self.tabs.setCurrentIndex((self.tabs.currentIndex() + by) % self.tabs.count())

    def _tab_menu(self, at) -> None:
        index = self.tabs.tabAt(at)
        if index >= 0 and index != self.tabs.currentIndex():
            self.tabs.setCurrentIndex(index)
        menu = QMenu(self)
        self._put(menu, [self.a_sheet_add, self.a_sheet_rename, self.a_sheet_copy, self.a_sheet_delete, None, self.a_protect])
        menu.exec(self.tabs.mapToGlobal(at))

    def _free_name(self) -> str:
        taken = {n.lower() for n in self.book.sheet_names()}
        n = len(taken) + 1
        while f"sheet{n}" in taken:
            n += 1
        return f"Sheet{n}"

    def add_sheet(self, name: str = "") -> None:
        if self.book:
            self.work(lambda: (self.book.add_sheet(name or self._free_name(), after=self.doc.part() + 1), self.canvas.set_freeze(0, 0)))

    def rename_sheet(self) -> None:
        if not self.book:
            return
        old = self.book.sheet_names()[self.doc.part()]
        new, ok = QInputDialog.getText(self, "Rename the sheet", "Name:", text=old)
        if ok and new.strip() and new.strip() != old:
            self.work(lambda: self.book.rename_sheet(old, new))

    def duplicate_sheet(self) -> None:
        if self.book:
            self.work(lambda: self.book.duplicate_sheet())

    def delete_sheet(self) -> None:
        if not self.book or self.doc.parts() < 2:
            return
        name = self.book.sheet_names()[self.doc.part()]
        box = QMessageBox(QMessageBox.Warning, APP_NAME, f"Delete the sheet “{name}” and everything on it?", parent=self)
        box.setInformativeText("Formulas on other sheets that use it will show #REF!. Undo brings it back.")
        go = box.addButton("Delete the Sheet", QMessageBox.DestructiveRole)
        box.setDefaultButton(box.addButton(QMessageBox.Cancel))
        box.exec()
        if box.clickedButton() is go:
            self.work(lambda: self.book.delete_sheet(name))

    def freeze(self, rows: int, cols: int) -> None:
        if self.book:
            self.work(lambda: self.book.freeze(rows, cols))
            self.canvas.set_freeze(rows, cols)

    def freeze_here(self) -> None:
        row, col = self.canvas.cell
        self.freeze(row, col)

    # ---- inserting ------------------------------------------------------------------

    def insert_chart(self) -> None:
        if not self.book:
            return
        r = self.canvas.selected_range()
        if cells.count(r) < 2:
            self.tip_label.setText("Select the cells to chart first, headings included; or put the cursor inside the table and try again.")
        self._uno(".uno:InsertObjectChart")

    def insert_picture(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Insert a picture", self._folder(), PICTURES)
        if path and self.book:
            self._uno(".uno:InsertGraphic", _args(FileName=Path(path).as_uri()))

    def add_comment(self) -> None:
        if not self.book:
            return
        where = cells.name(*self.canvas.cell)
        try:
            old = self.book.read().sheets[self.doc.part()].notes.get(self.canvas.cell, "")
        except (RuntimeError, IndexError):
            old = ""
        text, ok = QInputDialog.getMultiLineText(self, f"Comment on {where}", "A small mark in the cell's corner shows that it has a comment.", old)
        if ok and text.strip():
            if old:
                self.doc.do(".uno:DeleteNote")
            self._uno(".uno:InsertAnnotation", _args(Text=text.strip()))

    def find_duplicates(self) -> None:
        """Rows of the table around the cursor that appear more than once. Looks; changes nothing."""
        if not self.book:
            return
        s = self.book.read().sheets[self.doc.part()]
        r = self.canvas.selected_range()
        if cells.count(r) < 2:
            r = (0, 0, max(0, s.rows - 1), max(0, s.cols - 1))
        seen: dict[tuple, int] = {}
        twice: list[tuple[int, int]] = []
        for row in range(r[0], min(r[2], s.rows - 1) + 1):
            key = tuple(s.show(row, col).strip().lower() for col in range(r[1], min(r[3], s.cols - 1) + 1))
            if not any(key):
                continue
            if key in seen:
                twice.append((row, seen[key]))
            else:
                seen[key] = row
        if not twice:
            QMessageBox.information(self, "Duplicate rows", f"No row in {cells.range_name(r[0], r[1], min(r[2], max(0, s.rows - 1)), min(r[3], max(0, s.cols - 1)))} appears twice.")
            return
        lines = "\n".join(f"Row {a + 1} is the same as row {b + 1}" for a, b in twice[:200])
        self._text_window("Duplicate rows", f"{len(twice)} row{'s' if len(twice) != 1 else ''} appear more than once. Nothing was changed.\n\n" + lines
                          + "\n\nTo remove one, right-click its row number and choose Delete Rows.")

    def _dropped(self, paths: list[str]) -> None:
        for p in paths:
            if p.lower().endswith(PICTURE_ENDS) and self.book:
                self._uno(".uno:InsertGraphic", _args(FileName=Path(p).as_uri()))
            else:
                self.open_file(p)

    # ---- right-click menus ----------------------------------------------------------

    def _context_menu(self, at, kind: str) -> None:
        if not self.book:
            return
        menu = QMenu(self)
        if kind == "column":
            self._put(menu, [self.a_cut, self.a_copy, self.a_paste, None, self.a_col_left, self.a_col_right, self.a_del_cols, None, self.a_fit_columns, self.a_col_width,
                             self.a_hide_cols, self.a_show_cols, None, self.a_sort_up, self.a_sort_down, None, self.a_format_cells])
        elif kind == "row":
            self._put(menu, [self.a_cut, self.a_copy, self.a_paste, None, self.a_row_above, self.a_row_below, self.a_del_rows, None, self.a_row_height,
                             self.a_hide_rows, self.a_show_rows, None, self.a_format_cells])
        else:
            self._put(menu, [self.a_cut, self.a_copy, self.a_paste, self.a_paste_plain, None, self.a_row_above, self.a_row_below, self.a_col_left, self.a_col_right,
                             self.a_del_rows, self.a_del_cols, None, self.a_clear, self.a_clear_format, None, self.a_comment, self.a_del_comment, self.a_hyperlink, None,
                             self.a_sort_up, self.a_sort_down, self.a_filter, None, self.a_format_cells])
        menu.setAttribute(Qt.WA_DeleteOnClose)
        menu.popup(self.canvas.viewport().mapToGlobal(at))

    # ---- the side panel -------------------------------------------------------------

    def show_side(self, title: str, what: QWidget) -> None:
        self.side_title.setText(title)
        self.side_stack.setCurrentWidget(what)
        self.side.show()

    def close_side(self) -> None:
        self.side.hide()
        self.canvas.setFocus()

    def show_functions(self) -> None:
        self.show_side("Functions", self.functions)
        self.functions.ask.setFocus()
        self.functions.ask.selectAll()

    def check(self) -> None:
        if not self.book:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            found = checks.check(self.book.read())
        except (RuntimeError, OSError) as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, APP_NAME, str(e))
            return
        QApplication.restoreOverrideCursor()
        self.findings.show_findings(found)
        self.show_side("Check for Mistakes", self.findings)

    def _go_to_finding(self, sheet: str, cell: str) -> None:
        if not self.book:
            return
        try:
            self.book.show_sheet(sheet)
        except ValueError:
            return
        self._refresh_tabs()
        self.canvas.reset()
        self._freeze_from_file()
        self.canvas.go(cell)
        self.canvas.setFocus()

    # ---- what the engine reports ----------------------------------------------------

    def _on_engine(self, kind: int, payload: str) -> None:
        if kind in (lok.SEARCH_NOT_FOUND, lok.SEARCH_RESULT):
            self.find_bar.on_event(kind, payload)
        elif kind == lok.HYPERLINK_CLICKED:
            self.tip_label.setText(f"Link: {payload.strip()[:200]}   (Sheets doesn't open links by itself. Copy it into your browser if you trust it.)")
        elif kind == lok.ERROR:
            try:
                said = json.loads(payload).get("message", "")
            except ValueError:
                said = ""
            if said:
                self.tip_label.setText(said[:200])

    def _on_modified(self) -> None:
        if self._busy:
            return
        if not self._modified:
            self._modified = True
            self._retitle()
        if self.book:
            self.book.touch()
        self._touched()
        if self._applied and time.monotonic() - self._applied[1] > 1.5:
            self._close_applied()       # something else changed since: "undo all of it" would undo the wrong steps

    def _on_state(self, name: str, value: str) -> None:
        self._syncing = True
        try:
            toggles = {".uno:Bold": self.a_bold, ".uno:Italic": self.a_italic, ".uno:Underline": self.a_under, ".uno:Strikeout": self.a_strike,
                       ".uno:AlignLeft": self.a_left, ".uno:AlignHorizontalCenter": self.a_centre, ".uno:AlignRight": self.a_right, ".uno:WrapText": self.a_wrap,
                       ".uno:ToggleMergeCells": self.a_merge, ".uno:DataFilterAutoFilter": self.a_filter, ".uno:ToggleSheetGrid": self.a_grid_lines,
                       ".uno:SpellOnline": self.a_spell, ".uno:FormatPaintbrush": self.a_painter, ".uno:ToggleFormula": self.a_show_formulas}
            if name in toggles:
                toggles[name].setChecked(value == "true")
                if name == ".uno:ToggleMergeCells":
                    toggles[name].setEnabled(value != "disabled")
            elif name in (".uno:Undo", ".uno:Redo"):
                (self.a_undo if name.endswith("Undo") else self.a_redo).setEnabled(value != "disabled")
            elif name == ".uno:CharFontName":
                self.font_box.show_font(value)
            elif name == ".uno:FontHeight":
                self.size_box.setCurrentText(value.split(" ")[0] if value else "")
            elif name == ".uno:StateTableCell":
                self.stats_label.setText("" if value.strip() in ("", "Average: ; Sum: 0") else value.replace(";", "   "))
            elif name == ".uno:FreezePanes":
                pass
        finally:
            self._syncing = False

    # ---- view -----------------------------------------------------------------------

    def _page_mode(self, mode: str) -> None:
        self.canvas.set_page_mode(mode)
        self.settings["page_mode"] = mode
        self._keep_settings()

    def _zoom_to(self, zoom: float) -> None:
        self.canvas.set_zoom(round(zoom, 2))
        self._show_zoom()

    def _show_zoom(self) -> None:
        pct = round(self.canvas.zoom * 100)
        self.zoom_label.setText(f"{pct}%")
        self.zoom_slider.blockSignals(True)
        self.zoom_slider.setValue(pct)
        self.zoom_slider.blockSignals(False)

    def _full_screen(self, on: bool) -> None:
        self.showFullScreen() if on else self.showNormal()

    def _retitle(self) -> None:
        if not self.book:
            return self.setWindowTitle(APP_NAME)
        name = (self._recovered or "Untitled") if self.doc.untitled else self.doc.path.name
        self.setWindowTitle(f"{'• ' if self._modified else ''}{name} — {APP_NAME}")

    # ---- help -----------------------------------------------------------------------

    def _text_window(self, title: str, text: str) -> None:
        d = QDialog(self)
        d.setWindowTitle(title)
        d.resize(700, 560)
        box = QVBoxLayout(d)
        view = QPlainTextEdit(text, readOnly=True)
        box.addWidget(view)
        d.exec()
        self.canvas.setFocus()

    def show_keys(self) -> None:
        def walk(menu, rows, prefix=""):
            for a in menu.actions():
                if a.menu():
                    walk(a.menu(), rows, a.text().replace("&", "") + ": ")
                elif not a.shortcut().isEmpty():
                    keys = " or ".join(k.toString(QKeySequence.NativeText) for k in a.shortcuts())
                    rows.append(f"  {prefix + a.text().replace('&', '').rstrip('…'):<58}{keys}")
            return rows
        parts = []
        for top in self.menuBar().actions():
            rows = walk(top.menu(), [])
            if rows:
                parts.append(top.text().replace("&", "") + "\n" + "\n".join(rows))
        parts.append("In the grid\n" + "\n".join(f"  {what:<58}{keys}" for what, keys in (
            ("Type over the cell", "just type"), ("Change what the cell holds", "F2, or double-click"), ("A new line inside the cell", "Alt+Enter"),
            ("Keep what was typed and go down / right", "Enter / Tab"), ("Leave the cell as it was", "Escape"), ("Empty the cell", "Delete or Backspace"),
            ("To the edge of the data", "Ctrl+arrow keys"), ("To cell A1 / to the last filled cell", "Ctrl+Home / Ctrl+End"), ("Select while moving", "Shift+any of these"),
            ("Select the whole column / row", "Ctrl+Space / Shift+Space"), ("Fit a column to its contents", "double-click the line after its letter"),
            ("Scroll sideways", "Shift+mouse wheel"), ("Zoom", "Ctrl+mouse wheel"))))
        self._text_window("Keyboard shortcuts", "\n\n".join(parts))

    def show_howto(self) -> None:
        self._text_window("Using a local AI with Sheets", tools.howto())

    def show_guide(self) -> None:
        self._text_window("Phosphor Sheets guide", tools.guide().partition("## For a local AI")[0].replace("### ", "\n").replace("## ", "\n\n").replace("**", "").strip())

    def show_journal(self) -> None:
        try:
            lines = [json.loads(x) for x in journal.where().read_text(encoding="utf-8").splitlines()]
        except (OSError, ValueError):
            lines = []
        text = "\n\n".join(f"{x['time'][:16].replace('T', ' ')}  {x['from']}  {Path(x['deck']).name or 'Untitled'}\n" + "\n".join(["  applied: " + a for a in x["applied"]] + ["  turned down: " + r for r in x["refused"]])
                           for x in reversed(lines))
        self._text_window("What models suggested", text or "Nothing yet. Everything a model suggests, and what you did with it, is listed here.")

    def _commands(self) -> list[tuple]:
        out = []

        def walk(menu, prefix=""):
            for a in menu.actions():
                if a.menu():
                    walk(a.menu(), prefix + a.text().replace("&", "") + " › ")
                elif a.text() and not a.isSeparator() and a.isEnabled():
                    out.append((prefix + a.text().replace("&", "").rstrip("…"), a.toolTip().split("  (")[0] if a.toolTip() != a.text() else "", a.property("words") or "", a))
        for top in self.menuBar().actions():
            if top.menu() and top.menu() is not self.recent_menu:
                walk(top.menu(), top.text().replace("&", "") + " › ")
        for name, (attr, said, more) in PLACES.items():
            action = getattr(self, attr, None)
            if action is not None:
                out.append((action.text().replace("&", "").rstrip("…"), said, more + " " + name.replace("_", " "), action))
        return out

    def find_command(self) -> None:
        ask = helper.FindCommand(self._commands(), self)
        if ask.exec() and ask.picked is not None:
            QTimer.singleShot(0, ask.picked.trigger)

    def show_place(self, place: str) -> str:
        """Open the window or panel a place names, for a model that is showing the person around."""
        attr, said, _ = PLACES[place]
        action = getattr(self, attr)
        if action.isCheckable() or place in ("sort", "freeze", "merge", "wrap", "number_format", "autosum", "insert_rows", "column_width", "show_formulas", "sheets", "link", "view"):
            # These would change something at once. Say where it is and leave the click to the person.
            self.tip_label.setText(f"{action.text().rstrip('…')}: {said}")
            return f"Told the user where it is: {action.text().rstrip('…')}. {said} It was not clicked for them."
        QTimer.singleShot(0, action.trigger)
        return f"Opened {action.text().rstrip('…')}. {said}"

    # ---- Phosphor Link --------------------------------------------------------------

    def review(self, edits: list, source: str, why: str = "") -> dict:
        """Show proposed edits and apply what the person ticks. The only way a model's edits get in."""
        names = self.book.sheet_names()
        on_screen = names[self.doc.part()]
        edits = plan.tidy(edits)
        wrong = plan.validate(edits, names, on_screen)
        if wrong:
            return {"applied": [], "refused": [], "said": "Nothing was shown to the user or applied. " + " ".join(wrong), "problems": wrong}
        content = self.book.read()
        self._close_applied()
        ask = helper.Proposal(edits, content, on_screen, source, why, parent=self)
        self._come_forward("")
        agreed = bool(ask.exec())
        chosen, refused = (ask.chosen(), ask.left_out()) if agreed else ([], edits)
        described = {id(e): plan.describe(e, on_screen) for e in edits}
        applied: list[str] = []
        now: list[str] = []
        if chosen:
            self.book.mark()
            self.work(lambda: plan.apply(self.book, chosen, lambda i: applied.append(described[id(chosen[i])])), "Not everything could be applied. Undo takes back what was.")
            steps = self.book.steps
            try:
                now = plan.results(self.book, chosen[:len(applied)], on_screen)
            except (RuntimeError, OSError):
                now = []
            self._freeze_from_file()
            self._show_applied(source, len(applied), now, steps)
        left = [described[id(e)] for e in refused]
        failed = len(chosen) - len(applied)
        journal.add(source, "" if self.doc.untitled else str(self.doc.path), applied, left)
        said = (f"{len(applied)} applied" if applied else "nothing applied") + (f", {len(left)} turned down by the user" if left else "") + (f", {failed} failed" if failed else "") + "."
        out = {"applied": applied, "refused": left, "said": said[0].upper() + said[1:]}
        if now:
            out["now"] = now
        return out

    def _show_applied(self, source: str, n: int, now: list[str], steps: int) -> None:
        errors = [line for line in now if "error" in line]
        text = f"{n} change{'' if n == 1 else 's'} from {source} applied."
        if errors:
            text += " Look at this: " + "; ".join(errors[:3]) + "."
        elif now:
            text += " " + "; ".join(now[:4]) + ("…" if len(now) > 4 else ".")
        text += " Written by AI: check the numbers you rely on."
        self.applied_text.setText(text)
        self.applied_text.setStyleSheet(f"color: {theme.RED if errors else theme.LABEL}; background: transparent; border: none;")
        self._applied = (steps, time.monotonic())
        self.applied_bar.show()

    def _undo_applied(self) -> None:
        if self.book and self._applied:
            steps = self._applied[0]
            self._applied = None
            self.applied_bar.hide()
            self.work(lambda: self.book.undo(steps))
            self._freeze_from_file()
            self.tip_label.setText("The model's changes were taken back.")

    def _close_applied(self) -> None:
        if self._applied:
            self._applied = None
            self.applied_bar.hide()

    def _link(self, on: bool, quiet: bool = False) -> None:
        if on and not self.bus:
            if not quiet and not helper.LinkWarning(self).exec():
                self.a_link.setChecked(False)
                return
            try:
                self.bus = bus.Bus(self._from_link)
            except (RuntimeError, OSError) as e:
                self.a_link.setChecked(False)
                if not quiet:
                    QMessageBox.warning(self, APP_NAME, f"Phosphor Link could not start: {e}")
                return
        elif not on and self.bus:
            self.bus.close()
            self.bus = None
        if self.settings["link"] != on and not quiet:
            self.settings["link"] = on
            self._keep_settings()
        live = self.bus is not None
        self.a_link.setChecked(live)
        self.link_label.setText("Phosphor Link is on" if live else "")
        self.link_label.setToolTip("Phosphor Local AI on this computer can read this workbook and suggest changes. Tools, Phosphor Link switches it off.")

    def _from_link(self, tool: str, args: dict):
        """On the link's thread: hand the question to the window and wait for its answer."""
        box = {"tool": tool, "args": args, "ready": threading.Event()}
        self._ask.arrived.emit(box)
        if not box["ready"].wait(3600 if tool.startswith("propose") else 60):
            raise RuntimeError("Sheets is busy. Try again in a moment.")
        if "error" in box:
            raise RuntimeError(box["error"])
        return box["result"]

    def _serve(self, box: dict) -> None:
        try:
            box["result"] = self._answer(box["tool"], box["args"])
        except Exception as e:          # goes back to the asker; the window lives on
            box["error"] = str(e) or type(e).__name__
        finally:
            box["ready"].set()

    def _answer(self, tool: str, args: dict):
        if not self.book:
            raise RuntimeError("No workbook is open in Sheets.")
        if QApplication.activeModalWidget() or self.dialogs.showing() or self._busy:
            raise RuntimeError("The user is in the middle of something in Sheets (a window is open). Ask again when they're done.")
        if self.canvas.typing or self.formula.hasFocus():
            if tool.startswith("propose"):
                raise RuntimeError("The user is typing in a cell. Ask again when they have finished.")
        names = self.book.sheet_names()
        if tool == "status":
            return {"file": "" if self.doc.untitled else self.doc.path.name, "sheets": names, "on_screen": names[self.doc.part()], "cursor": self.canvas.address,
                    "unsaved": self._modified}
        if tool.startswith("propose"):
            answer = self.review(tools.edits_from(tool, args), "Phosphor Local AI", str(args.get("why", ""))[:400])
            if answer.get("refused") and not answer["applied"] and "problems" not in answer:
                answer["said"] = tools.NO
            return answer
        if tool == "show_me":
            if args.get("place") not in PLACES:
                raise ValueError("“place” should be one of: " + ", ".join(PLACES))
            self._come_forward("")
            return {"shown": self.show_place(args["place"])}
        if tool == "go_to":
            sheet = str(args.get("sheet") or "")
            row, col = cells.parse(str(args.get("cell", "")))
            self.book.show_sheet(sheet)
            self._refresh_tabs()
            self.canvas.reset()
            self._freeze_from_file()
            self.canvas.go(cells.name(row, col))
            return {"on_screen": names[self.doc.part()], "cursor": cells.name(row, col)}
        self.book.finish()
        return tools.answer(tool, args, self.book)

    # ---- files ----------------------------------------------------------------------

    def _set_book(self, book: Book) -> None:
        self.book = book
        self._modified = False
        self._password = None
        self._must_save_as = ""
        self._applied = None
        self.applied_bar.hide()
        self.canvas.set_document(book.doc)
        self._show_zoom()
        self._refresh_tabs()
        self._freeze_from_file()
        self._safety = recovery.SafetyCopy(None if book.doc.untitled else book.doc.path)
        self._unsaved_since_copy = False
        self.presence.set_path(None if book.doc.untitled else book.doc.path)
        self.formula.setText("")
        self.canvas._ask_cursor()
        self.canvas.go(self.canvas.address)     # so the engine says what that cell holds
        self._retitle()
        self.canvas.setFocus()

    def _drop_book(self) -> None:
        """Close what is open. The engine holds one workbook at a time: with two, formulas typed
        into one can come out wrong (measured; DECISIONS D6)."""
        self.dialogs.close_all()
        self.canvas.set_document(None)
        self._end_safety()
        if self.book:
            self.book.doc.close()
            self.book = None
        lok.discard_events()            # what the engine still had to say about the workbook that is gone
        self.dialogs.forget()
        if self._ready:
            self._ready.clean()
            self._ready = None

    def _may_discard(self) -> bool:
        if self.book:
            self.canvas.drain()
        if not self._modified:
            return True
        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        box.setText("Save the changes to this workbook?")
        box.setStandardButtons(QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        box.setDefaultButton(QMessageBox.Save)
        choice = box.exec()
        if choice == QMessageBox.Save:
            return self.save()
        return choice == QMessageBox.Discard

    def is_blank(self) -> bool:
        return bool(self.book) and self.doc.untitled and not self._modified

    def start_blank(self) -> None:
        self._drop_book()
        self._set_book(Book.new())

    def new_window(self) -> None:
        """File > New. Every workbook has a window of its own, so nothing is ever replaced."""
        if not instances.new_window():
            if self._may_discard():
                self.start_blank()

    def new_from_template(self, which: "str | Path" = "", examples: bool = True) -> None:
        """A new workbook from a template: one of Sheets' by its name, one of the person's own by its path."""
        if not which:
            ask = helper.TemplatePicker(self)
            if not ask.exec():
                return
            which, examples = ask.chosen(), ask.examples()
        own = isinstance(which, Path)
        if not self.is_blank():
            if instances.new_window(["--my-template", which.stem] if own else ["--template", which] + ([] if examples else ["--no-examples"])):
                return
            if not self._may_discard():
                return
        self._drop_book()
        QApplication.setOverrideCursor(Qt.WaitCursor)
        said = ""
        try:
            doc = templates.open_own(which) if own else templates.open_document(which, examples)
        except (lok.EngineError, OSError) as e:
            doc, said = lok.Document.new(), str(e)
        finally:
            QApplication.restoreOverrideCursor()
        lok.discard_events()
        self._set_book(Book(doc))
        if said:
            QMessageBox.warning(self, APP_NAME, f"The template could not be opened.\n\n{said}")
            return
        self._recovered = which.stem if own else which
        self.canvas.go("A1")
        self._retitle()
        self.tip_label.setText("Save keeps it under a name of your own. The template itself stays as it is.")

    def _folder(self) -> str:
        """Where the file windows start: next to the open file, or the chosen folder."""
        if self.book and not self.doc.untitled:
            return str(self.doc.path.parent)
        chosen = self.settings["save_folder"]
        if chosen and Path(chosen).is_dir():
            return chosen
        return QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation) or str(Path.home())

    def open_dialog(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Open", self._folder(), OPEN_FILTER)
        for path in paths:
            self.open_file(path)

    def open_file(self, path: str) -> bool:
        """Open a file the person picked: here if this window is blank, else in a window of its
        own. A file some window already has open is shown, not opened a second time."""
        if self.book and not self.doc.untitled and instances._same(str(self.doc.path), path):
            self._come_forward("")
            return True
        other = instances.holder(path)
        if other and instances.bring_forward(other):
            return True
        if self.is_blank() or not self.book:
            return self.open_path(path)
        if instances.new_window([path]):
            return True
        return self._may_discard() and self.open_path(path)

    def _come_forward(self, token: str) -> None:
        """Show this window: another Sheets was asked for the file it has, or a model has a question."""
        if token:
            os.environ["XDG_ACTIVATION_TOKEN"] = token      # the desktop's leave to take the focus
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()
        if self.windowHandle():
            self.windowHandle().requestActivate()
        QApplication.alert(self)

    def _fill_recent(self) -> None:
        self.recent_menu.clear()
        for path in self.settings["recent"]:
            if Path(path).is_file():
                self.recent_menu.addAction(Path(path).name.replace("&", "&&"), lambda p=path: self.open_file(p)).setToolTip(path)
        if self.recent_menu.isEmpty():
            self.recent_menu.addAction("Nothing yet").setEnabled(False)
        else:
            self.recent_menu.addSeparator()
            self.recent_menu.addAction("Forget This List", self._forget_recent)

    def _forget_recent(self) -> None:
        self.settings["recent"] = []
        self._keep_settings()

    def _remember(self, path: Path) -> None:
        if self.settings["keep_recent"]:
            self.settings["recent"] = [str(path), *(p for p in self.settings["recent"] if p != str(path))][:12]
            self._keep_settings()

    def _ask_password(self, name: str, wrong: bool) -> str | None:
        text, ok = QInputDialog.getText(
            self, "Password", ("That password didn't open it. " if wrong else "") + f"Password for {name}:", QLineEdit.Password)
        return text if ok else None

    def _cannot(self, said: str) -> None:
        QMessageBox.warning(self, APP_NAME, said)

    def open_path(self, path: str) -> bool:
        """Open a file in this window, replacing what is here (which the caller made sure may go)."""
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            ready = opening.check(path)
            opening.to_workbook(ready)      # a table of plain text is read by a program of its own
        except opening.CannotOpen as e:
            QApplication.restoreOverrideCursor()
            self._cannot(str(e))
            return False
        QApplication.restoreOverrideCursor()
        self._drop_book()               # before the new one is loaded: one workbook at a time
        password, doc = None, None
        while doc is None:
            try:
                with stuck.Watch(Path(path).name):
                    doc = lok.Document(ready.load, password)
            except lok.PasswordNeeded:
                password = self._ask_password(Path(path).name, password is not None)
                if password is None:
                    break
            except lok.EngineError as e:
                self._cannot(str(e))
                break
        if doc is not None and not doc.is_spreadsheet():
            doc.close()
            doc = None
            self._cannot(f"{Path(path).name} isn't a spreadsheet.")
        if doc is None:
            ready.clean()
            self._set_book(Book.new())
            return False
        real = Path(path).resolve()
        doc.path, doc.stamp = real, real.stat().st_mtime_ns
        self._ready = ready
        self._set_book(Book(doc))
        self._password = password
        self._remember(real)
        ext = real.suffix.lower()
        if ready.text_table:
            self._must_save_as = "text"
            self.tip_label.setText(ready.said)
        elif ready.macros or ext in (".xlsm", ".xltm"):
            self._must_save_as = "macros"
            QTimer.singleShot(0, lambda: QMessageBox.information(self, APP_NAME, MACROS))
        elif ext.lstrip(".") not in SAVE_FILTERS.values():
            self._must_save_as = "format"
        if doc.read_only:
            self.tip_label.setText("This file is protected against changes. Save As makes a copy you can change.")
        return True

    # ---- safety copies --------------------------------------------------------------

    def _start_safety_timer(self) -> None:
        minutes = self.settings["safety_minutes"]
        self._safety_timer.stop()
        if minutes:
            self._safety_timer.start(minutes * 60_000)

    def _touched(self) -> None:
        self._unsaved_since_copy = True

    def _safety_copy(self) -> None:
        # A password-protected file gets no safety copy: the copy would hold its numbers in the open.
        if self.book and self._safety and self._modified and self._unsaved_since_copy and not self._password and not self.dialogs.showing() and not self._busy and not self.canvas.typing:
            if self._safety.write(self.doc):
                self._unsaved_since_copy = False

    def _end_safety(self) -> None:
        """The workbook was saved, or closed on purpose: its copies have done their job."""
        if self._leftover:
            shutil.rmtree(self._leftover, ignore_errors=True)
            self._leftover = None
        if self._safety:
            self._safety.remove()
            self._safety = None

    def offer_recovery(self) -> bool:
        """At start: is there work a crashed session left behind?"""
        found = recovery.leftovers()
        if not found or not self.is_blank():
            return False
        ask = windows.RecoverWindow(found, self)
        ask.exec()
        chosen = found[max(0, ask.index())]
        if ask.choice == "delete":
            shutil.rmtree(chosen["dir"], ignore_errors=True)
        elif ask.choice == "open" and self.open_path(str(chosen["copy"])):
            # Opened as a new, unsaved workbook: the original is never overwritten unasked.
            self.settings["recent"] = [p for p in self.settings["recent"] if p != str(chosen["copy"])]
            self._keep_settings()
            self.doc.untitled = True
            self.presence.set_path(None)
            self._recovered = Path(chosen["original"]).stem if chosen.get("original") else "Recovered"
            self._modified = True
            self._leftover = chosen["dir"]
            self._retitle()
            return True
        return False

    _recovered = ""
    _leftover: Path | None = None

    # ---- printing, exporting, settings ----------------------------------------------

    def _pdf_of(self, target: Path, whole: bool, options: dict | None = None) -> bool:
        """A PDF of this sheet or of every sheet. The engine prints whole workbooks; for one sheet
        it gets a copy of the workbook with only that sheet printable."""
        self.book.finish()
        options = dict(options or {})
        if not whole and self.doc.parts() > 1:
            options["SheetRange"] = {"type": "string", "value": str(self.doc.part() + 1)}
        return self.doc.save_as(target, "pdf", options=options or None)

    def print_book(self) -> None:
        if not self.book:
            return
        with tempfile.TemporaryDirectory(prefix="psheets-print-") as d:
            def make(what: int) -> str:
                pdf = Path(d, f"print-{what}.pdf")
                options = {"SinglePageSheets": {"type": "boolean", "value": "true"}} if what == 2 else None
                if not pdf.exists() and not self._pdf_of(pdf, what != 0, options):
                    raise RuntimeError("Could not prepare the sheet for printing.")
                return str(pdf)
            title = "Untitled" if self.doc.untitled else self.doc.path.name
            try:
                windows.PrintWindow(make, title, 1, self).exec()
            except RuntimeError as e:
                QMessageBox.warning(self, APP_NAME, str(e))
        self.canvas.setFocus()

    def export_pdf(self) -> None:
        if not self.book:
            return
        ask = windows.PdfOptions(self.book.sheet_names()[self.doc.part()], self)
        if not ask.exec():
            return
        start = str(Path(self._folder(), (self._recovered or "Untitled") + ".pdf")) if self.doc.untitled else str(self.doc.path.with_suffix(".pdf"))
        path, _ = QFileDialog.getSaveFileName(self, "Export as PDF", start, "PDF (*.pdf)")
        if path:
            target = Path(path if path.lower().endswith(".pdf") else path + ".pdf")
            if not self._pdf_of(target, ask.whole_workbook(), ask.options()):
                QMessageBox.warning(self, APP_NAME, f"Could not export {target.name}.")
            else:
                self.tip_label.setText(f"Saved {target.name}.")

    def _keep_settings(self) -> None:
        try:
            settings.save(self.settings)
        except OSError as e:
            self.tip_label.setText(f"Could not keep the settings: {e.strerror}.")

    def open_settings(self) -> None:
        w = windows.SettingsWindow(self.settings, self)
        if w.exec():
            self.settings = w.result_values()
            self._keep_settings()
            self._start_safety_timer()
            if self.a_spell.isChecked() != self.settings["spelling"]:
                self._uno(".uno:SpellOnline")          # it only knows how to flip

    def save(self) -> bool:
        if not self.book:
            return False
        ext = self.doc.path.suffix.lstrip(".").lower()
        if self.doc.untitled or self._must_save_as or self.doc.read_only or ext not in SAVE_FILTERS.values():
            return self.save_as()
        return self._write(self.doc.path, ext)

    def save_as(self) -> bool:
        if not self.book:
            return False
        kinds = SAVE_FILTERS.values()
        if self.doc.untitled:
            first = self._recovered or "Untitled"
            start = Path(self._folder(), "".join(c for c in first if c not in '/\\:*?"<>|\n').strip()[:60] or "Untitled").as_posix() + ".ods"
        elif self._must_save_as == "macros":
            start = str(self.doc.path.with_name(self.doc.path.stem + " (no macros).xlsx"))
        elif self._must_save_as == "text":
            start = str(self.doc.path.with_suffix(".ods"))
        else:
            start = str(self.doc.path if self.doc.path.suffix.lstrip(".").lower() in kinds else self.doc.path.with_suffix(".ods"))
        now = Path(start).suffix.lstrip(".").lower()
        path, chosen = QFileDialog.getSaveFileName(self, "Save As", start, ";;".join(SAVE_FILTERS), next(k for k, v in SAVE_FILTERS.items() if v == now))
        if not path:
            return False
        ext, target = SAVE_FILTERS.get(chosen, "ods"), Path(path)
        typed = target.suffix.lstrip(".").lower()
        if typed in kinds and (typed == ext or typed != now):
            ext = typed
        elif typed in kinds:                    # the name still has the old ending: the list decides
            target = target.with_suffix("." + ext)
            if target.exists() and QMessageBox.question(self, APP_NAME, f"{target.name} is already there. Replace it?") != QMessageBox.Yes:
                return False
        else:
            target = target.with_name(target.name + "." + ext)
        if ext == "csv" and not self._confirm_csv(target):
            return False
        return self._write(target, ext)

    def _confirm_csv(self, target: Path) -> bool:
        box = QMessageBox(QMessageBox.Warning, APP_NAME, "A .csv file keeps only what this one sheet shows.", parent=self)
        more = f" The other {self.doc.parts() - 1} sheet{'s are' if self.doc.parts() > 2 else ' is'} left out." if self.doc.parts() > 1 else ""
        box.setInformativeText(f"No formulas (their results are written), no formats, no charts, no comments.{more}\n\nTo keep everything, also save as .ods or .xlsx.")
        go = box.addButton(f"Save {target.name}", QMessageBox.AcceptRole)
        box.setDefaultButton(box.addButton(QMessageBox.Cancel))
        box.exec()
        return box.clickedButton() is go

    def _write(self, target: Path, ext: str) -> bool:
        self.book.finish()
        if self._password and not self._confirm_open_text(target):
            return False
        other = instances.holder(target)
        if other:
            self._cannot(f"{target.name} is open in another Sheets window. Saving over it from here would undo what is being done there.\n\nSave under another name, or close that window first.")
            instances.bring_forward(other)
            return False
        if not self.doc.untitled and target.resolve() == self.doc.path and target.exists() and target.stat().st_mtime_ns != self.doc.stamp:
            if QMessageBox.question(self, APP_NAME, f"{target.name} was changed by another program since you opened it. Replace it with what you have here?") != QMessageBox.Yes:
                return False
        # Written beside the target first: a full disk or a crash never costs the file that was there.
        fresh = target.with_name(f".{target.name}.{os.getpid()}.part.{ext}")
        try:
            # A .csv is a copy of one sheet's values, written by Sheets itself: the workbook stays what it is.
            ok = self.book.write_csv(fresh) if ext == "csv" else self.doc.save_as(fresh, ext, take_ownership=True)
        except lok.EngineError as e:
            self._cannot(str(e))
            return False
        try:
            if ok and fresh.stat().st_size:
                if target.exists():
                    shutil.copymode(target, fresh)
                os.replace(fresh, target.resolve() if target.is_symlink() else target)
            else:
                ok = False
        except OSError:
            ok = False
        finally:
            fresh.unlink(missing_ok=True)
        if not ok:
            QMessageBox.warning(self, APP_NAME, f"Could not save {target.name}. What was there before is unchanged.")
            return False
        if ext == "csv":
            self.tip_label.setText(f"Saved the values of this sheet as {target.name}. The workbook itself is not saved yet.")
            return False if self._modified and self.doc.untitled else True
        self.doc.path = target.resolve()
        self.doc.stamp = self.doc.path.stat().st_mtime_ns
        self.doc.untitled = False
        self._must_save_as = ""
        self._saved()
        self._remember(self.doc.path)
        return True

    def _saved(self) -> None:
        self.canvas.drain()
        self._modified = False
        self._password = None
        self._recovered = ""
        self._end_safety()
        self._safety = recovery.SafetyCopy(self.doc.path)
        self._unsaved_since_copy = False
        self.presence.set_path(self.doc.path)
        self._retitle()
        self.tip_label.setText(f"Saved {self.doc.path.name}.")

    def _confirm_open_text(self, target: Path) -> bool:
        """Sheets can open a protected file but not yet write one, and must say so."""
        box = QMessageBox(QMessageBox.Warning, APP_NAME, "This file was protected by a password. Sheets can't put the password back yet.", parent=self)
        box.setInformativeText(f"Saving will write {target.name} without a password, so anyone who has the file can read it.")
        go = box.addButton("Save Without a Password", QMessageBox.AcceptRole)
        box.setDefaultButton(box.addButton(QMessageBox.Cancel))
        box.exec()
        return box.clickedButton() is go

    def check_updates(self) -> None:
        """The system's package service is asked; installing is left to the software app."""
        QApplication.setOverrideCursor(Qt.WaitCursor)
        with ThreadPoolExecutor(1) as pool:
            job = pool.submit(updates.newer)
            while not job.done():
                QApplication.processEvents()
                time.sleep(.02)
        QApplication.restoreOverrideCursor()
        try:
            found = job.result()
        except updates.CheckError as e:
            QMessageBox.warning(self, "Updates", f"The check didn't work.\n\n{e}")
            return
        if not found:
            QMessageBox.information(self, "Updates", f"{APP_NAME} {__version__} is the newest.")
        elif QMessageBox.question(self, "Updates", f"{APP_NAME} {found} is available; you have {__version__}.\n\nOpen Software to install it? Save your work first.") == QMessageBox.Yes:
            if not updates.open_software():
                QMessageBox.information(self, "Updates", "No software app was found here. In a terminal: sudo dnf upgrade phosphor-sheets")

    def about(self) -> None:
        QMessageBox.about(
            self, f"About {APP_NAME}",
            f"<b>{APP_NAME}</b> {__version__}<br>by Dennis Godowsky, a.k.a. Cate-Tech<br><br>"
            "The spreadsheet of the Phosphor suite. Free software under the GNU GPL, version 3 or later.<br><br>"
            "The engine is <b>LibreOffice</b> (MPL-2.0), used unmodified through LibreOfficeKit. It does every calculation. Sheets is not affiliated with or endorsed by "
            "The Document Foundation, Microsoft or Google; their product names are used only to say which files open.<br><br>"
            "No telemetry, no account, no network code. Your workbooks stay on this computer.")

    def closeEvent(self, event) -> None:
        if not self._may_discard():
            event.ignore()
            return
        if self.bus:
            self.bus.close()
        self._drop_book()
        self.presence.close()
        event.accept()
        # The engine's own exit handlers crash when run inside a host process (a known
        # LibreOfficeKit trait), so once the workbook is closed and saved, leave directly.
        os._exit(0)
