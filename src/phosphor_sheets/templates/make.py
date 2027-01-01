# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Write a ready-made workbook.

A template is a few lines of Python that say what goes in which cell. This module turns that into
one flat OpenDocument file, which the engine opens like any other workbook and calculates. No
number a formula shows is ever written here: formulas go in as formulas, without a result.

    s = Sheet("Bills", [24, 14, 12])
    s.title("Bill tracker", "Type your bills below.")
    t = s.table(6, [("Bill", "text"), ("Amount", "money"), ("Paid", "text", YES)], [["Rent", 1200, "Yes"]], n=40)
    s.put("B4", f"=SUM({t['Amount']})", "money total")

A cell's look is one or two words: what it holds (KINDS) and what part it plays (ROLES). A formula
gets the "calc" shade by itself, so a person sees which cells to leave alone. Cells marked as
examples are left out when somebody asks for a template without them.
"""

from __future__ import annotations

from datetime import date, timedelta
from xml.sax.saxutils import escape

from .. import cells
from ..engine import lok

KINDS = ("text", "code", "wrap", "money", "number", "int", "percent", "percent1", "date", "time", "month", "monthyear", "day", "general")
ROLES = ("", "calc", "total", "head", "title", "hint", "label", "section")
MARKS = {"late": "#ffc9c9", "soon": "#ffe8b3", "good": "#c3eccb", "done": "", "bar": "#5fbf7f", "barless": "#bfe3ca", "today": "#ffe066"}
SHADED = "Shaded cells work themselves out."

_HEAD = lok._BLANK.split("<office:font-face-decls>")[0].replace(
    " office:version",
    ' xmlns:number="urn:oasis:names:tc:opendocument:xmlns:datastyle:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"'
    ' xmlns:config="urn:oasis:names:tc:opendocument:xmlns:config:1.0" xmlns:ooo="http://openoffice.org/2004/office" xmlns:of="urn:oasis:names:tc:opendocument:xmlns:of:1.2"'
    ' xmlns:calcext="urn:org:documentfoundation:names:experimental:calc:xmlns:calcext:1.0"'
    ' xmlns:msoxl="http://schemas.microsoft.com/office/excel/formula" office:version', 1)
_NUMBERS = """
<number:currency-style style:name="NmoneyP" style:volatile="true"><number:currency-symbol number:language="en" number:country="US">$</number:currency-symbol><number:number number:decimal-places="2" number:min-decimal-places="2" number:min-integer-digits="1" number:grouping="true"/></number:currency-style>
<number:currency-style style:name="Nmoney"><number:text>-</number:text><number:currency-symbol number:language="en" number:country="US">$</number:currency-symbol><number:number number:decimal-places="2" number:min-decimal-places="2" number:min-integer-digits="1" number:grouping="true"/><style:map style:condition="value()&gt;=0" style:apply-style-name="NmoneyP"/></number:currency-style>
<number:number-style style:name="Nnumber"><number:number number:decimal-places="2" number:min-decimal-places="2" number:min-integer-digits="1" number:grouping="true"/></number:number-style>
<number:number-style style:name="Nint"><number:number number:decimal-places="0" number:min-decimal-places="0" number:min-integer-digits="1" number:grouping="true"/></number:number-style>
<number:percentage-style style:name="Npercent"><number:number number:decimal-places="0" number:min-decimal-places="0" number:min-integer-digits="1"/><number:text>%</number:text></number:percentage-style>
<number:percentage-style style:name="Npercent1"><number:number number:decimal-places="1" number:min-decimal-places="1" number:min-integer-digits="1"/><number:text>%</number:text></number:percentage-style>
<number:date-style style:name="Ndate"><number:month number:style="long"/><number:text>/</number:text><number:day number:style="long"/><number:text>/</number:text><number:year number:style="long"/></number:date-style>
<number:date-style style:name="Nmonth"><number:month number:textual="true"/></number:date-style>
<number:date-style style:name="Nmonthyear"><number:month number:style="long" number:textual="true"/><number:text> </number:text><number:year number:style="long"/></number:date-style>
<number:date-style style:name="Nday"><number:day/></number:date-style>
<number:time-style style:name="Ntime"><number:hours/><number:text>:</number:text><number:minutes number:style="long"/><number:text> </number:text><number:am-pm/></number:time-style>
<number:text-style style:name="Ncode"><number:text-content/></number:text-style>
"""
_RIGHT = ("money", "number", "int", "percent", "percent1", "month", "general")
_LEFT = ("date", "time", "monthyear")       # beside a column of words, a date on the right runs into it


def day(offset: int = 0) -> date:
    """A day counted from today, so that example dates are never years old."""
    return date.today() + timedelta(days=offset)


def this_year(ago: int) -> date:
    """Some days ago, but never last year: for examples that a yearly total should count."""
    return max(day(-ago), day().replace(month=1, day=1))


class Table:
    """Where a table landed. t["Amount"] is its column as a range that can be copied anywhere."""

    def __init__(self, head: int, first: int, last: int, columns: dict[str, str], sheet: str):
        self.head, self.first, self.last, self.columns, self.sheet = head, first, last, columns, sheet

    def __getitem__(self, name: str) -> str:
        c = self.columns[name]
        return f"${c}${self.first}:${c}${self.last}"

    def far(self, name: str) -> str:
        """The same, for a formula on another sheet."""
        return cells.quote_sheet(self.sheet) + "!" + self[name]


class Sheet:
    def __init__(self, name: str, widths: list[float], wide: bool = False, freeze: tuple[int, int] | None = None):
        self.name, self.widths, self.wide = name, widths, wide
        self.freeze = freeze or (0, 0)
        self.cells: dict[tuple[int, int], tuple] = {}           # (row, column) -> (value, look, is it an example)
        self.lists: list[tuple[str, object]] = []
        self.rules: list[tuple[str, str, str]] = []
        self.heights: dict[int, float] = {}
        self.head_row = 0

    def put(self, where: str, value=None, look: str = "", ex: bool = False) -> None:
        r, c = cells.parse(where)
        self._set(r, c, value, look, ex)

    def _set(self, r: int, c: int, value, look: str, ex: bool = False) -> None:
        kind, role = _look(look)
        if isinstance(value, str) and value.startswith("=") and not role:
            role = "calc"
        self.cells[(r, c)] = (value, (kind, role), ex)

    def row(self, where: str, *values, look: str = "", ex: bool = False) -> None:
        r, c = cells.parse(where)
        for i, v in enumerate(values):
            if v is not None:
                self._set(r, c + i, v, look, ex)

    def title(self, text: str, hint: str = "", shaded: bool = True) -> None:
        self.put("A1", text, "title")
        self.heights[0] = 0.85
        self.put("A2", (hint + " " + (SHADED if shaded else "")).strip(), "hint")

    def pairs(self, where: str, rows: list[tuple], ex: bool = True) -> None:
        """Labels with something beside them: (label, value, look). Typed values are examples."""
        r, c = cells.parse(where)
        for i, (label, value, look) in enumerate(rows):
            kind, role = _look(look)
            self._set(r + i, c, label, "text total" if role == "total" else "label")
            self._set(r + i, c + 1, value, look, ex and not (isinstance(value, str) and value.startswith("=")))

    def table(self, row: int, columns: list[tuple], rows: list[list], n: int = 0, keep: int = 0, start: str = "A", total: str = "") -> Table:
        """A heading row at `row` and n rows under it. A column is (heading, look), or with a third
        part: a list of choices, a range that holds the choices, or a formula with {r} for its row.
        `keep`: how many of the first columns stay when the examples are left out."""
        n = max(n, len(rows))
        c0 = cells.col_number(start)
        first, last = row + 1, row + n
        names = {}
        for i, col in enumerate(columns):
            c = c0 + i
            letter = cells.col_name(c)
            names[col[0]] = letter
            self._set(row - 1, c, col[0], ("num head" if _look(col[1])[0] in _RIGHT else "text head"))
            extra = col[2] if len(col) > 2 else None
            formula = extra if isinstance(extra, str) and extra.startswith("=") else ""
            for k in range(n):
                given = rows[k][i] if k < len(rows) and i < len(rows[k]) else None
                value = formula.replace("{r}", str(first + k)) if formula else given
                self._set(first - 1 + k, c, value, col[1], not formula and i >= keep)
            if extra is not None and not formula:
                self.choose(f"{letter}{first}:{letter}{last}", extra)
        self.head_row = self.head_row or row
        t = Table(row, first, last, names, self.name)
        if total:
            self._set(last, c0, total, "text total")
            for i, col in enumerate(columns[1:], 1):
                letter = names[col[0]]
                kind = _look(col[1])[0]
                adds = kind in ("money", "number", "int") and (len(col) < 4 or col[3])
                self._set(last, c0 + i, f"=SUM({letter}{first}:{letter}{last})" if adds else None, f"{kind} total")
        return t

    def choose(self, where: str, choices) -> None:
        """A drop-down list. Anything else can still be typed: a list here helps, it doesn't forbid."""
        self.lists.append((where, choices))

    def rule(self, where: str, formula: str, mark: str) -> None:
        """Colour cells for which a formula is true. Written for the first cell of the range."""
        self.rules.append((where, formula, mark))


def _look(look: str) -> tuple[str, str]:
    kind, role = "text", ""
    for w in look.split():
        if w in ROLES:
            role = w
        elif w in KINDS or w == "num":
            kind = w
        else:
            raise ValueError(f"no look called {w}")
    return kind, role


def _q(text: str) -> str:
    return escape(str(text), {'"': "&quot;"})


def _style(kind: str, role: str) -> str:
    """One cell style. Light shades, so the night sheet turns them into dark ones."""
    number = {"text": "", "wrap": "", "num": "", "general": ""}.get(kind, f' style:data-style-name="N{kind}"')
    fill = {"calc": "#eef2f0", "total": "#dfe9e3", "head": "#cfe3d7", "section": "#e6ece9"}.get(role, "")
    cell = f' fo:background-color="{fill}"' if fill else ""
    if role == "total":
        cell += ' fo:border-top="0.75pt solid #6b7f74"'
    side = 0.01 if kind == "day" else 0.09       # the narrow columns of a timeline have no room to give away
    cell += f' fo:padding-left="{side}cm" fo:padding-right="{side}cm" fo:padding-top="0.035cm" fo:padding-bottom="0.035cm"'
    if kind == "wrap" and not role:            # room to write in: lines that also print
        cell += ' fo:border="0.5pt solid #b5c2bb"'
    if kind == "wrap" or role == "head":
        cell += ' fo:wrap-option="wrap"'
    cell += ' style:vertical-align="top"' if kind == "wrap" else ' style:vertical-align="middle"'
    text = ""
    if role in ("total", "head", "label", "section", "title"):
        text += ' fo:font-weight="bold"'
    if role == "title":
        text += ' fo:font-size="16pt"'
    if role == "hint":
        text += ' fo:font-size="10pt" fo:color="#5c6670"'
    align = ""
    if (kind in _RIGHT or kind == "num") and role != "title":
        align = '<style:paragraph-properties fo:text-align="end"/>'
    elif kind in _LEFT:
        align = '<style:paragraph-properties fo:text-align="start"/>'
    elif kind == "day":
        align = '<style:paragraph-properties fo:text-align="center"/>'
    source = ' style:text-align-source="fix" style:repeat-content="false"' if align else ""
    return (f'<style:style style:name="{kind}-{role or "plain"}" style:family="table-cell" style:parent-style-name="Default"{number}>'
            f'<style:table-cell-properties{cell}{source}/>{align}' + (f"<style:text-properties{text}/>" if text else "") + "</style:style>")


def _cell(value, look: tuple[str, str], listed: str) -> str:
    kind, role = look
    head = f'<table:table-cell table:style-name="{kind}-{role or "plain"}"' + (f' table:content-validation-name="{listed}"' if listed else "")
    if value is None or value == "":
        return head + "/>"
    if isinstance(value, str) and value.startswith("="):
        return f'{head} table:formula="msoxl:{_q(value)}"/>'
    if isinstance(value, date):
        return f'{head} office:value-type="date" office:date-value="{value.isoformat()}"/>'
    if isinstance(value, tuple):                    # (hour, minute)
        return f'{head} office:value-type="time" office:time-value="PT{value[0]:02d}H{value[1]:02d}M00S"/>'
    if isinstance(value, (int, float)):
        what = {"money": 'currency" office:currency="USD', "percent": "percentage", "percent1": "percentage"}.get(kind, "float")
        return f'{head} office:value-type="{what}" office:value="{value}"/>'
    return f'{head} office:value-type="string">' + "".join(f"<text:p>{escape(line)}</text:p>" for line in str(value).split("\n")) + "</table:table-cell>"


def _place(sheet: str, where: str) -> str:
    """A1:B9 on a sheet, as the file writes it."""
    name = "'" + sheet.replace("'", "''") + "'"
    return ":".join(f"{name}.{part}" for part in where.split(":"))


def _condition(formula: str) -> str:
    """A rule's formula in the file's own form: [.$F5] for $F5. Rules here look only at their own sheet."""
    import re

    out = []
    for i, part in enumerate(re.split(r'("[^"]*")', formula.lstrip("="))):
        out.append(part if i % 2 else re.sub(r"(?<![A-Za-z$])(\$?[A-Z]{1,2}\$?\d+)(?![A-Za-z(\d])", r"[.\1]", part).replace(",", ";"))
    return "".join(out)


def workbook(sheets: list[Sheet], examples: bool = True) -> str:
    """The whole file."""
    looks = {("text", "")}
    lists, bodies, settings = [], [], []
    for n, s in enumerate(sheets):
        listed: dict[tuple[int, int], str] = {}
        for where, choices in s.lists:
            name = f"list{len(lists) + 1}"
            r1, c1, r2, c2 = cells.parse_range(where)
            if isinstance(choices, str):            # a range on this or another sheet
                sheet, ref = cells.split_sheet(choices)
                inner = "[" + "$'" + (sheet or s.name).replace("'", "''") + "'." + ref.replace(":", ":.") + "]"
            else:
                inner = ";".join('"' + str(c) + '"' for c in choices)
            lists.append(f'<table:content-validation table:name="{name}" table:condition="{_q(f"of:cell-content-is-in-list({inner})")}" table:allow-empty-cell="true"'
                         f' table:display-list="unsorted" table:base-cell-address="{_q(_place(s.name, cells.name(r1, c1)))}"><table:error-message table:display="false"/></table:content-validation>')
            for r in range(r1, r2 + 1):
                for c in range(c1, c2 + 1):
                    listed[(r, c)] = name
        out = [f'<table:table table:name="{_q(s.name)}" table:style-name="ta{n}">']
        out += [f'<table:table-column table:style-name="co{n}-{i}"/>' for i in range(len(s.widths))]
        rows: dict[int, dict[int, tuple]] = {}
        for (r, c), v in s.cells.items():
            rows.setdefault(r, {})[c] = v
        for r in range(max(rows) + 1):
            line = [f'<table:table-row table:style-name="ro{"T" if r in s.heights else "N"}">']
            have, c = rows.get(r, {}), 0
            for at in sorted(have):
                if at > c:
                    line.append(f'<table:table-cell table:number-columns-repeated="{at - c}"/>')
                value, look, ex = have[at]
                looks.add(look)
                line.append(_cell(None if ex and not examples else value, look, listed.get((r, at), "")))
                c = at + 1
            line.append("" if have else "<table:table-cell/>")
            line.append("</table:table-row>")
            text = "".join(line)
            out.append(f"<table:table-header-rows>{text}</table:table-header-rows>" if r == s.head_row - 1 else text)
        if s.rules:
            out.append("<calcext:conditional-formats>")
            for where, formula, mark in s.rules:
                first = where.split(":")[0]
                out.append(f'<calcext:conditional-format calcext:target-range-address="{_q(_place(s.name, where))}"><calcext:condition calcext:apply-style-name="Mark {mark}"'
                           f' calcext:value="{_q("formula-is(" + _condition(formula) + ")")}" calcext:base-cell-address="{_q(_place(s.name, first))}"/></calcext:conditional-format>')
            out.append("</calcext:conditional-formats>")
        out.append("</table:table>")
        bodies.append("".join(out))
        items = ""
        for axis, amount in (("Vertical", s.freeze[0]), ("Horizontal", s.freeze[1])):
            if amount:
                items += (f'<config:config-item config:name="{axis}SplitMode" config:type="short">2</config:config-item>'
                          f'<config:config-item config:name="{axis}SplitPosition" config:type="int">{amount}</config:config-item>')
        if items:
            pane = 3 if all(s.freeze) else (2 if s.freeze[0] else 1)
            items += (f'<config:config-item config:name="ActiveSplitRange" config:type="short">{pane}</config:config-item>'
                      f'<config:config-item config:name="PositionRight" config:type="int">{s.freeze[1]}</config:config-item>'
                      f'<config:config-item config:name="PositionBottom" config:type="int">{s.freeze[0]}</config:config-item>')
        settings.append(f'<config:config-item-map-entry config:name="{_q(s.name)}">{items}</config:config-item-map-entry>')

    marks = "".join(
        f'<style:style style:name="Mark {m}" style:family="table-cell" style:parent-style-name="Default">'
        + (f'<style:table-cell-properties fo:background-color="{colour}"/>' if colour else '<style:text-properties fo:color="#8a949e" style:text-line-through-style="solid" style:text-line-through-type="single"/>')
        + "</style:style>" for m, colour in MARKS.items())
    automatic = _NUMBERS + "".join(_style(*k) for k in sorted(looks))
    pages = ""
    for n, s in enumerate(sheets):
        automatic += f'<style:style style:name="ta{n}" style:family="table" style:master-page-name="Page{n}"><style:table-properties table:display="true"/></style:style>'
        automatic += "".join(f'<style:style style:name="co{n}-{i}" style:family="table-column"><style:table-column-properties style:column-width="{w * 0.2 + 0.15:.2f}cm"/></style:style>'
                             for i, w in enumerate(s.widths))
        size = 'fo:page-width="27.94cm" fo:page-height="21.59cm" style:print-orientation="landscape"' if s.wide else 'fo:page-width="21.59cm" fo:page-height="27.94cm" style:print-orientation="portrait"'
        automatic += (f'<style:page-layout style:name="pl{n}"><style:page-layout-properties {size} fo:margin="1.5cm" style:scale-to-X="1" style:scale-to-Y="0" style:print="objects charts drawings zero-values"/>'
                      '</style:page-layout>')
        pages += f'<style:master-page style:name="Page{n}" style:page-layout-name="pl{n}"><style:header style:display="false"/><style:footer style:display="false"/></style:master-page>'
    automatic += ('<style:style style:name="roN" style:family="table-row"><style:table-row-properties style:row-height="0.5cm" style:use-optimal-row-height="true"/></style:style>'
                  '<style:style style:name="roT" style:family="table-row"><style:table-row-properties style:row-height="0.85cm" style:use-optimal-row-height="false"/></style:style>')
    fonts, styles = lok._BLANK.split("<office:font-face-decls>")[1].split("<office:body>")[0].split("</office:font-face-decls>")
    return (_HEAD + '<office:settings><config:config-item-set config:name="ooo:view-settings"><config:config-item-map-indexed config:name="Views"><config:config-item-map-entry>'
            '<config:config-item config:name="ViewId" config:type="string">view1</config:config-item><config:config-item-map-named config:name="Tables">' + "".join(settings)
            + f'</config:config-item-map-named><config:config-item config:name="ActiveTable" config:type="string">{_q(sheets[0].name)}</config:config-item>'
            "</config:config-item-map-entry></config:config-item-map-indexed></config:config-item-set></office:settings>"
            f"<office:font-face-decls>{fonts}</office:font-face-decls>{styles.replace('</office:styles>', marks + '</office:styles>').strip()}"
            f"<office:automatic-styles>{automatic}</office:automatic-styles><office:master-styles>{pages}</office:master-styles>"
            "<office:body><office:spreadsheet><table:calculation-settings table:use-regular-expressions=\"false\"/>"
            + (f"<table:content-validations>{''.join(lists)}</table:content-validations>" if lists else "") + "".join(bodies)
            + "</office:spreadsheet></office:body></office:document>")
