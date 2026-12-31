> Kept as written when the app was started (2026-12-31). Later changes go in DECISIONS.md, not here.

# Phosphor Sheets — Handoff

The spreadsheet for the suite, asked for by Dennis on 2026-12-30 and started the next day:

> "Let's build a spreadsheet app that follows the same goals as doc docs, and pack it full of all of the features that anyone could ask for with the ability for phosphor local ai to give it commands or to plug a gguf in it for certain edits, with all the warnings before using AI to make decisions in the software."

His answers before the build: the name is Phosphor Sheets; the icon is an abacus; the first release is "Everyday plus the Local AI link", with a built-in model and pivot tables in 0.2; after the basics come, in this order, pivot tables, ready-made templates, drop-down lists and input rules, Excel macros.

- Repo The-Cate-Tech/phosphor-sheets. App ID io.github.the_cate_tech.PhosphorSheets. Command `phosphor-sheets`.
- Stack: Python + PySide6 over LibreOffice's Calc engine through LibreOfficeKit, as Doc-Docs and Show (the earlier brief is `docs/handoff/SPREADSHEET.md` in phosphor-doc-doc).
- The rule that matters most: a model is never the calculator. Every number comes from the engine, and every change a model suggests is shown first.
