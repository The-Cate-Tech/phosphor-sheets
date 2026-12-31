# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Read a workbook as plain data.

The engine can write what it holds as one flat XML file (.fods, the OpenDocument standard). This
module reads that file: for every sheet its name and, for every cell that holds something, what
it shows, what was typed (the formula, if there is one), and what kind of thing it is. Nothing
here calculates: every value is the engine's.

Formulas are turned from the file's form into the form people type:
    of:=SUM([.B2:.B4];[$Sheet2.A1])   ->   =SUM(B2:B4,Sheet2!A1)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from xml.etree import ElementTree as ET

from . import cells

_NS = {
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
    "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
    "calcext": "urn:org:documentfoundation:names:experimental:calc:xmlns:calcext:1.0",
    "config": "urn:oasis:names:tc:opendocument:xmlns:config:1.0",
    "draw": "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0",
}
_T, _O, _X, _C, _CFG = (f"{{{_NS[k]}}}" for k in ("table", "office", "text", "calcext", "config"))
ERRORS = ("#DIV/0!", "#REF!", "#NAME?", "#VALUE!", "#N/A", "#NUM!", "#NULL!")
MOST_CELLS = 2_000_000      # more than this is not read cell by cell; the sheet still works


@dataclass
class Cell:
    text: str = ""              # what the cell shows
    formula: str = ""           # "=SUM(B2:B4)", or "" when the cell holds a plain value
    kind: str = "text"          # number, text, date, time, percent, currency, boolean, error
    value: float | None = None  # for numbers and dates

    @property
    def typed(self) -> str:
        """What a person would type to get this cell."""
        return self.formula or self.text

    @property
    def is_error(self) -> bool:
        return self.kind == "error"


@dataclass
class Sheet:
    name: str
    cells: dict[tuple[int, int], Cell] = field(default_factory=dict)
    rows: int = 0               # used rows and columns
    cols: int = 0
    freeze_rows: int = 0
    freeze_cols: int = 0
    hidden: bool = False
    merged: list[tuple[int, int, int, int]] = field(default_factory=list)
    hidden_rows: set[int] = field(default_factory=set)
    charts: int = 0
    notes: dict[tuple[int, int], str] = field(default_factory=dict)
    cut_short: bool = False     # too big to read whole

    def get(self, row: int, col: int) -> Cell | None:
        return self.cells.get((row, col))

    def show(self, row: int, col: int) -> str:
        c = self.cells.get((row, col))
        return c.text if c else ""


@dataclass
class Content:
    sheets: list[Sheet] = field(default_factory=list)

    def sheet(self, name: str) -> Sheet | None:
        low = name.strip().lower()
        return next((s for s in self.sheets if s.name.lower() == low), None)

    def names(self) -> list[str]:
        return [s.name for s in self.sheets]


def _one_ref(ref: str, first_sheet: str = "") -> tuple[str, str]:
    """"$Sheet2.B4" -> ("Sheet2", "B4"); ".B4" -> ("", "B4")."""
    ref = ref.strip()
    if ref.startswith("$'") or ref.startswith("'"):
        body = ref.lstrip("$")
        end = body.find("'.", 1)
        if end > 0:
            return body[1:end].replace("''", "'"), body[end + 2:]
    sheet, dot, cell = ref.rpartition(".")
    return sheet.lstrip("$"), cell if dot else ref


def _ref(inner: str) -> str:
    if inner.startswith("#REF!") or "#REF!" in inner:
        return "#REF!"
    # A colon inside a quoted sheet name is not the range colon.
    depth, cut = False, -1
    for i, ch in enumerate(inner):
        if ch == "'":
            depth = not depth
        elif ch == ":" and not depth:
            cut = i
            break
    a = inner if cut < 0 else inner[:cut]
    b = "" if cut < 0 else inner[cut + 1:]
    sheet, cell = _one_ref(a)
    out = (cells.quote_sheet(sheet) + "!" if sheet else "") + cell
    if b:
        sheet2, cell2 = _one_ref(b)
        out += ":" + ((cells.quote_sheet(sheet2) + "!") if sheet2 and sheet2 != sheet else "") + cell2
    return out


def formula_text(odf: str) -> str:
    """The file's formula as people type it."""
    if not odf:
        return ""
    body = odf.partition(":")[2] if re.match(r"^[a-z]+:", odf) else odf
    out, i, n = [], 0, len(body)
    while i < n:
        ch = body[i]
        if ch == '"':                           # a text in the formula: copied as it is
            j = i + 1
            while j < n:
                if body[j] == '"':
                    if j + 1 < n and body[j + 1] == '"':
                        j += 2
                        continue
                    break
                j += 1
            out.append(body[i:j + 1])
            i = j + 1
        elif ch == "[":
            j = body.find("]", i)
            if j < 0:
                out.append(body[i:])
                break
            out.append(_ref(body[i + 1:j]))
            i = j + 1
        elif ch == ";":
            out.append(",")
            i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _text(cell) -> str:
    lines = []
    for p in cell.findall(f"{_X}p"):
        lines.append("".join(p.itertext()))
    return "\n".join(lines)


def _settings(root) -> dict[str, dict[str, int]]:
    """Frozen rows and columns, by sheet name."""
    out: dict[str, dict[str, int]] = {}
    for entry in root.iter(f"{_CFG}config-item-map-entry"):
        name = entry.get(f"{_CFG}name")
        if not name:
            continue
        found = {}
        for item in entry.findall(f"{_CFG}config-item"):
            key = item.get(f"{_CFG}name")
            if key in ("HorizontalSplitMode", "VerticalSplitMode", "HorizontalSplitPosition", "VerticalSplitPosition"):
                try:
                    found[key] = int(item.text or 0)
                except ValueError:
                    pass
        if found:
            out[name] = found
    return out


def read(path) -> Content:
    """The whole workbook. Reads the file once, front to back, without building it in memory."""
    content = Content()
    sheet: Sheet | None = None
    row = 0
    total = 0
    settings_root = None
    in_shapes = 0
    for event, el in ET.iterparse(str(path), events=("start", "end")):
        tag = el.tag
        if event == "start":
            if tag == f"{_T}table" and not in_shapes:
                sheet = Sheet(el.get(f"{_T}name", ""))
                sheet.hidden = False
                row = 0
            elif tag == f"{_T}shapes":
                in_shapes += 1
            continue
        if tag == f"{_T}shapes":
            in_shapes -= 1
            if sheet is not None:
                sheet.charts += sum(1 for _ in el.iter(f"{{{_NS['draw']}}}object"))
            el.clear()
        elif tag == f"{_T}table-row" and sheet is not None and not in_shapes:
            repeat = int(el.get(f"{_T}number-rows-repeated", "1"))
            hidden = el.get(f"{_T}visibility") in ("collapse", "filter")
            col, filled = 0, {}
            for c in el:
                if c.tag not in (f"{_T}table-cell", f"{_T}covered-table-cell"):
                    continue
                times = int(c.get(f"{_T}number-columns-repeated", "1"))
                kind = c.get(f"{_O}value-type") or ""
                formula = c.get(f"{_T}formula") or ""
                note = c.find(f"{_O}annotation")
                if c.tag == f"{_T}table-cell" and (kind or formula or note is not None):
                    shown = _text(c)
                    if note is not None:
                        # The comment's own paragraphs are inside the cell too: take them out of the text.
                        said = "\n".join("".join(p.itertext()) for p in note.findall(f"{_X}p"))
                        shown = "\n".join("".join(p.itertext()) for p in c.findall(f"{_X}p"))
                        sheet.notes[(row, col)] = said
                    made = Cell(shown, formula_text(formula), {"float": "number", "string": "text"}.get(kind, kind or "text"))
                    if c.get(f"{_C}value-type") == "error" or (formula and shown in ERRORS) or shown.startswith("Err:"):
                        made.kind = "error"
                    raw = c.get(f"{_O}value")
                    if raw is not None:
                        try:
                            made.value = float(raw)
                        except ValueError:
                            pass
                    if kind or formula:
                        filled[col] = (made, min(times, 64))        # a long run of the same value is formatting, not data
                    spanned = (int(c.get(f"{_T}number-rows-spanned", "1")), int(c.get(f"{_T}number-columns-spanned", "1")))
                    if spanned != (1, 1):
                        sheet.merged.append((row, col, row + spanned[0] - 1, col + spanned[1] - 1))
                col += times
            if filled:
                for r in range(row, row + min(repeat, 64)):
                    if total > MOST_CELLS:
                        sheet.cut_short = True
                        break
                    for c0, (made, times) in filled.items():
                        for k in range(times):
                            sheet.cells[(r, c0 + k)] = made
                            total += 1
                        sheet.cols = max(sheet.cols, c0 + times)
                    sheet.rows = max(sheet.rows, r + 1)
                    if hidden:
                        sheet.hidden_rows.add(r)
            row += repeat
            el.clear()
        elif tag == f"{_T}table" and sheet is not None and not in_shapes:
            content.sheets.append(sheet)
            sheet = None
            el.clear()
        elif tag == f"{_O}settings":
            settings_root = el
    if settings_root is not None:
        for name, found in _settings(settings_root).items():
            s = content.sheet(name)
            if s:
                s.freeze_cols = found.get("HorizontalSplitPosition", 0) if found.get("HorizontalSplitMode") == 2 else 0
                s.freeze_rows = found.get("VerticalSplitPosition", 0) if found.get("VerticalSplitMode") == 2 else 0
    return content
