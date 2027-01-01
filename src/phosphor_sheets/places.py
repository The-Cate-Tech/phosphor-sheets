# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Where things are, for people coming from another spreadsheet program.

"Find a Command" (Ctrl+/) searches these words along with every menu entry, and a model can point
at a place by name. name: (the window's action, what to say, other words people use for it)
"""

from __future__ import annotations

import re

PLACES: dict[str, tuple[str, str, str]] = {
    "new_from_template": ("a_template", "Ready-made sheets with the math filled in: budgets, expense reports, business books, grades, trips and many more.", "templates gallery new from template starter ready made examples"),
    "my_templates": ("a_own_template", "Keep this workbook as a starting point for new ones.", "custom template save as template own"),
    "functions": ("a_functions", "Every common function in plain words, with an example to put in the cell.", "insert function fx formula builder wizard help"),
    "autosum": ("a_sum", "Add up the numbers above or beside the cursor.", "sigma total sum quick"),
    "sort": ("a_sort_dialog", "Sort by one or more columns.", "order arrange a to z custom sort"),
    "filter": ("a_filter", "Arrows on the headings, to show only the rows you pick.", "autofilter funnel hide rows slicer"),
    "freeze": ("a_freeze_top", "Keep the heading row in view while scrolling.", "freeze panes lock rows split header stays"),
    "chart": ("a_chart", "Turn the selected cells into columns, lines or a pie.", "graph diagram plot visualization insert chart"),
    "pivot": ("a_pivot", "Pivot tables: existing ones show and recalculate; making new ones comes with version 0.2.", "pivot table summarize group by crosstab data pilot"),
    "conditional": ("a_conditional", "The rules that colour cells by what they hold. This version shows and removes them; making new ones comes with version 0.2.", "conditional formatting highlight rules colour scale data bars heat map"),
    "validation": ("a_validation", "Allow only certain values in a cell, or offer a drop-down list.", "data validation dropdown list restrict input rules"),
    "format_cells": ("a_format_cells", "Number format, font, borders, alignment and protection, all in one window.", "format cells number custom format borders alignment"),
    "number_format": ("a_currency", "Show numbers as money, percent, dates or plain.", "currency accounting percent decimals date format"),
    "merge": ("a_merge", "Make several cells into one, with the text centred.", "merge and center combine cells span"),
    "wrap": ("a_wrap", "Let long text use several lines inside its cell.", "wrap text multi line overflow"),
    "column_width": ("a_fit_columns", "Make columns as wide as what they hold. Double-clicking the line between two column letters does the same.", "autofit resize column width best fit"),
    "find": ("a_find", "Find text, or replace it everywhere.", "search replace ctrl f"),
    "check": ("a_check", "Look for the slips that make a sheet quietly wrong.", "error checking audit trace formula auditing mistakes review"),
    "show_formulas": ("a_show_formulas", "Sheets the formulas in the cells in place of their results.", "show formulas formula view ctrl grave"),
    "sheets": ("a_sheet_add", "Add a sheet. Right-click a tab to rename, copy, colour or delete it.", "tabs worksheet new sheet rename"),
    "insert_rows": ("a_row_above", "Add rows and columns. Right-clicking a row number or column letter offers the same.", "insert row column add line"),
    "comment": ("a_comment", "Attach a note to a cell.", "note annotation comment remark"),
    "named_ranges": ("a_names", "Give a range a name to use in formulas.", "name manager define name named range"),
    "text_to_columns": ("a_split", "Split one column into several at commas, spaces or another character.", "text to columns split delimiter separate"),
    "duplicates": ("a_duplicates", "Find rows that appear more than once.", "remove duplicates unique dedupe"),
    "protect": ("a_protect", "Stop cells from being changed by accident.", "protect sheet lock cells password"),
    "print": ("a_print", "Print with a preview, or fit a sheet on one page.", "print preview page setup scale to fit"),
    "page": ("a_page", "Paper size, margins, headers and footers, and what repeats on every printed page.", "page setup margins orientation landscape header footer print titles"),
    "export_pdf": ("a_pdf", "Save a PDF copy.", "pdf export save as pdf"),
    "view": ("a_night", "How the sheet is shown: Night sheet, Soft paper or True white. The file is the same in all three.", "dark mode theme light appearance night"),
    "link": ("a_link", "Let Phosphor Local AI read this workbook and suggest changes that you approve one by one.", "ai assistant copilot gemini model llm local ai"),
    "journal": ("a_journal", "Everything a model suggested, and what you did with it.", "ai history log audit"),
    "shortcuts": ("a_keys", "Every keyboard shortcut.", "keyboard shortcuts hotkeys keys"),
    "settings": ("a_settings", "Your name, where files are saved, safety copies.", "preferences options settings"),
}


def score(words: str, text: str, more: str = "") -> int:
    """How well some typed words fit a command: 0 for not at all."""
    asked = [w for w in re.split(r"\W+", words.lower()) if w]
    text, more = text.lower(), more.lower()
    if not asked:
        return 0
    total = 0
    for w in asked:
        if w in text.split():
            total += 5
        elif w in text:
            total += 3
        elif w in more:
            total += 1
        else:
            return 0
    return total
