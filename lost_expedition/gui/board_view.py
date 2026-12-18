"""The map: the board art with everything the game adds drawn on top of it.

Scene coordinates are the pixels of Board.jpg, so the hex geometry in map.json can be used directly.  The background may
be the full Board.jpg (origin 0,0) or the map-only crop (origin = where the crop sits in Board.jpg).
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QPixmap, QPolygonF)
from PySide6.QtWidgets import QGraphicsItem, QGraphicsPixmapItem, QGraphicsScene, QGraphicsView

from ..hexmap import Board, parse
from . import theme

MAP_RECT = QRectF(20, 395, 3260, 1130)       # the part of Board.jpg that holds the hexes
INTEREST_SHORT = {
    "lagos_de_oro": "Lagos De Oro", "ruined_mission": "Ruined Mission", "migration": "Migration",
    "natural_wonder": "Natural Wonder", "predict_eclipse": "Eclipse", "princess_kantyi": "Kantyi",
    "diego_mendoza": "Diego",
}


# What differs between the two painted styles; classic keeps its own hard-coded pencil look.
STYLE_COLORS = {
    "illustrated": dict(ribbon_line="#b8862b", ribbon_fill="#f6e7b4", ribbon_text=theme.INK, label=theme.TEAL_DARK,
                        route="#b5362a", route_w=9, route_dash=(0.2, 1.7),
                        party_fill="#b5362a", party_ring="#c9962f", party_num="#ffffff"),
    "vintage": dict(ribbon_line="#3a2618", ribbon_fill="#f7eed2", ribbon_text="#3a2618", label="#3a2618",
                    route="#9a2d20", route_w=8, route_dash=(0.1, 1.9),
                    party_fill="#8f261b", party_ring="#4e150f", party_num="#f6e8c6"),
}


class OverlayItem(QGraphicsItem):
    """Draws terrain, villages, trails, route, party and highlights in one go."""

    def __init__(self, board: Board, terrain_pix: dict[str, QPixmap], size: tuple[int, int],
                 illus_pix: dict[str, QPixmap] | None = None, vintage_pix: dict[str, QPixmap] | None = None):
        super().__init__()
        self.board = board
        self.terrain_pix = terrain_pix
        self.sets = {"illustrated": illus_pix or {}, "vintage": vintage_pix or {}}
        self.illus = self.sets["illustrated"]      # the pixmap set of the current painted style
        self.style = "classic"             # or "illustrated" / "vintage"
        self.alt_map = False               # True when a painted background is showing (it has none of the printed art)
        self.size = size
        self.state = None
        self.tint = True
        self.show_coords = False
        self.highlights: dict[str, tuple[str, str]] = {}   # hex -> (title, subtitle)
        self.preview: set[str] = set()
        self.hover: str | None = None
        self.setZValue(10)

    def boundingRect(self) -> QRectF:
        return QRectF(0, 0, *self.size)

    @property
    def fancy(self) -> bool:
        """True when one of the painted styles (and its pixmaps) is in use."""
        return self.style in ("illustrated", "vintage") and bool(self.illus)

    @property
    def colors(self) -> dict:
        return STYLE_COLORS.get(self.style, STYLE_COLORS["illustrated"])

    # ------------------------------------------------------------
    def _poly(self, h: str) -> QPolygonF:
        return QPolygonF([QPointF(x, y) for x, y in self.board.polygon(h)])

    def paint(self, p: QPainter, option, widget=None):
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        st = self.state
        b = self.board
        r = b.radius
        if st is not None:
            self._paint_terrain(p, st)
            self._paint_lakes_empires(p, st)
            self._paint_printed(p)
            self._paint_glyphs(p, st)
            self._paint_edges(p, st)
            self._paint_villages_interests(p, st)
            self._paint_route(p, st)
            self._paint_party(p, st)
        self._paint_highlights(p)
        if self.show_coords:
            f = QFont("Consolas", 16)
            p.setFont(f)
            p.setPen(QColor(120, 120, 120))
            for h in b.hexes:
                x, y = b.center(h)
                p.drawText(QPointF(x - r * 0.45, y + b.half_height * 0.8), h)

    # -- layers ----------------------------------------------------
    def _paint_terrain(self, p, st):
        if not self.tint:
            return
        for h, t in st.terrain.items():
            col = theme.qcolor(theme.TERRAIN_TINT.get(t, "#999999"), 70 if (h not in st.prefilled or self.alt_map) else 30)
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            p.drawPolygon(self._poly(h))

    def _paint_lakes_empires(self, p, st):
        b = self.board
        for g in st.lake_groups:
            pts = [b.center(h) for h in g]
            cx = sum(x for x, _ in pts) / len(pts)
            cy = sum(y for _, y in pts) / len(pts)
            p.setPen(QPen(theme.qcolor("#2f6f9f", 200), 5))
            p.setBrush(Qt.NoBrush)
            for h in g:
                p.drawPolygon(self._poly(h))
            # tiny island where the three hexes meet
            p.setBrush(theme.qcolor("#d8c68a"))
            p.setPen(QPen(QColor(theme.SEPIA), 3))
            p.drawEllipse(QPointF(cx, cy), 24, 17)
        for c in st.empires:
            p.setPen(QPen(theme.qcolor(theme.RED, 150), 4, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            for h in b.hexes:
                if b.distance(c, h) <= 2 and h != c:
                    p.drawPolygon(self._poly(h))
            x, y = b.center(c)
            p.setPen(QPen(QColor(theme.RED), 5))
            p.setBrush(theme.qcolor("#f0d9d0", 230))
            p.drawPolygon(self._poly(c))

    def _paint_glyphs(self, p, st):
        b = self.board
        r = b.radius
        fancy = self.fancy
        for h, t in st.terrain.items():
            if h in st.prefilled and not self.alt_map:
                continue                      # the printed board already has a sketch there
            pm = (self.illus if fancy else self.terrain_pix).get(t)
            if not pm:
                continue
            x, y = b.center(h)
            if fancy:
                w = r * 1.62
                hgt = w * pm.height() / pm.width()
                p.drawPixmap(QRectF(x - w / 2, y - hgt / 2 - 6, w, hgt), pm, QRectF(pm.rect()))
                continue
            w = r * (1.15 if t == "lake" else 0.85)
            hgt = w * pm.height() / pm.width()
            if hgt > b.half_height * 1.5:
                hgt = b.half_height * 1.5
                w = hgt * pm.width() / pm.height()
            p.drawPixmap(QRectF(x - w / 2 - r * 0.08, y - hgt / 2 - 12, w, hgt), pm, QRectF(pm.rect()))

    def _paint_printed(self, p):
        """What the printed board draws by hand, repainted for the illustrated map: 'Start Here' and the Interest magnifier."""
        if not self.alt_map:
            return
        b = self.board
        r = b.radius
        x, y = b.center(b.start)
        f = QFont("Palatino Linotype", 19)
        f.setItalic(True)
        f.setBold(True)
        p.setFont(f)
        rect = QRectF(x - r * 0.78, y + b.half_height * 0.50, r * 1.56, 38)
        c = self.colors
        p.setPen(QPen(QColor(c["ribbon_line"]), 3))
        p.setBrush(theme.qcolor(c["ribbon_fill"], 235))
        p.drawRoundedRect(rect, 10, 10)
        p.setPen(QColor(c["ribbon_text"]))
        p.drawText(rect, Qt.AlignCenter, "Start Here")
        pm = self.illus.get("event_interest") if self.illus else None
        if pm is not None:
            ix, iy = b.center(b.interest_icon)
            w = 60
            p.drawPixmap(QRectF(ix - w / 2, iy - b.half_height * 0.52 - w / 2, w, w), pm, QRectF(pm.rect()))

    def _edge_geom(self, e: str):
        a, c = e.split("|")
        (xa, ya), (xc, yc) = self.board.center(a), self.board.center(c)
        return (xa, ya), (xc, yc)

    def _paint_edges(self, p, st):
        if self.fancy:
            return self._paint_edges_illustrated(p, st)
        # trails: dashed pencil line from hex centre to hex centre
        pen = QPen(QColor("#6b4a1f"), 8, Qt.CustomDashLine)
        pen.setDashPattern([2.2, 1.6])
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        for e in st.trails:
            (xa, ya), (xc, yc) = self._edge_geom(e)
            p.drawLine(QPointF(xa + (xc - xa) * 0.18, ya + (yc - ya) * 0.18),
                       QPointF(xa + (xc - xa) * 0.82, ya + (yc - ya) * 0.82))
        # cataracts: a heavy bar across the shared side
        p.setPen(QPen(QColor("#1d4f5b"), 12, Qt.SolidLine, Qt.RoundCap))
        for e in st.cataracts:
            (xa, ya), (xc, yc) = self._edge_geom(e)
            mx, my = (xa + xc) / 2, (ya + yc) / 2
            dx, dy = xc - xa, yc - ya
            n = math.hypot(dx, dy)
            px, py = -dy / n, dx / n
            L = self.board.radius * 0.38
            p.drawLine(QPointF(mx - px * L, my - py * L), QPointF(mx + px * L, my + py * L))
            p.setPen(QPen(QColor("#e8f3f5"), 4, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(mx - px * L * 0.6, my - py * L * 0.6), QPointF(mx + px * L * 0.6, my + py * L * 0.6))
            p.setPen(QPen(QColor("#1d4f5b"), 12, Qt.SolidLine, Qt.RoundCap))

    def _paint_edges_illustrated(self, p, st):
        for e in st.trails:
            if self.style == "vintage":   # a dotted footpath, as inked on old charts
                (xa, ya), (xc, yc) = self._edge_geom(e)
                pen = QPen(QColor("#3a2618"), 6, Qt.CustomDashLine, Qt.RoundCap)
                pen.setDashPattern([0.05, 2.4])
                p.setPen(pen)
                p.drawLine(QPointF(xa + (xc - xa) * 0.16, ya + (yc - ya) * 0.16),
                           QPointF(xa + (xc - xa) * 0.84, ya + (yc - ya) * 0.84))
                continue
            # a worn path: dark edge, sandy fill, dashed centre line
            (xa, ya), (xc, yc) = self._edge_geom(e)
            a = QPointF(xa + (xc - xa) * 0.16, ya + (yc - ya) * 0.16)
            c = QPointF(xa + (xc - xa) * 0.84, ya + (yc - ya) * 0.84)
            for w, col in ((19, "#5a3b22"), (14, "#e6d09b")):
                p.setPen(QPen(QColor(col), w, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(a, c)
            pen = QPen(QColor("#9a7a45"), 3, Qt.CustomDashLine, Qt.RoundCap)
            pen.setDashPattern([0.4, 3.0])
            p.setPen(pen)
            p.drawLine(a, c)
        pm = self.illus.get("cataract")
        for e in st.cataracts:            # white-water rapids across the shared side
            (xa, ya), (xc, yc) = self._edge_geom(e)
            mx, my = (xa + xc) / 2, (ya + yc) / 2
            ang = math.degrees(math.atan2(yc - ya, xc - xa)) + 90
            if pm is None:
                continue
            w = self.board.radius * 0.8
            hgt = w * pm.height() / pm.width()
            p.save()
            p.translate(mx, my)
            p.rotate(ang if abs(ang) < 270 else ang)
            p.drawPixmap(QRectF(-w / 2, -hgt / 2, w, hgt), pm, QRectF(pm.rect()))
            p.restore()

    def _paint_villages_interests(self, p, st):
        if self.fancy:
            return self._paint_features_illustrated(p, st)
        b = self.board
        r = b.radius
        for h, n in st.villages.items():
            x, y = b.center(h)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.INK))
            for i in range(n):
                p.drawEllipse(QPointF(x - r * 0.6, y - b.half_height * 0.25 + i * 28), 11, 11)
        for h, n in st.peaceful.items():
            x, y = b.center(h)
            for i in range(n):
                cx = x - r * 0.6
                cy = y + b.half_height * 0.25 + i * 42 + (28 * st.villages.get(h, 0) if h in st.villages else 0)
                p.setPen(QPen(QColor(theme.INK), 4))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QPointF(cx, cy), 19, 19)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(theme.INK))
                p.drawEllipse(QPointF(cx, cy), 9, 9)
        f = QFont("Palatino Linotype", 14)
        f.setItalic(True)
        p.setFont(f)
        for h, key in st.interests.items():
            x, y = b.center(h)
            name = INTEREST_SHORT.get(key, key)
            p.setPen(QColor(theme.TEAL_DARK))
            rect = QRectF(x - r * 0.85, y + b.half_height * 0.62, r * 1.7, 30)
            p.drawText(rect, Qt.AlignHCenter | Qt.AlignVCenter, "★ " + name)
        for h in st.interest_queue:
            pass

    def _paint_features_illustrated(self, p, st):
        b = self.board
        r = b.radius
        hut, peace = self.illus.get("village"), self.illus.get("peaceful")
        for h in set(st.villages) | set(st.peaceful):
            x, y = b.center(h)
            k = 0
            for pm, n in ((hut, st.villages.get(h, 0)), (peace, st.peaceful.get(h, 0))):
                for _ in range(n):
                    if pm is None:
                        continue
                    w = 52
                    hgt = w * pm.height() / pm.width()
                    cx = x - r * 0.64 + (k // 3) * 36
                    cy = y - b.half_height * 0.55 + (k % 3) * 50
                    p.drawPixmap(QRectF(cx - w / 2, cy - hgt / 2, w, hgt), pm, QRectF(pm.rect()))
                    k += 1
        for c in st.empires:
            pm = self.illus.get("empire")
            if pm:
                x, y = b.center(c)
                w = r * 0.95
                hgt = w * pm.height() / pm.width()
                p.drawPixmap(QRectF(x - w / 2, y - hgt / 2 - 8, w, hgt), pm, QRectF(pm.rect()))
        f = QFont("Palatino Linotype", 14)
        f.setItalic(True)
        for h, key in st.interests.items():
            x, y = b.center(h)
            pm = self.illus.get("interest_" + key)
            if pm:
                w = 62
                p.drawPixmap(QRectF(x + r * 0.28, y - b.half_height * 0.78, w, w), pm, QRectF(pm.rect()))
            p.setFont(f)
            p.setPen(QColor(self.colors["label"]))
            p.drawText(QRectF(x - r * 0.85, y + b.half_height * 0.62, r * 1.7, 30), Qt.AlignHCenter | Qt.AlignVCenter,
                       INTEREST_SHORT.get(key, key))

    def _paint_route(self, p, st):
        if len(st.route) < 2:
            return
        b = self.board
        path = QPainterPath()
        for i, h in enumerate(st.route):
            x, y = b.center(h)
            if i == 0:
                path.moveTo(x, y + 6)
            else:
                path.lineTo(x, y + 6)
        if self.fancy:
            c = self.colors
            pen = QPen(QColor(c["route"]), c["route_w"], Qt.CustomDashLine, Qt.RoundCap, Qt.RoundJoin)
            pen.setDashPattern(list(c["route_dash"]))
        else:
            pen = QPen(theme.qcolor("#d2481f", 190), 8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)

    def _paint_party(self, p, st):
        b = self.board
        x, y = b.center(st.pos)
        x += b.radius * 0.38
        y += b.half_height * 0.1
        if self.fancy:
            c = self.colors
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 60))
            p.drawEllipse(QPointF(x + 4, y + 6), 48, 48)
            p.setPen(QPen(QColor(c["party_ring"]), 9))
            p.setBrush(QColor(c["party_fill"]))
            p.drawEllipse(QPointF(x, y), 44, 44)
            p.setPen(QPen(QColor(theme.INK), 2.5))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(x, y), 49, 49)
            p.drawEllipse(QPointF(x, y), 39, 39)
        else:
            p.setPen(QPen(QColor("#fff7e6"), 6))
            p.setBrush(QColor(theme.RED))
            p.drawEllipse(QPointF(x, y), 46, 46)
        f = QFont("Segoe UI", 30, QFont.Bold)
        p.setFont(f)
        p.setPen(QColor(self.colors["party_num"] if self.fancy else "white"))
        p.drawText(QRectF(x - 46, y - 46, 92, 92), Qt.AlignCenter, str(st.conquistadors))

    def _paint_highlights(self, p):
        b = self.board
        f = QFont("Segoe UI", 25, QFont.Bold)
        for h, (title, sub) in self.highlights.items():
            pen = QPen(QColor("#e8a400"), 9)
            p.setPen(pen)
            p.setBrush(theme.qcolor("#ffd34d", 70 if h != self.hover else 130))
            p.drawPolygon(self._poly(h))
            x, y = b.center(h)
            if title:
                p.setFont(f)
                w = max(220, 19 * max(len(title), len(sub)) + 30)
                hh = 66 if sub else 44
                rect = QRectF(x - w / 2, y - b.half_height * 0.82, w, hh)
                p.setPen(QPen(QColor("#6b4a1f"), 3))
                p.setBrush(theme.qcolor("#fff3c9", 240))
                p.drawRoundedRect(rect, 8, 8)
                p.setPen(QColor(theme.INK))
                if sub:
                    p.drawText(QRectF(rect.x(), rect.y() + 2, rect.width(), 32), Qt.AlignCenter, title)
                    p.setFont(QFont("Segoe UI", 20))
                    p.drawText(QRectF(rect.x(), rect.y() + 33, rect.width(), 30), Qt.AlignCenter, sub)
                    p.setFont(f)
                else:
                    p.drawText(rect, Qt.AlignCenter, title)
        for h in self.preview:
            p.setPen(QPen(QColor("#2f8fb8"), 10))
            p.setBrush(theme.qcolor("#7cc4e8", 90))
            p.drawPolygon(self._poly(h))
        if self.hover and self.hover not in self.highlights:
            p.setPen(QPen(theme.qcolor("#6b4a1f", 170), 6))
            p.setBrush(Qt.NoBrush)
            p.drawPolygon(self._poly(self.hover))


class BoardView(QGraphicsView):
    hexClicked = Signal(str)
    hexHovered = Signal(object)        # hex id or None

    def __init__(self, board: Board, board_pixmap: QPixmap, terrain_pix: dict[str, QPixmap],
                 illus_pix: dict[str, QPixmap] | None = None, origin: tuple[int, int] = (0, 0),
                 illus_bg: QPixmap | None = None, vintage_pix: dict[str, QPixmap] | None = None,
                 vintage_bg: QPixmap | None = None):
        super().__init__()
        self.board = board
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        ox, oy = origin
        self._bg = QGraphicsPixmapItem(board_pixmap)
        self._bg.setTransformationMode(Qt.SmoothTransformation)
        self._bg.setPos(ox, oy)
        self._classic_bg = board_pixmap
        self._illus_bg = illus_bg if (illus_bg is not None and not illus_bg.isNull()
                                      and illus_bg.size() == board_pixmap.size()) else None
        self._vintage_bg = vintage_bg if (vintage_bg is not None and not vintage_bg.isNull()
                                          and vintage_bg.size() == board_pixmap.size()) else None
        self._scene.addItem(self._bg)
        self.overlay = OverlayItem(board, terrain_pix, (ox + board_pixmap.width(), oy + board_pixmap.height()), illus_pix,
                                   vintage_pix)
        self._scene.addItem(self.overlay)
        self._scene.setSceneRect(QRectF(ox, oy, board_pixmap.width(), board_pixmap.height()))
        # full board: fit the part that holds the hexes; map-only background: fit all of it
        self._fit_rect = MAP_RECT if origin == (0, 0) else QRectF(self._scene.sceneRect())
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setMouseTracking(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setBackgroundBrush(QColor(theme.PARCHMENT_DARK))
        self.setFrameShape(QGraphicsView.NoFrame)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self._press = None
        self._moved = False
        self._fitted = True

    # -- state in --------------------------------------------------
    def set_state(self, state):
        self.overlay.state = state
        self.overlay.update()

    def set_highlights(self, h: dict[str, tuple[str, str]]):
        self.overlay.highlights = dict(h)
        self.overlay.update()

    def set_preview(self, hexes):
        self.overlay.preview = set(hexes)
        self.overlay.update()

    def set_style(self, style: str):
        ov = self.overlay
        ov.style = style if style in ("classic", "illustrated", "vintage") else "classic"
        ov.illus = ov.sets.get(ov.style) or ov.sets["illustrated"]
        bg = {"illustrated": self._illus_bg, "vintage": self._vintage_bg}.get(ov.style)
        use_alt = ov.fancy and bg is not None
        ov.alt_map = use_alt
        self._bg.setPixmap(bg if use_alt else self._classic_bg)
        ov.update()

    def set_tint(self, on: bool):
        self.overlay.tint = on
        self.overlay.update()

    def set_coords(self, on: bool):
        self.overlay.show_coords = on
        self.overlay.update()

    # -- view ------------------------------------------------------
    def fit_map(self):
        self.resetTransform()
        self.fitInView(self._fit_rect, Qt.KeepAspectRatio)
        self._fitted = True

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self._fitted:
            self.fitInView(self._fit_rect, Qt.KeepAspectRatio)

    def wheelEvent(self, e):
        factor = 1.18 if e.angleDelta().y() > 0 else 1 / 1.18
        cur = self.transform().m11()
        floor = self.viewport().width() / self.sceneRect().width()
        new = max(floor * 0.9, min(cur * factor, 1.2))
        if new == cur:
            return
        self._fitted = False
        self.scale(new / cur, new / cur)

    # -- mouse -----------------------------------------------------
    def _hex_at_event(self, e):
        pos = self.mapToScene(e.position().toPoint())
        return self.board.hex_at(pos.x(), pos.y())

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._press = e.position().toPoint()
            self._moved = False
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._press is not None and (e.buttons() & Qt.LeftButton):
            d = e.position().toPoint() - self._press
            if self._moved or d.manhattanLength() > 6:
                self._moved = True
                self._fitted = False
                self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - d.x())
                self.verticalScrollBar().setValue(self.verticalScrollBar().value() - d.y())
                self._press = e.position().toPoint()
                self.setCursor(Qt.ClosedHandCursor)
                return
        h = self._hex_at_event(e)
        if h != self.overlay.hover:
            self.overlay.hover = h
            self.overlay.update()
            self.hexHovered.emit(h)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self._press is not None and not self._moved:
            h = self._hex_at_event(e)
            if h:
                self.hexClicked.emit(h)
        self._press = None
        self.unsetCursor()
        super().mouseReleaseEvent(e)

    def leaveEvent(self, e):
        if self.overlay.hover is not None:
            self.overlay.hover = None
            self.overlay.update()
            self.hexHovered.emit(None)
        super().leaveEvent(e)
