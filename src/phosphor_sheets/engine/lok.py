# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""The document engine: LibreOffice's spreadsheet module, driven through LibreOfficeKit.

The same layer as Phosphor Doc-Docs' and Phosphor Show's, plus sheets and cells.
Sheets does not calculate, lay out or convert anything itself. LibreOffice's engine does all
three, and this module is the only place that talks to it, through the small C shim in
native/lokshim.c. Everything above this module (the grid, the window, the tools for a model)
sees a Document with plain Python methods and never a C pointer.
"""

from __future__ import annotations

import ctypes
import json
import os
import re
import shutil
import tempfile
import time
from pathlib import Path
from xml.sax.saxutils import escape

# LibreOfficeKit event types (LibreOfficeKitEnums.h)
INVALIDATE_TILES = 0
INVALIDATE_VISIBLE_CURSOR = 1
TEXT_SELECTION = 2
CURSOR_VISIBLE = 5
STATE_CHANGED = 8
DOCUMENT_SIZE_CHANGED = 13
GRAPHIC_SELECTION = 6
SEARCH_NOT_FOUND = 12
SEARCH_RESULT = 15
COMMAND_RESULT = 16
HYPERLINK_CLICKED = 7
ERROR = 22
WINDOW = 36
CONTEXT_CHANGED = 39
TABLE_SELECTED = 44
JSDIALOG = 46
CONTEXT_MENU = 23
CELL_CURSOR = 17            # "x, y, w, h, column, row" of the cell the cursor is on
CELL_FORMULA = 19           # what the cell holds, as typed
CALC_FUNCTION_LIST = 30
INVALIDATE_HEADER = 33
CELL_ADDRESS = 34           # "B4" or "B4:C9"
CELL_SELECTION_AREA = 42
CELL_AUTO_FILL_AREA = 43    # the small square at the corner of the selection
VALIDITY_LIST_BUTTON = 37
COMMENT = 32

KEY_DOWN, KEY_UP = 0, 1
SET_PART = 14

MOUSE_DOWN, MOUSE_UP, MOUSE_MOVE = 0, 1, 2

# Where scripts/fetch_engine.py puts the engine. A LibreOffice installed on the system is not used:
# another version answers some commands differently, and Sheets is tested against this one only.
_CANDIDATES = (
    str(Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "phosphor-sheets/engine/program"),
)

# What "Save as" offers: extension -> LibreOffice export filter name.
SAVE_FILTERS = {
    "ods": "ods",
    "xlsx": "xlsx",
    "xls": "xls",
    "fods": "fods",
    "ots": "ots",
    "pdf": "pdf",
    # Not .csv: for a workbook with more than one sheet the engine asks a question in a window of
    # its own and waits for ever (measured). book.py writes .csv itself.
}
# A blank workbook: one sheet, Carlito 11 pt (the stand-in for Calibri, so a sheet made here keeps
# its column widths in other programs).
_BLANK = """<?xml version="1.0" encoding="UTF-8"?>
<office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" office:version="1.3" office:mimetype="application/vnd.oasis.opendocument.spreadsheet">
<office:font-face-decls><style:font-face style:name="Carlito" svg:font-family="Carlito" style:font-family-generic="swiss"/></office:font-face-decls>
<office:styles><style:default-style style:family="table-cell"><style:text-properties style:font-name="Carlito" fo:font-size="11pt" style:font-name-asian="Carlito" style:font-size-asian="11pt" style:font-name-complex="Carlito" style:font-size-complex="11pt"/></style:default-style>
<style:style style:name="Default" style:family="table-cell"/></office:styles>
<office:body><office:spreadsheet><table:table table:name="Sheet1"><table:table-column/><table:table-row><table:table-cell/></table:table-row></table:table></office:spreadsheet></office:body>
</office:document>
"""


class EngineError(RuntimeError):
    pass


def find_engine() -> str:
    """The LibreOffice program directory Sheets will use.

    PSHEETS_ENGINE wins (the packages set it to their bundled copy).
    """
    env = os.environ.get("PSHEETS_ENGINE")
    if env:
        return env
    for path in _CANDIDATES:
        if Path(path, "libmergedlo.so").exists() or Path(path, "libsofficeapp.so").exists():
            return path
    raise EngineError("Sheets' engine is missing. Run scripts/fetch_engine.py, or set PSHEETS_ENGINE to its 'program' directory.")


class PasswordNeeded(EngineError):
    """The file is encrypted and the password was missing or wrong."""


_lib = None


def _shim() -> ctypes.CDLL:
    global _lib
    if _lib is not None:
        return _lib
    lib = ctypes.CDLL(str(Path(__file__).with_name("liblokshim.so")))
    vp, cp, ci = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int
    lib.pdd_init.argtypes, lib.pdd_init.restype = [cp, cp], ci
    lib.pdd_error.restype = cp
    lib.pdd_load.argtypes, lib.pdd_load.restype = [cp, cp, cp, ci], vp
    lib.pdd_password_state.restype = ci
    lib.pdd_view.argtypes, lib.pdd_view.restype = [vp], ci
    lib.pdd_set_view.argtypes = [vp, ci]
    lib.pdd_add_view.argtypes, lib.pdd_add_view.restype = [vp], ci
    lib.pdd_drop_view.argtypes = [vp, ci]
    lib.pdd_settle.argtypes, lib.pdd_settle.restype = [vp], ci
    lib.pdd_dialog.argtypes = [vp, ctypes.c_ulonglong, cp]
    lib.pdd_graphic.argtypes = [vp, ci, ci, ci]
    lib.pdd_close.argtypes = [vp]
    lib.pdd_size.argtypes = [vp, ctypes.POINTER(ctypes.c_long), ctypes.POINTER(ctypes.c_long)]
    lib.pdd_tile_mode.argtypes, lib.pdd_tile_mode.restype = [vp], ci
    lib.pdd_paint.argtypes = [vp, vp, ci, ci, ci, ci, ci, ci]
    lib.pdd_key.argtypes = [vp, ci, ci, ci]
    lib.pdd_mouse.argtypes = [vp, ci, ci, ci, ci, ci, ci]
    lib.pdd_uno.argtypes = [vp, cp, cp]
    lib.pdd_values.argtypes, lib.pdd_values.restype = [vp, cp], vp
    lib.pdd_page_rects.argtypes, lib.pdd_page_rects.restype = [vp], vp
    lib.pdd_free.argtypes = [vp]
    lib.pdd_selection.argtypes, lib.pdd_selection.restype = [vp, cp], vp
    lib.pdd_paste.argtypes, lib.pdd_paste.restype = [vp, cp, cp, ctypes.c_size_t], ci
    lib.pdd_save_as.argtypes, lib.pdd_save_as.restype = [vp, cp, cp, cp], ci
    lib.pdd_visible_area.argtypes = lib.pdd_client_zoom.argtypes = [vp, ci, ci, ci, ci]
    lib.pdd_drain.argtypes, lib.pdd_drain.restype = [ctypes.c_char_p, ci], ci
    for name in ("pdd_parts", "pdd_part", "pdd_doc_type"):
        getattr(lib, name).argtypes, getattr(lib, name).restype = [vp], ci
    lib.pdd_set_part.argtypes = [vp, ci]
    lib.pdd_part_name.argtypes, lib.pdd_part_name.restype = [vp, ci], vp
    lib.pdd_paint_part.argtypes = [vp, vp] + [ci] * 8
    lib.pdd_text_input.argtypes = [vp, ci, cp]
    _lib = lib
    return lib


_started = False

FONT_DIR = Path(__file__).resolve().parent.parent / "fontfiles"


def engine_fonts() -> Path:
    """The fonts that come with the engine (Carlito, Caladea, Liberation, DejaVu and more)."""
    return Path(find_engine()).parent / "share" / "fonts" / "truetype"


def _fontconfig(config_dir: Path) -> str:
    """A fontconfig file that adds Sheets' bundled fonts to the system's.

    The engine finds fonts through fontconfig, so this is how the bundled metric-compatible
    fonts reach it on a machine that doesn't have them installed.
    """
    conf = config_dir / "fonts.conf"
    conf.write_text(
        '<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "fonts.dtd">\n<fontconfig>\n'
        '  <include ignore_missing="yes">/etc/fonts/fonts.conf</include>\n'
        f"  <dir>{FONT_DIR}</dir>\n  <dir>{engine_fonts()}</dir>\n</fontconfig>\n"
    )
    return str(conf)


# Settings written into the engine's own profile at every start, so that a document, or pasted
# text, can never make the engine go online or run a macro. (path, name, value)
_SAFE = [
    # Not DisableActiveContent: it makes the engine drop every embedded object as a file opens,
    # charts included, and saving would then lose them for good. Written as "false" at every start,
    # because a profile can carry "true" from elsewhere (Doc-Docs' DECISIONS D49).
    ("org.openoffice.Office.Common/Security/Scripting", "DisableActiveContent", "false"),
    ("org.openoffice.Office.Common/Security/Scripting", "BlockUntrustedRefererLinks", "true"),
    ("org.openoffice.Office.Common/Security/Scripting", "DisableMacrosExecution", "true"),
    ("org.openoffice.Office.Common/Security/Scripting", "DisablePythonRuntime", "true"),
    ("org.openoffice.Office.Common/Security/Scripting", "MacroSecurityLevel", "3"),
    # Links to other files and to the web are never refreshed by themselves.
    ("org.openoffice.Office.Calc/Content/Update", "Link", "1"),
    # Typing: no silent "corrections". A spreadsheet that rewrites what you typed is a trap.
    ("org.openoffice.Office.Calc/Input", "AutoInput", "false"),
    # No "corrections" at all: what is typed is what goes in. No capital letter put at the start, no
    # curly quotes, no (c) turned into a sign, no web address turned into a link.
    *[("org.openoffice.Office.Common/AutoCorrect", name, "false") for name in (
        "UseReplacementTable", "TwoCapitalsAtStart", "CapitalAtStartSentence", "ChangeUnderlineWeight", "SetInetAttr", "ChangeOrdinalNumber",
        "AddNonBreakingSpace", "ChangeDash", "RemoveDoubleSpaces", "ReplaceSingleQuote", "CorrectAccidentalCapsLock", "ReplaceDoubleQuote")],
    # Formulas are written the way most people (and most models) learned them: Sheet2!A1, commas.
    # This is only how they are typed and shown; files keep the standard form.
    ("org.openoffice.Office.Calc/Formula/Syntax", "Grammar", "1"),
    # Any web access the engine attempts anyway goes to a proxy that isn't there: port 9 of this
    # computer, where nothing listens. It fails at once and nothing leaves the machine.
    ("org.openoffice.Inet/Settings", "ooInetProxyType", "2"),
    ("org.openoffice.Inet/Settings", "ooInetHTTPProxyName", "127.0.0.1"),
    ("org.openoffice.Inet/Settings", "ooInetHTTPProxyPort", "9"),
    ("org.openoffice.Inet/Settings", "ooInetHTTPSProxyName", "127.0.0.1"),
    ("org.openoffice.Inet/Settings", "ooInetHTTPSProxyPort", "9"),
    ("org.openoffice.Inet/Settings", "ooInetNoProxy", ""),
]
_XCU_HEAD = ('<?xml version="1.0" encoding="UTF-8"?>\n<oor:items xmlns:oor="http://openoffice.org/2001/registry" '
             'xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">\n')


def _write_profile(profile_dir: str, author: str, spelling: bool) -> None:
    """Put our settings into the profile's registry file, keeping whatever else is in it."""
    path = Path(profile_dir, "user", "registrymodifications.xcu")
    path.parent.mkdir(parents=True, exist_ok=True)
    ours = [*_SAFE, ("org.openoffice.UserProfile/Data", "givenname", author),
            ("org.openoffice.Office.Linguistic/SpellChecking", "IsSpellAuto", str(spelling).lower())]
    lines = [f'<item oor:path="/{p}"><prop oor:name="{n}" oor:op="fuse"><value>{escape(v)}</value></prop></item>' for p, n, v in ours]
    try:
        old = path.read_text(encoding="utf-8")
    except OSError:
        old = ""
    if "<oor:items" not in old or "</oor:items>" not in old:
        old = _XCU_HEAD + "</oor:items>"
    for p, n, _ in ours:
        old = re.sub(rf'<item oor:path="/{re.escape(p)}"><prop oor:name="{n}"[^>]*>.*?</prop></item>\n?', "", old, flags=re.S)
    path.write_text(old.replace("</oor:items>", "\n".join(lines) + "\n</oor:items>"), encoding="utf-8")


def start(profile_dir: str | None = None, author: str = "", spelling: bool = True) -> None:
    """Start the engine once per process, with a profile of Sheets' own."""
    global _started
    if _started:
        return
    if profile_dir is None:
        base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
        profile_dir = str(Path(base, "phosphor-sheets", "engine-profile"))
    Path(profile_dir).mkdir(parents=True, exist_ok=True)
    _write_profile(profile_dir, author, spelling)
    # Spelling runs in the engine (Hunspell); it only loads the languages named here.
    os.environ.setdefault("LOK_ALLOWLIST_LANGUAGES", "en-US en-GB")
    os.environ["FONTCONFIG_FILE"] = _fontconfig(Path(profile_dir).parent)
    # A NO_PROXY list on this computer would let the engine reach the sites on it past the dead proxy
    # in _SAFE: the engine's downloader reads that list itself. Sheets needs no web access at all.
    for name in ("no_proxy", "NO_PROXY"):
        os.environ.pop(name, None)
    ok = _shim().pdd_init(find_engine().encode(), Path(profile_dir).as_uri().encode())
    if not ok:
        raise EngineError("LibreOffice engine failed to start")
    _started = True


def discard_events() -> None:
    """Throw away what the engine has queued. Its queue is one for the whole program, so after a
    workbook is closed, what was still waiting would be taken for news about the next one."""
    if _lib is None:
        return
    buf = ctypes.create_string_buffer(1 << 20)
    for _ in range(64):
        if not _lib.pdd_drain(buf, len(buf)):
            break


class Document:
    """One open document."""

    def __init__(self, path: str | os.PathLike, password: str | None = None, options: str | None = None, helper: bool = False):
        start()
        self._lib = _shim()
        self.path = Path(path).resolve()
        if not self.path.is_file():
            raise EngineError(f"There is no file {self.path}.")
        # The engine works on a private copy. Opened in place it would leave a lock file beside the
        # original, and treat a file that is locked or write-protected as one it may not edit,
        # without saying so (DECISIONS D19).
        self._work = tempfile.TemporaryDirectory(prefix="psheets-work-", ignore_cleanup_errors=True)
        work = Path(self._work.name, "book" + self.path.suffix.lower())
        try:
            shutil.copyfile(self.path, work)
        except OSError as e:
            raise EngineError(f"Could not read {self.path.name}: {e.strerror}.") from None
        self.stamp = self.path.stat().st_mtime_ns
        self._doc = self._lib.pdd_load(
            work.as_uri().encode(), (options or "DeviceFormFactor=desktop").encode(), password.encode() if password else None, int(helper))
        state = self._lib.pdd_password_state()
        self.read_only = bool(self._doc) and state == 2
        if not self._doc and state:
            raise PasswordNeeded(f"{self.path.name} is protected by a password.")
        if not self._doc:
            raise EngineError(f"Could not open {self.path.name}: {self._lib.pdd_error().decode()}")
        self._view = self._lib.pdd_view(self._doc)
        self._eyes: int | None = None       # the view other sheets are painted through
        Document._open.append(self)
        Document._current = self
        self.bgra = self._lib.pdd_tile_mode(self._doc) == 1
        self._held: list[tuple[int, str]] = []
        self._drain_buf = ctypes.create_string_buffer(1 << 22)
        # The engine is still building its views when loading is "done", and drops commands until
        # they are there. Let it get through its own queue first.
        for _ in range(4 if helper else 16):
            self.settle()

    @classmethod
    def new(cls) -> "Document":
        """A blank workbook."""
        fd, name = tempfile.mkstemp(suffix=".fods", prefix="psheets-new-")
        os.write(fd, _BLANK.encode())
        os.close(fd)
        try:
            doc = cls(name)
        finally:
            os.unlink(name)
        doc.untitled = True
        return doc

    untitled = False
    _open: "list[Document]" = []
    _current: "Document | None" = None      # the one the engine has as its current view

    def activate(self) -> None:
        self._here()

    def _here(self, looking: bool = False):
        """Make this document the engine's current one (see pdd_view in native/lokshim.c).

        The engine keeps two notions of "current": the view, which can be asked, and the active
        frame, which commands go to and which can't. Setting a view that is already current does
        nothing, even when the frame is another document's. So while a second document is open,
        go by way of that one: then both are set for certain (DECISIONS D17)."""
        if self._eyes is not None and not looking:
            # Gone before anything changes: it may stand on the very sheet that is about to be deleted.
            self._lib.pdd_set_view(self._doc, self._view)
            self._lib.pdd_drop_view(self._doc, self._eyes)
            self._lib.pdd_set_view(self._doc, self._view)
            self._eyes = None
        others = [d for d in Document._open if d is not self and d._doc]
        if others:
            self._lib.pdd_set_view(others[-1]._doc, others[-1]._view)
            self._lib.pdd_set_view(self._doc, self._view)
        elif Document._current is not self or self._lib.pdd_view(self._doc) != self._view:
            self._lib.pdd_set_view(self._doc, self._view)
        Document._current = self
        return self._doc

    def close(self) -> None:
        if self._doc:
            others = [d for d in Document._open if d is not self and d._doc]
            if others:
                others[-1].activate()       # never leave the engine pointing at a document that is gone
            self._lib.pdd_close(self._doc)
            self._doc = None
            Document._open.remove(self)
            Document._current = None
            if others:
                others[-1].activate()
            self._work.cleanup()

    def size(self) -> tuple[int, int]:
        """Document size in twips (1/1440 inch)."""
        w, h = ctypes.c_long(), ctypes.c_long()
        self._lib.pdd_size(self._doc, ctypes.byref(w), ctypes.byref(h))
        return w.value, h.value

    def paint(self, px_w: int, px_h: int, x: int, y: int, w: int, h: int) -> bytearray:
        """Render the twip rectangle (x, y, w, h) into px_w x px_h premultiplied pixels."""
        buf = bytearray(px_w * px_h * 4)
        c_buf = (ctypes.c_ubyte * len(buf)).from_buffer(buf)
        self._lib.pdd_paint(self._here(looking=True), ctypes.addressof(c_buf), px_w, px_h, x, y, w, h)
        del c_buf
        return buf

    def key(self, char_code: int, key_code: int) -> None:
        self._lib.pdd_key(self._here(), KEY_DOWN, char_code, key_code)
        self._lib.pdd_key(self._here(), KEY_UP, char_code, key_code)

    def type_text(self, text: str) -> None:
        for ch in text:
            if ch == "\n":
                self.key(13, 1280)
            elif ch == "\t":
                self.key(9, 1282)
            else:
                self.key(ord(ch), 0)

    def compose(self, text: str) -> None:
        """Text an input method is still putting together; shown in the cell as it grows."""
        self._lib.pdd_text_input(self._here(), 0, text.encode())

    def commit(self, text: str = "") -> None:
        """What an input method settled on: an emoji, an accented letter, a Chinese word.
        Empty text ends a composition and keeps what compose() last showed."""
        if text:
            self._lib.pdd_text_input(self._here(), 0, text.encode())
        self._lib.pdd_text_input(self._here(), 2, b"")

    def mouse(self, kind: int, x: int, y: int, count: int = 1, buttons: int = 1, modifier: int = 0) -> None:
        self._lib.pdd_mouse(self._here(), kind, x, y, count, buttons, modifier)

    def command(self, name: str, args_json: str | None = None) -> None:
        """Run a LibreOffice command such as '.uno:Bold'."""
        self._lib.pdd_uno(self._here(), name.encode(), args_json.encode() if args_json else None)

    def do(self, name: str, args: str | None = None) -> None:
        """command(), carried out before this returns instead of in the engine's own time."""
        values = json.loads(args) if args else {}
        values["SynchronMode"] = {"type": "boolean", "value": "true"}
        self.command(name, json.dumps(values))

    def settle(self) -> None:
        """Wait until the engine has worked through everything sent so far (at most 3 seconds)."""
        self._lib.pdd_settle(self._here())

    def dialog(self, window: str, args: dict) -> None:
        """Answer a dialog the engine described. Every value is sent as text, as it expects."""
        self._lib.pdd_dialog(self._here(), int(window), json.dumps({k: str(v) for k, v in args.items()}).encode())

    def graphic(self, kind: int, x: int, y: int) -> None:
        self._lib.pdd_graphic(self._here(), kind, x, y)

    def _take(self, ptr) -> str:
        if not ptr:
            return ""
        text = ctypes.string_at(ptr).decode("utf-8", "replace")
        self._lib.pdd_free(ptr)
        return text

    def values(self, command: str) -> str:
        return self._take(self._lib.pdd_values(self._here(), command.encode()))

    def selection(self, mime: str = "text/plain;charset=utf-8") -> str:
        return self._take(self._lib.pdd_selection(self._here(), mime.encode()))

    def paste(self, text: str | bytes, mime: str = "text/plain;charset=utf-8") -> bool:
        data = text.encode() if isinstance(text, str) else text
        return bool(self._lib.pdd_paste(self._here(), mime.encode(), data, len(data)))

    def page_rects(self) -> list[tuple[int, int, int, int]]:
        """Each page as (x, y, w, h) in twips."""
        out = []
        for part in self._take(self._lib.pdd_page_rects(self._doc)).split(";"):
            nums = [int(n) for n in part.replace(" ", "").split(",") if n.lstrip("-").isdigit()]
            if len(nums) == 4:
                out.append(tuple(nums))
        return out

    # ---- sheets ---------------------------------------------------------------------

    def is_spreadsheet(self) -> bool:
        return self._lib.pdd_doc_type(self._doc) == 1

    def parts(self) -> int:
        return self._lib.pdd_parts(self._here(looking=True))

    def part(self) -> int:
        return self._lib.pdd_part(self._here(looking=True))

    def set_part(self, n: int) -> None:
        self._lib.pdd_set_part(self._here(), n)

    def part_name(self, n: int) -> str:
        return self._take(self._lib.pdd_part_name(self._here(looking=True), n))

    def client_zoom(self, tile_px: int, tile_twips: int) -> None:
        """How big a tile is on screen. The engine snaps cells to whole pixels at this size."""
        self._lib.pdd_client_zoom(self._here(looking=True), tile_px, tile_px, tile_twips, tile_twips)

    def paint_part(self, part: int, px_w: int, px_h: int, x: int, y: int, w: int, h: int) -> bytearray:
        buf = bytearray(px_w * px_h * 4)
        c_buf = (ctypes.c_ubyte * len(buf)).from_buffer(buf)
        doc = self._here(looking=True)
        # Painting another sheet leaves the view it's painted through pointing at that one, and what
        # the person does next would go there without a word. So other sheets get a view of their own.
        away = part != self.part()
        if away and self._eyes is None:
            self._eyes = self._lib.pdd_add_view(doc)
        if away:
            self._lib.pdd_set_view(doc, self._eyes)
        self._lib.pdd_paint_part(doc, ctypes.addressof(c_buf), part, 0, px_w, px_h, x, y, w, h)
        if away:
            self._lib.pdd_set_view(doc, self._view)
        del c_buf
        return buf

    def set_visible_area(self, x: int, y: int, w: int, h: int) -> None:
        self._lib.pdd_visible_area(self._here(), x, y, w, h)

    def save_as(self, path: str | os.PathLike, fmt: str | None = None, take_ownership: bool = False,
                options: dict | str | None = None) -> bool:
        """Write the document. With take_ownership the document becomes that file (Save);
        without, a copy is written and the document stays what it was (Export)."""
        target = Path(path).resolve()
        ext = (fmt or target.suffix.lstrip(".")).lower()
        if ext not in SAVE_FILTERS:
            raise EngineError(f"Sheets cannot save as .{ext}")
        if ext == "pdf":
            self._lib.pdd_settle(self._here())      # or the engine's PDF writer can crash
        if take_ownership:                          # Save: the engine moves on to a new private copy
            self._saves += 1
            work = Path(self._work.name, f"saved-{self._saves}.{ext}")
            if not self._lib.pdd_save_as(self._here(), work.as_uri().encode(), SAVE_FILTERS[ext].encode(), b"TakeOwnership"):
                return False
            try:
                shutil.copyfile(work, target)
            except OSError:
                return False
            for old in Path(self._work.name).iterdir():     # what is open stays readable until it's closed
                if old != work:
                    old.unlink(missing_ok=True)
            return True
        if isinstance(options, dict):
            options = json.dumps(options)
        return bool(self._lib.pdd_save_as(self._here(), target.as_uri().encode(), SAVE_FILTERS[ext].encode(), options.encode() if options else None))

    _saves = 0

    def events(self) -> list[tuple[int, str]]:
        """Engine events queued since the last call, as (type, payload)."""
        held, self._held = self._held, []
        return held + self._drain()

    def wait_for(self, wanted, seconds: float = 3.0):
        """Pull events until wanted(type, payload) returns something, and return that. Every event
        is kept for events(), so the interface misses nothing."""
        until = time.monotonic() + seconds
        while True:
            for event in self._drain():
                self._held.append(event)
                found = wanted(*event)
                if found is not None:
                    return found
            if time.monotonic() > until:
                return None
            time.sleep(.01)

    def _drain(self) -> list[tuple[int, str]]:
        n = self._lib.pdd_drain(self._drain_buf, len(self._drain_buf))
        out = []
        for line in self._drain_buf.raw[:n].decode("utf-8", "replace").splitlines():
            kind, _, payload = line.partition("\t")
            if kind.isdigit():
                out.append((int(kind), payload))
        return out
