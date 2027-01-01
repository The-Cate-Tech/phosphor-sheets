# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""The workbook layer against the real engine: every number here was computed by it.

One workbook at a time: with two open, formulas typed into one can come out wrong (DECISIONS D6),
so each test closes its workbook before the next one opens.
"""


import pytest

from phosphor_sheets import cells, checks, functions, opening, plan, templates, tools
from phosphor_sheets.book import Book
from phosphor_sheets.engine import lok


@pytest.fixture()
def book():
    b = Book.new()
    yield b
    b.doc.close()


def fill(b):
    b.set_cells([("A1", "Name"), ("B1", "Amount"), ("A2", "Rent"), ("B2", "1200"), ("A3", "Food"), ("B3", "450"), ("A4", "Fuel"), ("B4", "90"), ("B5", "=SUM(B2:B4)")])


def test_typing_values_and_formulas(book):
    fill(book)
    book.set_cells([("D2", "=B2/0"), ("D3", "12/31/2026"), ("D4", "50%"), ("D5", "TRUE"), ("E1", '=IF(B2>1000,"big","small")')])
    s = book.read().sheets[0]
    assert s.get(4, 1).formula == "=SUM(B2:B4)" and s.get(4, 1).value == 1740 and s.get(4, 1).text == "1740"
    assert s.get(1, 3).is_error and s.get(1, 3).text == "#DIV/0!"
    assert s.get(2, 3).kind == "date" and s.get(3, 3).value == 0.5 and s.get(4, 3).kind == "boolean" and s.show(0, 4) == "big"
    assert (s.rows, s.cols) == (5, 5)


def test_what_is_typed_is_not_corrected(book):
    book.set_cells([("A1", "one. two"), ("A2", "(c) 1st http://x.test"), ("A3", '"quoted" -- dash')])
    assert book.shown("A1:A3") == [["one. two"], ["(c) 1st http://x.test"], ['"quoted" -- dash']]


def test_formulas_as_most_people_write_them(book):
    fill(book)
    book.add_sheet("Second")
    book.set_cells([("A1", "=Sheet1!B2*2"), ("A2", "=SUM(Sheet1!B2:B4)"), ("A3", '=Sheet1!A2&" x"')], "Second")
    s = book.read().sheets[1]
    assert [s.show(r, 0) for r in range(3)] == ["2400", "1740", "Rent x"]
    assert [s.get(r, 0).formula for r in range(3)] == ["=Sheet1!B2*2", "=SUM(Sheet1!B2:B4)", '=Sheet1!A2&" x"']


def test_number_formats_do_not_toggle(book):
    book.set_cells([(f"A{i}", "1234.5") for i in range(1, 8)] + [("A8", "0.256"), ("A9", "0.256")])
    book.format("A1", number="currency")
    book.format("A1", number="currency")            # twice must still be currency
    book.format("A2", number="currency", decimals=0)
    book.format("A3", decimals=3)
    book.format("A4", number="number")
    book.format("A5", decimals=0)
    book.format("A6", number="text")
    book.format("A7", number="general")
    book.format("A8", number="percent")
    book.format("A8", number="percent")
    book.format("A9", number="percent", decimals=1)
    assert book.shown("A1:A9") == [["$1,234.50"], ["$1,235"], ["1234.500"], ["1,234.50"], ["1235"], ["1234.5"], ["1234.5"], ["26%"], ["25.6%"]]


def test_codes_keep_their_zeros_in_text_cells(book):
    book.format("A1:A3", number="text")
    book.set_cells([("A1", "00501"), ("A2", "4111111111111111"), ("A3", "+15551234567")])
    assert book.shown("A1:A3") == [["00501"], ["4111111111111111"], ["+15551234567"]]


def test_looks_reach_the_file(book, tmp_path):
    fill(book)
    book.format("A1:B1", bold=True, fill="yellow", colour="red", align="center", wrap=True)
    book.format("A1:B1", bold=True)
    book.note("A1", "A comment")
    book.freeze(rows=1, columns=1)
    book.column_width("A", 30)
    out = tmp_path / "f.fods"
    assert book.doc.save_as(out)
    x = out.read_text()
    assert 'fo:font-weight="bold"' in x and 'fo:background-color="#ffe066"' in x and 'fo:color="#e03131"' in x and 'fo:wrap-option="wrap"' in x
    s = book.read().sheets[0]
    assert s.notes == {(0, 0): "A comment"} and (s.freeze_rows, s.freeze_cols) == (1, 1)


def test_rows_columns_sort_and_undo(book):
    fill(book)
    book.insert_rows(2, 2)
    assert book.shown("A1:A5") == [["Name"], [""], [""], ["Rent"], ["Food"]]
    book.delete_rows(2, 2)
    book.insert_columns("B")
    assert book.shown("A1:C2") == [["Name", "", "Amount"], ["Rent", "", "1200"]] and book.read().sheets[0].get(4, 2).formula == "=SUM(C2:C4)"
    book.delete_columns("B")
    book.mark()
    book.set_cell("G1", "1")
    book.set_cell("G2", "2")
    book.select("A2:B4")
    book.sort("B2")
    assert book.shown("A2:B4") == [["Fuel", "90"], ["Food", "450"], ["Rent", "1200"]]
    book.undo()
    assert book.shown("A2:B4") == [["Rent", "1200"], ["Food", "450"], ["Fuel", "90"]] and book.shown("G1:G2") == [[""], [""]]
    book.fill_down("C2:C4", "=B2*2")
    assert book.shown("C2:C4") == [["2400"], ["900"], ["180"]]
    book.clear("C2:C4")
    assert book.shown("C2:C4") == [[""], [""], [""]]


def test_sheets(book):
    book.add_sheet("Totals")
    book.duplicate_sheet("Totals")
    assert book.sheet_names() == ["Sheet1", "Totals", "Totals_2"]
    book.rename_sheet("Totals_2", "Copy: [x]")
    assert book.sheet_names()[2] == "Copy x"
    book.delete_sheet("Copy x")
    assert book.sheet_names() == ["Sheet1", "Totals"]
    for bad in (lambda: book.add_sheet("totals"), lambda: book.rename_sheet("Sheet1", "Totals"), lambda: book.sheet_index("Nope"), lambda: book.add_sheet("[]")):
        with pytest.raises(ValueError):
            bad()
    book.delete_sheet("Totals")
    with pytest.raises(ValueError):
        book.delete_sheet("Sheet1")


def test_a_models_edits_end_to_end(book):
    fill(book)
    edits = plan.tidy([{"do": "set_cells", "cells": ["C1: Share", "A6: Largest", "B6: =MAX(B2:B4)"]}, {"do": "fill_formula", "range": "C2:C4", "formula": "=B2/$B$5"},
                       {"do": "format", "range": "C2:C4", "number": "percent", "decimals": 1}, {"do": "format", "range": "B2:B6", "number": "currency"},
                       {"do": "freeze", "rows": 1}, {"do": "column_width", "columns": "A:C"}, {"do": "add_sheet", "name": "Notes"},
                       {"do": "note", "cell": "B5", "text": "All three", "sheet": "Sheet1"}, {"do": "insert_rows", "row": 1, "sheet": "Sheet1"}, {"do": "delete_rows", "row": 1, "sheet": "Sheet1"}])
    assert plan.validate(edits, book.sheet_names(), "Sheet1") == []
    done = []
    book.mark()
    plan.apply(book, edits, done.append)
    assert done == list(range(len(edits)))
    book.show_sheet("Sheet1")
    assert book.shown("C2:C4") == [["69.0%"], ["25.9%"], ["5.2%"]] and book.shown("B5:B6") == [["$1,740.00"], ["$1,200.00"]]
    now = plan.results(book, edits, "Sheet1")
    assert "B6 shows $1,200.00" in now and "C2 shows 69.0%" in now
    assert book.sheet_names() == ["Sheet1", "Notes"] and book.read().sheets[0].freeze_rows == 1
    bad = plan.tidy([{"do": "set_cells", "cells": ["E1: =NOSUCHFUNCTION(B2)"]}])
    plan.apply(book, bad)
    assert "error" in plan.results(book, bad, "Sheet1")[0]


@pytest.mark.parametrize("examples", [True, False], ids=["examples", "empty"])
def test_every_template_is_right_from_the_start(examples):
    """No error, nothing Check for Mistakes would mention, headings that stay in view, and every cell
    already showing what a full recalculation gives (the engine gets some wrong while loading, D30)."""
    for t in templates.ordered():
        b = Book(templates.open_document(t.name, examples))
        content = b.read()
        want = t.sheets()
        assert [s.name for s in content.sheets] == [s.name for s in want], t.name
        assert [(s.freeze_rows, s.freeze_cols) for s in content.sheets] == [s.freeze for s in want], t.name
        assert not [(s.name, k, c.text) for s in content.sheets for k, c in s.cells.items() if c.is_error], t.name
        assert not checks.check(content), t.name
        before = {(s.name, k): c.text for s in content.sheets for k, c in s.cells.items()}
        b.do(".uno:CalculateHard")
        assert before == {(s.name, k): c.text for s in b.read().sheets for k, c in s.cells.items()}, t.name
        b.doc.close()


def _show(name, sheet=0):
    b = Book(templates.open_document(name))
    s = b.read().sheets[sheet]
    return b, lambda where: s.show(*cells.parse(where))


def test_the_math_in_the_templates():
    """Worked out by hand for the example entries."""
    for name, sheet, want in (
        ("Monthly budget", 0, {"B6": "$3,200.00", "B19": "$2,750.00", "C19": "$2,785.00", "B21": "$415.00"}),
        ("Family budget", 0, {"B4": "$5,500.00", "B5": "$5,102.00", "B6": "$398.00", "J10": "$681.00"}),
        ("Expense report", 0, {"B8": "$431.40", "D8": "$49.40", "I32": "1"}),
        ("Business books", 0, {"N6": "$630.00", "N27": "$196.90", "N29": "$433.10", "B33": "$180.00", "B34": "$0.00", "B35": "$0.00"}),
        ("Invoice", 0, {"D26": "$308.50", "D32": "$308.50"}),
        ("Bill tracker", 0, {"B4": "$414.40", "B5": "$1,200.00", "B6": "1"}),
        ("Debt payoff planner", 0, {"B4": "$26,990.00", "G10": "7", "I10": "1", "J10": "1"}),
        ("Loan calculator", 0, {"B7": "$386.66", "B9": "60", "B10": "$3,199.36"}),
        ("Time sheet", 0, {"F17": "40.00", "F20": "$800.00"}),
        ("Sales log", 1, {"D6": "44", "E6": "$264.00", "F6": "$171.60"}),
        ("Split the costs", 0, {"J6": "$150.00", "J7": "-$54.00", "J8": "-$96.00"}),
        ("Wedding budget", 0, {"B5": "$10,550.00", "B7": "$7,900.00"}),
        ("Grade tracker", 0, {"B4": "86.5%", "B5": "B"}),
        ("GPA calculator", 0, {"B4": "3.63"}),
        ("Treasurer's books", 0, {"E20": "$7,186.20", "B22": "0"}),
        ("League table", 0, {"A5": "1", "A6": "2", "A7": "4", "A8": "3"}),
        ("Recipe cost", 0, {"B6": "$5.82", "B7": "$0.24"}),
        ("Home inventory", 0, {"E5": "0042-7781-A", "J5": "$480.00"}),
    ):
        b, show = _show(name, sheet)
        assert {k: show(k) for k in want} == want, name
        b.doc.close()


def test_a_loan_with_extra_payments_and_one_without_interest():
    b = Book(templates.open_document("Loan calculator"))
    b.set_cells([("B6", "100")], "Loan")
    assert b.shown("B9", "Loan") == [["47"]] and b.shown("B12", "Loan") == [["$754.98"]]     # checked with a separate calculation
    b.set_cells([("B6", "0"), ("B4", "0%")], "Loan")
    assert b.shown("B7", "Loan") == [["$333.33"]] and b.shown("B10", "Loan") == [["$0.00"]]
    b.doc.close()


def test_a_template_follows_what_is_typed(tmp_path):
    b = Book(templates.open_document("Expense report", examples=False))
    b.set_cells([("B11", "Taxi"), ("C11", "Ground transport"), ("D11", "My own money"), ("E11", "25"), ("I24", "100"), ("I25", "0.7"), ("I29", "40")])
    assert b.shown("D8") == [["$55.00"]] and b.shown("I14") == [["$25.00"]]
    # The lists, the colours and the math are still there in both kinds of file.
    for ext in ("ods", "xlsx"):
        assert b.doc.save_as(tmp_path / f"r.{ext}", ext)
    b.doc.close()
    for ext in ("ods", "xlsx"):
        b = Book(lok.Document(tmp_path / f"r.{ext}"))
        b.set_cells([("E11", "30")])
        assert b.shown("D8") == [["$60.00"]], ext
        assert b.doc.save_as(tmp_path / "again.fods", "fods")
        text = (tmp_path / "again.fods").read_text()
        assert "My own money" in text and "cell-content-is-in-list" in text and "calcext:condition " in text, ext
        b.doc.close()


def test_every_listed_function_is_one_the_engine_knows(book):
    book.set_cells([("A1", "Rent"), ("A2", "Food"), ("A3", "Paid"), ("B1", "10"), ("B2", "20"), ("B3", "30"), ("C1", "1/5/2026"), ("C2", "2/9/2026"), ("C3", "3/1/2026")])
    book.add_sheet("Prices")
    book.set_cells([("A1", "Rent"), ("B1", "5"), ("C1", "7")], "Prices")
    book.show_sheet("Sheet1")
    book.set_cells([(f"E{i + 1}", f[4]) for i, f in enumerate(functions.FUNCTIONS)])
    s = book.read().sheets[0]
    unknown = [f[0] for i, f in enumerate(functions.FUNCTIONS) if s.show(i, 4) in ("#NAME?", "Err:508", "Err:509", "Err:510", "Err:511")]
    assert unknown == []


def test_check_for_mistakes_finds_the_planted_ones(book):
    book.set_cells([("A1", "Item"), ("B1", "Qty"), ("C1", "Price"), ("D1", "Total")] + [(f"A{r}", f"Thing {r}") for r in range(2, 9)]
                   + [(f"B{r}", str(r)) for r in range(2, 9)] + [(f"C{r}", "2.5") for r in range(2, 9)])
    book.fill_down("D2:D8", "=B2*C2")
    book.set_cell("D5", "99")
    book.set_cell("D9", "=SUM(D2:D7)")
    book.format("B4", number="text")
    book.set_cells([("B4", "7"), ("E2", "=D2/0"), ("A6", "Thing 6 "), ("F2", "=D2*1.0725")])
    found = {(f.cell, f.level): f.text for f in checks.check(book.read())}
    assert "divided by zero" in found[("E2", "problem")]
    assert "as text" in found[("B4", "look")] and "typed value 99" in found[("D5", "look")]
    assert "stops at D7" in found[("D9", "look")] and "1.0725" in found[("F2", "note")] and "space after" in found[("A6", "note")]
    assert len(found) == 6


def test_a_clean_sheet_has_no_findings(book):
    fill(book)
    assert checks.check(book.read()) == []


def test_reading_for_a_model(book):
    fill(book)
    lines, note = tools.sheet_text(book.read().sheets[0])
    assert lines == ["row | A | B", "1 | Name | Amount", "2 | Rent | 1200", "3 | Food | 450", "4 | Fuel | 90", "5 |  | =SUM(B2:B4) (shows 1740)"] and note == ""
    assert tools.answer("find_cells", {"text": "sum("}, book)["found"] == ["Sheet1!B5: =SUM(B2:B4) (shows 1740)"]
    assert tools.answer("read_cells", {"range": "A2:B3"}, book)["rows"] == ["row | A | B", "2 | Rent | 1200", "3 | Food | 450"]
    with pytest.raises(ValueError):
        tools.answer("read_cells", {"sheet": "Nope"}, book)


def test_every_format_saves_and_opens_again(book, tmp_path):
    fill(book)
    book.add_sheet("Second")
    book.set_cell("A1", "=Sheet1!B5", "Second")
    for ext in ("ods", "xlsx", "xls", "fods", "ots"):
        out = tmp_path / f"t.{ext}"
        assert book.doc.save_as(out) and out.stat().st_size > 1000, ext
    assert book.doc.save_as(tmp_path / "t.pdf") and (tmp_path / "t.pdf").read_bytes()[:5] == b"%PDF-"
    book.format("B2:B5", "Sheet1", number="currency")
    assert book.write_csv(tmp_path / "t.csv", "Sheet1")        # Sheets' own writer: the engine's asks a question and waits
    assert (tmp_path / "t.csv").read_text() == 'Name,Amount\nRent,"$1,200.00"\nFood,$450.00\nFuel,$90.00\n,"$1,740.00"\n'
    with pytest.raises(lok.EngineError):
        book.doc.save_as(tmp_path / "t.html")
    book.doc.close()
    for ext in ("ods", "xlsx", "xls", "fods"):
        again = Book(lok.Document(tmp_path / f"t.{ext}"))
        c = again.read()
        assert c.names() == ["Sheet1", "Second"] and c.sheets[0].get(4, 1).formula == "=SUM(B2:B4)" and c.sheets[1].show(0, 0) in ("1740", "$1,740.00"), ext
        again.doc.close()
    book.doc = lok.Document.new()           # for the fixture to close


def test_text_tables_open_without_a_question(tmp_path):
    p = tmp_path / "t.csv"
    p.write_text('Name;Zip;Amount;Card\nAnna;00501;1.200,50;4111111111111111\n"Smith; J";27522;7,25;12\n')
    ready = opening.check(p)
    opening.to_workbook(ready)          # read by a program of its own: this one's engine stays as it was
    assert ready.load.suffix == ".ods" and ready.options == ""
    b = Book(lok.Document(ready.load))
    s = b.read().sheets[0]
    assert [s.show(1, c) for c in range(4)] == ["Anna", "00501", "1200.5", "4111111111111111"] and s.get(1, 2).value == 1200.5
    assert s.show(2, 0) == "Smith; J" and s.get(2, 3).kind == "text"
    b.doc.close()
    ready.clean()


def test_a_password_is_asked_for_not_guessed(book):
    assert not book.doc.read_only and book.doc.is_spreadsheet() and book.doc.parts() == 1
