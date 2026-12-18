"""The "what just happened" pop-up shown after die rolls and other events.

It is a child widget of the main window (not a separate window), so it never steals focus.  It closes by itself after a
few seconds (a thin bar at the bottom counts down; hovering the mouse over it pauses the countdown) or when the player
presses Space, Esc or clicks on it.  Events that arrive while one is showing wait in a queue.
"""
from __future__ import annotations

from html import escape

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from . import theme
from .dice_widget import DiceRow
from .events import Event

TONE_COLOUR = {"good": "#3f7d3a", "bad": "#a8321f", "mixed": "#b8862b", "neutral": "#2a6b7a"}
TRACKER_LABEL = {"conquistadors": "Conquistadors", "muskets": "Muskets", "food": "Food", "morale": "Morale",
                 "progress": "Movement Progress"}
MINUS = "−"


def chip_text(key: str, delta: int, why: str) -> tuple[str, str]:
    """(plain text, colour) for one tracker change."""
    label = TRACKER_LABEL.get(key, key)
    if delta == 0:                                  # a gain (or loss) that could not be applied
        full = "already at 0" if "already at 0" in why else "already at max"
        why = ", ".join(p for p in (x.strip() for x in why.split(",")) if p and not p.startswith("already"))
        txt = f"{label}: {full}, nothing changes"
        col = theme.SEPIA
    else:
        txt = f"{label} {'+' if delta > 0 else MINUS}{abs(delta)}"
        good = delta > 0 if key != "progress" or delta > 0 else False
        col = theme.GREEN if good else theme.RED
    if why:
        txt += f"  ({why})"
    return txt, col


class ResultToast(QFrame):
    closed = Signal()                       # the last queued event has been dismissed

    def __init__(self, parent: QWidget, pixmaps: dict[str, QPixmap]):
        super().__init__(parent)
        self.pixmaps = pixmaps
        self.duration_ms = 5000
        self.explain_enabled = True             # show the "What this means" box (View > Result pop-ups)
        self._total = self.duration_ms          # time this pop-up stays: duration + reading time for the explanation
        self.queue: list[Event] = []
        self.current: Event | None = None
        self._left = 0
        self._hover = False
        self.anchor: QWidget | None = None
        self.setObjectName("toast")
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor)

        self.icon = QLabel()
        self.icon.setFixedSize(112, 112)
        self.icon.setAlignment(Qt.AlignCenter)
        self.title = QLabel()
        self.title.setStyleSheet(f"color:{theme.TEAL_DARK}; font-weight:bold; letter-spacing:1px; font-size:9.5pt;")
        self.note = QLabel()
        self.note.setStyleSheet("color:#5a5148; font-size:9pt;")
        self.note.setWordWrap(True)
        self.dice = DiceRow(30)
        self.headline = QLabel()
        self.headline.setWordWrap(True)
        self.headline.setStyleSheet("font-size:16pt; font-weight:bold;")
        self.details = QLabel()
        self.details.setWordWrap(True)
        self.details.setStyleSheet("color:#3d352d;")
        self.chips = QLabel()
        self.chips.setTextFormat(Qt.RichText)
        self.chips.setWordWrap(True)
        self.explain = QLabel()                      # "What this means" - plain-language help for first-time players
        self.explain.setTextFormat(Qt.RichText)
        self.explain.setWordWrap(True)
        self.explain.setStyleSheet("color:#3d352d; font-size:9.5pt; background:rgba(42,107,122,28); "
                                   "border-radius:6px; padding:6px 8px;")
        self.footer = QLabel()
        self.footer.setStyleSheet("color:#7a6f60; font-size:8.5pt;")
        self.footer.setAlignment(Qt.AlignRight)

        top = QHBoxLayout()
        top.setSpacing(10)
        top.addWidget(self.title)
        top.addStretch(1)
        right = QVBoxLayout()
        right.setSpacing(3)
        right.addLayout(top)
        diceline = QHBoxLayout()
        diceline.setSpacing(8)
        diceline.addWidget(self.dice, 0)
        diceline.addWidget(self.note, 1)
        right.addLayout(diceline)
        right.addWidget(self.headline)
        right.addWidget(self.details)
        right.addWidget(self.chips)
        right.addWidget(self.explain)
        right.addWidget(self.footer)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 14, 18, 18)
        lay.setSpacing(14)
        lay.addWidget(self.icon, 0, Qt.AlignTop)
        lay.addLayout(right, 1)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Minimum)

        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._tick)
        self.hide()

    # -- queue -------------------------------------------------------------------
    @property
    def active(self) -> bool:
        return self.isVisible() and self.current is not None

    def show_events(self, events: list[Event]):
        self.queue.extend(events)
        if self.current is None and self.queue:
            self._next()
        elif self.current is not None:
            self._update_footer()

    def dismiss(self):
        """Close the current pop-up (the next queued one, if any, appears)."""
        if self.current is None:
            return
        self._next()

    def dismiss_all(self):
        self.queue.clear()
        if self.current is not None:
            self._next()

    def _next(self):
        if not self.queue:
            self.current = None
            self._timer.stop()
            self.hide()
            self.closed.emit()
            return
        self.current = self.queue.pop(0)
        self._fill(self.current)
        self._total = self.duration_ms + self._reading_time(self.current)
        self._left = self._total
        self._timer.start()
        self.place()
        self.show()
        self.raise_()
        self.update()

    def _reading_time(self, ev: Event) -> int:
        """Extra milliseconds to read the explanation (about 20 characters a second), at most 15 s."""
        if not (self.explain_enabled and ev.explain):
            return 0
        return min(15000, 50 * sum(len(x) for x in ev.explain))

    def _tick(self):
        if self._hover:
            return
        self._left -= self._timer.interval()
        self.update()
        if self._left <= 0:
            self.dismiss()

    # -- content -----------------------------------------------------------------
    def _fill(self, ev: Event):
        col = TONE_COLOUR.get(ev.tone, TONE_COLOUR["neutral"])
        pm = self.pixmaps.get(ev.icon) or self.pixmaps.get("event_dice")
        if pm is not None and not pm.isNull():
            self.icon.setPixmap(pm.scaled(104, 104, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            self.icon.clear()
        self.title.setText(ev.title.upper())
        self.dice.set_values(ev.dice)
        self.dice.setVisible(bool(ev.dice))
        self.note.setText(ev.roll_note)
        self.note.setVisible(bool(ev.roll_note))
        self.headline.setText(ev.headline)
        self.headline.setStyleSheet(f"font-size:16pt; font-weight:bold; color:{col};")
        self.details.setText("\n".join(ev.details))
        self.details.setVisible(bool(ev.details))
        if ev.changes:
            parts = []
            for key, delta, why in ev.changes:
                txt, c = chip_text(key, delta, why)
                parts.append(f"<span style='color:{c}; font-weight:bold'>{escape(txt)}</span>")
            self.chips.setText("<br>".join(parts))
            self.chips.show()
        else:
            self.chips.hide()
        if self.explain_enabled and ev.explain:
            body = "".join(f"<li>{escape(x)}</li>" for x in ev.explain)
            self.explain.setText(f"<b>What this means</b><ul style='margin:2px 0 0 -18px'>{body}</ul>")
            self.explain.show()
        else:
            self.explain.hide()
        self._update_footer()
        self.setFixedWidth(self._width())
        self.layout().activate()
        self.adjustSize()

    def _width(self) -> int:
        pw = self.parentWidget().width() if self.parentWidget() else 800
        return max(360, min(640, pw - 40))

    def _update_footer(self):
        more = f"   ·   {len(self.queue)} more" if self.queue else ""
        self.footer.setText(f"Space or click to dismiss{more}")

    # -- geometry / painting ---------------------------------------------------------
    def place(self):
        """Centre horizontally over the anchor widget (the map) near its top edge."""
        par = self.parentWidget()
        if par is None:
            return
        self.setFixedWidth(self._width())
        self.layout().activate()
        self.adjustSize()
        if self.anchor is not None:
            top_left = self.anchor.mapTo(par, self.anchor.rect().topLeft())
            cx = top_left.x() + self.anchor.width() // 2
            y = top_left.y() + max(12, (self.anchor.height() - self.height()) // 4)
        else:
            cx, y = par.width() // 2, 80
        x = max(8, min(par.width() - self.width() - 8, cx - self.width() // 2))
        y = max(8, min(y, par.height() - self.height() - 8))      # never hang off the bottom of a small window
        self.move(x, y)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        col = QColor(TONE_COLOUR.get(self.current.tone if self.current else "neutral"))
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 40))
        p.drawRoundedRect(r.translated(2, 3), 12, 12)
        p.setBrush(QColor("#fbf3dc"))
        p.setPen(QPen(QColor(theme.SEPIA), 2))
        p.drawRoundedRect(r, 12, 12)
        # accent stripe on the left
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawRoundedRect(QRectF(r.left() + 1, r.top() + 10, 6, r.height() - 20), 3, 3)
        # countdown bar
        frac = max(0.0, min(1.0, self._left / max(1, self._total)))
        bar = QRectF(r.left() + 18, r.bottom() - 10, (r.width() - 36), 4)
        p.setBrush(QColor(0, 0, 0, 28))
        p.drawRoundedRect(bar, 2, 2)
        p.setBrush(col)
        p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * frac, bar.height()), 2, 2)

    # -- mouse -------------------------------------------------------------------
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.dismiss()
        e.accept()

    def enterEvent(self, e):
        self._hover = True
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        super().leaveEvent(e)
