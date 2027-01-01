# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""The windows around a model and around looking things up: the warning before Phosphor Link is
switched on, the preview where a person approves a model's edits, Check for Mistakes, the
Functions list, the template picker and Find a Command."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from .. import functions, plan, templates
from ..places import score
from . import theme

DESTRUCTIVE = ("clear", "delete_rows", "delete_columns", "delete_sheet")
WARNING = ("Written by an AI model. Models make mistakes and state them with confidence, and a spreadsheet makes a wrong number look official. "
           "Read each change before you tick it. Nothing happens until you press Apply, and one click takes all of it back.")


def _plain(text: str, style: str = "") -> QLabel:
    label = QLabel(text)
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    if style:
        label.setStyleSheet(style)
    return label


def _notice(text: str, colour: str) -> QFrame:
    """A boxed notice: a coloured line down its left side, plain words."""
    box = QFrame()
    box.setObjectName("notice")
    box.setStyleSheet(f"QFrame#notice {{ background: {theme.PANEL_FACE}; border: 1px solid {theme.PANEL_EDGE}; border-left: 3px solid {colour}; border-radius: 4px; }}")
    inner = QVBoxLayout(box)
    inner.setContentsMargins(12, 8, 12, 8)
    inner.addWidget(_plain(text, "background: transparent;"))
    return box


class LinkWarning(QDialog):
    """Shown before Phosphor Link is switched on. Enter, Escape and closing all mean no."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Before a model may use Sheets")
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 16, 18, 14)
        box.setSpacing(10)
        head = _plain("Phosphor Link lets Phosphor Local AI, on this computer, work with the workbook you have open.")
        head.setObjectName("value")
        head.setMinimumWidth(630)
        box.addWidget(head)
        for title, text in (
            ("What it can see", "Every sheet of the open workbook: what the cells show and their formulas. Sheets you have hidden too."),
            ("What it can change", "Nothing by itself. It can suggest changes; each is shown to you first with what is there now, and only the ones you tick are applied. "
                                   "It can't save, open, print or delete a file."),
            ("Models make mistakes", "Wrong cells, formulas that look right and aren't, numbers that were made up. Sheets marks numbers that are in neither your workbook "
                                     "nor your request, and shows what a formula gives once it is in. It can't catch everything. Don't rely on a model for money, tax, "
                                     "health or legal figures without checking them yourself."),
            ("Files from other people", "A model reads the text in the cells. Text in a workbook someone sent you can be written to mislead it. Be more careful there."),
            ("Where it goes", "Nowhere through Sheets: the link is a private connection on this computer that only your account can use. Sheets has no network code."),
        ):
            row = QHBoxLayout()
            name = QLabel(title)
            name.setFixedWidth(150)
            name.setAlignment(Qt.AlignTop)
            name.setStyleSheet(f"color: {theme.GREEN}; font-weight: 600;")
            row.addWidget(name)
            words = _plain(text)
            words.setFixedWidth(470)
            words.setMinimumHeight(words.heightForWidth(470))
            words.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            row.addWidget(words, 1)
            box.addLayout(row)
        last = _notice("How to ask a model for good work, and what to check: CH7 MANUAL in Phosphor Local AI, or Help, Using a Local AI, in Sheets. "
                       "You can switch the link off at any time under Tools.", theme.AMBER)
        last.setMinimumHeight(64)
        box.addWidget(last)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        no, yes = QPushButton("Not Now"), QPushButton("Switch It On")
        no.setDefault(True)
        no.setAutoDefault(True)
        yes.setAutoDefault(False)
        no.clicked.connect(self.reject)
        yes.clicked.connect(self.accept)
        buttons.addWidget(yes)
        buttons.addWidget(no)
        box.addLayout(buttons)
        no.setFocus()


class Proposal(QDialog):
    """Every edit with what is there now and what would be there. Nothing happens without Apply."""

    def __init__(self, edits: list[dict], content, on_screen: str, source: str, why: str = "", said: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Suggested changes")
        self.resize(760, 620)
        self.edits = edits
        known = plan.known_numbers(content, said + " " + why)
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 14, 16, 14)
        box.setSpacing(8)
        n = len(edits)
        head = _plain(f"{source} suggests {n} change{'' if n == 1 else 's'}." + (f" It says: {why}" if why else ""))
        head.setObjectName("value")
        box.addWidget(head)
        box.addWidget(_notice(WARNING, theme.AMBER))
        body = QWidget()
        rows = QVBoxLayout(body)
        rows.setContentsMargins(0, 4, 8, 4)
        self.boxes: list[QCheckBox] = []
        for e in edits:
            card = QFrame()
            card.setObjectName("card")
            card.setStyleSheet(f"QFrame#card {{ background: {theme.PANEL_FACE}; border: 1px solid {theme.PANEL_EDGE}; border-radius: 6px; }}")
            inner = QVBoxLayout(card)
            risky = e["do"] in DESTRUCTIVE
            # A change that takes something away starts unticked: it has to be chosen on purpose.
            tick = QCheckBox(plan.describe(e, on_screen).replace("&", "&&"), checked=not risky)
            tick.toggled.connect(self._count)
            self.boxes.append(tick)
            inner.addWidget(tick)
            shown = plan.before(e, content, on_screen)
            if shown:
                grid = QGridLayout()
                grid.setContentsMargins(22, 0, 0, 0)
                grid.setHorizontalSpacing(16)
                for col, name in enumerate(("Cell", "Now", "New")):
                    h = QLabel(name)
                    h.setObjectName("dim")
                    grid.addWidget(h, 0, col)
                for i, (where, old, new) in enumerate(shown[:14], 1):
                    grid.addWidget(_plain(where, "background: transparent;"), i, 0)
                    grid.addWidget(_plain(old[:300] or "(empty)", f"color: {theme.DIM if not old else theme.LABEL}; background: transparent;"), i, 1)
                    new_label = _plain(new[:300] or "(empty)", f"color: {theme.GREEN}; background: transparent;")
                    new_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
                    grid.addWidget(new_label, i, 2)
                if len(shown) > 14:
                    more = len(e.get("cells", [])) - 14 if e["do"] == "set_cells" else len(shown) - 14
                    grid.addWidget(_plain(f"… and {more} more cells, the same way.", f"color: {theme.DIM}; background: transparent;"), 15, 0, 1, 3)
                grid.setColumnStretch(1, 1)
                grid.setColumnStretch(2, 1)
                inner.addLayout(grid)
            lost = plan.losses(e, content, on_screen)
            if lost:
                inner.addWidget(_plain(lost, f"color: {theme.RED if risky else theme.AMBER}; background: transparent; padding-left: 22px;"))
            strange = plan.new_numbers(e, known)
            if strange:
                inner.addWidget(_plain("Check " + ", ".join(strange[:8]) + ": " + ("this number is" if len(strange) == 1 else "these numbers are")
                                       + " neither in your workbook nor in what you asked for. The model may have made " + ("it" if len(strange) == 1 else "them") + " up.",
                                       f"color: {theme.AMBER}; background: transparent; padding-left: 22px;"))
            rows.addWidget(card)
        rows.addStretch(1)
        area = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
        area.setWidget(body)
        box.addWidget(area, 1)
        if any(t.startswith("=") for e in edits if e["do"] == "set_cells" for _, t in e["cells"]) or any(e["do"] == "fill_formula" for e in edits):
            note = QLabel("Sheets does the arithmetic. A formula goes in as a formula, so you can read how each number is reached.")
            note.setObjectName("dim")
            note.setWordWrap(True)
            box.addWidget(note)
        row = QHBoxLayout()
        row.addStretch(1)
        no, self.go = QPushButton("Don't Change Anything"), QPushButton()
        no.clicked.connect(self.reject)
        no.setDefault(True)                     # Enter must not approve by accident
        self.go.setObjectName("go")
        self.go.setAutoDefault(False)
        self.go.clicked.connect(self.accept)
        row.addWidget(self.go)
        row.addWidget(no)
        box.addLayout(row)
        self._count()
        no.setFocus()

    def _count(self) -> None:
        n = sum(b.isChecked() for b in self.boxes)
        self.go.setText(f"Apply {n} Change{'' if n == 1 else 's'}" if n else "Apply")
        self.go.setEnabled(n > 0)

    def chosen(self) -> list[dict]:
        return [e for e, b in zip(self.edits, self.boxes) if b.isChecked()]

    def left_out(self) -> list[dict]:
        return [e for e, b in zip(self.edits, self.boxes) if not b.isChecked()]


class Findings(QWidget):
    """Check for Mistakes, as a panel: one line a finding, a click goes to the cell."""

    go_to = Signal(str, str)        # sheet, cell

    def __init__(self, parent=None):
        super().__init__(parent)
        box = QVBoxLayout(self)
        box.setContentsMargins(10, 8, 10, 10)
        self.head = _plain("")
        self.head.setObjectName("value")
        box.addWidget(self.head)
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setResizeMode(QListWidget.Adjust)
        self.list.setSpacing(2)
        self.list.itemActivated.connect(self._picked)
        self.list.itemClicked.connect(self._picked)
        box.addWidget(self.list, 1)
        note = QLabel("Found by fixed rules, not by a model. Each one is something to look at, not a certain mistake.")
        note.setObjectName("dim")
        note.setWordWrap(True)
        box.addWidget(note)

    def show_findings(self, found) -> None:
        self.list.clear()
        marks = {"problem": theme.RED, "look": theme.AMBER, "note": theme.DIM}
        words = {"problem": "Wrong as it stands", "look": "Worth a look", "note": "Good to know"}
        for f in found:
            item = QListWidgetItem(f"{f.sheet}  {f.cell}   {words[f.level]}\n{f.cell} {f.text}")
            item.setData(Qt.UserRole, (f.sheet, f.cell))
            item.setForeground(Qt.white)
            item.setToolTip("Click to go to the cell")
            self.list.addItem(item)
            item.setData(Qt.DecorationRole, _dot(marks[f.level]))
        counts = {k: sum(1 for f in found if f.level == k) for k in marks}
        self.head.setText("Nothing stands out. That is not proof that every number is right: check the totals you rely on." if not found else
                          ", ".join(f"{n} {w}" for n, w in ((counts["problem"], "wrong as it stands" if counts["problem"] == 1 else "wrong as they stand"),
                                                                      (counts["look"], "worth a look"), (counts["note"], "good to know")) if n) + ".")

    def _picked(self, item) -> None:
        sheet, cell = item.data(Qt.UserRole)
        self.go_to.emit(sheet, cell)


def _dot(colour: str):
    from PySide6.QtGui import QColor, QPainter, QPixmap

    pm = QPixmap(12, 12)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(colour))
    p.drawEllipse(2, 2, 8, 8)
    p.end()
    return pm


class Functions(QWidget):
    """The function list in plain words. Insert puts the example's function into the cell."""

    insert = Signal(str)            # "=SUM("

    def __init__(self, parent=None):
        super().__init__(parent)
        box = QVBoxLayout(self)
        box.setContentsMargins(10, 8, 10, 10)
        self.ask = QLineEdit(placeholderText="What do you want to work out?  (total, average, look up, loan…)")
        self.ask.setClearButtonEnabled(True)
        self.ask.textChanged.connect(self._fill)
        box.addWidget(self.ask)
        self.list = QListWidget()
        self.list.currentItemChanged.connect(self._show)
        self.list.itemActivated.connect(lambda _: self._insert())
        box.addWidget(self.list, 1)
        self.name = QLabel("")
        self.name.setObjectName("value")
        self.about = _plain("")
        self.example = QLabel("")
        self.example.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.example.setStyleSheet(f"color: {theme.GREEN}; font-family: monospace;")
        for w in (self.name, self.about, self.example):
            box.addWidget(w)
        row = QHBoxLayout()
        self.put = QPushButton("Put It in the Cell")
        self.put.clicked.connect(self._insert)
        row.addStretch(1)
        row.addWidget(self.put)
        box.addLayout(row)
        note = QLabel("These are the functions most people use. Any other function works too when you type it.")
        note.setObjectName("dim")
        note.setWordWrap(True)
        box.addWidget(note)
        self._fill("")

    def _fill(self, words: str) -> None:
        self.list.clear()
        found = functions.search(words)
        group = None
        for f in found:
            if not words.strip() and f[1] != group:
                group = f[1]
                head = QListWidgetItem(group)
                head.setFlags(Qt.NoItemFlags)
                head.setForeground(Qt.gray)
                self.list.addItem(head)
            item = QListWidgetItem(f"{f[0]}    {f[3].split('.')[0]}")
            item.setData(Qt.UserRole, f)
            self.list.addItem(item)
        first = next((i for i in range(self.list.count()) if self.list.item(i).data(Qt.UserRole)), -1)
        if first >= 0:
            self.list.setCurrentRow(first)
        else:
            self.name.setText("Nothing by that word")
            self.about.setText("Try another word for it, or type the function's name if you know it.")
            self.example.setText("")
        self.put.setEnabled(first >= 0)

    def _show(self, item, _old=None) -> None:
        f = item.data(Qt.UserRole) if item else None
        if f:
            self.name.setText(f[2])
            self.about.setText(f[3])
            self.example.setText("Example:  " + f[4])

    def _insert(self) -> None:
        item = self.list.currentItem()
        f = item.data(Qt.UserRole) if item else None
        if f:
            self.insert.emit(f"={f[0]}(")


class TemplatePicker(QDialog):
    """Every template, the most wanted first: search or browse, with a picture of each."""

    WANTED, ALL, OWN = "wanted", "all", "own"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Templates")
        self.resize(1020, 640)
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 14, 16, 14)
        box.setSpacing(10)
        self.ask = QLineEdit(placeholderText="What do you need? Try “wedding”, “hours” or “car”")
        self.ask.setClearButtonEnabled(True)
        self.ask.setAccessibleName("Search the templates")
        self.ask.textChanged.connect(self._fill)
        self.ask.installEventFilter(self)
        box.addWidget(self.ask)
        middle = QHBoxLayout()
        middle.setSpacing(12)
        self.groups = QListWidget()
        self.groups.setFixedWidth(210)
        self.groups.setAccessibleName("Kinds of templates")
        for key, label in [(self.WANTED, "Most wanted"), (self.ALL, "All of them")] + list(templates.GROUPS.items()) + [(self.OWN, "My templates")]:
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, key)
            self.groups.addItem(item)
        middle.addWidget(self.groups)
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setResizeMode(QListWidget.Adjust)
        self.list.setSpacing(2)
        self.list.setAccessibleName("Templates")
        self.list.currentItemChanged.connect(lambda *_: self._show())
        self.list.itemDoubleClicked.connect(lambda _: self.accept())
        middle.addWidget(self.list, 1)
        side = QVBoxLayout()
        self.picture = QLabel(alignment=Qt.AlignTop | Qt.AlignHCenter)
        self.picture.setFixedSize(440, 290)
        side.addWidget(self.picture)
        self.name = _plain("", f"color: {theme.HOVER_FG}; font-size: 15px; font-weight: 600;")
        side.addWidget(self.name)
        self.about = _plain("")
        self.about.setFixedWidth(440)
        side.addWidget(self.about)
        self.inside = _plain("")
        self.inside.setObjectName("dim")
        self.inside.setFixedWidth(440)
        side.addWidget(self.inside)
        side.addStretch(1)
        self.with_examples = QCheckBox("Fill in example entries, to see how it works")
        self.with_examples.setChecked(True)
        side.addWidget(self.with_examples)
        middle.addLayout(side)
        box.addLayout(middle, 1)
        row = QHBoxLayout()
        self.remove = QPushButton("Delete This One of Mine…")
        self.remove.setAutoDefault(False)
        self.remove.clicked.connect(self._remove)
        row.addWidget(self.remove)
        row.addStretch(1)
        no, self.go = QPushButton("Cancel"), QPushButton("Use It")
        no.setAutoDefault(False)
        self.go.setDefault(True)
        no.clicked.connect(self.reject)
        self.go.clicked.connect(self.accept)
        row.addWidget(no)
        row.addWidget(self.go)
        box.addLayout(row)
        self.groups.currentItemChanged.connect(lambda *_: self._browse())
        self.groups.setCurrentRow(0)
        self.ask.setFocus()

    def eventFilter(self, watched, event) -> bool:
        if watched is self.ask and event.type() == QEvent.KeyPress and event.key() in (Qt.Key_Down, Qt.Key_Up):
            step = 1 if event.key() == Qt.Key_Down else -1
            self.list.setCurrentRow(max(0, min(self.list.count() - 1, self.list.currentRow() + step)))
            return True
        return super().eventFilter(watched, event)

    def _browse(self) -> None:
        if self.ask.text():
            self.ask.clear()            # fills the list by itself
        else:
            self._fill("")

    def _fill(self, words: str) -> None:
        self.list.clear()
        key = self.groups.currentItem().data(Qt.UserRole) if self.groups.currentItem() else self.WANTED
        mine = templates.own()
        if words.strip():               # a search looks everywhere, whatever kind is picked on the left
            found = templates.search(words)
            mine = [p for p in mine if all(w in p.stem.lower() for w in words.lower().split())]
        elif key == self.OWN:
            found = []
        else:
            mine = [] if key != self.ALL else mine
            found = templates.most_wanted() if key == self.WANTED else templates.ordered("" if key == self.ALL else key)
        for p in mine if words.strip() or key == self.OWN else []:
            self._add(p.stem, "One of yours", p)
        for t in found:
            self._add(t.name, t.about, t.name)
        if key == self.ALL and not words.strip():
            for p in mine:
                self._add(p.stem, "One of yours", p)
        if not self.list.count():
            item = QListWidgetItem("Nothing by that name. Try a shorter word." if words.strip() else
                                   "None yet. Make a workbook the way you like to start, then File, Save as My Template.")
            item.setFlags(Qt.NoItemFlags)
            self.list.addItem(item)
        else:
            self.list.setCurrentRow(0)
        self._show()

    def _add(self, name: str, about: str, which) -> None:
        item = QListWidgetItem(f"{name}\n{about}")
        item.setData(Qt.UserRole, which)
        self.list.addItem(item)

    def _show(self) -> None:
        which = self.chosen()
        own = isinstance(which, Path)
        self.go.setEnabled(bool(which))
        self.remove.setVisible(own)
        self.with_examples.setVisible(bool(which) and not own)
        self.picture.clear()
        self.name.setText(which.stem if own else which)
        self.about.setText("")
        self.inside.setText("")
        if own:
            self.about.setText("Opens as a new workbook. The template itself doesn't change.")
        elif which:
            t = templates.find(which)
            self.about.setText(t.about)
            sheets = [s.name for s in t.sheets()]
            self.inside.setText(("Sheets in it: " + ", ".join(sheets) + "." if len(sheets) > 1 else "One sheet.") + " Shaded cells work themselves out.")
            shot = QPixmap(str(templates.picture(t)))
            if not shot.isNull():
                ratio = self.devicePixelRatioF()
                shot = shot.scaled(self.picture.size() * ratio, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                shot.setDevicePixelRatio(ratio)
                self.picture.setPixmap(shot)

    def _remove(self) -> None:
        which = self.chosen()
        if not isinstance(which, Path):
            return
        box = QMessageBox(QMessageBox.Warning, "Delete a template", f"Delete your template “{which.stem}”?", QMessageBox.Yes | QMessageBox.No, self)
        box.setInformativeText("It can't be brought back. Workbooks you made from it stay as they are.")
        box.setDefaultButton(QMessageBox.No)
        if box.exec() == QMessageBox.Yes:
            try:
                which.unlink(missing_ok=True)
            except OSError as e:
                QMessageBox.warning(self, "Delete a template", str(e))
            self._fill(self.ask.text())

    def chosen(self) -> "str | Path":
        """The name of one of Sheets' templates, or the path of one of the person's own."""
        item = self.list.currentItem()
        return (item.data(Qt.UserRole) or "") if item else ""

    def examples(self) -> bool:
        return self.with_examples.isChecked()


class FindCommand(QDialog):
    """Type what you want to do; pick the command. Knows the words other programs use."""

    def __init__(self, commands: list[tuple], parent=None):
        """commands: (words shown, what it says, more words to match, the action to run)"""
        super().__init__(parent)
        self.setWindowTitle("Find a Command")
        self.resize(560, 420)
        self.commands = commands
        self.picked = None
        box = QVBoxLayout(self)
        box.setContentsMargins(14, 12, 14, 12)
        self.ask = QLineEdit(placeholderText="What do you want to do?")
        self.ask.textChanged.connect(self._fill)
        box.addWidget(self.ask)
        self.list = QListWidget()
        self.list.itemActivated.connect(self._run)
        self.list.itemClicked.connect(self._run)
        box.addWidget(self.list, 1)
        self._fill("")
        self.ask.installEventFilter(self)

    def eventFilter(self, watched, event) -> bool:
        if watched is self.ask and event.type() == QEvent.KeyPress:
            if event.key() in (Qt.Key_Down, Qt.Key_Up):
                step = 1 if event.key() == Qt.Key_Down else -1
                self.list.setCurrentRow(max(0, min(self.list.count() - 1, self.list.currentRow() + step)))
                return True
            if event.key() in (Qt.Key_Return, Qt.Key_Enter) and self.list.currentItem():
                self._run(self.list.currentItem())
                return True
        return super().eventFilter(watched, event)

    def _fill(self, words: str) -> None:
        self.list.clear()
        found = []
        for text, said, more, action in self.commands:
            s = score(words, text, f"{said} {more}") if words.strip() else 1
            if s:
                found.append((s, text, said, action))
        found.sort(key=lambda t: (-t[0], t[1]))
        for _, text, said, action in found[:60]:
            item = QListWidgetItem(text + (f"\n{said}" if said else ""))
            item.setData(Qt.UserRole, action)
            self.list.addItem(item)
        self.list.setCurrentRow(0)

    def _run(self, item) -> None:
        self.picked = item.data(Qt.UserRole)
        self.accept()
