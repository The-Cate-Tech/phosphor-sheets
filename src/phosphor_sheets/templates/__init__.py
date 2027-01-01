# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Ready-made workbooks, and the ones a person saves for themselves.

Each template is a short description in Python (money.py, business.py...), written out as one flat
workbook by make.py and opened by the engine like any file. All of them are original to Sheets: no
file, layout or wording is taken from another program.
"""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

from .. import settings
from . import business, groups, making, money, planning, school  # noqa: F401  (each puts its templates on the list)
from .library import GROUPS, TEMPLATES, Template
from .make import workbook

PICTURES = Path(__file__).resolve().parent.parent / "assets" / "templates"


def names() -> list[str]:
    return [t.name for t in ordered()]


def most_wanted() -> list[Template]:
    return sorted((t for t in TEMPLATES if t.wanted), key=lambda t: t.wanted)


def ordered(group: str = "") -> list[Template]:
    """The most wanted first, then by group, as the lists show them."""
    rank = list(GROUPS)
    return sorted((t for t in TEMPLATES if group in ("", t.group)), key=lambda t: (t.wanted or 99, rank.index(t.group)))


def find(name: str) -> Template:
    return next(t for t in TEMPLATES if t.name.lower() == name.strip().lower())


def search(words: str) -> list[Template]:
    """Templates for some typed words: every word has to fit somewhere, names count most."""
    asked = [w for w in re.split(r"\W+", words.lower()) if w]
    found = []
    for i, t in enumerate(ordered()):
        total = 0
        for w in asked:
            score = next((points for points, text in ((8, t.name), (4, t.words), (2, t.about + " " + GROUPS[t.group])) if re.search(rf"\b{re.escape(w)}", text.lower())), 0)
            if not score:
                break
            total += score
        else:
            found.append((-total, i, t))
    return [t for _, _, t in sorted(found, key=lambda f: f[:2])]


def file_name(t: Template) -> str:
    return re.sub(r"[^a-z]+", "-", t.name.lower()).strip("-")


def picture(t: Template) -> Path:
    return PICTURES / f"{file_name(t)}.png"


def open_document(name: str, examples: bool = True):
    """A new, unsaved workbook made from a template."""
    from ..engine import lok

    fd, path = tempfile.mkstemp(suffix=".fods", prefix="psheets-new-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(workbook(find(name).sheets(), examples))
    try:
        doc = lok.Document(path)
    finally:
        os.unlink(path)
    # The engine works some formulas out while the file is still loading, before the cells they
    # use are there, and keeps what it got. So everything is worked out once more (DECISIONS D30).
    doc.command(".uno:CalculateHard")
    doc.settle()
    doc.untitled = True
    return doc


# ---- a person's own ---------------------------------------------------------------------


def own_folder() -> Path:
    return settings.data_dir() / "templates"


def own() -> list[Path]:
    try:
        return sorted((p for p in own_folder().iterdir() if p.suffix == ".ods" and p.is_file()), key=lambda p: p.stem.lower())
    except OSError:
        return []


def own_path(name: str) -> Path:
    clean = re.sub(r'[/\\:*?"<>|\x00-\x1f]', "", name).strip().strip(".")[:80].strip()
    if not clean:
        raise ValueError("A template needs a name.")
    return own_folder() / f"{clean}.ods"


def open_own(path: Path):
    from ..engine import lok

    doc = lok.Document(path)
    doc.untitled = True
    return doc
