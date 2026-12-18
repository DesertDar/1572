"""Dice faces drawn with QPainter, plus an animated row of dice."""
from __future__ import annotations

import random

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from . import theme

PIPS = {
    1: [(0.5, 0.5)],
    2: [(0.25, 0.25), (0.75, 0.75)],
    3: [(0.25, 0.25), (0.5, 0.5), (0.75, 0.75)],
    4: [(0.25, 0.25), (0.75, 0.25), (0.25, 0.75), (0.75, 0.75)],
    5: [(0.25, 0.25), (0.75, 0.25), (0.5, 0.5), (0.25, 0.75), (0.75, 0.75)],
    6: [(0.25, 0.25), (0.75, 0.25), (0.25, 0.5), (0.75, 0.5), (0.25, 0.75), (0.75, 0.75)],
}


def draw_die(p: QPainter, rect: QRectF, value: int | None, *, selected: bool = False, wild: bool = False,
             dim: bool = False):
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    body = QColor("#fffaf0") if not dim else QColor("#ece4d0")
    border = QColor(theme.RED if selected else theme.SEPIA)
    p.setPen(QPen(border, 4 if selected else 2))
    p.setBrush(body)
    p.drawRoundedRect(rect, rect.width() * 0.16, rect.width() * 0.16)
    if value is None:
        p.setPen(QColor(theme.SEPIA))
        p.setFont(QFont("Palatino Linotype", int(rect.width() * 0.4), QFont.Bold))
        p.drawText(rect, Qt.AlignCenter, "?")
    else:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.RED if (value == 1 and wild) else theme.INK))
        rad = rect.width() * (0.115 if value != 1 else 0.17)
        for fx, fy in PIPS[value]:
            p.drawEllipse(QPointF(rect.x() + rect.width() * fx, rect.y() + rect.height() * fy), rad, rad)
    if wild and value == 1:
        p.setPen(QColor(theme.RED))
        p.setFont(QFont("Segoe UI", max(7, int(rect.width() * 0.17)), QFont.Bold))
        p.drawText(QRectF(rect.x(), rect.bottom() - rect.height() * 0.24, rect.width(), rect.height() * 0.22),
                   Qt.AlignCenter, "WILD")
    p.restore()


class DiceRow(QWidget):
    """A row of dice. Values may be None (not rolled yet). Can animate and can toggle selection."""
    toggled = Signal(int)
    animationFinished = Signal()

    def __init__(self, size: int = 64, parent=None):
        super().__init__(parent)
        self.die = size
        self.values: list[int | None] = []
        self.selected: set[int] = set()
        self.selectable = False
        self.wild_ones = False
        self.allowed: set[int] | None = None      # when set, only these dice can be selected (others are dimmed)
        self._anim_left = 0
        self._final: list[int] = []
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.setMinimumHeight(size + 8)

    def sizeHint(self):
        return QSize(max(1, len(self.values)) * (self.die + 10) + 8, self.die + 8)

    def set_values(self, values, *, selectable=False, wild_ones=False, allowed=None):
        self._timer.stop()
        self.values = list(values)
        self.selected = set()
        self.selectable = selectable
        self.wild_ones = wild_ones
        self.allowed = None if allowed is None else set(allowed)
        self.updateGeometry()
        self.update()

    def animate_to(self, final: list[int], ms: int = 750):
        self._final = list(final)
        self.values = [random.randint(1, 6) for _ in final]
        self._anim_left = max(1, ms // 55)
        self._timer.start(55)

    def _tick(self):
        self._anim_left -= 1
        if self._anim_left <= 0:
            self._timer.stop()
            self.values = list(self._final)
            self.update()
            self.animationFinished.emit()
            return
        # dice settle one by one near the end
        settled = max(0, len(self._final) - self._anim_left // 3 - 1) if self._anim_left < 3 * len(self._final) else 0
        self.values = [self._final[i] if i < settled else random.randint(1, 6) for i in range(len(self._final))]
        self.update()

    @property
    def animating(self) -> bool:
        return self._timer.isActive()

    def _rect(self, i):
        return QRectF(4 + i * (self.die + 10), 4, self.die, self.die)

    def paintEvent(self, e):
        p = QPainter(self)
        for i, v in enumerate(self.values):
            dim = self.allowed is not None and i not in self.allowed
            draw_die(p, self._rect(i), v, selected=i in self.selected, wild=self.wild_ones, dim=dim)

    def mousePressEvent(self, e):
        if not self.selectable:
            return
        for i in range(len(self.values)):
            if self._rect(i).contains(e.position()):
                if self.allowed is not None and i not in self.allowed:
                    return
                if i in self.selected:
                    self.selected.discard(i)
                else:
                    self.selected.add(i)
                self.toggled.emit(i)
                self.update()
                return
