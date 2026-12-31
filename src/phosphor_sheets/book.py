# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""A workbook: the engine's document, with the jobs a spreadsheet does written as plain methods.

Every method here ends in an engine command, and every number that comes back was computed by the
engine. Nothing in Sheets adds, sorts or rounds by itself.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from . import cells, flatods
from .engine import lok

# Number formats a person can ask for by name -> the engine's built-in format number (US English),
# for no decimals and for two. Set by number, never by the engine's toggling commands: those switch
# a format off again when it is already there.
NUMBER_FORMATS = {
    "general": (0, 0),
    "number": (3, 4),           # 1,235 and 1,234.50
    "currency": (20, 21),       # $1,235 and $1,234.50
    "percent": (10, 11),        # 12% and 12.00%
    "date": (36, 36),           # 12/31/2026
    "time": (60, 60),           # 18:00
    "scientific": (-1, -1),
    "text": (100, 100),         # keep exactly what is typed
}
_TWO_BY_DEFAULT = ("number", "currency")
ALIGN = {"left": ".uno:CommonAlignLeft", "center": ".uno:CommonAlignHorizontalCenter", "right": ".uno:CommonAlignRight"}
COLOURS = {
    "none": -1, "black": 0x000000, "white": 0xFFFFFF, "grey": 0x808080, "light grey": 0xD9D9D9, "red": 0xE03131, "light red": 0xFFC9C9,
    "orange": 0xE8730C, "yellow": 0xFFE066, "light yellow": 0xFFF3BF, "green": 0x2F9E44, "light green": 0xB2F2BB, "blue": 0x1864AB,
    "light blue": 0xA5D8FF, "purple": 0x862E9C, "pink": 0xD6336C,
}


def _args(**values) -> str:
    """Engine arguments; the type follows from the value, and __ stands for a dot."""
    kinds = {bool: "boolean", int: "long", str: "string", float: "float"}
    return json.dumps({k.replace("__", "."): {"type": kinds[type(v)], "value": str(v).lower() if isinstance(v, bool) else str(v)}
                       for k, v in values.items()})


class Book:
    def __init__(self, doc: lok.Document):
        self.doc = doc
        self._content: flatods.Content | None = None
        self.steps = 0              # engine steps since the last mark(): what one Undo-all takes back

    @classmethod
    def new(cls) -> "Book":
        return cls(lok.Document.new())

    # ---- reading --------------------------------------------------------------------

    def touch(self) -> None:
        """Something changed: what was read is out of date."""
        self._content = None

    def read(self) -> flatods.Content:
        """Everything in the workbook, as the engine holds it now."""
        if self._content is None:
            self.finish()
            with tempfile.TemporaryDirectory(prefix="psheets-read-") as d:
                target = Path(d, "book.fods")
                if not self.doc.save_as(target, "fods"):
                    raise RuntimeError("The workbook could not be read.")
                self._content = flatods.read(target)
        return self._content

    def write_csv(self, target, sheet: str = "") -> bool:
        """What one sheet shows, as comma-separated text (UTF-8). Formulas go out as their results."""
        import csv

        s = self.read().sheets[self.sheet_index(sheet)]
        try:
            with open(target, "w", encoding="utf-8", newline="") as f:
                out = csv.writer(f)
                for row in range(s.rows):
                    out.writerow([s.show(row, col) for col in range(s.cols)])
            return True
        except OSError:
            return False

    def sheet_names(self) -> list[str]:
        return [self.doc.part_name(i) for i in range(self.doc.parts())]

    def sheet_index(self, name: str = "") -> int:
        """The number of a sheet by its name; the one on screen for no name."""
        if not name:
            return self.doc.part()
        low = name.strip().lower()
        for i, n in enumerate(self.sheet_names()):
            if n.lower() == low:
                return i
        raise ValueError(f"There is no sheet called “{name}”. The sheets are: " + ", ".join(self.sheet_names()) + ".")

    # ---- the basics every job uses --------------------------------------------------

    def do(self, command: str, **values) -> None:
        self.doc.do(command, _args(**values) if values else None)
        self.steps += 1
        self._content = None

    def finish(self) -> None:
        """Leave a cell that is being typed in, keeping what was typed, and let the engine catch up."""
        self.doc.settle()

    def show_sheet(self, name: str = "") -> int:
        n = self.sheet_index(name)
        if n != self.doc.part():
            self.doc.set_part(n)
            self.doc.settle()
        return n

    def select(self, where: str, sheet: str = "") -> None:
        """Put the cursor on a cell or select a range. "B:D" and "2:5" select whole columns and rows."""
        self.show_sheet(sheet)
        r = cells.parse_range(where)
        self.doc.do(".uno:GoToCell", _args(ToPoint=cells.range_name(*r)))

    def mark(self) -> None:
        self.steps = 0

    def undo(self, steps: int | None = None) -> None:
        n = self.steps if steps is None else steps
        if n > 0:
            self.doc.do(".uno:Undo", _args(Undo=n))
        self.steps = 0
        self._content = None

    # ---- cells ----------------------------------------------------------------------

    def set_cell(self, where: str, typed: str, sheet: str = "") -> None:
        """As if typed and Enter pressed: "12", "12/31/2026", "=SUM(B2:B4)", "Rent"."""
        self.select(where, sheet)
        self.do(".uno:EnterString", StringName=str(typed))

    def set_cells(self, entries, sheet: str = "") -> None:
        for where, typed in entries:
            self.set_cell(where, typed, sheet)

    def clear(self, where: str, sheet: str = "") -> None:
        self.select(where, sheet)
        self.do(".uno:ClearContents")

    def fill_down(self, where: str, formula: str, sheet: str = "") -> None:
        """Type a formula in the first cell of a range and copy it down the rest, the way dragging does."""
        r = cells.parse_range(where)
        self.set_cell(cells.name(r[0], r[1]), formula, sheet)
        if r[2] > r[0]:
            self.select(where, sheet)
            self.do(".uno:FillDown")

    def shown(self, where: str, sheet: str = "") -> list[list[str]]:
        """What a range shows, row by row."""
        r = cells.parse_range(where)
        s = self.read().sheets[self.sheet_index(sheet)]
        return [[s.show(row, col) for col in range(r[1], r[3] + 1)] for row in range(r[0], r[2] + 1)]

    # ---- looks ----------------------------------------------------------------------

    def format(self, where: str, sheet: str = "", bold: bool | None = None, italic: bool | None = None, number: str = "", decimals: int | None = None,
               fill: str = "", colour: str = "", align: str = "", wrap: bool | None = None) -> None:
        self.select(where, sheet)
        if bold is not None:
            self.do(".uno:Bold", Bold=bold)
        if italic is not None:
            self.do(".uno:Italic", Italic=italic)
        if number == "scientific":
            self.do(".uno:NumberFormatScientific")
        elif number or decimals is not None:
            kind = number or "number"
            places = decimals if decimals is not None else (2 if kind in _TWO_BY_DEFAULT else 0)
            none, two = NUMBER_FORMATS[kind] if number else (1, 2)      # decimals alone: plain 1235 and 1234.50
            self.do(".uno:NumberFormatValue", NumberFormatValue=none if places == 0 else two)
            if kind in ("general", "number", "currency", "percent") and places not in (0, 2) and none != two:
                for _ in range(max(0, min(10, places) - 2)):
                    self.do(".uno:NumberFormatIncDecimals")
                if places == 1:
                    self.do(".uno:NumberFormatDecDecimals")
        if fill:
            self.do(".uno:BackgroundColor", BackgroundColor=COLOURS[fill])
        if colour:
            self.do(".uno:Color", Color__Color=COLOURS[colour])
        if align:
            self.do(ALIGN[align])
        if wrap is not None:
            self.do(".uno:WrapText", WrapText=wrap)

    def column_width(self, columns: str, chars: float | None = None, sheet: str = "") -> None:
        """Width in characters of the standard font; None fits each column to what it holds."""
        self.select(columns, sheet)
        if chars is None:
            self.do(".uno:SetOptimalColumnWidthDirect")
        else:
            r = cells.parse_range(columns)
            for col in range(r[1], r[3] + 1):
                self.do(".uno:ColumnWidth", ColumnWidth=int(max(1.0, min(200.0, chars)) * 200 + 150), Column=col + 1)

    # ---- rows, columns, sheets ------------------------------------------------------

    def insert_rows(self, row: int, count: int = 1, sheet: str = "") -> None:
        """New empty rows above row (1 is the first)."""
        self.select(f"{row}:{row + count - 1}", sheet)
        self.do(".uno:InsertRowsBefore")

    def delete_rows(self, row: int, count: int = 1, sheet: str = "") -> None:
        self.select(f"{row}:{row + count - 1}", sheet)
        self.do(".uno:DeleteRows")

    def insert_columns(self, column: str, count: int = 1, sheet: str = "") -> None:
        first = cells.col_number(column)
        self.select(f"{cells.col_name(first)}:{cells.col_name(first + count - 1)}", sheet)
        self.do(".uno:InsertColumnsBefore")

    def delete_columns(self, column: str, count: int = 1, sheet: str = "") -> None:
        first = cells.col_number(column)
        self.select(f"{cells.col_name(first)}:{cells.col_name(first + count - 1)}", sheet)
        self.do(".uno:DeleteColumns")

    def sort(self, cell: str, descending: bool = False, sheet: str = "") -> None:
        """Sort the table around a cell by that cell's column. The engine finds the table and its heading row."""
        self.select(cell, sheet)
        self.do(".uno:SortDescending" if descending else ".uno:SortAscending")

    def freeze(self, rows: int = 0, columns: int = 0, sheet: str = "") -> None:
        self.show_sheet(sheet)
        self.do(".uno:FreezePanesColumn", Index=max(0, columns))
        self.do(".uno:FreezePanesRow", Index=max(0, rows))

    def add_sheet(self, name: str, after: int | None = None) -> None:
        """A new sheet after the given one (counted from 1); at the end for None."""
        name = clean_sheet_name(name)
        if name.lower() in (n.lower() for n in self.sheet_names()):
            raise ValueError(f"There already is a sheet called “{name}”.")
        self.do(".uno:Insert", Name=name, Index=(self.doc.parts() if after is None else after) + 1)
        self.doc.settle()

    def rename_sheet(self, old: str, new: str) -> None:
        new = clean_sheet_name(new)
        if new.lower() in (n.lower() for n in self.sheet_names() if n.lower() != old.lower()):
            raise ValueError(f"There already is a sheet called “{new}”.")
        self.show_sheet(old)
        self.do(".uno:Name", Name=new)

    def delete_sheet(self, name: str) -> None:
        if self.doc.parts() < 2:
            raise ValueError("A workbook needs at least one sheet.")
        self.do(".uno:Remove", Index=self.sheet_index(name) + 1)
        self.doc.settle()

    def duplicate_sheet(self, name: str = "") -> None:
        self.show_sheet(name)
        self.do(".uno:DuplicateSheet")
        self.doc.settle()

    def note(self, where: str, text: str, sheet: str = "") -> None:
        self.select(where, sheet)
        self.do(".uno:InsertAnnotation", Text=text)


def clean_sheet_name(name: str) -> str:
    """A name every program accepts: at most 31 characters, none of [ ] * ? : / \\ and no ' at an end."""
    name = "".join(ch for ch in str(name) if ch not in "[]*?:/\\" and ch.isprintable()).strip().strip("'")[:31].strip()
    if not name:
        raise ValueError("A sheet needs a name.")
    return name
