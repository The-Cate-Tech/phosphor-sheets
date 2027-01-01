# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""The grid: a Qt widget that shows and edits one sheet of the workbook the engine holds.

The engine paints the cells as square tiles and reports what changed. This widget keeps the
tiles, paints the ones in view, draws what the engine leaves to its host (the column letters and
row numbers, the cell cursor, the selection, rows and columns kept in place) and passes keys and
mouse input back.

Everything is measured in "sheet pixels": pixels of the sheet at the current zoom, counted from
the top left corner of cell A1. The engine counts in twips (1/1440 inch); `self.scale` turns one
into the other.
"""

from __future__ import annotations

import json
from collections import OrderedDict

import numpy as np
from PySide6.QtCore import QMimeData, QPoint, QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QContextMenuEvent, QFont, QGuiApplication, QImage, QPainter, QPen
from PySide6.QtWidgets import QAbstractScrollArea

from .. import cells, pasting
from ..engine import lok
from . import theme

TILE = 256              # logical pixels per tile side
CACHE_TILES = 220       # about 58 MB at 1x
HEAD_H = 22             # the strip of column letters
GRAB = 4                # how near a header line counts as on it
HANDLE = 8
MARKER = "application/x-phosphor-sheets"    # on the clipboard: this came from here

SHIFT, CTRL, ALT = 4096, 8192, 16384

# Qt key -> the engine's key code (com.sun.star.awt.Key)
_KEYS = {
    Qt.Key_Down: 1024, Qt.Key_Up: 1025, Qt.Key_Left: 1026, Qt.Key_Right: 1027,
    Qt.Key_Home: 1028, Qt.Key_End: 1029, Qt.Key_PageUp: 1030, Qt.Key_PageDown: 1031,
    Qt.Key_Return: 1280, Qt.Key_Enter: 1280, Qt.Key_Escape: 1281, Qt.Key_Tab: 1282,
    Qt.Key_Backtab: 1282, Qt.Key_Backspace: 1283, Qt.Key_Space: 1284,
    Qt.Key_Insert: 1285, Qt.Key_Delete: 1286,
}
_MOVING = {Qt.Key_Down, Qt.Key_Up, Qt.Key_Left, Qt.Key_Right, Qt.Key_Home, Qt.Key_End, Qt.Key_PageUp, Qt.Key_PageDown,
           Qt.Key_Return, Qt.Key_Enter, Qt.Key_Tab, Qt.Key_Backtab, Qt.Key_Backspace, Qt.Key_Delete, Qt.Key_Space}
# Keys that may reach the engine with Ctrl held: moving to the edge of the data and the sheet.
_CTRL_MOVES = {Qt.Key_Down, Qt.Key_Up, Qt.Key_Left, Qt.Key_Right, Qt.Key_Home, Qt.Key_End}


def _ints(payload: str) -> list[int]:
    out = []
    for part in payload.replace(";", ",").split(","):
        part = part.strip()
        if part.lstrip("-").isdigit():
            out.append(int(part))
    return out


def _flip_lightness(buf: bytearray, paper: tuple[int, int, int]) -> None:
    """Flip light and dark in place while keeping each colour's hue, then lift the dark to "paper".

    out = c + 255 - max(r, g, b) - min(r, g, b). White becomes black, black becomes white, a red
    stays red. A plain colour inversion would turn that red into cyan.
    """
    px = np.frombuffer(buf, dtype=np.uint8).reshape(-1, 4)
    rgb = px[:, :3].astype(np.int16)
    shift = 255 - rgb.max(axis=1, keepdims=True) - rgb.min(axis=1, keepdims=True)
    rgb = np.clip(rgb + shift, 0, 255)
    lift = np.array(paper, dtype=np.int16)
    px[:, :3] = (lift + rgb * (255 - lift) // 255).astype(np.uint8)


def _tint(buf: bytearray, tint: tuple[int, int, int]) -> None:
    px = np.frombuffer(buf, dtype=np.uint8).reshape(-1, 4)
    px[:, :3] = (px[:, :3].astype(np.uint16) * np.array(tint, dtype=np.uint16) // 255).astype(np.uint8)


class Grid(QAbstractScrollArea):
    state_changed = Signal(str, str)    # ".uno:Bold", "true"
    modified = Signal()
    dialog_message = Signal(str)        # a window the engine described
    engine_event = Signal(int, str)     # search results and the rest
    address_changed = Signal(str)       # "B4" or "B2:D9"
    formula_changed = Signal(str)       # what the cell under the cursor holds, as typed
    typing_changed = Signal(bool)       # a cell is being typed in
    sheet_changed = Signal()            # another sheet is on screen, or the sheets changed
    files_dropped = Signal(list)
    menu_wanted = Signal(QPoint, str)   # where, and "cell", "column" or "row"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.doc: lok.Document | None = None
        self.zoom = 1.0
        self.page_mode = theme.DEFAULT_PAGE_MODE
        self._tiles: OrderedDict[tuple[int, int], QImage] = OrderedDict()
        self._extent = (TILE * 4, TILE * 4)         # sheet pixels the scroll bars cover
        self.cursor: QRectF | None = None           # the cell the cursor is on, sheet pixels
        self.cell = (0, 0)                          # its row and column
        self.address = "A1"
        self._selection: list[QRectF] = []
        self._fill_handle: QRectF | None = None
        self._caret: QRectF | None = None           # the text cursor while a cell is typed in
        self._caret_on = True
        self.typing = False
        self._list_cell: tuple[int, int] | None = None      # the cursor's cell, when it has a drop-down list
        self.popup_at: QRect | None = None          # where the list the engine is about to send belongs, on the screen
        self._graphic: QRectF | None = None         # a selected chart or picture
        self._grab: dict | None = None
        self.freeze_cols = self.freeze_rows = 0     # how many are kept in place
        self._fx = self._fy = 0                     # and how many sheet pixels that is
        self._cols: list[tuple[str, int, int, int]] = []   # (letter, number, from, to) in view
        self._rows: list[tuple[str, int, int, int]] = []
        self._heads_for = None
        self._head_w = 44
        self._drag = ""                             # "cells", "cols", "rows", "colsize", "rowsize"
        self._drag_from = 0
        self._sizing: tuple[int, int, int] | None = None    # (number, start edge, now)
        self._follow = True
        self._set_scale()
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_InputMethodEnabled, True)
        self.setAcceptDrops(True)
        self.setAccessibleName("Sheet")
        self.viewport().setMouseTracking(True)
        self._pump = QTimer(self, interval=15, timeout=self.drain)
        self._blink = QTimer(self, interval=530, timeout=self._toggle_caret)
        self._composing = False

    # ---- the sheet ------------------------------------------------------------------

    def set_document(self, doc: lok.Document | None) -> None:
        self.doc = doc
        self.freeze_cols = self.freeze_rows = 0
        self.reset()
        if doc:
            self._tell_zoom()
            self._pump.start()
            self._blink.start()
        else:
            self._pump.stop()
            self._blink.stop()

    def reset(self) -> None:
        """Another sheet, or this one after a job in several steps: forget what was drawn."""
        self._tiles.clear()
        self._selection = []
        self._fill_handle = self._caret = self._graphic = self._grab = None
        self._heads_for = None
        self._drag = ""
        if self.typing:
            self.typing = False
            self.typing_changed.emit(False)
        if self.doc:
            self._grow()
        self._layout()
        self.viewport().update()

    def pause(self) -> None:
        self._pump.stop()

    def resume(self) -> None:
        if self.doc:
            self._pump.start()

    def set_page_mode(self, mode: str) -> None:
        if mode in theme.PAGE_MODES and mode != self.page_mode:
            self.page_mode = mode
            self._tiles.clear()
            self.viewport().update()

    def set_zoom(self, zoom: float) -> None:
        zoom = max(0.3, min(4.0, zoom))
        if abs(zoom - self.zoom) < 1e-3:
            return
        # Keep the same cell at the top left.
        fx, fy = self.horizontalScrollBar().value() / self.zoom, self.verticalScrollBar().value() / self.zoom
        self.zoom = zoom
        self._set_scale()
        self._tell_zoom()
        self._tiles.clear()
        self._heads_for = None
        if self.cursor is not None and self.doc:
            self._ask_cursor()
        self._grow()
        self._layout()
        self.horizontalScrollBar().setValue(int(fx * zoom))
        self.verticalScrollBar().setValue(int(fy * zoom))
        self._freeze_extent()
        self.viewport().update()

    def _set_scale(self) -> None:
        # Whole twips per tile, so neighbouring tiles meet without a seam.
        self._tile_twips = max(1, round(TILE * 1440 / (96 * self.zoom)))
        self.scale = TILE / self._tile_twips        # sheet pixels per twip

    def _tell_zoom(self) -> None:
        if self.doc:
            self.doc.client_zoom(TILE, self._tile_twips)

    def _ask_cursor(self) -> None:
        """Where the engine has the cell cursor (it only reports it by itself when it moves)."""
        try:
            nums = _ints(json.loads(self.doc.values(".uno:CellCursor") or "{}").get("commandValues", "") if self.doc else "")
        except ValueError:
            nums = []
        if len(nums) >= 4:
            self.cursor = self._px(nums[:4])
        if len(nums) >= 6:
            self.cell = (nums[5], nums[4])
            self.address = cells.name(*self.cell)
            self.address_changed.emit(self.address)
            self.viewport().update()

    def _px(self, r) -> QRectF:
        s = self.scale
        return QRectF(r[0] * s, r[1] * s, r[2] * s, r[3] * s)

    def _twips(self, x: float, y: float) -> tuple[int, int]:
        return int(x / self.scale), int(y / self.scale)

    def _room(self) -> tuple[int, int]:
        """The part of the viewport the cells have, after the headers."""
        return max(1, self.viewport().width() - self._head_w), max(1, self.viewport().height() - HEAD_H)

    def _grow(self) -> None:
        """The scroll bars cover the used part of the sheet and a screen beyond what is in view."""
        w, h = (v * self.scale for v in self.doc.size()) if self.doc else (0, 0)
        room_w, room_h = self._room()
        sx, sy = self.horizontalScrollBar().value(), self.verticalScrollBar().value()
        most_w, most_h = cells.MAX_COL * 20 * self.zoom, cells.MAX_ROW * 12 * self.zoom
        self._extent = (int(min(most_w, max(w + room_w // 2, sx + room_w * 2, self._extent[0] if sx else 0))),
                        int(min(most_h, max(h + room_h // 2, sy + room_h * 2, self._extent[1] if sy else 0))))

    def _layout(self) -> None:
        room_w, room_h = self._room()
        for bar, extent, room, frozen in ((self.horizontalScrollBar(), self._extent[0], room_w, self._fx), (self.verticalScrollBar(), self._extent[1], room_h, self._fy)):
            bar.setRange(0, max(0, extent - room))
            bar.setPageStep(max(20, room - frozen))
            bar.setSingleStep(40)
        if self.doc:
            sx, sy = self._twips(self.horizontalScrollBar().value(), self.verticalScrollBar().value())
            self.doc.set_visible_area(sx, sy, *self._twips(room_w, room_h))

    # ---- where things are -----------------------------------------------------------

    def _offsets(self) -> tuple[int, int]:
        return self.horizontalScrollBar().value(), self.verticalScrollBar().value()

    def _view_x(self, x: float) -> float:
        return self._head_w + x - (0 if x < self._fx else self._offsets()[0])

    def _view_y(self, y: float) -> float:
        return HEAD_H + y - (0 if y < self._fy else self._offsets()[1])

    def _sheet_x(self, vx: float) -> float:
        x = vx - self._head_w
        return x if x < self._fx else x + self._offsets()[0]

    def _sheet_y(self, vy: float) -> float:
        y = vy - HEAD_H
        return y if y < self._fy else y + self._offsets()[1]

    def _panes(self) -> list[tuple[QRect, int, int]]:
        """The up to four parts of the view: (where on screen, how far its cells are scrolled)."""
        vw, vh = self.viewport().width(), self.viewport().height()
        sx, sy = self._offsets()
        xs = ([(self._head_w, self._head_w + self._fx, 0)] if self._fx else []) + [(self._head_w + self._fx, vw, sx)]
        ys = ([(HEAD_H, HEAD_H + self._fy, 0)] if self._fy else []) + [(HEAD_H + self._fy, vh, sy)]
        return [(QRect(x0, y0, max(0, x1 - x0), max(0, y1 - y0)), ox, oy) for (x0, x1, ox) in xs for (y0, y1, oy) in ys]

    def _to_view(self, r: QRectF) -> QRectF:
        """A sheet rectangle on screen (for one that lies inside a single pane)."""
        return QRectF(self._view_x(r.x()), self._view_y(r.y()), r.width(), r.height())

    def cursor_on_screen(self) -> QRect:
        """Where the cell cursor is, in this widget's coordinates: for windows that open beside it."""
        r = self._to_view(self.cursor) if self.cursor is not None else QRectF(self._head_w, HEAD_H, 80, 20)
        return r.toAlignedRect()

    # ---- headers --------------------------------------------------------------------

    def _read_heads(self) -> None:
        """Ask the engine where the columns and rows in view begin and end."""
        sx, sy = self._offsets()
        room_w, room_h = self._room()
        key = (sx, sy, room_w, room_h, self._fx, self._fy, self.zoom, self.doc.part() if self.doc else -1)
        if key == self._heads_for or not self.doc:
            return
        self._heads_for = key

        def ask(x, y, w, h):
            tx, ty = self._twips(x, y)
            tw, th = self._twips(w, h)
            try:
                return json.loads(self.doc.values(f".uno:ViewRowColumnHeaders?x={tx}&y={ty}&width={max(1, tw)}&height={max(1, th)}") or "{}")
            except ValueError:
                return {}

        def spans(items) -> list[tuple[str, int, int, int]]:
            # The first entry says how many came before and where the first one starts.
            out = []
            if not items:
                return out
            try:
                number, start = int(items[0].get("text", 0)), int(items[0].get("size", 0))
            except (TypeError, ValueError):
                return out
            for item in items[1:]:
                end = int(item.get("size", start))
                out.append((str(item.get("text", "")), number, start, end))
                number, start = number + 1, end
            return out

        main = ask(self._fx + sx, self._fy + sy, room_w, room_h)
        cols, rows = spans(main.get("columns")), spans(main.get("rows"))
        if self._fx or self._fy:
            kept = ask(0, 0, max(self._fx, 1), max(self._fy, 1))
            cols = [c for c in spans(kept.get("columns")) if c[1] < self.freeze_cols] + [c for c in cols if c[1] >= self.freeze_cols]
            rows = [r for r in spans(kept.get("rows")) if r[1] < self.freeze_rows] + [r for r in rows if r[1] >= self.freeze_rows]
        self._cols, self._rows = cols, rows
        digits = max([len(r[0]) for r in rows] or [1])
        head_w = max(36, 16 + digits * 8)
        if head_w != self._head_w:
            self._head_w = head_w
            self._heads_for = None
            self._layout()

    def _freeze_extent(self) -> None:
        """How many sheet pixels the rows and columns kept in place take."""
        fx = fy = 0
        if self.doc and (self.freeze_cols or self.freeze_rows):
            try:
                said = json.loads(self.doc.values(".uno:ViewRowColumnHeaders?x=0&y=0&width=400000&height=400000") or "{}")
            except ValueError:
                said = {}
            cols, rows = said.get("columns") or [], said.get("rows") or []
            if self.freeze_cols and len(cols) > self.freeze_cols:
                fx = int(cols[self.freeze_cols].get("size", 0))
            if self.freeze_rows and len(rows) > self.freeze_rows:
                fy = int(rows[self.freeze_rows].get("size", 0))
        room_w, room_h = self._room()
        # A frozen part bigger than the window would leave nothing to scroll: then it isn't kept.
        fx, fy = (fx if fx < room_w * 0.8 else 0), (fy if fy < room_h * 0.8 else 0)
        if (fx, fy) != (self._fx, self._fy):
            self._fx, self._fy = fx, fy
            self._heads_for = None
            self._layout()
            self.viewport().update()

    def set_freeze(self, rows: int, cols: int) -> None:
        if (rows, cols) != (self.freeze_rows, self.freeze_cols):
            self.freeze_rows, self.freeze_cols = max(0, rows), max(0, cols)
            self._freeze_extent()

    def _col_at(self, vx: float) -> tuple[int, bool, int] | None:
        """(column number, whether the pointer is on its right edge, that edge) under a view x."""
        x = self._sheet_x(vx)
        for _, number, start, end in self._cols:
            if abs(x - end) <= GRAB and end > start:
                return number, True, end
        for _, number, start, end in self._cols:
            if start <= x < end:
                return number, False, end
        return None

    def _row_at(self, vy: float) -> tuple[int, bool, int] | None:
        y = self._sheet_y(vy)
        for _, number, start, end in self._rows:
            if abs(y - end) <= GRAB and end > start:
                return number, True, end
        for _, number, start, end in self._rows:
            if start <= y < end:
                return number, False, end
        return None

    # ---- engine events --------------------------------------------------------------

    def drain(self) -> None:
        if not self.doc:
            return
        dirty = False
        part = self.doc.part()
        for kind, payload in self.doc.events():
            if kind == lok.INVALIDATE_TILES:
                nums = _ints(payload)
                if len(nums) >= 5 and nums[4] != part:
                    continue
                if len(nums) >= 4 and "EMPTY" not in payload:
                    self._drop_tiles(*nums[:4])
                else:
                    self._tiles.clear()
                dirty = True
                self.modified.emit()
            elif kind == lok.CELL_CURSOR:
                nums = _ints(payload)
                if len(nums) >= 6:
                    self.cursor = self._px(nums[:4])
                    self.cell = (nums[5], nums[4])
                    if self._follow and not self._drag:
                        self._keep_visible(self.cursor)
                    dirty = True
            elif kind == lok.TEXT_SELECTION:
                nums = _ints(payload)
                self._selection = [self._px(nums[i:i + 4]) for i in range(0, len(nums) - 3, 4)]
                dirty = True
            elif kind == lok.CELL_AUTO_FILL_AREA:
                nums = _ints(payload)
                self._fill_handle = self._px(nums[:4]) if len(nums) >= 4 else None
                dirty = True
            elif kind == lok.INVALIDATE_VISIBLE_CURSOR:
                nums = _ints(payload.partition("{")[0])
                if len(nums) >= 4:
                    self._caret = self._px(nums[:4])
                    self._caret_on = True
                    self._blink.start()
                    dirty = True
            elif kind == lok.CURSOR_VISIBLE:
                self._set_typing(payload.strip() == "true")
                dirty = True
            elif kind == lok.CONTEXT_CHANGED:
                self._set_typing(payload.strip().endswith("EditCell"))
            elif kind == lok.CELL_ADDRESS:
                self.address = payload.strip()
                self.address_changed.emit(self.address)
            elif kind == lok.CELL_FORMULA:
                self.formula_changed.emit(payload)
            elif kind == lok.GRAPHIC_SELECTION:
                nums = _ints(payload.partition("{")[0])
                self._graphic = self._px(nums[:4]) if len(nums) >= 4 and "EMPTY" not in payload else None
                self._grab = None
                dirty = True
                self.engine_event.emit(kind, payload)
            elif kind == lok.INVALIDATE_HEADER:
                self._heads_for = None
                self._freeze_extent()
                dirty = True
            elif kind == lok.DOCUMENT_SIZE_CHANGED:
                self._grow()
                self._layout()
                dirty = True
            elif kind == lok.SET_PART:
                self.reset()
                self.sheet_changed.emit()
                part = self.doc.part()
            elif kind == lok.VALIDITY_LIST_BUTTON:
                nums = _ints(payload)
                if len(nums) >= 3:
                    if nums[2]:
                        self._list_cell = (nums[1], nums[0])
                    elif self._list_cell == (nums[1], nums[0]):
                        self._list_cell = None
                    dirty = True
            elif kind == lok.JSDIALOG:
                self._dialog(payload)
            elif kind == lok.STATE_CHANGED:
                name, sep, value = payload.partition("=")
                if sep and not payload.lstrip().startswith("{"):
                    if name in (".uno:FreezePanesColumn", ".uno:FreezePanesRow"):
                        self._freeze_said(name, value)
                    self.state_changed.emit(name, value)
            else:
                self.engine_event.emit(kind, payload)
            if not self.doc:            # a slot closed the workbook
                return
        if dirty:
            self.viewport().update()

    def _dialog(self, payload: str) -> None:
        # The engine also keeps its own formula bar and name box up to date this way.
        head = payload[:60]
        if '"formulabar"' in head:
            try:
                data = json.loads(payload).get("data") or {}
            except ValueError:
                return
            if data.get("action_type") == "setText":
                self.formula_changed.emit(data.get("text", ""))
        elif '"addressinputfield"' in head:
            pass                        # CELL_ADDRESS says the same
        else:
            self.dialog_message.emit(payload)

    def _freeze_said(self, name: str, value: str) -> None:
        nums = _ints(value.replace("/", ","))
        if not nums or (len(nums) > 1 and self.doc and nums[1] != self.doc.part()):
            return
        if name.endswith("Column"):
            self.set_freeze(self.freeze_rows, nums[0])
        else:
            self.set_freeze(nums[0], self.freeze_cols)

    def _set_typing(self, on: bool) -> None:
        if on != self.typing:
            self.typing = on
            if not on:
                self._caret = None
            self.typing_changed.emit(on)

    def _drop_tiles(self, x: int, y: int, w: int, h: int) -> None:
        t = self._tile_twips
        for key in [k for k in self._tiles if k[0] * t < x + w and (k[0] + 1) * t > x and k[1] * t < y + h and (k[1] + 1) * t > y]:
            del self._tiles[key]

    def _keep_visible(self, r: QRectF) -> None:
        room_w, room_h = self._room()
        for bar, start, size, frozen, room in ((self.horizontalScrollBar(), r.x(), r.width(), self._fx, room_w), (self.verticalScrollBar(), r.y(), r.height(), self._fy, room_h)):
            if start < frozen:
                continue                # in the part that is kept in place: always in view
            value, shown = bar.value(), room - frozen
            want = value
            if start - frozen < value:
                want = int(start - frozen)
            elif start + size - frozen > value + shown:
                want = int(start + size - frozen - shown) + (0 if size > shown else 6)
            if want != value:
                if want > bar.maximum():
                    self._extent = (max(self._extent[0], int(r.right() + room_w * 2)), self._extent[1]) if bar is self.horizontalScrollBar() \
                        else (self._extent[0], max(self._extent[1], int(r.bottom() + room_h * 2)))
                    self._layout()
                bar.setValue(max(0, want))

    def _toggle_caret(self) -> None:
        self._caret_on = not self._caret_on
        if self._caret is not None and self.typing:
            self.viewport().update()

    # ---- painting -------------------------------------------------------------------

    def _tile(self, i: int, j: int) -> QImage:
        key = (i, j)
        img = self._tiles.get(key)
        if img is not None:
            self._tiles.move_to_end(key)
            return img
        dpr = self.devicePixelRatioF()
        px, t = round(TILE * dpr), self._tile_twips
        buf = self.doc.paint(px, px, i * t, j * t, t, t)
        mode = theme.PAGE_MODES[self.page_mode]
        if mode["invert"]:
            paper = QColor(mode["paper"])
            # The engine hands over BGRA or RGBA; the lift is given in the same order.
            lift = (paper.blue(), paper.green(), paper.red()) if self.doc.bgra else (paper.red(), paper.green(), paper.blue())
            _flip_lightness(buf, lift)
        elif mode["tint"]:
            tint = QColor(mode["tint"])
            _tint(buf, (tint.blue(), tint.green(), tint.red()) if self.doc.bgra else (tint.red(), tint.green(), tint.blue()))
        img = QImage(buf, px, px, px * 4, QImage.Format_ARGB32_Premultiplied).copy()
        if not self.doc.bgra:
            img = img.rgbSwapped()
        img.setDevicePixelRatio(dpr)
        self._tiles[key] = img
        while len(self._tiles) > CACHE_TILES:
            self._tiles.popitem(last=False)
        return img

    def paintEvent(self, event) -> None:
        p = QPainter(self.viewport())
        p.fillRect(event.rect(), QColor(theme.VIEW_BG))
        if not self.doc:
            return
        self._read_heads()
        night = theme.PAGE_MODES[self.page_mode]["invert"]
        mark = QColor(theme.GREEN)
        for clip, ox, oy in self._panes():
            if clip.isEmpty():
                continue
            p.save()
            p.setClipRect(clip)
            left, top = clip.left() - self._head_w + ox, clip.top() - HEAD_H + oy          # sheet pixels at the pane's corner
            for j in range(top // TILE, (top + clip.height()) // TILE + 1):
                for i in range(left // TILE, (left + clip.width()) // TILE + 1):
                    p.drawImage(QPoint(self._head_w + i * TILE - ox, HEAD_H + j * TILE - oy), self._tile(i, j))
            p.translate(self._head_w - ox, HEAD_H - oy)
            if self._selection:
                fill = QColor(theme.GREEN if night else "#1f8f4e")
                fill.setAlpha(46)
                for r in self._selection:
                    p.fillRect(r, fill)
                    if len(self._selection) == 1 and (self.cursor is None or r != self.cursor):
                        p.setPen(QPen(mark, 1))
                        p.drawRect(r.adjusted(0, 0, -1, -1))
            if self.cursor is not None:
                p.setPen(QPen(mark, 2))
                p.setBrush(Qt.NoBrush)
                p.drawRect(self.cursor.adjusted(0, 0, -1, -1))
            if self._fill_handle is not None and not self.typing:
                c = self._fill_handle.center()
                p.fillRect(QRectF(c.x() - 4, c.y() - 4, 7, 7), QColor(theme.PANEL_BG))
                p.fillRect(QRectF(c.x() - 3, c.y() - 3, 5, 5), mark)
            arrow = self._list_arrow()
            if arrow is not None:
                p.setRenderHint(QPainter.Antialiasing)
                p.setPen(Qt.NoPen)
                p.setBrush(mark)
                p.drawRoundedRect(arrow, 3, 3)
                p.setPen(QPen(QColor(theme.PANEL_BG), 1.8))
                c = arrow.center()
                p.drawPolyline([QPointF(c.x() - 3.5, c.y() - 1.8), QPointF(c.x(), c.y() + 1.9), QPointF(c.x() + 3.5, c.y() - 1.8)])
                p.setRenderHint(QPainter.Antialiasing, False)
            if self._caret is not None and self.typing and self._caret_on and self.hasFocus():
                c = self._caret
                p.fillRect(QRectF(c.x(), c.y(), max(1.6, c.width()), c.height()), QColor("#e8ebf0" if night else "#101216"))
            if self._graphic is not None:
                self._paint_frame(p)
            p.restore()
        self._paint_heads(p)

    def _list_arrow(self) -> QRectF | None:
        """The button that opens a cell's drop-down list, inside the cell at its right, in sheet pixels."""
        if self._list_cell is None or self._list_cell != self.cell or self.cursor is None or self.typing:
            return None
        side = min(18.0, self.cursor.height() - 3, self.cursor.width() - 3)
        return QRectF(self.cursor.right() - side - 2, self.cursor.bottom() - side - 2, side, side) if side >= 8 else None

    def open_list(self) -> bool:
        """Show the drop-down list of the cell the cursor is on. False if it has none."""
        if not self.doc or self._list_cell is None or self._list_cell != self.cell:
            return False
        r = self.cursor_on_screen()
        self.popup_at = QRect(self.viewport().mapToGlobal(r.topLeft()), r.size())
        self.doc.command(".uno:DataSelect")
        return True

    def _paint_frame(self, p: QPainter) -> None:
        box = self._grab["now"] if self._grab else self._graphic
        p.setPen(QPen(QColor(theme.ACCENT), 1.4))
        p.setBrush(Qt.NoBrush)
        p.drawRect(box)
        p.setPen(QPen(QColor(theme.PANEL_BG), 1))
        p.setBrush(QColor(theme.ACCENT))
        for h in self._handles(box):
            p.drawRect(h)

    @staticmethod
    def _handles(box: QRectF) -> list[QRectF]:
        xs, ys = (box.left(), box.center().x(), box.right()), (box.top(), box.center().y(), box.bottom())
        points = [(xs[i], ys[j]) for j in range(3) for i in range(3) if (i, j) != (1, 1)]
        return [QRectF(x - HANDLE / 2, y - HANDLE / 2, HANDLE, HANDLE) for x, y in points]

    def _paint_heads(self, p: QPainter) -> None:
        vw, vh = self.viewport().width(), self.viewport().height()
        face, edge, text, lit = QColor(theme.STATUS_BG), QColor(theme.PANEL_EDGE), QColor(theme.DIM), QColor(theme.GREEN)
        chosen = QColor(theme.SELECT_BG)
        font = QFont(self.font())
        font.setPixelSize(11)
        p.setFont(font)
        sel = self._selection or ([self.cursor] if self.cursor is not None else [])
        p.fillRect(QRect(0, 0, vw, HEAD_H), face)
        p.fillRect(QRect(0, 0, self._head_w, vh), face)
        for across in (True, False):
            for label, number, start, end in (self._cols if across else self._rows):
                frozen = number < (self.freeze_cols if across else self.freeze_rows) and (self._fx if across else self._fy)
                a = (self._view_x(start) if across else self._view_y(start))
                size = end - start
                low = (self._head_w + (0 if frozen else self._fx)) if across else (HEAD_H + (0 if frozen else self._fy))
                if size <= 0 or a + size <= low or a > (vw if across else vh):
                    continue
                box = QRectF(a, 0, size, HEAD_H) if across else QRectF(0, a, self._head_w, size)
                p.save()
                p.setClipRect(QRectF(low, 0, vw, HEAD_H) if across else QRectF(0, low, self._head_w, vh))
                on = any((r.left() < end and r.right() > start) if across else (r.top() < end and r.bottom() > start) for r in sel)
                if on:
                    p.fillRect(box, chosen)
                p.setPen(lit if on else text)
                p.drawText(box, Qt.AlignCenter, label)
                p.setPen(QPen(edge, 1))
                if across:
                    p.drawLine(QPointF(a + size - 0.5, 4), QPointF(a + size - 0.5, HEAD_H - 4))
                else:
                    p.drawLine(QPointF(6, a + size - 0.5), QPointF(self._head_w - 6, a + size - 0.5))
                p.restore()
        p.fillRect(QRect(0, 0, self._head_w, HEAD_H), face)
        p.setPen(QPen(edge, 1))
        p.drawLine(0, HEAD_H - 1, vw, HEAD_H - 1)
        p.drawLine(self._head_w - 1, 0, self._head_w - 1, vh)
        # Where the rows and columns kept in place end: a white line, the suite's mark for structure.
        p.setPen(QPen(QColor("#c9ced8"), 1))
        if self._fx:
            p.drawLine(self._head_w + self._fx, 0, self._head_w + self._fx, vh)
        if self._fy:
            p.drawLine(0, HEAD_H + self._fy, vw, HEAD_H + self._fy)
        if self._sizing:
            p.setPen(QPen(lit, 1, Qt.DashLine))
            if self._drag == "colsize":
                x = self._view_x(self._sizing[2])
                p.drawLine(QPointF(x, 0), QPointF(x, vh))
            else:
                y = self._view_y(self._sizing[2])
                p.drawLine(QPointF(0, y), QPointF(vw, y))

    def resizeEvent(self, event) -> None:
        self._grow()
        self._layout()
        self._freeze_extent()
        super().resizeEvent(event)

    def scrollContentsBy(self, dx: int, dy: int) -> None:
        bar_x, bar_y = self.horizontalScrollBar(), self.verticalScrollBar()
        if bar_x.value() >= bar_x.maximum() - 2 or bar_y.value() >= bar_y.maximum() - 2:
            self._grow()                # at the end: there is always more sheet
        self._layout()
        self.viewport().update()

    # ---- keys -----------------------------------------------------------------------

    @staticmethod
    def _mods(event) -> int:
        m, out = event.modifiers(), 0
        if m & Qt.ShiftModifier:
            out |= SHIFT
        if m & Qt.ControlModifier:
            out |= CTRL
        if m & Qt.AltModifier:
            out |= ALT
        return out

    def keyPressEvent(self, event) -> None:
        if not self.doc:
            return
        key, mods, text = event.key(), self._mods(event), event.text()
        self._follow = True
        if mods & CTRL and not mods & ALT:
            if key == Qt.Key_C or key == Qt.Key_Insert:
                return self.copy()
            if key == Qt.Key_X:
                return self.cut()
            if key == Qt.Key_V:
                return self.paste_plain() if mods & SHIFT else self.paste()
            if key == Qt.Key_Space:
                return self.select_columns(self.cell[1], self.cell[1])
        if mods == SHIFT and key == Qt.Key_Insert:
            return self.paste()
        if mods == SHIFT and key == Qt.Key_Delete:
            return self.cut()
        if mods == SHIFT and key == Qt.Key_Space and not self.typing:
            return self.select_rows(self.cell[0], self.cell[0])
        if key in (Qt.Key_Return, Qt.Key_Enter) and mods & (ALT | CTRL) and self.typing:
            return self.doc.key(13, 1280 | CTRL)        # a new line inside the cell
        if key == Qt.Key_Backspace and not self.typing and not mods:
            # In the engine this key opens a window of choices. Here it empties the cell, as people expect.
            return self.doc.command(".uno:ClearContents")
        if key == Qt.Key_Down and mods == ALT and self.open_list():
            return
        if key == Qt.Key_F2 and not mods:
            return self.doc.key(0, 769)
        held = mods & (CTRL | ALT)
        if key == Qt.Key_Escape and not held:
            code = _KEYS[key]
        elif key in _MOVING and not held:
            code = _KEYS[key]
        elif key in _CTRL_MOVES and mods & CTRL and not mods & ALT:
            code = _KEYS[key]
        elif held:
            # A shortcut. The window's own (Ctrl+B, Ctrl+S...) never get here, and the engine's are
            # not wanted: some of them end the program (Doc-Docs' DECISIONS D50).
            return event.ignore()
        elif Qt.Key_A <= key <= Qt.Key_Z:
            code = 512 + key - Qt.Key_A
        elif Qt.Key_0 <= key <= Qt.Key_9:
            code = 256 + key - Qt.Key_0
        else:
            code = 0
        char = ord(text[0]) if text and text.isprintable() and not mods & CTRL else 0
        if key in (Qt.Key_Return, Qt.Key_Enter):
            char = 13
        elif key in (Qt.Key_Tab, Qt.Key_Backtab):
            char = 9
        if not code and not char:
            return super().keyPressEvent(event)
        if char > 0xFFFF or len(text) > 1:
            return self.doc.commit(text)        # one key event holds one 16-bit unit; an emoji is two
        self.doc.key(char, code | mods)

    def focusNextPrevChild(self, _next: bool) -> bool:
        return False                    # Tab belongs to the sheet: it goes to the next cell

    def inputMethodEvent(self, event) -> None:
        if not self.doc:
            return
        commit, draft = event.commitString(), event.preeditString()
        if commit:
            self.doc.commit(commit)
            self._composing = False
        elif self._composing and not draft:
            self.doc.compose("")
            self.doc.commit()
            self._composing = False
        if draft:
            self.doc.compose(draft)
            self._composing = True
        event.accept()

    def inputMethodQuery(self, query):
        if query == Qt.ImCursorRectangle:
            return self.cursor_on_screen()
        return super().inputMethodQuery(query)

    # ---- selecting whole rows and columns -------------------------------------------

    def select_columns(self, a: int, b: int) -> None:
        a, b = sorted((max(0, a), min(cells.MAX_COL - 1, b)))
        self.go(f"{cells.col_name(a)}1:{cells.col_name(b)}{cells.MAX_ROW}", follow=False)

    def select_rows(self, a: int, b: int) -> None:
        a, b = sorted((max(0, a), min(cells.MAX_ROW - 1, b)))
        self.go(f"A{a + 1}:{cells.col_name(cells.MAX_COL - 1)}{b + 1}", follow=False)

    def go(self, where: str, follow: bool = True) -> None:
        if self.doc:
            self._follow = follow
            self.doc.command(".uno:GoToCell", json.dumps({"ToPoint": {"type": "string", "value": where}}))

    def selected_range(self) -> tuple[int, int, int, int]:
        """(first row, first column, last row, last column) of what is selected."""
        try:
            return cells.parse_range(self.address)
        except ValueError:
            return self.cell[0], self.cell[1], self.cell[0], self.cell[1]

    # ---- mouse ----------------------------------------------------------------------

    def _button(self, event) -> int:
        return {Qt.LeftButton: 1, Qt.RightButton: 4}.get(event.button(), 2)

    def _zone(self, pos) -> str:
        if pos.x() < self._head_w and pos.y() < HEAD_H:
            return "corner"
        if pos.y() < HEAD_H:
            return "cols"
        if pos.x() < self._head_w:
            return "rows"
        return "cells"

    def _post(self, kind: int, pos, count: int = 1, button: int = 1, mods: int = 0) -> None:
        x, y = self._twips(max(0.0, self._sheet_x(pos.x())), max(0.0, self._sheet_y(pos.y())))
        self.doc.mouse(kind, x, y, count, button, mods)

    def _on_graphic(self, pos) -> str:
        if self._graphic is None:
            return ""
        at = QPointF(self._sheet_x(pos.x()), self._sheet_y(pos.y()))
        for i, h in enumerate(self._handles(self._graphic)):
            if h.adjusted(-3, -3, 3, 3).contains(at):
                return str(i)
        return "inside" if self._graphic.contains(at) else ""

    def mousePressEvent(self, event) -> None:
        if not self.doc:
            return
        self.setFocus()
        pos, zone = event.position(), self._zone(event.position())
        shift = bool(event.modifiers() & Qt.ShiftModifier)
        right = event.button() == Qt.RightButton
        if zone == "corner":
            return self.doc.command(".uno:SelectAll")
        if zone in ("cols", "rows"):
            found = self._col_at(pos.x()) if zone == "cols" else self._row_at(pos.y())
            if not found:
                return
            number, on_edge, edge = found
            if on_edge and not right:
                self._drag = "colsize" if zone == "cols" else "rowsize"
                start = next(s for _, n, s, e in (self._cols if zone == "cols" else self._rows) if n == number)
                self._sizing = (number, start, edge)
                return
            r = self.selected_range()
            whole = (r[0] == 0 and r[2] == cells.MAX_ROW - 1) if zone == "cols" else (r[1] == 0 and r[3] == cells.MAX_COL - 1)
            inside = whole and ((r[1] <= number <= r[3]) if zone == "cols" else (r[0] <= number <= r[2]))
            if right and inside:
                return                      # keep what is selected; the menu comes on release
            self._drag_from = (self.cell[1] if zone == "cols" else self.cell[0]) if shift else number
            (self.select_columns if zone == "cols" else self.select_rows)(self._drag_from, number)
            self._drag = "" if right else zone
            return
        if event.button() == Qt.LeftButton and self._graphic is not None and not shift:
            on = self._on_graphic(pos)
            if on.isdigit():
                at = QPointF(self._sheet_x(pos.x()), self._sheet_y(pos.y()))
                self._grab = {"on": on, "from": self._handles(self._graphic)[int(on)].center(), "press": at, "box": QRectF(self._graphic), "now": QRectF(self._graphic)}
                return
        arrow = self._list_arrow()
        if event.button() == Qt.LeftButton and arrow is not None and arrow.contains(QPointF(self._sheet_x(pos.x()), self._sheet_y(pos.y()))):
            self.open_list()
            return
        if right:
            # A right-click outside what is selected moves the cursor there first, as everywhere.
            at = QPointF(self._sheet_x(pos.x()), self._sheet_y(pos.y()))
            if not any(r.contains(at) for r in (self._selection or ([self.cursor] if self.cursor is not None else []))):
                self._follow = False
                self._post(lok.MOUSE_DOWN, pos)
                self._post(lok.MOUSE_UP, pos)
            return
        self._follow = False
        self._post(lok.MOUSE_DOWN, pos, 1, self._button(event), self._mods(event))
        self._drag = "cells"

    def mouseDoubleClickEvent(self, event) -> None:
        if not self.doc or event.button() != Qt.LeftButton:
            return
        pos, zone = event.position(), self._zone(event.position())
        if zone == "cols":
            found = self._col_at(pos.x())
            if found and found[1]:          # the line between two columns: fit to what the column holds
                self.select_columns(found[0], found[0])
                self.doc.command(".uno:SetOptimalColumnWidthDirect")
            return
        if zone == "rows":
            found = self._row_at(pos.y())
            if found and found[1]:
                self.select_rows(found[0], found[0])
                self.doc.command(".uno:SetOptimalRowHeightDirect")
            return
        if zone == "cells":
            self._post(lok.MOUSE_DOWN, pos, 2, 1, self._mods(event))
            self._post(lok.MOUSE_UP, pos, 2, 1, self._mods(event))

    def mouseMoveEvent(self, event) -> None:
        pos = event.position()
        if self._grab:
            self._resize_graphic(QPointF(self._sheet_x(pos.x()), self._sheet_y(pos.y())))
            return self.viewport().update()
        if self._drag in ("colsize", "rowsize") and self._sizing:
            number, start, _ = self._sizing
            now = self._sheet_x(pos.x()) if self._drag == "colsize" else self._sheet_y(pos.y())
            self._sizing = (number, start, int(max(start + 3, now)))
            return self.viewport().update()
        if self._drag == "cols":
            found = self._col_at(pos.x())
            if found:
                self.select_columns(self._drag_from, found[0])
            return
        if self._drag == "rows":
            found = self._row_at(pos.y())
            if found:
                self.select_rows(self._drag_from, found[0])
            return
        if self._drag == "cells" and self.doc:
            self._edge_scroll(pos)
            return self._post(lok.MOUSE_MOVE, pos, 1, 1, self._mods(event))
        if not event.buttons():
            zone = self._zone(pos)
            shape = Qt.ArrowCursor
            if zone == "cols":
                found = self._col_at(pos.x())
                shape = Qt.SplitHCursor if found and found[1] else Qt.ArrowCursor
            elif zone == "rows":
                found = self._row_at(pos.y())
                shape = Qt.SplitVCursor if found and found[1] else Qt.ArrowCursor
            elif zone == "cells":
                on = self._on_graphic(pos)
                shape = {"0": Qt.SizeFDiagCursor, "7": Qt.SizeFDiagCursor, "2": Qt.SizeBDiagCursor, "5": Qt.SizeBDiagCursor, "1": Qt.SizeVerCursor,
                         "6": Qt.SizeVerCursor, "3": Qt.SizeHorCursor, "4": Qt.SizeHorCursor, "inside": Qt.SizeAllCursor}.get(on, Qt.ArrowCursor)
                if not on and self._fill_handle is not None:
                    at = QPointF(self._sheet_x(pos.x()), self._sheet_y(pos.y()))
                    if self._fill_handle.adjusted(-3, -3, 3, 3).contains(at):
                        shape = Qt.CrossCursor
            self.viewport().setCursor(shape)

    def _edge_scroll(self, pos) -> None:
        """Dragging a selection past the edge of the window scrolls the sheet along."""
        vw, vh = self.viewport().width(), self.viewport().height()
        for bar, at, low, high in ((self.horizontalScrollBar(), pos.x(), self._head_w + self._fx, vw), (self.verticalScrollBar(), pos.y(), HEAD_H + self._fy, vh)):
            if at > high - 12:
                bar.setValue(bar.value() + 24)
            elif at < low + 6 and bar.value() > 0:
                bar.setValue(bar.value() - 24)

    def _resize_graphic(self, at: QPointF) -> None:
        g, box = self._grab, self._grab["box"]
        d = at - g["press"]
        i = int(g["on"])
        i += i >= 4                     # 3 x 3 without the middle
        col, row = i % 3 - 1, i // 3 - 1
        w, h = max(12.0, box.width() + col * d.x()), max(12.0, box.height() + row * d.y())
        now = QRectF(box.left() if col >= 0 else box.right() - w, box.top() if row >= 0 else box.bottom() - h, w, h)
        g["now"] = now
        g["to"] = QPointF((now.left(), now.center().x(), now.right())[col + 1], (now.top(), now.center().y(), now.bottom())[row + 1])

    def mouseReleaseEvent(self, event) -> None:
        if not self.doc:
            return
        pos, drag = event.position(), self._drag
        self._drag = ""
        if self._grab:
            g, self._grab = self._grab, None
            if g.get("to") is not None:
                self.doc.graphic(0, *self._twips(g["from"].x(), g["from"].y()))
                self.doc.graphic(1, *self._twips(g["to"].x(), g["to"].y()))
            return self.viewport().update()
        if drag in ("colsize", "rowsize") and self._sizing:
            number, start, now = self._sizing
            self._sizing = None
            size = max(3, now - start)
            hundredths_mm = int(size / self.scale * 2540 / 1440)
            if drag == "colsize":
                self.doc.command(".uno:ColumnWidth", json.dumps({"ColumnWidth": {"type": "long", "value": str(hundredths_mm)}, "Column": {"type": "long", "value": str(number + 1)}}))
            else:
                self.doc.command(".uno:RowHeight", json.dumps({"RowHeight": {"type": "long", "value": str(hundredths_mm)}, "Row": {"type": "long", "value": str(number + 1)}}))
            self._heads_for = None
            return self.viewport().update()
        if event.button() == Qt.RightButton:
            zone = self._zone(pos)
            if zone != "corner":
                self.menu_wanted.emit(pos.toPoint(), {"cols": "column", "rows": "row"}.get(zone, "cell"))
            return
        if drag == "cells":
            self._post(lok.MOUSE_UP, pos, 1, self._button(event), self._mods(event))

    def wheelEvent(self, event) -> None:
        if event.modifiers() & Qt.ControlModifier:
            self.set_zoom(round(self.zoom * (1.1 if event.angleDelta().y() > 0 else 1 / 1.1), 2))
            self.zoom_changed()
        elif event.modifiers() & Qt.ShiftModifier:
            bar = self.horizontalScrollBar()
            bar.setValue(bar.value() - event.angleDelta().y())
        else:
            super().wheelEvent(event)

    def zoom_changed(self) -> None:     # replaced by the window
        pass

    def contextMenuEvent(self, event) -> None:
        # Right-clicks are handled in mouseReleaseEvent; this is the Menu key and Shift+F10.
        if self.doc and event.reason() == QContextMenuEvent.Keyboard:
            self.menu_wanted.emit(self.cursor_on_screen().bottomLeft(), "cell")
        event.accept()

    def dragEnterEvent(self, event) -> None:
        if any(u.isLocalFile() for u in event.mimeData().urls()):
            event.acceptProposedAction()

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, event) -> None:
        self.files_dropped.emit([u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()])
        event.acceptProposedAction()

    def focusInEvent(self, event) -> None:
        self.viewport().update()
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:
        self.viewport().update()
        super().focusOutEvent(event)

    # ---- clipboard ------------------------------------------------------------------

    # Copying puts two forms on the desktop's clipboard (a table for other programs, plain text
    # with tabs for everything else), plus a marker. Pasting something that carries the current
    # marker uses the engine's own copy, which keeps formulas and formats.

    _copies = 0

    def _stamp(self) -> bytes:
        return f"{id(self)}-{self._copies}".encode()

    def copy(self) -> None:
        if not self.doc:
            return
        text = self.doc.selection()
        data = QMimeData()
        if text:
            rich = self.doc.selection("text/html")
            if rich:
                data.setHtml(rich)
            # One cell: without the line end the engine adds, so it pastes cleanly into a sentence.
            data.setText(text[:-1] if text.endswith("\n") and "\t" not in text and text.count("\n") == 1 else text)
        self.doc.command(".uno:Copy")
        self._copies += 1
        data.setData(MARKER, self._stamp())
        QGuiApplication.clipboard().setMimeData(data)

    def cut(self) -> None:
        if not self.doc:
            return
        if self.typing:
            self.copy()
            return self.doc.key(0, 1286)
        text = self.doc.selection()
        data = QMimeData()
        if text:
            data.setText(text)
        self.doc.command(".uno:Cut")
        self._copies += 1
        data.setData(MARKER, self._stamp())
        QGuiApplication.clipboard().setMimeData(data)

    def delete_selection(self) -> None:
        if self.doc:
            self.doc.key(0, 1286)

    def paste_plain(self) -> None:
        """What was copied, as plain values: no formats, no formulas from elsewhere."""
        data = QGuiApplication.clipboard().mimeData()
        if not self.doc or not data:
            return
        if data.hasFormat(MARKER) and bytes(data.data(MARKER)) == self._stamp() and not self.typing:
            return self.doc.command(".uno:PasteOnlyValue")
        text = QGuiApplication.clipboard().text()
        if not text:
            return
        if self.typing:
            self.doc.paste(text)
        else:
            self.doc.paste(pasting.table(text), "text/html")

    def paste(self) -> None:
        data = QGuiApplication.clipboard().mimeData()
        if not self.doc or not data:
            return
        if self.typing:
            text = QGuiApplication.clipboard().text()
            if text:
                self.doc.paste(text)
        elif data.hasFormat(MARKER) and bytes(data.data(MARKER)) == self._stamp():
            self.doc.command(".uno:Paste")
        elif data.hasHtml() and "<table" in data.html().lower():
            self.doc.paste(pasting.clean(data.html()), "text/html")
        elif data.hasText() and data.text():
            # Plain text goes in as a table of its own making. Handed over as text, the engine
            # would open its import window and wait for an answer (measured).
            self.doc.paste(pasting.table(data.text()), "text/html")
        elif data.hasImage():
            from PySide6.QtCore import QBuffer
            image = QImage(data.imageData())
            if not image.isNull():
                buf = QBuffer()
                buf.open(QBuffer.WriteOnly)
                image.save(buf, "PNG")
                self.doc.paste(bytes(buf.data()), "image/png")


def to_image(doc, buf, w: int, h: int) -> QImage:
    """Pixels from the engine as a picture of their own."""
    img = QImage(buf, w, h, w * 4, QImage.Format_ARGB32_Premultiplied).copy()
    return img if doc.bgra else img.rgbSwapped()
