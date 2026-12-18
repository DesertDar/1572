"""Side panels: trackers, status, event log."""
from __future__ import annotations

from html import escape

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QGridLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QTextBrowser, QVBoxLayout,
                               QWidget)

from ..state import MAX_TRACK, PHASE_NAMES
from . import theme

TRACKER_LABELS = {
    "conquistadors": "Conquistadors", "muskets": "Muskets", "food": "Food", "morale": "Morale",
    "progress": "Movement",
}


class PipsWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.value = 0
        self.setFixedSize(QSize(MAX_TRACK * 20 + 4, 20))

    def set_value(self, v: int):
        self.value = v
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        for i in range(MAX_TRACK):
            r = QRectF(2 + i * 20, 2, 16, 16)
            filled = i < self.value
            p.setPen(QPen(QColor(theme.SEPIA), 1.5))
            low = self.value <= 1
            p.setBrush(QColor(theme.RED if low else theme.TEAL) if filled else QColor("#fbf5e2"))
            p.drawRoundedRect(r, 3, 3)


class TrackerPanel(QGroupBox):
    adjust = Signal(str, int)

    def __init__(self, icons: dict[str, QPixmap], parent=None):
        super().__init__("Expedition", parent)
        grid = QGridLayout(self)
        grid.setVerticalSpacing(4)
        self.pips, self.values, self.minus, self.plus, self.chips = {}, {}, {}, {}, {}
        for n, key in enumerate(TRACKER_LABELS):
            row = n * 2
            ic = QLabel()
            pm = icons.get(key)
            if pm:
                ic.setPixmap(pm.scaled(34, 26, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            ic.setFixedWidth(38)
            name = QLabel(TRACKER_LABELS[key])
            pips = PipsWidget()
            val = QLabel("0")
            val.setMinimumWidth(16)
            val.setStyleSheet("font-weight: bold;")
            mn, pl = QPushButton("−"), QPushButton("+")
            for b, d in ((mn, -1), (pl, +1)):
                b.setObjectName("pm")
                b.setToolTip("Manual correction (logged, and kept when you undo or reload)")
                b.clicked.connect(lambda _=False, k=key, dd=d: self.adjust.emit(k, dd))
            for col, w in enumerate((ic, name, pips, val, mn, pl)):
                grid.addWidget(w, row, col)
            self.pips[key], self.values[key], self.minus[key], self.plus[key] = pips, val, mn, pl
            chip = QLabel()
            chip.setTextFormat(Qt.RichText)
            chip.setStyleSheet("font-size: 9pt;")
            chip.hide()
            grid.addWidget(chip, row + 1, 1, 1, 5)
            self.chips[key] = chip
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.RichText)
        grid.addWidget(self.status, len(TRACKER_LABELS) * 2, 0, 1, 6)
        grid.setRowStretch(len(TRACKER_LABELS) * 2 + 1, 1)

    @staticmethod
    def chip_html(changes) -> str:
        parts = []
        for delta, why in changes:
            if delta > 0:
                parts.append(f"<span style='color:{theme.GREEN}'><b>+{delta}</b> {escape(why)}</span>")
            elif delta < 0:
                parts.append(f"<span style='color:{theme.RED}'><b>−{-delta}</b> {escape(why)}</span>")
            else:
                parts.append(f"<span style='color:#7a7168'>gain lost: already at 6 ({escape(why)})</span>")
        return " &nbsp;·&nbsp; ".join(parts)

    def refresh(self, st, tables, enabled: bool, changes=None):
        changes = changes or {}
        for k, chip in self.chips.items():
            ch = changes.get(k)
            chip.setVisible(bool(ch))
            chip.setText(self.chip_html(ch) if ch else "")
        for k in TRACKER_LABELS:
            v = getattr(st, k)
            self.pips[k].set_value(v)
            self.values[k].setText(str(v))
            self.minus[k].setEnabled(enabled and v > 0)
            self.plus[k].setEnabled(enabled and v < MAX_TRACK)
        badges = []
        if st.fever:
            badges.append(f"<span style='color:{theme.RED}'><b>FEVER</b></span>")
        if st.diego:
            badges.append("Diego " + ("(+1 used)" if st.diego_used else "(+1 ready)"))
        if st.kantyi:
            badges.append("Princess Kantyi")
        if st.eclipse_charges:
            badges.append(f"Eclipse ×{st.eclipse_charges}")
        if st.natural_wonders:
            badges.append(f"Wonders ×{st.natural_wonders}")
        exp = ""
        if st.expedition:
            et = tables.expedition_types.get(str(st.expedition), {})
            exp = (f"<b>Expedition:</b> {escape(et.get('name', str(st.expedition)))}"
                   f" <span style='color:#5a5148'>— {escape(et.get('text', ''))}</span><br>")
        self.status.setText(exp + (" · ".join(badges) if badges else "<span style='color:#5a5148'>No special effects</span>"))


class LogView(QTextBrowser):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setOpenLinks(False)
        self._shown = 0
        self._first_turn_seen = -1

    @staticmethod
    def _html(e) -> str:
        col = theme.LOG_COLOURS.get(e.kind, theme.INK)
        txt = escape(e.text)
        if e.kind == "turn":
            return f"<div style='margin-top:8px;border-top:1px solid {theme.SEPIA}'><b style='color:{col}'>{txt}</b></div>"
        if e.kind == "roll":
            return f"<div style='color:{col}'>🎲 {txt}</div>"
        if e.kind == "warn":
            return f"<div style='color:{col}'><b>⚠ {txt}</b></div>"
        if e.kind == "journal":
            return f"<div style='color:{col}'><i>✎ {txt}</i></div>"
        return f"<div style='color:{col}'>{txt}</div>"

    def refresh(self, log: list, reset: bool = False):
        if reset or len(log) < self._shown:
            self.clear()
            self._shown = 0
        for e in log[self._shown:]:
            self.append(self._html(e))
        self._shown = len(log)
        sb = self.verticalScrollBar()
        sb.setValue(sb.maximum())


def header_text(st, rules, board) -> tuple[str, str]:
    phase = PHASE_NAMES.get(st.phase, "")
    t = st.terrain.get(st.pos) or "?"
    return (f"Day {st.turn} of {rules.max_turns}   ·   {phase}",
            f"Party at hex {st.pos} ({t})  ·  {board.distance(st.pos, board.delta)} hexes to the River Delta  ·  "
            f"Mapped hexes: {len([h for h in st.terrain if h not in st.prefilled])}")
