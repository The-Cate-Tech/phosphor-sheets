# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""A look at a file before the engine gets it.

The engine is good at spreadsheets and bad at everything else. Handed a workbook that was cut off
during a download, an ordinary .zip, or a file of raw bytes, it puts up a question in a window of
its own, which Sheets never shows, and waits for the answer for ever (measured in Doc-Docs; see
its TESTING.md). So the cases that can be told apart cheaply are told apart here, in plain words,
and the engine only sees files it can open. What still gets stuck is caught by stuck.py.

Also here: tables of plain text (.csv, .tsv, .txt). The engine would ask how to read them:
which character separates the columns, which encoding, which columns are text. Sheets works that
out itself, says what it decided, and keeps codes that only look like numbers (ZIP codes with a
leading zero, card and phone numbers) exactly as they were written.

And macros: a workbook can carry a program. Sheets never runs one; this module only notices that
one is there, so the window can say so.
"""

from __future__ import annotations

import codecs
import csv
import io
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from xml.parsers import expat
from dataclasses import dataclass
from pathlib import Path

from . import settings


class CannotOpen(Exception):
    """The reason, in words fit to show."""


@dataclass
class Ready:
    load: Path                  # what the engine should read: the file, or a UTF-8 copy of it
    encoding: str = ""          # set when a copy was made: what the file was read as
    copy_dir: Path | None = None
    options: str = ""           # how a table of plain text is to be read (see to_workbook)
    said: str = ""              # what was decided about a text file, for the person
    macros: bool = False        # the file carries a program (which Sheets will not run)
    text_table: bool = False    # opened from plain text: Save must ask for a format

    def clean(self) -> None:
        if self.copy_dir:
            shutil.rmtree(self.copy_dir, ignore_errors=True)
            self.copy_dir = None


# OpenDocument kinds that aren't spreadsheets, by what the file says it is.
_NOT_SHEET = {
    "opendocument.text": "a text document. Phosphor Doc-Docs opens those", "presentation": "a presentation. Phosphor Sheets opens those",
    "graphics": "a drawing", "opendocument.chart": "a chart on its own", "formula": "a formula", "database": "a database", "epub": "an e-book",
}
_PICTURE = "is a picture. To put it on a sheet, use Insert > Picture."
# What a file starts with -> the rest of the sentence. The ones spelled in plain letters only
# count in a file that also holds zero bytes, so a table that begins "BM" or "RIFF" stays a table.
_MAGIC = (
    (b"%PDF-", "is a PDF. Phosphor Read opens PDFs, and Sheets can make one with File > Export as PDF."),
    (b"\x89PNG\r\n\x1a\n", _PICTURE), (b"\xff\xd8\xff", _PICTURE), (b"GIF8", _PICTURE), (b"BM", _PICTURE),
    (b"II*\x00", _PICTURE), (b"MM\x00*", _PICTURE), (b"RIFF", "is a sound, video or picture file."),
    (b"\x7fELF", "is a program."), (b"\x1f\x8b", "is a compressed archive."), (b"7z\xbc\xaf", "is a compressed archive."),
    (b"Rar!", "is a compressed archive."), (b"SQLite format 3", "is a database. Sheets opens spreadsheets and tables of text."), (b"ID3", "is a sound file."),
    (b"OggS", "is a sound or video file."), (b"\x1aE\xdf\xa3", "is a video."), (b"fLaC", "is a sound file."),
)
# Old spreadsheet formats the engine reads, which have no magic number worth checking here.
_LEGACY = {".xls", ".xlt", ".xlw", ".wk1", ".wks", ".123", ".wb2", ".wq1", ".wq2", ".dif", ".slk", ".sylk", ".sxc", ".stc", ".sdc", ".uos", ".et", ".dbf", ".numbers", ".gnumeric", ".qpw"}
_TEXT_TABLES = {".csv", ".tsv", ".tab", ".txt", ".prn", ".dat"}


def _well_formed(z: zipfile.ZipFile, member: str, name: str) -> None:
    """The part that holds the text must at least be whole XML; the engine waits for ever on less."""
    parser = expat.ParserCreate()

    class HasDoctype(Exception):
        pass

    def doctype(*_):
        raise HasDoctype        # documents don't carry one; whatever this is, the engine may judge it
    parser.StartDoctypeDeclHandler = doctype
    try:
        with z.open(member) as f:
            while chunk := f.read(1 << 16):
                parser.Parse(chunk, False)
            parser.Parse(b"", True)
    except HasDoctype:
        return
    except expat.ExpatError:
        raise CannotOpen(f"{name} is damaged: the part that holds its cells is broken. If it was downloaded or copied, try getting it again.") from None


def _zip_kind(path: Path) -> tuple[str | None, bool]:
    """What a zip-shaped file holds: (None for a spreadsheet, else words for what it is; has macros)."""
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            broken = z.testzip()
            if broken:
                raise CannotOpen(f"{path.name} is damaged: part of it can't be read. If it was downloaded or copied, try getting it again.")
            if "mimetype" in names:
                kind = z.read("mimetype").decode("ascii", "replace").strip()
                for word, said in _NOT_SHEET.items():
                    if word in kind:
                        return said, False
                if "content.xml" in names:
                    _well_formed(z, "content.xml", path.name)
                return None, any(n.startswith(("Basic/", "Scripts/")) and not n.endswith("/") for n in names)
            if "[Content_Types].xml" in names:
                if any(n.startswith("xl/") for n in names):
                    if "xl/workbook.xml" in names:
                        _well_formed(z, "xl/workbook.xml", path.name)
                    return None, any(n.lower().endswith("vbaproject.bin") for n in names)
                if any(n.startswith("word/") for n in names):
                    return "a text document. Phosphor Doc-Docs opens those", False
                if any(n.startswith("ppt/") for n in names):
                    return "a presentation. Phosphor Sheets opens those", False
                return "an Office file that isn't a spreadsheet", False
            if path.suffix.lower() in _LEGACY:      # .numbers and friends are zips too
                return None, False
            raise CannotOpen(f"{path.name} is a compressed folder (a .zip), not a spreadsheet.")
    except CannotOpen:
        raise
    except zipfile.BadZipFile:
        raise CannotOpen(f"{path.name} is damaged: it stops before its end. If it was downloaded or copied, try getting it again.") from None
    except (OSError, RuntimeError, NotImplementedError, EOFError) as e:
        raise CannotOpen(f"{path.name} can't be read: {e}.") from None


def _decode(data: bytes) -> tuple[str, str] | None:
    """(text, what it was read as) for text that isn't UTF-8, or None when it is."""
    if data.startswith(codecs.BOM_UTF8):
        return None
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        try:
            return data.decode("utf-16"), "UTF-16"
        except UnicodeDecodeError:
            return data.decode("utf-16", "replace"), "UTF-16"
    try:
        data.decode("utf-8")
        return None
    except UnicodeDecodeError:
        pass
    try:
        return data.decode("cp1252"), "Windows-1252"
    except UnicodeDecodeError:
        return data.decode("latin-1"), "Latin-1"


_SEPARATORS = {",": "commas", ";": "semicolons", "\t": "tabs", "|": "bars"}
_CODE = re.compile(r"^(0\d+|\+?\d{16,}|\+\d{7,}|\d{3}-\d{2}-\d{4})$")      # leading zero, too long for a number, phone, ID


def separator(sample: str, ext: str = "") -> str:
    """Which character splits the columns: the one that gives the same count on most lines."""
    lines = [ln for ln in sample.splitlines()[:200] if ln.strip()]
    if not lines:
        return "\t" if ext in (".tsv", ".tab") else ","
    best, best_score = ",", -1.0
    for sep in _SEPARATORS:
        try:
            counts = [len(row) for row in csv.reader(io.StringIO("\n".join(lines)), delimiter=sep)]
        except csv.Error:
            continue
        most = max(set(counts), key=counts.count)
        if most < 2:
            continue
        score = counts.count(most) / len(counts) * 10 + min(most, 20) / 20 + (0.5 if (sep == "\t" and ext in (".tsv", ".tab")) else 0)
        if score > best_score:
            best, best_score = sep, score
    if best_score < 0:
        return "\t" if ext in (".tsv", ".tab") else ","
    return best


def read_plan(text: str, ext: str = "") -> tuple[str, str]:
    """(options for the engine, what was decided in words) for a table of plain text."""
    sample = text[:400_000]
    sep = separator(sample, ext)
    rows = []
    try:
        for i, row in enumerate(csv.reader(io.StringIO(sample), delimiter=sep)):
            rows.append(row)
            if i >= 3000:
                break
    except csv.Error:
        pass
    width = max((len(r) for r in rows), default=1)
    as_text = [col for col in range(width) if any(len(r) > col and _CODE.match(r[col].strip()) for r in rows[1:] or rows)]
    # A semicolon file with 1.234,50 in it was written where the comma is the decimal sign.
    joined = "\n".join(sep.join(r) for r in rows[:500])
    comma_decimals = sep == ";" and len(re.findall(r"\b\d+,\d{1,2}\b", joined)) > len(re.findall(r"\b\d+\.\d{1,2}\b", joined))
    formats = "/".join(f"{col + 1}/2" for col in as_text)
    options = f"Batch=true,{ord(sep)},34,76,1,{formats},{1031 if comma_decimals else 1033},false,true"
    said = f"Read as columns separated by {_SEPARATORS[sep]}."
    if as_text:
        names = ", ".join(cells_col(c) for c in as_text[:6]) + ("…" if len(as_text) > 6 else "")
        said += f" Column{'s' if len(as_text) > 1 else ''} {names} kept as text, so codes keep their leading zeros and long numbers stay whole."
    if comma_decimals:
        said += " Numbers were read with a comma as the decimal sign."
    return options, said


def cells_col(col: int) -> str:
    from .cells import col_name
    return col_name(col)


def check(path: str | os.PathLike) -> Ready:
    """Raises CannotOpen, or says what to hand the engine."""
    p = Path(path)
    name = p.name or str(p)
    try:
        if p.is_dir():
            raise CannotOpen(f"{name} is a folder.")
        if not p.exists():
            raise CannotOpen(f"{name} isn't there any more. It may have been moved, renamed or deleted.")
        with open(p, "rb") as f:
            head = f.read(8192)
    except PermissionError:
        raise CannotOpen(f"You don't have permission to read {name}.") from None
    except OSError as e:
        raise CannotOpen(f"{name} can't be read: {e.strerror or e}.") from None
    ext = p.suffix.lower()
    if head.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
        said, macros = _zip_kind(p)
        if said:
            raise CannotOpen(f"{name} is {said}.")
        return Ready(p, macros=macros)
    binary = b"\x00" in head
    for magic, said in _MAGIC:
        if head.startswith(magic) and (binary or magic == b"%PDF-" or not magic.isascii()):
            raise CannotOpen(f"{name} {said}")
    if head.startswith(b"\xd0\xcf\x11\xe0"):
        if ext in (".doc", ".dot", ".ppt", ".pps", ".pot", ".msi", ".msg"):
            raise CannotOpen(f"{name} isn't a spreadsheet.")
        return Ready(p, macros=b"_VBA_PROJECT" in _tail(p) or b"V\x00B\x00A\x00" in _tail(p))
    if ext in _LEGACY:
        return Ready(p)
    start = head.lstrip(b"\xef\xbb\xbf \t\r\n")[:400].lower()
    if start.startswith(b"<"):
        try:
            with open(p, "rb") as f:
                more = f.read(1 << 16)
        except OSError:
            more = head
        kind = re.search(rb'office:mimetype="application/vnd\.oasis\.opendocument\.([a-z-]+)"', more)
        if kind and kind.group(1).startswith(b"spreadsheet"):
            return Ready(p)
        if kind:
            word = "opendocument." + kind.group(1).decode()
            said = next((v for k, v in _NOT_SHEET.items() if k in word), "a document that isn't a spreadsheet")
            raise CannotOpen(f"{name} is {said}.")
        if ext in (".fods", ".uos") or b"urn:schemas-microsoft-com:office:spreadsheet" in more:
            return Ready(p)
        raise CannotOpen(f"{name} is a web page or another kind of marked-up text, not a spreadsheet.")
    if binary and not head.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        raise CannotOpen(f"{name} isn't a kind of file Sheets can open.")
    # What is left is plain text: a table of values.
    try:
        if p.stat().st_size > 256 * 1024 * 1024:
            raise CannotOpen(f"{name} is larger than 256 MB. A spreadsheet holds about a million rows; a file this size needs a database.")
        data = p.read_bytes()
    except OSError as e:
        raise CannotOpen(f"{name} can't be read: {e.strerror or e}.") from None
    if not data.strip():
        raise CannotOpen(f"{name} is empty.")
    found = _decode(data)
    text, encoding = found if found else (data.decode("utf-8-sig"), "")
    options, said = read_plan(text, ext)
    folder = settings.state_dir() / "opened"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    copy_dir = Path(tempfile.mkdtemp(prefix=f"text-{os.getpid()}-", dir=folder))
    copy = copy_dir / (p.stem + ".csv")            # the ending tells the engine which reader to use
    copy.write_bytes(text.encode("utf-8"))
    os.chmod(copy, 0o600)
    if encoding:
        said += f" The text was read as {encoding}."
    return Ready(copy, encoding, copy_dir, options=options, said=said, text_table=True)


def to_workbook(ready: Ready, timeout: float = 180.0) -> None:
    """Turn a table of plain text into a workbook the window can open, in a program of its own.

    The engine reads such a file without asking only in its "batch" mode, and that mode then
    stays on for as long as the program runs: no window of the engine's opens any more, Format
    Cells included (measured; DECISIONS D7). So a second, short-lived Sheets does the reading and
    writes an .ods beside the UTF-8 copy; this one opens that. Raises CannotOpen.
    """
    if not ready.text_table or not ready.options:
        return
    from . import instances

    target = ready.load.with_suffix(".ods")
    # A source checkout is found through the folder this file is in; an installed copy finds itself.
    here = str(Path(__file__).resolve().parent.parent)
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in (here, os.environ.get("PYTHONPATH", "")) if p), "QT_QPA_PLATFORM": "offscreen"}
    try:
        done = subprocess.run([*instances.command(), "--convert-text", str(ready.load), str(target), ready.options], env=env,
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout)
        ok = done.returncode == 0 and target.is_file() and target.stat().st_size > 0
    except (OSError, subprocess.TimeoutExpired):
        ok = False
    if not ok:
        raise CannotOpen(f"{ready.load.stem} could not be read as a table of text.")
    os.chmod(target, 0o600)
    ready.load, ready.options = target, ""


def _tail(p: Path) -> bytes:
    """The directory of an old Office file sits near its end or its start; look at both."""
    try:
        size = p.stat().st_size
        with open(p, "rb") as f:
            start = f.read(1 << 18)
            f.seek(max(0, size - (1 << 18)))
            return start + f.read()
    except OSError:
        return b""


def sweep() -> None:
    """Remove UTF-8 copies that a session which ended badly left behind: they hold people's text."""
    folder = settings.state_dir() / "opened"
    try:
        for d in folder.iterdir():
            pid = d.name.split("-")[1] if d.name.count("-") >= 2 else ""
            if d.is_dir() and not (pid.isdigit() and Path(f"/proc/{pid}").exists()):
                shutil.rmtree(d, ignore_errors=True)
    except OSError:
        pass
