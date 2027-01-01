# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Everything that needs no engine: addresses, the edits a model may propose, file checks, the tools."""

import json
import zipfile

import pytest

from phosphor_sheets import cells, checks, flatods, functions, opening, plan, places, templates, tools
from phosphor_sheets.flatods import Cell, Content, Sheet


def test_addresses():
    assert cells.parse("B4") == (3, 1) and cells.parse("$aa$10") == (9, 26) and cells.name(3, 1) == "B4"
    assert cells.col_name(0) == "A" and cells.col_name(25) == "Z" and cells.col_name(26) == "AA" and cells.col_name(16383) == "XFD"
    assert cells.parse_range("D9:B2") == (1, 1, 8, 3) and cells.parse_range("B:D") == (0, 1, cells.MAX_ROW - 1, 3)
    assert cells.parse_range("2:5") == (1, 0, 4, cells.MAX_COL - 1) and cells.parse_range("C") == (0, 2, cells.MAX_ROW - 1, 2)
    assert cells.split_sheet("'My sheet'!B4") == ("My sheet", "B4") and cells.split_sheet("B4") == ("", "B4")
    for bad in ("", "4B", "B0", "XFE1", "A1048577", "B2:", "hello"):
        with pytest.raises(ValueError):
            cells.parse_range(bad)


def test_formulas_from_the_file_read_as_typed():
    f = flatods.formula_text
    assert f("of:=SUM([.B2:.B4])") == "=SUM(B2:B4)"
    assert f("of:=[$Sheet2.A1]*2") == "=Sheet2!A1*2"
    assert f("of:=SUM([$'My sheet'.B2:.B4];[.C1])") == "=SUM('My sheet'!B2:B4,C1)"
    assert f('of:=IF([.A1]>5;"a;b";"[x]")') == '=IF(A1>5,"a;b","[x]")'
    assert f("of:=[.$B$2]+[#REF!]") == "=$B$2+#REF!"
    assert f("") == ""


def test_edits_are_checked_in_words():
    sheets = ["Sheet1", "Data"]
    v = lambda e: plan.validate(plan.tidy(e), sheets, "Sheet1")
    assert v([{"do": "set_cells", "cells": ["B5: =SUM(B2:B4)", "A5: Total"]}]) == []
    assert v({"do": "set_cells", "cells": [["b5", 12.0], ["a5", True]]}) == []
    assert "isn't a cell" in v([{"do": "set_cells", "cells": ["nonsense"]}])[0]
    assert "no sheet called" in v([{"do": "clear", "range": "A1", "sheet": "Nope"}])[0]
    assert "outside this workbook" in v([{"do": "set_cells", "cells": ['A1: =WEBSERVICE("http://x")']}])[0]
    assert "outside this workbook" in v([{"do": "fill_formula", "range": "A1:A3", "formula": "='file:///home/x/[b.xlsx]S'!A1"}])[0]
    assert "brackets" in v([{"do": "set_cells", "cells": ["A1: =SUM(B2:B4"]}])[0]
    assert "one column" in v([{"do": "fill_formula", "range": "A1:B3", "formula": "=1"}])[0]
    assert "should be one of" in v([{"do": "format", "range": "A1", "number": "money"}])[0]
    assert "say what to change" in v([{"do": "format", "range": "A1"}])[0]
    assert "at least one sheet" in v([{"do": "delete_sheet", "sheet": "Sheet1"}, {"do": "delete_sheet", "sheet": "Data"}])[-1]
    assert "already is a sheet" in v([{"do": "add_sheet", "name": "data"}])[0]
    assert "at most" in v([{"do": "set_cells", "cells": [f"A{i}: x" for i in range(1, 2100)]}])[-1]
    assert "do” should be one of" in v([{"do": "run_macro"}])[0] and v([]) != []
    assert len(v([{"do": "note", "cell": "A1", "text": "x"}] * 61)) == 1


def test_edits_are_described_for_a_person():
    d = lambda e: plan.describe(plan.tidy([e])[0], "Sheet1")
    assert d({"do": "set_cells", "cells": ["B5: =SUM(B2:B4)"]}) == "Put a formula in B5"
    assert d({"do": "set_cells", "cells": ["A1: x", "B2: =1"], "sheet": "Data"}) == "Fill 2 cells in A1:B2 on “Data” (1 of them formulas)"
    assert d({"do": "delete_rows", "row": 3, "count": 2}) == "Delete rows 3 to 4, with everything in them"
    assert d({"do": "format", "range": "b2:b9", "number": "currency", "bold": True}) == "Show B2:B9 as: currency, bold"
    assert d({"do": "sort", "cell": "b2", "order": "descending"}) == "Sort the table around B2 by column B, largest first"
    assert d({"do": "freeze", "rows": 1}) == "Keep the top row in place while scrolling"
    assert d({"do": "column_width", "columns": "a:c"}) == "Fit columns A:C to what they hold"


def _content():
    s = Sheet("Sheet1", rows=4, cols=2)
    s.cells = {(0, 0): Cell("Item"), (0, 1): Cell("Amount"), (1, 0): Cell("Rent"), (1, 1): Cell("$1,200.00", "", "currency", 1200.0),
               (2, 1): Cell("450", "", "number", 450.0), (3, 1): Cell("1650", "=SUM(B2:B3)", "number", 1650.0)}
    return Content([s])


def test_numbers_from_nowhere_are_noticed():
    known = plan.known_numbers(_content(), "add 7.25% tax please")
    new = lambda cells_: plan.new_numbers(plan.tidy([{"do": "set_cells", "cells": cells_}])[0], known)
    assert new(["C2: =B2*1.0725"]) == ["1.0725"]
    assert new(["C2: =B2*7.25%", "C3: 1200", "C4: =SUM(B2:B3)/2", "C5: =B2*100"]) == []
    assert new(["C2: 999"]) == ["999"] and new(["C2: =B2*0.085"]) == ["0.085"] and new(["C2: =B2*0.0725"]) == []
    assert new(['C2: =IF(B2>450,"over 9000","ok")']) == []
    assert plan.new_numbers({"do": "fill_formula", "range": "C2:C3", "formula": "=B2*19.99"}, known) == ["19.99"]


def test_what_would_be_lost_is_counted():
    c = _content()
    assert plan.losses({"do": "delete_rows", "row": 2, "count": 1}, c, "Sheet1").startswith("2 filled cells would be deleted")
    assert plan.losses({"do": "clear", "range": "B2:B4"}, c, "Sheet1") == "3 filled cells would be emptied."
    assert "1 formula would be replaced by a fixed value" in plan.losses(plan.tidy([{"do": "set_cells", "cells": ["B4: 1650"]}])[0], c, "Sheet1")
    assert plan.before(plan.tidy([{"do": "set_cells", "cells": ["B4: =SUM(B2:B3)*2"]}])[0], c, "Sheet1") == [("B4", "=SUM(B2:B3)", "=SUM(B2:B3)*2")]


def test_the_tools_are_flat_and_complete():
    schema = tools.schema()
    names = [t["function"]["name"] for t in schema]
    assert len(names) == len(set(names)) == 15 and tools.connector()["prefix"] == "sheets"
    for t in schema:        # Local AI offers only tools whose arguments are plain values or lists of them
        for name, p in t["function"]["parameters"]["properties"].items():
            assert p["type"] in ("string", "integer", "number", "boolean") or (p["type"] == "array" and p["items"]["type"] in ("string", "number", "integer")), (t, name)
    assert tools.connector()["asks_user"] == [n for n in names if n.startswith("propose")]
    assert not any(n in names for n in ("save", "open", "delete_file", "print", "run"))
    for place, (attr, said, more) in places.PLACES.items():
        assert attr.startswith("a_") and said.endswith(".")
    guide = tools.guide()
    for n in names:
        assert f"`{n}`" in guide, n
    assert "Never do arithmetic yourself" in tools.instructions() and "Never invent a number" in tools.instructions()
    assert "### " not in tools.howto() and "What should I check" in tools.howto()
    # Every question names the app, so Local AI's manual can find it (the suite's guide rule).
    people = guide.partition("## For a local AI")[0]
    assert all("Phosphor Sheets" in line or "model" in line.lower() or "spreadsheet" in line.lower() for line in people.splitlines() if line.startswith("### "))


def test_propose_tools_become_edits():
    e = tools.edits_from
    assert e("propose_formula", {"cell": "D2", "formula": "=B2*C2", "down_to": 40}) == [{"do": "fill_formula", "range": "D2:D40", "formula": "=B2*C2"}]
    assert e("propose_table", {"start": "B2", "rows": ["a | b", "1 | 2"], "heading": True}) == [
        {"do": "set_cells", "cells": [["B2", "a"], ["C2", "b"], ["B3", "1"], ["C3", "2"]]}, {"do": "format", "range": "B2:C2", "bold": True}]
    assert e("propose_rows", {"action": "delete", "row": 3}) == [{"do": "delete_rows", "row": 3, "count": 1}]
    assert e("propose_sheet", {"action": "rename", "name": "Sheet1", "new_name": "2027"}) == [{"do": "rename_sheet", "sheet": "Sheet1", "name": "2027"}]
    assert e("propose", {"edits": [json.dumps({"do": "clear", "range": "A1"}), json.dumps([{"do": "freeze", "rows": 1}])]}) == [{"do": "clear", "range": "A1"}, {"do": "freeze", "rows": 1}]
    with pytest.raises(ValueError):
        e("propose", {"edits": ["not json"]})


def test_reading_for_a_model_says_what_was_left_out():
    s = Sheet("Big", rows=500, cols=40)
    s.cells = {(r, c): Cell(str(r * c)) for r in range(500) for c in range(40)}
    lines, note = tools.sheet_text(s)
    assert len(lines) == tools.MOST_ROWS + 1 and "Rows after 200" in note and "Columns after Z" in note
    lines, _ = tools.sheet_text(_content().sheets[0])
    assert lines[0] == "row | A | B" and lines[-1] == "4 |  | =SUM(B2:B3) (shows 1650)"


def test_the_shape_of_a_formula():
    assert checks.shape("=B2*C2", 1, 3) == checks.shape("=B3*C3", 2, 3) != checks.shape("=B3*C4", 2, 3)
    assert checks.shape("=B2*$F$1", 1, 3) == checks.shape("=B9*$F$1", 8, 3)
    assert checks.shape('=IF(A2="B2",1,0)', 1, 3) == checks.shape('=IF(A3="B2",1,0)', 2, 3)


def test_text_tables_are_read_with_care(tmp_path):
    options, said = opening.read_plan("Name;Zip;Amount\nAnna;00501;1.200,50\nBob;27522;7,25\n", ".csv")
    assert options == "Batch=true,59,34,76,1,2/2,1031,false,true" and "semicolons" in said and "comma as the decimal sign" in said
    options, said = opening.read_plan("a\tb\n1\t2\n", ".tsv")
    assert options.startswith("Batch=true,9,") and "tabs" in said
    assert opening.separator('n,"x, y"\n1,"a, b"\n') == ","
    assert "/2" in opening.read_plan("card,n\n4111111111111111,1\n", ".csv")[0] and "/2" not in opening.read_plan("n,m\n10,20\n", ".csv")[0]
    p = tmp_path / "latin.csv"
    p.write_bytes("Name,Town\nJos\xe9,M\xe1laga\n".encode("cp1252"))
    ready = opening.check(p)
    assert ready.text_table and ready.encoding == "Windows-1252" and "José" in ready.load.read_text(encoding="utf-8")
    ready.clean()
    assert not ready.load.exists()


def test_files_that_are_not_spreadsheets_are_named(tmp_path):
    def refused(name, data):
        p = tmp_path / name
        p.write_bytes(data)
        with pytest.raises(opening.CannotOpen) as e:
            opening.check(p)
        return str(e.value)
    assert "is a PDF" in refused("a.pdf", b"%PDF-1.7\n")
    assert "picture" in refused("a.png", b"\x89PNG\r\n\x1a\n\x00\x00")
    assert "stops before its end" in refused("cut.xlsx", b"PK\x03\x04half")
    assert "is empty" in refused("empty.csv", b"  \n")
    assert "web page" in refused("page.html", b"<html><body>hi</body></html>")
    assert "isn't there any more" in str(pytest.raises(opening.CannotOpen, opening.check, tmp_path / "gone.ods").value)
    with zipfile.ZipFile(tmp_path / "doc.docx", "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", "<w/>")
    assert "Doc-Docs" in str(pytest.raises(opening.CannotOpen, opening.check, tmp_path / "doc.docx").value)
    with zipfile.ZipFile(tmp_path / "bad.xlsx", "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("xl/workbook.xml", "<workbook><sheets>")
    assert "damaged" in str(pytest.raises(opening.CannotOpen, opening.check, tmp_path / "bad.xlsx").value)
    with zipfile.ZipFile(tmp_path / "m.xlsm", "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("xl/workbook.xml", "<workbook/>")
        z.writestr("xl/vbaProject.bin", b"\x00")
    assert opening.check(tmp_path / "m.xlsm").macros


def test_functions_can_be_found_by_everyday_words():
    top = lambda words: [f[0] for f in functions.search(words)[:4]]
    assert "SUM" in top("total") and "PMT" in top("loan payment") and "VLOOKUP" in top("look up") and top("sumif")[0] == "SUMIF"
    assert functions.search("zzzz") == [] and len(functions.search("")) == len(functions.FUNCTIONS) > 90
    assert len({f[0] for f in functions.FUNCTIONS}) == len(functions.FUNCTIONS)
    assert all(f[1] in functions.GROUPS and f[4].startswith("=" + f[0]) or f[4].startswith("=") for f in functions.FUNCTIONS)


def test_the_templates_list():
    from phosphor_sheets.templates import GROUPS, TEMPLATES, most_wanted, ordered, picture, search

    assert len({t.name.lower() for t in TEMPLATES}) == len(TEMPLATES) >= 60
    assert all(t.group in GROUPS and t.about.endswith(".") and len(t.name) <= 32 for t in TEMPLATES)
    assert [t.wanted for t in most_wanted()] == list(range(1, len(most_wanted()) + 1)) and ordered()[0].name == "Monthly budget"
    assert all(len(ordered(g)) >= 4 for g in GROUPS)
    assert not [t.name for t in TEMPLATES if not picture(t).is_file()]          # tools/make-template-pictures.py
    for words, want in (("clock in", "Time sheet"), ("mortgage", "Loan calculator"), ("church", "Treasurer's books"), ("bookkeeping", "Business books"), ("expense", "Expense report"),
                        ("wedding", "Wedding budget"), ("gantt", "Project plan"), ("christmas", "Gift list"), ("homelab", "Computers and network")):
        assert search(words)[0].name == want, words
    assert search("zebra") == []


def test_templates_reach_nowhere_and_say_nothing_about_rates():
    for t in templates.TEMPLATES:
        for s in t.sheets():
            for value, look, ex in s.cells.values():
                assert not (isinstance(value, str) and plan._OUTSIDE.search(value)), t.name
    # Tax and mileage rates change and differ by place: the person types them, Sheets never guesses.
    flat = [(v, s.cells.get((r, c + 1), (None,))[0]) for t in templates.TEMPLATES for s in t.sheets() for (r, c), (v, _, _) in s.cells.items()]
    assert {b for a, b in flat if isinstance(a, str) and ("tax rate" in a.lower() or "rate a mile" in a.lower() or a == "Work rate")} == {0}


def test_store_rules_for_the_summary():
    """phosphor-packages audit refuses more than 35 characters; 0.1.0 was stopped by this."""
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    meta = re.search(r"<summary>(.*?)</summary>", (root / "data/io.github.the_cate_tech.PhosphorSheets.metainfo.xml").read_text()).group(1)
    spec = re.search(r"^Summary:\s+(.*)$", (root / "packaging/rpm/phosphor-sheets.spec").read_text(), re.M).group(1)
    desk = re.search(r"^Comment=(.*)$", (root / "data/io.github.the_cate_tech.PhosphorSheets.desktop").read_text(), re.M).group(1)
    assert meta == spec == desk
    assert len(meta) <= 35 and meta[0].isupper() and not meta.endswith(".") and "sheets" not in meta.lower() and not re.match(r"(a|an|the)\s", meta, re.I)


def test_the_version_is_the_same_everywhere():
    import re
    from pathlib import Path

    import phosphor_sheets

    root = Path(__file__).resolve().parent.parent
    v = phosphor_sheets.__version__
    assert f'version = "{v}"' in (root / "pyproject.toml").read_text()
    assert re.search(rf"^Version:\s+{re.escape(v)}$", (root / "packaging/rpm/phosphor-sheets.spec").read_text(), re.M)
    assert f'<release version="{v}"' in (root / "data/io.github.the_cate_tech.PhosphorSheets.metainfo.xml").read_text()
    assert f"## {v} " in (root / "CHANGELOG.md").read_text()
    import json
    assert json.loads((root / "data/phosphor-sheets.tools.json").read_text()) == tools.connector()
    assert (root / "src/phosphor_sheets/assets/phosphor-sheets.svg").read_text() == (root / "data/phosphor-sheets.svg").read_text()
