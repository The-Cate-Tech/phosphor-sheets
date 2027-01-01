# Phosphor Sheets: Decisions

Numbered, with reasons. Changes to a decision get a new number that names the old one. The suite's rules are in the [design guide](https://github.com/The-Cate-Tech/phosphor-suite) and are not repeated here. "Measured" means it was seen in a test run for this version; the test is named in [TESTING.md](TESTING.md).

## What it is

**D1. The name is Phosphor Sheets** (Dennis, 2026-12-31). "Sheets" is the plain word people search for, as "Docs" is for Doc-Docs. Another company's registered mark is its own name followed by "Sheets", not the word alone; what would cause confusion is copying a look (a green sheet with a folded corner), which this icon does not. Package and command `phosphor-sheets`, app ID `io.github.the_cate_tech.PhosphorSheets`.

**D2. The icon is an abacus** (Dennis, 2026-12-31): black frame, white rods and bead rims, "Sheets" in green. A dark ruled sheet is Doc-Docs' object; an abacus is its own shape and reads at 24 px. See [docs/ICON.md](docs/ICON.md).

**D3. Same engine and stack as Doc-Docs and Show.** LibreOffice 26.2.7, the official build, unmodified, pinned by SHA-256, through LibreOfficeKit, with the Calc module in place of Writer and Impress. Python and PySide6. The code started from Phosphor Show 0.1.0 (packaging, Phosphor Link, update check) and took Doc-Docs 0.1.2's engine lessons (file checks before loading, the watch for a stuck load, allow-listed keys, input methods, one process per window, engine windows answered on a thread). Sheets is not a fork of LibreOffice and patches nothing in it.

**D4. The first release is "Everyday plus Phosphor Link"** (Dennis, 2026-12-31). A model built into Sheets (Load a model / Eject) and pivot tables come in 0.2. His order for what follows the basics: pivot tables, templates, drop-down lists and input rules, Excel macros. Templates and drop-down lists are already in 0.1 because they cost little; see D10 for why pivot tables are not.

## How it behaves

**D5. Formulas are typed and shown in the form most people learned:** commas between arguments, `Sheet2!A1` for another sheet (the engine's "Excel A1" setting). People arriving from other programs, and every model, write them that way. It changes typing and display only; files keep the standard form, and `tests/test_book.py` checks that formulas survive .ods, .xlsx and .xls.

**D6. One workbook per process, never two.** Measured: with two workbooks open in one engine, a formula typed into the second (`=IF(B8="","",B8*C8)`) came out as Err:508, and the totals that used it with it. Each window is its own program (Doc-Docs' D51), and a window closes its workbook before it loads another.

**D7. Text tables are read by Sheets' plan, in a program of its own.** The engine would ask how to read a .csv in a window of its own. Sheets works out the separator, the encoding, a comma used as the decimal sign, and which columns hold codes (a leading zero, 16 digits or more, a phone number), and says what it decided at the bottom of the window. The engine only reads such a file without its question in "batch" mode, and measured: that mode then stays on for the life of the process and none of the engine's windows opens any more, Format Cells included. So a second, short-lived Sheets converts the text to .ods and the window opens that.

**D8. .csv files are written by Sheets.** Measured: for a workbook with more than one sheet the engine's .csv export asks a question nobody sees and waits for ever. Sheets writes what the sheet shows, UTF-8, comma-separated, after saying what a .csv leaves out. .html export is not offered for the same reason.

**D9. The engine's windows are drawn by Sheets** (Format Cells, Sort, Validity, Standard Filter, the chart window, Page Style, Protect, names, special characters, text to columns), with the renderer from Doc-Docs. Additions here: windows taller than the screen scroll (the chart window shows its four steps at once); the filter list on a heading is drawn as one list, without its side menus (by colour, by condition: use Data, Filter by Conditions); a window closed from Sheets' side can't be brought back by the engine's late messages about it; and when a workbook closes, what the engine still had queued is thrown away, because its queue is one for the whole program.

**D10. Left out of 0.1 because the engine's window can't be worked from here.** Making a pivot table needs dragging fields between lists, which the renderer doesn't do. The window for a new colour-by-rule (conditional formatting) rule never arrives through LibreOfficeKit; only the list of existing rules does. Subtotals likewise. Each of these needs a window of Sheets' own. Until then the menu says so plainly, and existing pivot tables and rules in a file still show and work.

**D11. Number formats are set by number, never by the engine's toggling commands.** Measured: the engine's "percent" command switches percent off again when the cell already is one, so a template that formatted a typed `6%` showed 0.06. Sheets sets the engine's built-in format by its number, which is the same whatever was there.

**D12. What is typed is what goes in.** The engine's auto-correction is off: no capital put at the start, no curly quotes, no (c) turned into a sign, no web address turned into a link, no completing a word from the column above. A spreadsheet that rewrites what you typed is a trap.

**D13. Keys.** Only typing, moving and deleting keys reach the engine (Doc-Docs' D50: some engine shortcuts end the program). Backspace empties the cell; in the engine it opens a window of choices. Alt+Enter starts a new line in a cell. Tab belongs to the sheet.

**D14. The night sheet is a view.** The engine paints the true colours; Sheets flips light and dark, keeping each colour's hue, and lifts black to a dark grey. Soft paper tints, true white shows it as it is. The file is never changed. As in Doc-Docs, pictures on the night sheet have light and dark flipped too.

**D15. Rows and columns kept in place are drawn by Sheets.** The engine paints the sheet without them and leaves the keeping to its host. The setting itself is the engine's and is saved in the file.

**D16. The workbook is read through a flat file.** To give a model (or Check for Mistakes) the cells, Sheets has the engine write its own flat format to a private temporary file and reads that: what each cell shows, its formula, its kind. Nothing is computed outside the engine.

**D17. New workbooks use Carlito 11 pt,** the stand-in for the font most spreadsheets from other programs use, so column widths carry over. Claude's choice; for Dennis to confirm.

**D18. Macros are never run in 0.1.** A file that has them opens with a notice saying so, and Save becomes Save As with a new name, because saving leaves the macros out. Dennis wants Excel macros supported later; that needs its own decision about when a macro may run.

**D19. Links are not opened.** A click on a link in a cell shows its address at the bottom of the window. The one place Sheets opens the web browser is Help, Report a Problem.

## A model and the sheet

**D20. A model proposes edits in a small vocabulary** (`plan.py`): cells, a formula copied down, clearing, formats, rows, columns, sorting, keeping rows in place, column widths, sheets, notes. It never reaches the engine and has no tool to save, open, print or delete a file. Formulas that reach the web or another file are refused before the person sees them.

**D21. The model is never the calculator.** A formula goes into the cell as a formula and the engine works it out. The guide tells the model so, the approval window tells the person so, and the answer to the model lists what the new formulas show.

**D22. Numbers from nowhere are marked.** A number in a proposed value or formula that is neither in the workbook nor in the request is named in amber in the approval window. This is the commonest serious mistake a model makes in a spreadsheet: an invented rate or price.

**D23. Warnings** (the suite's rule of 2026-12-30, after Share). Before Phosphor Link is switched on, a window says what a model will see and can do and what goes wrong; Not Now is the default, and Enter, Escape and closing mean no. `phosphor-sheets link on` only works in a real terminal and asks for the word yes. Every proposal opens the approval window with the warning at its top; Don't Change Anything is the default; edits that delete something start unticked and say in red what would be lost. After applying, a line above the sheet says what the formulas show, says in red if one doesn't work, and offers Undo All of It. There is no auto-apply.

**D24. Tools are flat** (Show's D24): every argument is a plain value or a list of plain values, because Local AI offers no others. `tests/test_plain.py` holds that line.

**D25. Check for Mistakes is fixed rules, not a model.** It can't be talked into anything, gives the same answer twice, and works without the link.

## Packaging

**D26. One RPM that carries its own Python, Qt and engine,** as Show's D20: RHEL 10 has no LibreOffice, and `Requires` must stay inside BaseOS and AppStream. RPM first (the suite's order of 2026-12-30); other packages after the RPM suite is tested.

**D27. Check for Updates asks the system's package service** and opens the software app; it installs nothing. The reasons and the evidence are in [SOFTWARE-MANAGERS.md](https://github.com/The-Cate-Tech/phosphor-packages/blob/main/SOFTWARE-MANAGERS.md).

**D28. Templates are descriptions, not files** (changed in 0.1.1). In 0.1.0 a template was a list of edits. Edits can't make a drop-down list, a color rule or a page setup, so now each template is a few lines of Python saying what goes where, and `templates/make.py` writes that as one flat OpenDocument file the engine opens. There is still no workbook file in the repository. The only binary files are the pictures in the template window, made by `tools/make-template-pictures.py` from the real grid.

## Templates (0.1.1)

**D29. Templates have a menu of their own, next to File,** and a button (Dennis, 2026-12-31: easy to find, most wanted at the top). The order of the first twelve is a judgement, led by the ones he named: budgets, family budget, expense reports, business books. There are no usage numbers behind it, and Sheets collects none.

**D30. A template is calculated a second time when it opens.** Measured: while a file loads, the engine works some formulas out before the cells they use are there and keeps the result, so "Total income" showed $0.00. `tests/test_book.py` opens every template, with and without examples, and compares every cell with a full recalculation.

**D31. No tax rate, mileage rate or wage is filled in.** They change by year and place, and a wrong one in a tidy sheet looks official. Those cells start at zero and say whose figure belongs there. A test holds that line.

**D32. Lists help, they don't forbid.** A drop-down list in a template accepts other words too. Example dates are counted from today, so a new bill tracker never opens with everything late.

**D33. Shaded means calculated.** Formula cells have a light shade in every template, and each sheet says so under its title. Color rules use four meanings only: late or too much, soon, good, done.

**D34. A person's own templates** are ordinary .ods files in `~/.local/share/phosphor-sheets/templates`, readable by the user only. Opening one makes a new, unsaved workbook from a copy.

**D35. The arrow on a cell with a drop-down list is drawn by Sheets.** The engine only says which cell has one. 0.1.0 listened for the wrong message number, so the arrow never came; the list itself was there. Found while building the templates.
