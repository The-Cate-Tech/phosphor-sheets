# Phosphor Sheets: Testing

Everything here was run by Claude on 2026-12-31 for 0.1.1, without a screen, in a cloud workspace (Ubuntu 24.04) with the exact CPython 3.12.16, Qt 6.12.1 and LibreOffice 26.2.7 that the package carries.

**Nobody has used Sheets on a real desktop yet.** The RPM of 0.1.0 was built on Dennis's Rocky 10 PC on 2026-12-31: its self-test passed 29 of 29 there, without a screen, and the store check then refused it because its summary was 36 characters (the limit is 35), so 0.1.0 was never released. The RPM of 0.1.1 has not been built: this workspace has no Rocky container and no rpmbuild. The folder the RPM carries was built and tested (below). The list at the end says what is open.

## Automatic

- 66 tests: `make test`, or `python -m pytest` with the engine in place. The workbook jobs run on the real engine. The window is driven with real key and mouse events, without a screen.
- `phosphor-sheets --selftest`, 24 checks: makes a workbook, changes it through the edits a model may propose, saves it in seven formats, reads four back, opens a text table, builds every template twice, with and without its examples. Part of the RPM build.

| Area | What the tests cover |
|---|---|
| Cells and formulas | Typing values and formulas with real keys; formulas across sheets in the `Sheet2!A1` form; errors; dates, percent, text; nothing typed is "corrected" |
| Number formats | Currency, percent, decimals, text; setting the same format twice leaves it on; codes keep leading zeros |
| Rows, columns, sheets | Insert, delete, hide, show, resize by dragging, fit; add, rename, duplicate, delete sheets and the refusals (same name, last sheet) |
| Sorting, filter | Sort with undo; the filter list on a heading: untick a value, rows hide |
| Kept rows and columns | Stay in view however far the rest is scrolled; a click in the kept corner lands on the right cell; all four parts paint |
| Clipboard | Copy and paste a block; tab-separated text for other programs; text from another program pasted without the engine's import window; cut |
| Engine windows | Format Cells, Sort, Validity, Standard Filter, Column Width, Manage Names arrive, are drawn, fit the screen and close; the chart window makes a chart, which can be selected and deleted |
| Files | .ods, .xlsx, .xls, .fods save and reopen with formulas intact; .ots, .pdf save; .csv written by Sheets with two sheets open; PDF of one sheet or all; cut-off, wrong-kind and damaged files refused in words; macros noticed; text tables with semicolons, decimal commas, quoted separators, Windows-1252 text |
| Check for Mistakes | Six planted slips found, each by the right rule; a clean sheet and every template give no findings |
| Templates | All 61, with and without examples: no error value, no remark from Check for Mistakes, headings kept in place, every cell equal to a full recalculation. The totals of 18 checked against figures worked out by hand, a loan with extra payments against a separate calculation. One refilled, saved as .ods and .xlsx and reopened with its lists, color rules and math. Search, menu, window, a person's own: save, open, delete |
| Drop-down lists | The arrow appears only where there is a list, opens it under the cell, a click picks; Alt+Down and Enter do the same |
| Functions | every listed function is one the engine knows; "total" finds SUM before SUBTOTAL |
| A model's edits | Validation in words (bad cells, unknown sheets, formulas that reach the web or another file, too many cells); descriptions; what would be lost; numbers from nowhere; apply, read back, report errors |
| Phosphor Link | Off by default; the warning's default is no and Enter and Escape mean no; socket and journal readable by the owner only; every tool; a proposal applied in part, undone as a whole, refused, refused by Enter; deletes start unticked; no proposal while a cell is being typed in; link off means no answer |
| Safety | Safety copy written and removed; nothing offered while the window is alive; the workbook closed before another is loaded |
| Network | Only `bus.py` has a socket and it is a Unix one; the browser is opened in one place; the engine's offline settings are written |

## The folder the RPM carries

`scripts/build-bundle.sh` was run from `vendor/` alone and produced the 839 MB folder that the spec installs as `/usr/lib64/phosphor-sheets`. Its own self-test passed 29 of 29, started through its launcher with its isolated Python, and passed again with the network cut off (`unshare -rn`). `scripts/check-libs.sh` found every `Requires` line of the spec still needed, no text relocations and no executable stacks; the system libraries it lists beyond the spec (GTK, GStreamer, Java, Qt Multimedia) belong to engine plug-ins Sheets never loads, as in Show.

## Found and fixed on the way

Each of these was seen in a run and is now held by a test. Details in [DECISIONS.md](DECISIONS.md).

| What was seen | Decision |
|---|---|
| Two workbooks in one process: a formula typed into the second came out as Err:508 | D6 |
| After a .csv was read in the engine's batch mode, none of its windows opened again | D7 |
| Saving .csv from a workbook with two sheets waited for ever | D8 |
| The percent command switched percent off on a cell that already was one | D11 |
| "two" typed on a second line of a cell became "Two" | D12 |
| Tab left the grid instead of moving to the next cell | D13 |
| Plain text pasted as text opened the engine's import window | D9 |
| The filter list's side menus popped up beside it, unasked | D9 |
| A closed engine window stayed on screen, and blocked the link | D9 |
| Totals above a template's table showed $0.00 until something changed | D30 |
| No arrow on cells with a drop-down list (in 0.1.0) | D35 |
| The engine's leftover messages about a closed workbook reached the next one | D9 |

## Not tested

- **Templates:** nobody has used one for real work. Six were looked at as PDF pages (each fits the width of one page); none on paper. Their color rules and lists were not opened in Excel, only saved as .xlsx and read back here. Whether the twelve at the top are what people want most is a judgement.
- **The RPM of 0.1.1:** building it, the store audit (`phosphor-packages audit`), installing on a clean Rocky 10, the listing in GNOME Software and KDE Discover, an upgrade. `scripts/release.sh` does the first three.
- **A real desktop:** GNOME or KDE, Wayland, a real mouse and keyboard, a HiDPI screen, two windows at once, opening a file from the file manager, drag and drop, input methods and the emoji picker, SELinux enforcing.
- **A real printer.** The print window is Show's, with new choices; only the PDFs behind it were checked.
- **Phosphor Local AI itself:** the tools were called through `phosphor-sheets call`'s own code path, not from Local AI's window, and not checked against its `phosphor/apps.py`. **No model has used them.** How well a small model follows the guide is unknown.
- **Large and old files:** nothing over a few hundred rows was opened; no real .xls from the 1990s, no Lotus or Quattro file, no .numbers file.
- **Check for Updates:** the code is Show's, unchanged; not run here.
- **The three sweeps** from Doc-Docs' bug pass (every menu entry in every kind of place, every key combination, random mouse) were not run. Engine key shortcuts are blocked by an allow-list and five known bad ones are tested; the full sweep is on the roadmap.
- **Speed** on a long sheet, and memory with many tiles at high zoom.
- **Colour and wording:** the menus mix "Colour" and "Center"; see OPEN-QUESTIONS.md.

## By hand, on Petra

1. Install from the repository; find it in Software by searching "phosphor"; the abacus icon shows.
2. Type a small table with the keyboard only: Tab, Enter, arrows, F2, Escape, Backspace, Alt+Enter.
3. A formula by typing, by the Σ button, and from the fx panel ("loan payment").
4. Select with the mouse; drag a column's edge; double-click it; drag the small square at the corner of the selection to fill down.
5. View: Night, Soft, White; zoom with Ctrl and the wheel; keep the top row in place and scroll.
6. Format Cells, Sort, Filter (untick a value), a drop-down list, a chart from a selection. Move and delete the chart.
7. Open a real .xlsx and a real .csv of yours. Does the line at the bottom say something sensible about the .csv?
8. Save as .ods and .xlsx, close, open again. Save a two-sheet workbook as .csv.
9. Print one sheet to a real printer; "each sheet shrunk onto one page".
10. The Templates menu: open the first twelve. Use one for something real. In Bill tracker, click a cell under Paid, then its arrow; pick with the mouse, then with Alt+Down and Enter. Print the expense report. Save one of your own and delete it again.
11. Tools, Check for Mistakes on a workbook of yours.
12. Kill the program with unsaved work (`pkill -9 -f phosphor_sheets`), start it again: is the work offered back?
13. Tools, Phosphor Link: read the warning; press Enter (it must stay off); switch it on; link it in Phosphor Local AI; ask a model for a total. Read the approval window. Apply, then Undo All of It.
14. Open a workbook with macros (.xlsm): the notice, and Save asking for a new name.
