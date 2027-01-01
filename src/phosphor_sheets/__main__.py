# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
from __future__ import annotations

import json
import sys

HELP = """Usage: phosphor-sheets [FILE...]

Each file opens in a window of its own. A file that is already open is brought forward.

  FILE             a spreadsheet (.ods .xlsx .xls ...) or a table of text (.csv .tsv .txt)
  --template NAME  start from a template; --templates lists them
                   add --no-examples to leave the example entries out
  --my-template NAME  start from a template you saved yourself
  --check FILE     list likely mistakes in a file, without opening a window
  link on|off      let Phosphor Local AI use the open workbook, or stop it
  call TOOL ARGS   use one of Sheets' tools; ARGS is a JSON object
  --tool-schema    the tools, as OpenAI-style function definitions
  --tool-guide     instructions for a model, meant as its first input
  --version        print the version
  --selftest       make, change, save and reopen a workbook in every format, then quit
  --help           this text"""


def _link(words: list[str]) -> int:
    from . import settings

    values = settings.load()
    if words[:1] == ["on"]:
        # A model that runs commands must not be able to allow itself.
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            print("Type this in a terminal yourself: phosphor-sheets link on", file=sys.stderr)
            return 1
        print("Phosphor Link lets Phosphor Local AI on this computer read the workbook you have open in Sheets,\n"
              "every sheet of it, and suggest changes. Each change is shown to you first and only applied if you\n"
              "tick it. Models make mistakes and make numbers up: check what you rely on, above all money, tax,\n"
              "health and legal figures. More: Help, Using a Local AI, in Sheets, or CH7 MANUAL in Phosphor Local AI.")
        if input("Switch it on? Type yes to agree, anything else to leave it off: ").strip().lower() != "yes":
            print("Left off.")
            return 1
        values["link"] = True
        settings.save(values)
        print("Phosphor Link is on. If Sheets is open, start it again or allow it under Tools, Phosphor Link.")
    elif words[:1] == ["off"]:
        values["link"] = False
        settings.save(values)
        print("Phosphor Link is off. A window that is open keeps it until it closes or you switch it off under Tools.")
    else:
        print("Phosphor Link is " + ("on" if values["link"] else "off"))
    return 0


def _call(words: list[str]) -> int:
    from . import bus, settings, tools

    names = [t["function"]["name"] for t in tools.schema()]
    try:
        args = json.loads(words[1]) if len(words) > 1 else {}
    except ValueError:
        args = None
    if not words or words[0] not in names:
        reply = {"ok": False, "error": "The tools are: " + ", ".join(names)}
    elif not isinstance(args, dict):
        reply = {"ok": False, "error": "The arguments should be one JSON object."}
    else:
        reply = bus.call(words[0], args)
        if not reply["ok"] and not settings.load()["link"] and "isn't open" in reply["error"]:
            reply["error"] = tools.OFF
    print(json.dumps(reply, ensure_ascii=False))
    return 0 if reply["ok"] else 1


def _leave(code: int) -> int:
    import os

    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)      # the engine's own exit handlers crash inside another program


def _check(words: list[str]) -> int:
    from . import checks, opening
    from .book import Book
    from .engine import lok

    try:
        ready = opening.check(words[0])
    except opening.CannotOpen as e:
        print(e, file=sys.stderr)
        return 2
    try:
        opening.to_workbook(ready)
        found = checks.check(Book(lok.Document(ready.load)).read())
    except opening.CannotOpen as e:
        print(e, file=sys.stderr)
        return 2
    except lok.EngineError as e:
        print(e, file=sys.stderr)
        return _leave(2)
    finally:
        ready.clean()
    for f in found:
        print(f"{f.sheet}!{f.cell}  {f.level}: {f.cell} {f.text}")
    if not found:
        print("Nothing stands out.")
    return _leave(1 if any(f.level == "problem" for f in found) else 0)


def main() -> int:
    words = sys.argv[1:]
    if words[:1] == ["link"]:
        return _link(words[1:])
    if words[:1] == ["call"]:
        return _call(words[1:])
    if words[:1] == ["--check"] and len(words) == 2:
        return _check(words[1:])
    if "--version" in words:
        from . import __version__

        print(f"Phosphor Sheets {__version__}")
        return 0
    if "--help" in words or "-h" in words:
        print(HELP)
        return 0
    if "--templates" in words:
        from . import templates

        print("\n".join(templates.names()))
        return 0
    if "--selftest" in words:
        from .selftest import run

        return run()
    if words[:1] == ["--convert-text"] and len(words) == 4:     # started by opening.to_workbook
        from .engine import lok

        try:
            ok = lok.Document(words[1], options=words[3]).save_as(words[2], "ods")
        except lok.EngineError:
            ok = False
        return _leave(0 if ok else 1)
    if "--stuck" in words:          # started by stuck.py: the window that offers a way out
        from .stuck import run_window

        rest = words[words.index("--stuck") + 1:]
        return run_window(int(rest[0]), rest[1] if len(rest) > 1 else "The file") if rest and rest[0].isdigit() else 2
    for flag in ("--tool-schema", "--tool-guide"):
        if flag in words:
            from . import tools

            print({"--tool-schema": lambda: json.dumps(tools.schema(), ensure_ascii=False, indent=1), "--tool-guide": tools.instructions}[flag]())
            return 0
    template, examples = "", "--no-examples" not in words
    if "--template" in words:
        from . import templates

        at = words.index("--template")
        template = next((n for n in templates.names() if n.lower() == " ".join(words[at + 1:at + 2]).strip().lower()), "")
        if not template:
            print("The templates are: " + ", ".join(templates.names()), file=sys.stderr)
            return 2
        del words[at:at + 2]
    elif "--my-template" in words:
        from . import templates

        at = words.index("--my-template")
        template = next((p for p in templates.own() if p.stem == " ".join(words[at + 1:at + 2])), "")
        if not template:
            print("Your templates are: " + (", ".join(p.stem for p in templates.own()) or "none yet"), file=sys.stderr)
            return 2
        del words[at:at + 2]
    import os

    from . import instances

    paths = [os.path.abspath(a) for a in words if not a.startswith("-")]
    # A file another window already has open: show that window. Nothing else to start for it.
    waiting = [p for p in paths if not ((other := instances.holder(p)) and instances.bring_forward(other))]
    if paths and not waiting:
        return 0
    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QFontDatabase
    from PySide6.QtWidgets import QApplication

    from . import opening, settings
    from .engine import lok
    from .ui import dialogs, theme
    from .ui.main_window import APP_NAME, MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setDesktopFileName("io.github.the_cate_tech.PhosphorSheets")
    # The font list shows what the engine can use: Sheets' fonts, the engine's, the system's.
    for folder in (lok.FONT_DIR, lok.engine_fonts()):
        for font in sorted(folder.glob("*.[to]tf")):
            QFontDatabase.addApplicationFont(str(font))
    app.setStyleSheet(theme.stylesheet() + dialogs.style())
    chosen = settings.load()
    opening.sweep()
    lok.start(author=chosen["author"], spelling=chosen["spelling"])
    window = MainWindow()
    window.show()
    for extra in waiting[1:]:
        instances.new_window([extra])

    def begin() -> None:
        window.start_blank()
        if template:
            window.new_from_template(template, examples)
        elif waiting:
            window.open_path(waiting[0])
        else:
            window.offer_recovery()
    QTimer.singleShot(0, begin)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
