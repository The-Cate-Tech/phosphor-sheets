# Phosphor Sheets

A spreadsheet for your own computer. Opens and saves .xlsx, .xls, .ods and .csv. No account, no cloud, no telemetry.

![Phosphor Sheets](docs/img/main.png)

> **Sheets is new and has not been run on a real desktop yet.** It was built and tested without a screen, with the exact Python, Qt and engine the package carries. Keep a copy of workbooks that matter. [TESTING.md](TESTING.md) says exactly what was tried and what wasn't.

## Install

On Rocky, RHEL or AlmaLinux 10, once Sheets is in the Phosphor repository:

```bash
sudo dnf install https://the-cate-tech.github.io/phosphor-packages/phosphor-repo.rpm
sudo dnf install phosphor-sheets
```

It's about 250 MB, because it brings its own LibreOffice engine: Rocky 10 has none. After that it's in GNOME Software and KDE Discover, and updates come like any other.

## What it does

- **Calculate:** formulas written the way most people learned them (`=SUM(B2:B20)`, `Sheet2!A1`), and about a hundred functions explained in plain words. Click `fx` and type "loan payment".
- **Look right:** number formats, fonts, colours, borders, merged cells, wrapped text, a format painter.
- **Organise:** sort, filter by ticking values, drop-down lists and input rules, rows and columns kept in place, sheets, comments, named ranges, find and replace.
- **Show:** charts from the selected cells. Print with a preview, one sheet or all, or each sheet shrunk onto one page. PDF.
- **Start quickly:** a Templates menu with 61 ready-made workbooks, the math already in them: budgets, expense reports, business books, invoices, time sheets, grades, trips and more. Save your own as templates too.
- **Catch slips:** Tools, Check for Mistakes finds error values, numbers stored as text, a formula column with one cell typed over, a sum that stops a row short. Fixed rules, no AI.
- **Keep codes whole:** opening a .csv keeps ZIP codes, phone and card numbers exactly as written, and says which columns it treated that way.
- **Easy on the eyes:** a dark sheet by default, soft paper or true white one click away. None of them changes the file.

## Templates

![The template window](docs/img/templates.png)

Click **Templates**, pick one, type over the examples, or start without them. Shaded cells work themselves out. Tax, mileage and wage figures are left for you to fill in, because they differ by place and year.

## Coming from another program?

Press **Ctrl+/** and type the word you know: "freeze panes", "autofit", "data validation", "format painter". Your .xlsx files open directly. From Google Sheets, use its File, Download first.

## A model on your own computer, if you like

With Tools, Phosphor Link switched on, [Phosphor Local AI](https://github.com/The-Cate-Tech/phosphor) 0.20.0 and later can read the open workbook, check it for mistakes, explain formulas and suggest changes. **It can't change anything by itself:**

![Suggestions wait for your yes](docs/img/approve.png)

- A warning comes first, before the link is switched on, and "no" is its default answer.
- Every suggestion is shown with what the cell holds now and what it would hold. Enter and Escape apply nothing. Changes that delete something start unticked.
- Sheets does the arithmetic. A model's formula goes into the cell as a formula, so you can read how a number is reached.
- Numbers that are neither in your workbook nor in what you asked for are marked: a model that needs a tax rate will make one up.
- After applying, a line above the sheet says what the new formulas show, flags any that don't work, and offers Undo All of It.
- A model can't save, open, print or delete a file, and formulas that reach the web or another file are refused.

Models make mistakes and state them with confidence. Check what you rely on, above all money, tax, health and legal figures.

## Not yet

- **Macros are never run.** A file that has them opens with a notice; saving from Sheets leaves them out.
- **New pivot tables and new colour-by-rule (conditional formatting) rules** can't be made yet. Existing ones in a file show and work.
- A model built into Sheets itself (Load a model / Eject). For now a model works through Phosphor Local AI.
- Number, date and currency formats are US English.
- Charts are made with the engine's own chart window and can be moved, sized and deleted, but not edited afterwards.
- A workbook's password can be opened but not set.

More in [ROADMAP.md](ROADMAP.md).

## AI assistance

The code, documents, templates and icon were written with Claude (Anthropic), to Dennis Godowsky's design and decisions: 0.1.0 with Claude Fable 5.2, 0.1.1 with Claude Opus 5.6. The tests in [TESTING.md](TESTING.md) were run by Claude without a screen; nobody has yet used this version on a real desktop. Sheets contains no AI model.

The policy for the whole suite: [AI-POLICY.md](AI-POLICY.md).

## More

[Guide, as questions](src/phosphor_sheets/guide.md) · [DECISIONS.md](DECISIONS.md) · [ARCHITECTURE.md](ARCHITECTURE.md) · [PRIVACY.md](PRIVACY.md) · [LICENSING.md](LICENSING.md) · [THIRD-PARTY.md](THIRD-PARTY.md) · [TESTING.md](TESTING.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [CHANGELOG.md](CHANGELOG.md) · [TRADEMARKS.md](TRADEMARKS.md) · [OPEN-QUESTIONS.md](OPEN-QUESTIONS.md)

GPL-3.0-or-later. Copyright (C) 2026 Dennis Walter Godowsky. Part of the [Phosphor suite](https://github.com/The-Cate-Tech/phosphor-suite).

The engine is LibreOffice, unmodified. Sheets isn't made by or connected with The Document Foundation, Microsoft or Google.
