# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Ready-made sheets. Each is a list of the same edits a model may propose (plan.py), carried
out on a blank workbook by the same code, so a template is nothing a person couldn't have typed.
All of them are original to Sheets: no file, layout or wording is taken from another program.
The numbers are examples to type over."""

from __future__ import annotations


def _cells(*pairs) -> dict:
    return {"do": "set_cells", "cells": [[a, str(t)] for a, t in pairs]}


def _row(row: int, start: str, *values) -> list[list[str]]:
    first = ord(start) - 65
    return [[f"{chr(65 + first + i)}{row}", str(v)] for i, v in enumerate(values) if v != ""]


def _budget() -> list[dict]:
    expenses = [("Rent or mortgage", 1200, 1200), ("Electricity, water, heat", 180, 195), ("Groceries", 450, 480), ("Car and transport", 160, 140),
                ("Phone and internet", 110, 110), ("Insurance", 140, 140), ("Medical", 60, 35), ("Fun", 100, 120), ("Savings", 300, 300), ("Everything else", 50, 65)]
    pairs = [["A1", "Monthly budget"], ["A3", "Income"], ["A4", "Pay"], ["B4", "3200"], ["A5", "Other income"], ["B5", "0"], ["A6", "Total income"], ["B6", "=SUM(B4:B5)"]]
    pairs += _row(8, "A", "Expense", "Planned", "Actual", "Difference")
    for i, (name, planned, actual) in enumerate(expenses):
        pairs += _row(9 + i, "A", name, planned, actual)
    last = 8 + len(expenses)
    pairs += [[f"A{last + 1}", "Total"], [f"B{last + 1}", f"=SUM(B9:B{last})"], [f"C{last + 1}", f"=SUM(C9:C{last})"],
              [f"A{last + 3}", "Left over this month"], [f"B{last + 3}", f"=B6-C{last + 1}"]]
    return [
        {"do": "set_cells", "cells": pairs},
        {"do": "fill_formula", "range": f"D9:D{last + 1}", "formula": "=B9-C9"},
        {"do": "format", "range": "B4:B6", "number": "currency"},
        {"do": "format", "range": f"B9:D{last + 1}", "number": "currency"},
        {"do": "format", "range": f"B{last + 3}", "number": "currency", "bold": True},
        {"do": "format", "range": "A1", "bold": True},
        {"do": "format", "range": "A3", "bold": True},
        {"do": "format", "range": "A8:D8", "bold": True, "fill": "light grey"},
        {"do": "format", "range": f"A{last + 1}:D{last + 1}", "bold": True},
        {"do": "format", "range": "A6:B6", "bold": True},
        {"do": "column_width", "columns": "A", "width": 26},
        {"do": "column_width", "columns": "B:D", "width": 13},
    ]


def _invoice() -> list[dict]:
    pairs = [["A1", "INVOICE"], ["A3", "From"], ["B3", "Your name or business"], ["A4", "To"], ["B4", "Customer's name"],
             ["D3", "Invoice number"], ["E3", "1001"], ["D4", "Date"], ["E4", "=TODAY()"], ["D5", "Due"], ["E5", "=E4+30"]]
    pairs += _row(7, "A", "Description", "Quantity", "Unit price", "Amount")
    pairs += _row(8, "A", "Work done", 1, 100)
    pairs += [["C17", "Subtotal"], ["D17", "=SUM(D8:D15)"], ["C18", "Tax rate"], ["D18", "0%"], ["C19", "Tax"], ["D19", "=D17*D18"], ["C20", "Total due"], ["D20", "=D17+D19"]]
    return [
        {"do": "set_cells", "cells": pairs},
        {"do": "fill_formula", "range": "D8:D15", "formula": '=IF(B8="","",B8*C8)'},
        {"do": "format", "range": "C8:D15", "number": "currency"},
        {"do": "format", "range": "D17", "number": "currency"},
        {"do": "format", "range": "D19:D20", "number": "currency"},
        {"do": "format", "range": "D18", "number": "percent"},
        {"do": "format", "range": "E4:E5", "number": "date"},
        {"do": "format", "range": "A1", "bold": True},
        {"do": "format", "range": "A7:D7", "bold": True, "fill": "light grey"},
        {"do": "format", "range": "C20:D20", "bold": True},
        {"do": "column_width", "columns": "A", "width": 34},
        {"do": "column_width", "columns": "B:E", "width": 15},
    ]


def _inventory() -> list[dict]:
    pairs = _row(1, "A", "Item", "Room", "Bought", "Price", "Serial number", "Notes")
    pairs += _row(2, "A", "Television", "Living room", "3/14/2025", 480, "", "Receipt in the desk")
    pairs += _row(3, "A", "Laptop", "Office", "9/2/2026", 1150)
    pairs += [["H1", "Total value"], ["I1", "=SUM(D2:D500)"], ["H2", "Items"], ["I2", "=COUNTA(A2:A500)"]]
    return [
        {"do": "format", "range": "E2:E500", "number": "text"},
        {"do": "set_cells", "cells": pairs},
        {"do": "set_cells", "cells": [["E2", "0042-7781-A"]]},
        {"do": "format", "range": "D2:D500", "number": "currency"},
        {"do": "format", "range": "I1", "number": "currency", "bold": True},
        {"do": "format", "range": "C2:C500", "number": "date"},
        {"do": "format", "range": "A1:F1", "bold": True, "fill": "light grey"},
        {"do": "format", "range": "H1:H2", "bold": True},
        {"do": "freeze", "rows": 1, "columns": 0},
        {"do": "column_width", "columns": "A:B", "width": 20},
        {"do": "column_width", "columns": "C:E", "width": 14},
        {"do": "column_width", "columns": "F", "width": 30},
        {"do": "column_width", "columns": "H:I", "width": 13},
    ]


def _mileage() -> list[dict]:
    pairs = _row(1, "A", "Date", "From", "To", "Purpose", "Start", "End", "Miles")
    pairs += _row(2, "A", "1/4/2027", "Home", "Client's office", "Meeting", 41250, 41282)
    pairs += [["I1", "Total miles"], ["J1", "=SUM(G2:G500)"], ["I2", "Rate per mile"], ["J2", "0"], ["I3", "Amount"], ["J3", "=J1*J2"],
              ["I5", "Type your own rate per mile into J2."]]
    return [
        {"do": "set_cells", "cells": pairs},
        {"do": "fill_formula", "range": "G2:G500", "formula": '=IF(F2="","",F2-E2)'},
        {"do": "format", "range": "A2:A500", "number": "date"},
        {"do": "format", "range": "J2:J3", "number": "currency"},
        {"do": "format", "range": "A1:G1", "bold": True, "fill": "light grey"},
        {"do": "format", "range": "I1:I3", "bold": True},
        {"do": "freeze", "rows": 1, "columns": 0},
        {"do": "column_width", "columns": "B:D", "width": 20},
        {"do": "column_width", "columns": "I", "width": 14},
    ]


def _loan() -> list[dict]:
    return [
        _cells(("A1", "Loan calculator"), ("A3", "Amount borrowed"), ("B3", 20000), ("A4", "Interest rate a year"), ("B4", "6%"), ("A5", "Years to pay it back"), ("B5", 5),
               ("A7", "Payment each month"), ("B7", "=-PMT(B4/12,B5*12,B3)"), ("A8", "Paid in total"), ("B8", "=B7*B5*12"), ("A9", "Of that, interest"), ("B9", "=B8-B3"),
               ("A11", "Change the three numbers at the top. The rest follows.")),
        {"do": "format", "range": "B3", "number": "currency"},
        {"do": "format", "range": "B7:B9", "number": "currency"},
        {"do": "format", "range": "B4", "number": "percent"},
        {"do": "format", "range": "A1", "bold": True},
        {"do": "format", "range": "A7:B7", "bold": True},
        {"do": "column_width", "columns": "A", "width": 26},
        {"do": "column_width", "columns": "B", "width": 15},
    ]


def _todo() -> list[dict]:
    pairs = _row(1, "A", "Task", "Due", "Done", "Notes")
    pairs += _row(2, "A", "Renew the car registration", "1/31/2027", "", "Needs the inspection first")
    pairs += _row(3, "A", "Call the dentist", "1/12/2027", "yes")
    pairs += [["F1", "Still to do"], ["G1", '=COUNTA(A2:A500)-COUNTIF(C2:C500,"yes")'], ["F2", "Write yes in the Done column when a task is finished."]]
    return [
        {"do": "set_cells", "cells": pairs},
        {"do": "format", "range": "B2:B500", "number": "date"},
        {"do": "format", "range": "A1:D1", "bold": True, "fill": "light grey"},
        {"do": "format", "range": "F1:G1", "bold": True},
        {"do": "freeze", "rows": 1, "columns": 0},
        {"do": "column_width", "columns": "A", "width": 34},
        {"do": "column_width", "columns": "D", "width": 30},
        {"do": "column_width", "columns": "F", "width": 14},
    ]


TEMPLATES = [
    {"name": "Monthly budget", "about": "Income, planned and actual spending, and what is left over.", "sheet": "Budget", "edits": _budget},
    {"name": "Invoice", "about": "Lines with quantity and price, subtotal, tax and total.", "sheet": "Invoice", "edits": _invoice},
    {"name": "Home inventory", "about": "What you own, where it is and what it cost, for insurance.", "sheet": "Inventory", "edits": _inventory},
    {"name": "Mileage log", "about": "Trips with odometer readings; miles and the amount add themselves up.", "sheet": "Mileage", "edits": _mileage},
    {"name": "Loan calculator", "about": "The monthly payment and the interest for any loan.", "sheet": "Loan", "edits": _loan},
    {"name": "To-do list", "about": "Tasks with due dates and a count of what is still open.", "sheet": "To do", "edits": _todo},
]


def names() -> list[str]:
    return [t["name"] for t in TEMPLATES]


def build(book, name: str) -> None:
    """Fill a blank workbook with a template."""
    from . import plan

    t = next(t for t in TEMPLATES if t["name"].lower() == name.lower())
    edits = plan.tidy(t["edits"]())
    wrong = plan.validate(edits, book.sheet_names(), book.sheet_names()[0])
    if wrong:
        raise RuntimeError("; ".join(wrong))
    plan.apply(book, edits)
    book.rename_sheet(book.sheet_names()[0], t["sheet"])
    book.select("A1")
    book.finish()
