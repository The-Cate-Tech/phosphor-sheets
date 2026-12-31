# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""The edits a model may propose, and nothing else.

A model never reaches the engine. It hands over a list of edits in the small vocabulary below;
this module checks them, says in plain words what each would do and what is there now, and, only
for the ones the person ticked, carries them out through book.py. The engine does every
calculation: a model's formula is typed into the cell as a formula, so the number is the
engine's and the person can read how it was reached.

    {"do": "set_cells", "sheet": "", "cells": [["B5", "=SUM(B2:B4)"], ["A5", "Total"]]}
    {"do": "fill_formula", "range": "C2:C20", "formula": "=A2*B2"}
    {"do": "clear", "range": "D2:D9"}
    {"do": "format", "range": "B2:B9", "number": "currency", "bold": true, "fill": "light yellow", "align": "right"}
    {"do": "insert_rows", "row": 3, "count": 2}      {"do": "delete_rows", "row": 3, "count": 1}
    {"do": "insert_columns", "column": "C", "count": 1}   {"do": "delete_columns", "column": "C"}
    {"do": "sort", "cell": "B2", "order": "descending"}
    {"do": "freeze", "rows": 1, "columns": 0}
    {"do": "column_width", "columns": "A:C"}         (fit)   or with "width": 20 (characters)
    {"do": "add_sheet", "name": "Summary"}  {"do": "rename_sheet", "sheet": "Sheet1", "name": "2026"}
    {"do": "delete_sheet", "sheet": "Old"}
    {"do": "note", "cell": "B5", "text": "Includes December"}

"sheet" is optional everywhere: without it the edit is for the sheet on screen.
"""

from __future__ import annotations

import re

from . import cells
from .book import ALIGN, COLOURS, NUMBER_FORMATS, Book, clean_sheet_name

MOST_EDITS = 60
MOST_CELLS = 2_000              # in one proposal: more than a person can check is not a proposal
# What a formula may not do, whoever wrote it: reach outside this computer or this file.
_OUTSIDE = re.compile(r"\b(WEBSERVICE|FILTERXML|DDE|RTD|STYLE|CALL|REGISTER\.ID|EXEC)\s*\(|https?://|ftp://|file://|\\\\|\[[^\]]*\.(xlsx?|ods|csv)\]", re.I)
_NUMBER = re.compile(r"(?<![A-Za-z_$.!:])-?\d[\d,]*\.?\d*%?(?![A-Za-z_!:(])")
_PLAIN_NUMBER = re.compile(r"^\s*[-+]?[$€£]?\s*\d[\d,]*\.?\d*\s*%?\s*$")
_EVERYDAY = {"0", "1", "2", "3", "4", "5", "7", "10", "12", "24", "30", "31", "52", "60", "100", "365", "1000"}

KINDS = ("set_cells", "fill_formula", "clear", "format", "insert_rows", "delete_rows", "insert_columns", "delete_columns", "sort", "freeze",
         "column_width", "add_sheet", "rename_sheet", "delete_sheet", "note")


def tidy(edits) -> list[dict]:
    """What arrived, as a list of edits; what isn't one stays as it is for validate() to name."""
    if isinstance(edits, dict):
        edits = [edits]
    out = []
    for e in edits if isinstance(edits, list) else []:
        if isinstance(e, dict) and e.get("do") == "set_cells":
            pairs = []
            for item in e.get("cells") or []:
                if isinstance(item, str):               # "B5: =SUM(B2:B4)"
                    m = re.match(r"^\s*(\$?[A-Za-z]{1,3}\$?\d{1,7})\s*:\s?(.*)$", item, re.S)
                    pairs.append([m.group(1).replace("$", "").upper(), m.group(2)] if m else item)
                elif isinstance(item, (list, tuple)) and len(item) == 2:
                    pairs.append([str(item[0]).replace("$", "").upper(), _typed(item[1])])
                else:
                    pairs.append(item)
            e = {**e, "cells": pairs}
        out.append(e)
    return out


def _typed(value) -> str:
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return "" if value is None else str(value)


def _formula_ok(text: str) -> str:
    """Empty when fine, else what is wrong with it."""
    if not text.startswith("="):
        return ""
    if _OUTSIDE.search(text):
        return f"“{text[:60]}” reaches outside this workbook (another file or the web). Sheets doesn't take that from a model."
    if text.count("(") != text.count(")"):
        return f"“{text[:60]}” has brackets that don't match."
    if text.count('"') % 2:
        return f"“{text[:60]}” has a text that isn't closed with a quotation mark."
    return ""


def validate(edits: list, sheets: list[str], on_screen: str = "") -> list[str]:
    """Every reason these edits can't be shown to the person, in words. Empty when they can."""
    wrong: list[str] = []
    if not edits:
        return ["There is nothing to change in this suggestion."]
    if len(edits) > MOST_EDITS:
        return [f"That is {len(edits)} changes at once. Suggest at most {MOST_EDITS}, so the person can check them."]
    known = {s.lower() for s in sheets}
    total = 0
    for i, e in enumerate(edits, 1):
        def bad(text):
            wrong.append(f"Change {i}: {text}")
        if not isinstance(e, dict) or e.get("do") not in KINDS:
            bad("“do” should be one of: " + ", ".join(KINDS) + ".")
            continue
        do, sheet = e["do"], e.get("sheet") or ""
        if not isinstance(sheet, str):
            bad("“sheet” should be a sheet's name.")
            continue
        if sheet and sheet.lower() not in known and do != "add_sheet":
            bad(f"there is no sheet called “{sheet}”. The sheets are: " + ", ".join(sheets) + ".")
            continue
        try:
            if do == "set_cells":
                pairs = e.get("cells")
                if not isinstance(pairs, list) or not pairs:
                    bad("“cells” should be a list like [\"B5: =SUM(B2:B4)\", \"A5: Total\"].")
                    continue
                for item in pairs:
                    if not (isinstance(item, list) and len(item) == 2 and isinstance(item[1], str)):
                        bad(f"“{str(item)[:50]}” isn't a cell and what goes in it. Write it like “B5: =SUM(B2:B4)”.")
                        break
                    cells.parse(item[0])
                    said = _formula_ok(item[1])
                    if said:
                        bad(said)
                        break
                    if len(item[1]) > 8000:
                        bad(f"what goes into {item[0]} is too long for a cell.")
                        break
                total += len(pairs)
            elif do == "fill_formula":
                r = cells.parse_range(e.get("range", ""))
                formula = e.get("formula")
                if not isinstance(formula, str) or not formula.startswith("="):
                    bad("“formula” should be a formula, starting with =.")
                elif _formula_ok(formula):
                    bad(_formula_ok(formula))
                elif r[1] != r[3]:
                    bad("“range” should be in one column, like C2:C20; the formula is copied down it.")
                total += cells.count(r)
            elif do in ("clear", "format"):
                r = cells.parse_range(e.get("range", ""))
                if do == "clear":
                    total += min(cells.count(r), MOST_CELLS + 1)
                else:
                    for key, allowed in (("number", NUMBER_FORMATS), ("fill", COLOURS), ("colour", COLOURS), ("align", ALIGN)):
                        if e.get(key) and e[key] not in allowed:
                            bad(f"“{key}” should be one of: " + ", ".join(allowed) + ".")
                    for key in ("bold", "italic", "wrap"):
                        if key in e and not isinstance(e[key], bool):
                            bad(f"“{key}” should be true or false.")
                    if "decimals" in e and not (isinstance(e["decimals"], int) and 0 <= e["decimals"] <= 10):
                        bad("“decimals” should be 0 to 10.")
                    if not any(k in e for k in ("number", "fill", "colour", "align", "bold", "italic", "wrap", "decimals")):
                        bad("say what to change: number, decimals, bold, italic, fill, colour, align or wrap.")
            elif do in ("insert_rows", "delete_rows"):
                row, n = e.get("row"), e.get("count", 1)
                if not (isinstance(row, int) and 1 <= row <= cells.MAX_ROW and isinstance(n, int) and 1 <= n <= 1000):
                    bad("“row” should be a row number from 1, and “count” 1 to 1000.")
            elif do in ("insert_columns", "delete_columns"):
                col, n = e.get("column"), e.get("count", 1)
                if not (isinstance(col, str) and re.fullmatch(r"[A-Za-z]{1,3}", col) and isinstance(n, int) and 1 <= n <= 100):
                    bad("“column” should be a column letter, and “count” 1 to 100.")
            elif do == "sort":
                cells.parse(e.get("cell", ""))
                if e.get("order", "ascending") not in ("ascending", "descending"):
                    bad("“order” should be ascending or descending.")
            elif do == "freeze":
                if not all(isinstance(e.get(k, 0), int) and 0 <= e.get(k, 0) <= 100 for k in ("rows", "columns")):
                    bad("“rows” and “columns” should be 0 to 100.")
            elif do == "column_width":
                r = cells.parse_range(e.get("columns", ""))
                if r[3] - r[1] > 200:
                    bad("that is more than 200 columns.")
                if e.get("width") is not None and not (isinstance(e["width"], (int, float)) and 1 <= e["width"] <= 200):
                    bad("“width” should be 1 to 200 characters; leave it out to fit the contents.")
            elif do == "add_sheet":
                name = clean_sheet_name(e.get("name", ""))
                if name.lower() in known:
                    bad(f"there already is a sheet called “{name}”.")
                known.add(name.lower())
            elif do == "rename_sheet":
                old = sheet or on_screen
                name = clean_sheet_name(e.get("name", ""))
                if name.lower() in known and name.lower() != old.lower():
                    bad(f"there already is a sheet called “{name}”.")
                known.discard(old.lower())
                known.add(name.lower())
            elif do == "delete_sheet":
                if not sheet:
                    bad("say which sheet, by name.")
                elif len(known) < 2:
                    bad("a workbook needs at least one sheet.")
                else:
                    known.discard(sheet.lower())
            elif do == "note":
                cells.parse(e.get("cell", ""))
                if not isinstance(e.get("text"), str) or not e["text"].strip():
                    bad("“text” should be the note's words.")
        except ValueError as err:
            bad(str(err))
    if total > MOST_CELLS:
        wrong.append(f"These changes touch {total} cells. Suggest at most {MOST_CELLS} at a time, so the person can check them.")
    return wrong


def _where(e: dict, on_screen: str) -> str:
    sheet = e.get("sheet") or ""
    return f" on “{sheet}”" if sheet and sheet.lower() != on_screen.lower() else ""


def describe(e: dict, on_screen: str = "") -> str:
    """One line a person can agree to or not."""
    do, at = e["do"], _where(e, on_screen)
    n = e.get("count", 1)
    if do == "set_cells":
        pairs = e["cells"]
        if len(pairs) == 1:
            kind = "a formula" if pairs[0][1].startswith("=") else "a value"
            return f"Put {kind} in {pairs[0][0]}{at}"
        box = _bounds(pairs)
        formulas = sum(1 for _, t in pairs if t.startswith("="))
        return f"Fill {len(pairs)} cells in {box}{at}" + (f" ({formulas} of them formulas)" if formulas else "")
    if do == "fill_formula":
        return f"Copy a formula down {e['range'].upper()}{at}"
    if do == "clear":
        return f"Empty {e['range'].upper()}{at}"
    if do == "format":
        parts = []
        if e.get("number"):
            parts.append({"general": "plain numbers", "text": "text, kept exactly as typed"}.get(e["number"], e["number"]))
        if "decimals" in e:
            parts.append(f"{e['decimals']} decimal place" + ("" if e["decimals"] == 1 else "s"))
        for key in ("bold", "italic"):
            if key in e:
                parts.append(key if e[key] else f"not {key}")
        if e.get("fill"):
            parts.append("no background" if e["fill"] == "none" else f"{e['fill']} background")
        if e.get("colour"):
            parts.append("standard text colour" if e["colour"] == "none" else f"{e['colour']} text")
        if e.get("align"):
            parts.append(f"aligned {e['align']}")
        if "wrap" in e:
            parts.append("wrapped text" if e["wrap"] else "no wrapping")
        return f"Show {e['range'].upper()}{at} as: " + ", ".join(parts)
    if do == "insert_rows":
        return (f"Add {n} empty rows above row {e['row']}" if n > 1 else f"Add an empty row above row {e['row']}") + at
    if do == "delete_rows":
        return (f"Delete rows {e['row']} to {e['row'] + n - 1}" if n > 1 else f"Delete row {e['row']}") + at + ", with everything in " + ("them" if n > 1 else "it")
    if do == "insert_columns":
        return (f"Add {n} empty columns" if n > 1 else "Add an empty column") + f" before column {e['column'].upper()}{at}"
    if do == "delete_columns":
        last = cells.col_name(cells.col_number(e["column"]) + n - 1)
        return (f"Delete columns {e['column'].upper()} to {last}" if n > 1 else f"Delete column {e['column'].upper()}") + at + ", with everything in " + ("them" if n > 1 else "it")
    if do == "sort":
        col = re.sub(r"\d", "", e["cell"]).upper()
        return f"Sort the table around {e['cell'].upper()}{at} by column {col}, " + ("largest first" if e.get("order") == "descending" else "smallest first")
    if do == "freeze":
        rows, cols = e.get("rows", 0), e.get("columns", 0)
        if not rows and not cols:
            return f"Stop keeping rows and columns in place{at}"
        parts = ([f"the top {rows} rows" if rows > 1 else "the top row"] if rows else []) + ([f"the first {cols} columns" if cols > 1 else "the first column"] if cols else [])
        return "Keep " + " and ".join(parts) + f" in place while scrolling{at}"
    if do == "column_width":
        return (f"Fit columns {e['columns'].upper()} to what they hold" if e.get("width") is None else f"Make columns {e['columns'].upper()} {e['width']:g} characters wide") + at
    if do == "add_sheet":
        return f"Add a sheet called “{clean_sheet_name(e['name'])}”"
    if do == "rename_sheet":
        return f"Rename the sheet “{e.get('sheet') or on_screen}” to “{clean_sheet_name(e['name'])}”"
    if do == "delete_sheet":
        return f"Delete the sheet “{e['sheet']}”, with everything on it"
    if do == "note":
        return f"Add a note to {e['cell'].upper()}{at}"
    return do


def _bounds(pairs) -> str:
    spots = [cells.parse(a) for a, _ in pairs]
    return cells.range_name(min(r for r, _ in spots), min(c for _, c in spots), max(r for r, _ in spots), max(c for _, c in spots))


def _sheet_of(e: dict, content, on_screen: str):
    return content.sheet(e.get("sheet") or on_screen)


def before(e: dict, content, on_screen: str) -> list[tuple[str, str, str]]:
    """(cell, what is there now, what would be there) for edits that replace something."""
    s = _sheet_of(e, content, on_screen)
    do = e["do"]
    if do == "set_cells":
        rows = []
        for where, typed in e["cells"][:200]:
            r, c = cells.parse(where)
            old = s.get(r, c) if s else None
            rows.append((where, old.typed if old else "", typed))
        return rows
    if do == "fill_formula":
        r = cells.parse_range(e["range"])
        rows = []
        for row in range(r[0], min(r[2], r[0] + 199) + 1):
            old = s.get(row, r[1]) if s else None
            rows.append((cells.name(row, r[1]), old.typed if old else "", e["formula"] if row == r[0] else "(the same formula, one row down)"))
        return rows
    if do == "note":
        r, c = cells.parse(e["cell"])
        return [(e["cell"].upper(), s.notes.get((r, c), "") if s else "", e["text"])]
    return []


def losses(e: dict, content, on_screen: str) -> str:
    """What a destructive edit would take away, counted; empty for edits that take nothing."""
    s = _sheet_of(e, content, on_screen)
    do = e["do"]
    if not s:
        return ""
    if do == "clear":
        r = cells.parse_range(e["range"])
        n = sum(1 for (row, col) in s.cells if r[0] <= row <= r[2] and r[1] <= col <= r[3])
        return f"{n} filled cell" + ("" if n == 1 else "s") + " would be emptied." if n else "Those cells are already empty."
    if do == "delete_rows":
        a, b = e["row"] - 1, e["row"] + e.get("count", 1) - 2
        n = sum(1 for (row, _) in s.cells if a <= row <= b)
        return f"{n} filled cell" + ("" if n == 1 else "s") + " would be deleted. Formulas elsewhere that use them will show #REF!." if n else ""
    if do == "delete_columns":
        a = cells.col_number(e["column"])
        b = a + e.get("count", 1) - 1
        n = sum(1 for (_, col) in s.cells if a <= col <= b)
        return f"{n} filled cell" + ("" if n == 1 else "s") + " would be deleted. Formulas elsewhere that use them will show #REF!." if n else ""
    if do == "delete_sheet":
        return f"The sheet holds {len(s.cells)} filled cell" + ("" if len(s.cells) == 1 else "s") + ". Formulas on other sheets that use it will show #REF!."
    if do == "set_cells":
        over = sum(1 for where, typed in e["cells"] if (old := s.get(*cells.parse(where))) and old.typed != typed)
        gone = sum(1 for where, typed in e["cells"] if (old := s.get(*cells.parse(where))) and old.formula and not typed.startswith("="))
        said = f"{over} cell" + ("" if over == 1 else "s") + " that hold something now would be replaced." if over else ""
        if gone:
            said += f" {gone} formula" + ("" if gone == 1 else "s") + " would be replaced by a fixed value."
        return said.strip()
    if do == "fill_formula":
        r = cells.parse_range(e["range"])
        over = sum(1 for row in range(r[0], r[2] + 1) if s.get(row, r[1]))
        return f"{over} cell" + ("" if over == 1 else "s") + " that hold something now would be replaced." if over else ""
    if do == "sort":
        return "Sorting moves whole rows. If the table has a total row, it gets sorted in with the rest."
    return ""


def _numbers_in(text: str) -> list[str]:
    if text.startswith("="):
        body = re.sub(r'"[^"]*"', "", text)                          # not the texts inside it
        return [m.group(0) for m in _NUMBER.finditer(body)]
    return [text.strip()] if _PLAIN_NUMBER.match(text) else []


def _same_number(a: str) -> str:
    a = a.replace(",", "").replace("$", "").replace("€", "").replace("£", "").replace("+", "").strip()
    scale = 1.0
    if a.endswith("%"):
        a, scale = a[:-1], 0.01
    try:
        return f"{float(a) * scale:.10g}"
    except ValueError:
        return a


def known_numbers(content, said: str = "") -> set[str]:
    """Every number in the workbook and in what the person wrote, in one comparable form."""
    out = set()
    for s in content.sheets:
        for c in s.cells.values():
            if c.value is not None:
                out.add(f"{c.value:.10g}")
            for n in _numbers_in(c.formula) if c.formula else ():
                out.add(_same_number(n))
            if c.kind == "text":
                for m in _NUMBER.finditer(c.text):
                    out.add(_same_number(m.group(0)))
    for m in re.finditer(r"-?\d[\d,]*\.?\d*%?", said):
        out.add(_same_number(m.group(0)))
        if m.group(0).endswith("%"):
            out.add(_same_number(m.group(0)[:-1]))
    return out


def new_numbers(e: dict, known: set[str]) -> list[str]:
    """Numbers this edit brings in that are neither in the workbook nor in what the person asked.
    A model that needs a tax rate will happily make one up; this is where it shows."""
    texts = [t for _, t in e["cells"]] if e["do"] == "set_cells" else [e["formula"]] if e["do"] == "fill_formula" else []
    found: list[str] = []
    for text in texts:
        for n in _numbers_in(text):
            same = _same_number(n)
            if same in known or n in _EVERYDAY or same in _EVERYDAY or n in found:
                continue
            if n.endswith("%") and _same_number(n[:-1]) in known:
                continue
            found.append(n)
    return found[:12]


def apply(book: Book, edits: list[dict], done=None) -> None:
    """Carry out the edits, in order. done(i) is called after each, so a failure shows how far it got."""
    for i, e in enumerate(edits):
        do, sheet = e["do"], e.get("sheet") or ""
        if do == "set_cells":
            book.set_cells(e["cells"], sheet)
        elif do == "fill_formula":
            book.fill_down(e["range"], e["formula"], sheet)
        elif do == "clear":
            book.clear(e["range"], sheet)
        elif do == "format":
            book.format(e["range"], sheet, **{k: e[k] for k in ("bold", "italic", "number", "decimals", "fill", "colour", "align", "wrap") if k in e})
        elif do == "insert_rows":
            book.insert_rows(e["row"], e.get("count", 1), sheet)
        elif do == "delete_rows":
            book.delete_rows(e["row"], e.get("count", 1), sheet)
        elif do == "insert_columns":
            book.insert_columns(e["column"], e.get("count", 1), sheet)
        elif do == "delete_columns":
            book.delete_columns(e["column"], e.get("count", 1), sheet)
        elif do == "sort":
            book.sort(e["cell"], e.get("order") == "descending", sheet)
        elif do == "freeze":
            book.freeze(e.get("rows", 0), e.get("columns", 0), sheet)
        elif do == "column_width":
            book.column_width(e["columns"], e.get("width"), sheet)
        elif do == "add_sheet":
            book.add_sheet(e["name"])
        elif do == "rename_sheet":
            book.rename_sheet(sheet or book.sheet_names()[book.doc.part()], e["name"])
        elif do == "delete_sheet":
            book.delete_sheet(sheet)
        elif do == "note":
            book.note(e["cell"], e["text"], sheet)
        if done:
            done(i)


def results(book: Book, edits: list[dict], on_screen: str) -> list[str]:
    """After applying: what the cells that got a formula now show, errors first. For the person and
    for the model, so a formula that doesn't work is seen at once."""
    content = book.read()
    out, bad = [], []
    for e in edits:
        s = content.sheet(e.get("sheet") or on_screen)
        if not s:
            continue
        spots = []
        if e["do"] == "set_cells":
            spots = [cells.parse(w) for w, t in e["cells"] if t.startswith("=")]
        elif e["do"] == "fill_formula":
            r = cells.parse_range(e["range"])
            spots = [(row, r[1]) for row in range(r[0], r[2] + 1)]
        for row, col in spots:
            c = s.get(row, col)
            if not c:
                continue
            line = f"{cells.name(row, col)} shows {c.text or '(nothing)'}"
            (bad if c.is_error else out).append(line + (": that is an error, the formula doesn't work as written" if c.is_error else ""))
    return (bad + out)[:40]
