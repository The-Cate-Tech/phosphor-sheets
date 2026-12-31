# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Cell addresses: "B4", "B2:D9", "Sheet2!A1". Plain functions, no engine."""

from __future__ import annotations

import re

MAX_ROW, MAX_COL = 1_048_576, 16_384
_CELL = re.compile(r"^\$?([A-Za-z]{1,3})\$?([0-9]{1,7})$")
_COLS = re.compile(r"^\$?([A-Za-z]{1,3}):\$?([A-Za-z]{1,3})$")
_ROWS = re.compile(r"^\$?([0-9]{1,7}):\$?([0-9]{1,7})$")


def col_name(col: int) -> str:
    """0 -> A, 25 -> Z, 26 -> AA."""
    out = ""
    col += 1
    while col:
        col, rest = divmod(col - 1, 26)
        out = chr(65 + rest) + out
    return out


def col_number(letters: str) -> int:
    n = 0
    for ch in letters.upper():
        n = n * 26 + ord(ch) - 64
    return n - 1


def name(row: int, col: int) -> str:
    return f"{col_name(col)}{row + 1}"


def parse(text: str) -> tuple[int, int]:
    """"B4" -> (3, 1). Raises ValueError with words for a person."""
    m = _CELL.match(str(text).strip())
    if not m:
        raise ValueError(f"“{text}” isn't a cell. A cell is a column letter and a row number, like B4.")
    row, col = int(m.group(2)) - 1, col_number(m.group(1))
    if not (0 <= row < MAX_ROW and 0 <= col < MAX_COL):
        raise ValueError(f"“{text}” is outside the sheet.")
    return row, col


def parse_range(text: str) -> tuple[int, int, int, int]:
    """"B2:D9", "B4", "B:D" or "2:5" -> (first row, first column, last row, last column)."""
    text = str(text).strip().replace("$", "")
    m = _COLS.match(text)
    if m:
        a, b = sorted((col_number(m.group(1)), col_number(m.group(2))))
        if b >= MAX_COL:
            raise ValueError(f"“{text}” is outside the sheet.")
        return 0, a, MAX_ROW - 1, b
    m = _ROWS.match(text)
    if m:
        a, b = sorted((int(m.group(1)) - 1, int(m.group(2)) - 1))
        if a < 0 or b >= MAX_ROW:
            raise ValueError(f"“{text}” is outside the sheet.")
        return a, 0, b, MAX_COL - 1
    if re.fullmatch(r"[A-Za-z]{1,3}", text):          # one whole column
        return parse_range(f"{text}:{text}")
    first, sep, last = text.partition(":")
    try:
        r1, c1 = parse(first)
        r2, c2 = parse(last) if sep else (r1, c1)
    except ValueError:
        raise ValueError(f"“{text}” isn't a range. A range is two cells with a colon, like B2:D9.") from None
    return min(r1, r2), min(c1, c2), max(r1, r2), max(c1, c2)


def range_name(r1: int, c1: int, r2: int, c2: int) -> str:
    return name(r1, c1) if (r1, c1) == (r2, c2) else f"{name(r1, c1)}:{name(r2, c2)}"


def count(r: tuple[int, int, int, int]) -> int:
    return (r[2] - r[0] + 1) * (r[3] - r[1] + 1)


def split_sheet(text: str) -> tuple[str, str]:
    """"Sheet2!B4" or "'My sheet'!B4" -> ("Sheet2", "B4"); no sheet -> ("", "B4")."""
    text = str(text).strip()
    if text.startswith("'"):
        end = text.find("'!", 1)
        if end > 0:
            return text[1:end].replace("''", "'"), text[end + 2:]
    sheet, sep, rest = text.rpartition("!")
    return (sheet, rest) if sep else ("", text)


def quote_sheet(sheet: str) -> str:
    return sheet if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", sheet) else "'" + sheet.replace("'", "''") + "'"
