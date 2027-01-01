# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Check for Mistakes: the slips that make a spreadsheet quietly wrong.

Fixed rules, no model, no opinions. Each finding names a cell and says in plain words what is
odd about it and why it matters. A finding is a question to look at, not a verdict: a number
typed into a column of formulas can be exactly what was meant.

    problem   the sheet shows something that is wrong as it stands (an error value)
    look      very likely a slip
    note      worth knowing
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import cells
from .flatods import Content, Sheet

_REF = re.compile(r"(?<![A-Za-z_.!'])(\$?)([A-Z]{1,3})(\$?)(\d{1,7})(?![A-Za-z_(!])")
_SUM = re.compile(r"\b(SUM|AVERAGE|COUNT|COUNTA|MAX|MIN|MEDIAN|PRODUCT)\(\$?([A-Z]{1,3})\$?(\d+):\$?([A-Z]{1,3})\$?(\d+)\)", re.I)
_NUMBERISH = re.compile(r"^\s*[-+(]?[$€£]?\s*\d[\d,]*\.?\d*\s*%?\)?\s*$")
_CONSTANT = re.compile(r"(?<![A-Za-z_$.!:\d])\d+\.\d+|(?<![A-Za-z_$.!:\d,(])\d{3,}(?![\d:!A-Za-z(])")
WHY = {
    "#DIV/0!": "something is divided by zero or by an empty cell",
    "#REF!": "the formula points at a cell, row, column or sheet that was deleted",
    "#NAME?": "the formula uses a name the sheet doesn't know: a misspelt function, or text without quotation marks",
    "#VALUE!": "the formula does arithmetic with something that isn't a number",
    "#N/A": "a lookup didn't find what it was looking for",
    "#NUM!": "the result is not a number that can exist, or is too large",
    "#NULL!": "two ranges that should meet don't",
    "Err:522": "the formula uses its own cell, directly or by way of others",
    "Err:508": "a bracket is missing",
    "Err:509": "an operator such as + or * is missing",
    "Err:510": "something is missing between two operators",
    "Err:511": "a function is missing a value it needs",
    "Err:504": "a function was given the wrong kind of value",
    "Err:502": "a function was given a value it can't use",
}
MOST = 200


@dataclass
class Finding:
    sheet: str
    cell: str
    level: str
    text: str


def shape(formula: str, row: int, col: int) -> str:
    """A formula with every cell it uses written as a distance from its own cell, so that
    =B2*C2 in row 2 and =B3*C3 in row 3 come out the same."""
    body = re.sub(r'"[^"]*"', '""', formula)

    def rel(m):
        c = cells.col_number(m.group(2))
        r = int(m.group(4)) - 1
        return ("C" + str(c) if m.group(1) else f"C[{c - col}]") + ("R" + str(r) if m.group(3) else f"R[{r - row}]")
    return _REF.sub(rel, body.upper())


def _errors(s: Sheet, out: list[Finding]) -> None:
    for (row, col), c in sorted(s.cells.items()):
        if c.is_error:
            why = WHY.get(c.text) or WHY.get(c.text.split()[0] if c.text else "", "the formula can't be worked out")
            out.append(Finding(s.name, cells.name(row, col), "problem", f"shows {c.text or 'an error'}: {why}."))


def _text_numbers(s: Sheet, out: list[Finding]) -> None:
    """A number that is really text is left out of every sum without a word."""
    by_col: dict[int, list[tuple[int, object]]] = {}
    for (row, col), c in s.cells.items():
        by_col.setdefault(col, []).append((row, c))
    for col, items in sorted(by_col.items()):
        numbers = sum(1 for _, c in items if c.value is not None and c.kind != "boolean")
        odd = [(row, c) for row, c in items if c.kind == "text" and not c.formula and _NUMBERISH.match(c.text) and any(ch.isdigit() for ch in c.text)]
        if not odd or numbers < max(2, len(odd)):
            continue                    # a column of codes kept as text on purpose is fine
        for row, c in sorted(odd)[:20]:
            if c.text.strip().startswith("0") and len(c.text.strip()) > 1 and "." not in c.text:
                continue                # a code with a leading zero: text is right
            out.append(Finding(s.name, cells.name(row, col), "look",
                               f"holds “{c.text.strip()}” as text, not as a number, in a column of numbers. Sums and averages skip it."))


def _broken_pattern(s: Sheet, out: list[Finding]) -> None:
    """A column of the same formula with one cell that differs: usually typed over by hand."""
    for col in range(s.cols):
        run: list[tuple[int, str]] = []

        def close():
            if len(run) < 4:
                return
            shapes: dict[str, int] = {}
            for _, sh in run:
                shapes[sh] = shapes.get(sh, 0) + 1
            usual, n = max(shapes.items(), key=lambda kv: kv[1])
            if usual == "" or n < len(run) - 2 or n == len(run):
                return
            for row, sh in run:
                if sh == usual:
                    continue
                c = s.get(row, col)
                if c.formula and row == run[-1][0] and _SUM.search(c.formula):
                    continue            # the total under a column of formulas
                if c.formula and row == run[0][0]:
                    continue            # where a running balance starts
                if sh == "":
                    out.append(Finding(s.name, cells.name(row, col), "look",
                                       f"holds the typed value {c.text} where the cells above and below hold a formula. It won't follow when the numbers change."))
                else:
                    out.append(Finding(s.name, cells.name(row, col), "look", f"has a different formula ({c.formula}) from the cells around it."))
        for row in range(s.rows + 1):
            c = s.get(row, col)
            if c and (c.formula or c.value is not None):
                run.append((row, shape(c.formula, row, col) if c.formula else ""))
            else:
                close()
                run = []
        close()


def _short_sums(s: Sheet, out: list[Finding]) -> None:
    """=SUM(B2:B9) with a number in B10 just below, and the total after it: a row was added later."""
    for (row, col), c in sorted(s.cells.items()):
        if not c.formula:
            continue
        for m in _SUM.finditer(c.formula):
            c1, r1, c2, r2 = cells.col_number(m.group(2).upper()), int(m.group(3)) - 1, cells.col_number(m.group(4).upper()), int(m.group(5)) - 1
            if c1 != c2 or c1 != col or r2 <= r1:
                continue
            below = s.get(r2 + 1, c1)
            if row > r2 + 1 and below and below.value is not None and not _SUM.search(below.formula):
                out.append(Finding(s.name, cells.name(row, col), "look",
                                   f"{m.group(1).upper()} stops at {cells.name(r2, c1)}, but {cells.name(r2 + 1, c1)} just below also holds a number ({below.text}). Was a row added after the formula was written?"))


def _typed_into_formula(s: Sheet, out: list[Finding]) -> None:
    seen = 0
    for (row, col), c in sorted(s.cells.items()):
        if not c.formula or c.is_error:
            continue
        body = re.sub(r'"[^"]*"', "", c.formula)
        body = re.sub(r"\$?[A-Z]{1,3}\$?\d+", "", body)
        found = [n for n in _CONSTANT.findall(body) if n not in ("100", "365", "1000", "1024")]
        if found and seen < 15:
            seen += 1
            out.append(Finding(s.name, cells.name(row, col), "note",
                               f"has {', '.join(found[:3])} typed into its formula ({c.formula[:60]}). A rate or price is easier to see and change in a cell of its own."))


def _spaces(s: Sheet, out: list[Finding]) -> None:
    seen = 0
    for (row, col), c in sorted(s.cells.items()):
        if c.kind == "text" and not c.formula and c.text and c.text != c.text.strip() and c.text.strip() and seen < 15:
            seen += 1
            out.append(Finding(s.name, cells.name(row, col), "note",
                               f"has a space {'before' if c.text[0] == ' ' else 'after'} “{c.text.strip()}”. To a lookup or a filter that is a different text."))


def _headings(s: Sheet, out: list[Finding]) -> None:
    if s.rows < 3:
        return
    first = {col: s.get(0, col) for col in range(s.cols)}
    texts = [c for c in first.values() if c and c.kind == "text"]
    if len(texts) < 2:
        return                          # row 1 isn't a heading row
    seen: dict[str, int] = {}
    for col in range(s.cols):
        c = first[col]
        has_data = sum(1 for row in range(1, min(s.rows, 200)) if s.get(row, col)) >= 2
        if not c and has_data:
            out.append(Finding(s.name, cells.name(0, col), "note", f"is empty, but column {cells.col_name(col)} holds data. Sorting and filtering treat a column without a heading as a separate table."))
        elif c and c.kind == "text":
            key = c.text.strip().lower()
            if key in seen and key:
                out.append(Finding(s.name, cells.name(0, col), "note", f"has the same heading (“{c.text.strip()}”) as {cells.name(0, seen[key])}."))
            seen.setdefault(key, col)


def check(content: Content) -> list[Finding]:
    out: list[Finding] = []
    for s in content.sheets:
        for rule in (_errors, _text_numbers, _broken_pattern, _short_sums, _typed_into_formula, _spaces, _headings):
            rule(s, out)
        if s.cut_short:
            out.append(Finding(s.name, "A1", "note", "is too large to check in full; only the first part was looked at."))
    order = {"problem": 0, "look": 1, "note": 2}
    out.sort(key=lambda f: order[f.level])
    return out[:MOST]
