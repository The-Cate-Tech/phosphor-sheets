# Phosphor Sheets: Architecture

## Parts

| File | What it does |
|---|---|
| `native/lokshim.c` | The only C: loads LibreOfficeKit, passes calls on, collects its events |
| `engine/lok.py` | `Document`: open, paint, click, type, save. The engine's settings (offline, no macros, no auto-correction) |
| `book.py` | `Book`: the jobs a spreadsheet does, each ending in an engine command. Reads the workbook back |
| `flatods.py`, `cells.py` | Reads the engine's flat file into sheets and cells; cell addresses |
| `plan.py` | The edits a model may propose: check, describe, what is there now, what would be lost, apply, what came of it |
| `checks.py` | Check for Mistakes: fixed rules |
| `templates/` | The ready-made workbooks: `money.py`, `business.py`, `planning.py`, `school.py`, `groups.py`, `making.py` describe them, `make.py` writes one as a flat workbook, `__init__.py` lists, finds and opens them and keeps a person's own |
| `functions.py` | The function list in plain words |
| `opening.py`, `stuck.py` | A look at a file before the engine gets it; the plan for text tables; a way out of a stuck load |
| `tools.py`, `bus.py`, `guide.md`, `journal.py` | Phosphor Link: the tools, the socket, the guide, the record |
| `instances.py`, `recovery.py`, `settings.py`, `updates.py`, `printing.py`, `pasting.py` | One window per workbook, safety copies, settings, the update check, printing, cleaning what is pasted |
| `places.py` | Where things are, in the words of other programs |
| `ui/canvas.py` | The grid: tiles from the engine, headers, cursor, selection, kept rows and columns, keys and mouse |
| `ui/main_window.py`, `ui/helper.py`, `ui/dialogs.py`, `ui/windows.py`, `ui/find.py` | The window; the windows around a model; the engine's windows drawn in Phosphor; print, PDF, settings; find |

## How an edit from a model travels

1. Phosphor Local AI calls a `propose` tool through `phosphor-sheets call`, which talks to the open window over a private socket.
2. `plan.validate` answers with what is wrong, in words, before the person sees anything. Nothing is guessed or repaired.
3. `helper.Proposal` shows every edit: what the cells hold now, what they would hold, what would be lost, and numbers that came from nowhere.
4. What the person ticked goes through `plan.apply` and `book.py` into the engine. The engine calculates.
5. `plan.results` reads the changed cells back. The person sees it above the sheet with Undo All of It; the model gets it in its answer. `journal.py` records what was applied and what was turned down.

## Where things live

| What | Where |
|---|---|
| Settings | `~/.config/phosphor-sheets/` |
| Safety copies, UTF-8 copies of opened text tables | `~/.local/state/phosphor-sheets/` |
| Journal of applied and refused suggestions | `~/.local/share/phosphor-sheets/journal.jsonl` |
| Phosphor Link's socket (only while it is on); each window's note of its file | `$XDG_RUNTIME_DIR` |
| Program, Python, Qt, engine (RPM) | `/usr/lib64/phosphor-sheets/` |
| For Phosphor Local AI (RPM) | `/usr/share/phosphor/tools/phosphor-sheets.json`, `/usr/share/phosphor/guides/phosphor-sheets.md` |

## Phosphor Link

The contract is the suite's: [CONNECTOR.md](https://github.com/The-Cate-Tech/phosphor-doctor/blob/main/docs/CONNECTOR.md). Off until the person switches it on, in Sheets (after the warning) or with `phosphor-sheets link on` in a real terminal.

| Tool | Does |
|---|---|
| `status`, `read_cells`, `find_cells`, `check_sheet` | Look only |
| `go_to`, `show_me` | Bring a cell on screen, or open a window to show where something is |
| `propose_cells`, `propose_table`, `propose_formula`, `propose_format`, `propose_rows`, `propose_columns`, `propose_sort`, `propose_sheet`, and `propose` for several at once | Show what would change and wait for the person |

No tool saves, opens, prints or deletes a file.
