"""Generates the 'vintage' graphics set (SVG): pen-and-ink terrain, huts, pyramid and medallions in the manner of a
16th-century hand-coloured map.  Used by the GUI's Vintage style.

    python tools/make_vintage_assets.py

Output: lost_expedition/gui/assets/vintage/*.svg   (deterministic; edit and re-run to restyle)

Every drawing is built from hatching, stippling and thin inked outlines with a pale watercolour wash, never from
gradients.  Hatch lines are clipped to their shapes by a small scan-line routine, so the SVGs need nothing beyond
basic paths (Qt's SVG renderer is happy with that).
"""
from __future__ import annotations

import math
import random
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "lost_expedition" / "gui" / "assets" / "vintage"
INK = "#3a2414"          # iron-gall brown-black
INK_SOFT = "#6b4a2a"
PAPER = "#f1e3bd"        # opaque fill that hides what is behind a shape (close to the hex colour on the vintage map)
RED = "#a8382a"          # vermilion
OCHRE = "#d6aa4c"
WASH = {"stone": "#cdb68a", "green": "#b3b982", "dgreen": "#9aa670", "blue": "#a9c1c3", "sand": "#e4cf92",
        "earth": "#d2b07a", "red": "#c9805f"}


# ------------------------------------------------------------------ little drawing kit
class Pen:
    def __init__(self, seed: int):
        self.r = random.Random(seed)
        self.parts: list[str] = []

    # -- geometry
    def jit(self, pts, amp=0.35, step=5.0):
        """Subdivide a polyline and shake it a little, as if drawn by hand."""
        out = []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            n = max(1, int(math.hypot(x1 - x0, y1 - y0) / step))
            for i in range(n):
                t = i / n
                out.append((x0 + (x1 - x0) * t + self.r.uniform(-amp, amp), y0 + (y1 - y0) * t + self.r.uniform(-amp, amp)))
        out.append(pts[-1])
        return out

    @staticmethod
    def bez(p0, p1, p2, n=12):
        return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
                 (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in (i / n for i in range(n + 1))]

    @staticmethod
    def blob(cx, cy, rx, ry, n=14, seed=0, wob=0.12):
        r = random.Random(seed)
        pts = []
        for i in range(n):
            a = 2 * math.pi * i / n
            k = 1 + r.uniform(-wob, wob)
            pts.append((cx + math.cos(a) * rx * k, cy + math.sin(a) * ry * k))
        pts.append(pts[0])
        return pts

    @staticmethod
    def hatch(poly, angle, spacing, inset=0.0):
        """Parallel lines clipped to a polygon (even-odd), as segments."""
        a = math.radians(angle)
        d = (math.cos(a), math.sin(a))
        n = (-d[1], d[0])
        cs = [n[0] * x + n[1] * y for x, y in poly]
        segs = []
        c = min(cs) + spacing / 2
        while c < max(cs):
            hits = []
            for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
                da, db = n[0] * x0 + n[1] * y0 - c, n[0] * x1 + n[1] * y1 - c
                if da * db < 0:
                    t = da / (da - db)
                    x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
                    hits.append((d[0] * x + d[1] * y, x, y))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                (s0, x0, y0), (s1, x1, y1) = hits[i], hits[i + 1]
                if s1 - s0 > 2 * inset + 1.5:
                    k0, k1 = inset / (s1 - s0), 1 - inset / (s1 - s0)
                    segs.append(((x0 + (x1 - x0) * k0, y0 + (y1 - y0) * k0), (x0 + (x1 - x0) * k1, y0 + (y1 - y0) * k1)))
            c += spacing
        return segs

    # -- svg pieces
    @staticmethod
    def d(pts, close=False):
        s = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        return s + (" Z" if close else "")

    def line(self, pts, w=1.3, col=INK, fill="none", op=1.0, close=False, hand=True, dash=None, amp=0.3):
        if hand:
            pts = self.jit(pts, amp)
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(f'<path d="{self.d(pts, close)}" fill="{fill}" stroke="{col}" stroke-width="{w}" '
                          f'stroke-linecap="round" stroke-linejoin="round" opacity="{op}"{extra}/>')

    def shape(self, pts, fill=PAPER, w=1.5, col=INK, amp=0.3):
        """Opaque, outlined shape."""
        pts = self.jit(pts, amp)
        self.parts.append(f'<path d="{self.d(pts, True)}" fill="{fill}" stroke="{col}" stroke-width="{w}" '
                          f'stroke-linecap="round" stroke-linejoin="round"/>')

    def wash(self, pts, col, op=0.55):
        self.parts.append(f'<path d="{self.d(pts, True)}" fill="{col}" opacity="{op}" stroke="none"/>')

    def hatching(self, poly, angle, spacing, w=0.9, col=INK, op=0.85, inset=0.0, wobble=0.5):
        segs = self.hatch(poly, angle, spacing, inset)
        if not segs:
            return
        d = ""
        for (x0, y0), (x1, y1) in segs:
            j = self.r.uniform(-wobble, wobble)
            d += f"M{x0:.1f},{y0 + j:.1f} L{x1:.1f},{y1 + self.r.uniform(-wobble, wobble):.1f} "
        self.parts.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{w}" stroke-linecap="round" opacity="{op}"/>')

    def dot(self, x, y, r=1.0, col=INK, op=0.9):
        self.parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{col}" opacity="{op}"/>')

    def ground(self, y, x0, x1, amp=2.0):
        """A loose ground line with a few ticks under it."""
        pts = [(x0 + (x1 - x0) * i / 10, y + self.r.uniform(-amp, amp)) for i in range(11)]
        self.line(pts, 1.1, INK_SOFT, op=0.8)

    def svg(self, w, h):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
                + "".join(self.parts) + "</svg>")


def silhouette(pen: Pen, a, apex, b, jag=3.2, n=7):
    """Left slope, apex, right slope: slightly concave and craggy, like a hand-drawn peak."""
    def slope(p, q, bow):
        mid = ((p[0] + q[0]) / 2 + bow, (p[1] + q[1]) / 2 + abs(bow) * 0.4)
        pts = Pen.bez(p, mid, q, n)
        return [(x + (pen.r.uniform(-jag, jag) if 0 < i < n else 0), y + (pen.r.uniform(-jag, jag) if 0 < i < n else 0))
                for i, (x, y) in enumerate(pts)]
    h = abs(b[0] - a[0]) * 0.06
    left = slope(a, apex, h)
    right = slope(apex, b, -h)
    return left + right[1:], left, right


# ------------------------------------------------------------------ terrain
def mountains() -> str:
    p = Pen(1)
    p.wash(Pen.blob(120, 156, 108, 11, 18, 3), WASH["earth"], 0.35)
    for a, apex, b, shade in (((4, 150), (52, 88), (104, 150), 1), ((128, 150), (184, 70), (236, 150), 1),
                              ((46, 154), (112, 36), (180, 154), 1)):
        outline, left, right = silhouette(p, a, apex, b)
        p.shape(outline + [(b[0], b[1] + 3), (a[0], a[1] + 3)], PAPER, 1.6)
        # shaded (right-hand) face: ridge from the summit to a point on the base, hatched downhill
        foot = (apex[0] + 4, b[1] + 1)
        face = [apex] + right[1:] + [foot]
        p.wash(face, WASH["stone"], 0.45)
        p.hatching(face, 72, 3.6, 0.9, INK, 0.8, inset=0.5)
        p.line([apex, (apex[0] + 1, (apex[1] + foot[1]) / 2), foot], 1.3, INK)
        # a few strokes of rock texture on the lit face
        for i in range(4):
            t = 0.25 + i * 0.17
            x = left[0][0] + (apex[0] - left[0][0]) * t
            y = left[0][1] + (apex[1] - left[0][1]) * t
            p.line([(x + 3, y + 7), (x + 7, y + 17)], 0.9, INK_SOFT, op=0.8)
    p.ground(155, 6, 232)
    return p.svg(240, 175)


def hills() -> str:
    p = Pen(2)
    p.wash(Pen.blob(120, 150, 108, 9, 18, 4), WASH["sand"], 0.4)
    for x0, x1, top, y in ((60, 168, 86, 126), (-2, 100, 60, 150), (130, 240, 70, 156), (60, 150, 100, 158)):
        mid = (x0 + x1) / 2
        arc = Pen.bez((x0, y), (mid, top - (y - top) * 0.55), (x1, y), 18)
        dome = arc
        p.shape(dome + [(x1, y + 3), (x0, y + 3)], PAPER, 1.5)
        face = [p_ for p_ in arc if p_[0] > mid + (x1 - x0) * 0.04] + [(x1, y + 2), (mid + (x1 - x0) * 0.04, y + 2)]
        p.wash(face, WASH["earth"], 0.45)
        p.hatching(face, 62, 3.4, 0.85, INK, 0.75, inset=0.6)
    for x, y in ((28, 120), (92, 108), (150, 126), (210, 128), (64, 150)):
        p.line([(x, y), (x - 2, y - 5)], 0.9, INK_SOFT)
        p.line([(x, y), (x + 1, y - 6)], 0.9, INK_SOFT)
        p.line([(x, y), (x + 3, y - 4)], 0.9, INK_SOFT)
    return p.svg(240, 165)


def _round_tree(p: Pen, x, y, h, wash):
    """Scalloped crown on a stick."""
    rx, ry = h * 0.30, h * 0.36
    cy = y - h * 0.62
    n = 8
    pts = []
    for i in range(n * 6 + 1):
        a = 2 * math.pi * i / (n * 6)
        bump = 1 + 0.16 * abs(math.sin(a * n / 2))
        pts.append((x + math.cos(a) * rx * bump, cy + math.sin(a) * ry * bump))
    p.line([(x, y), (x + 0.5, cy + ry * 0.7)], 1.7, INK)
    p.shape(pts, PAPER, 1.3, amp=0.15)
    face = [(x + math.cos(a) * rx * 0.97, cy + math.sin(a) * ry * 0.97) for a in [math.radians(k) for k in range(-70, 100, 12)]]
    p.wash(pts, wash, 0.55)
    p.hatching(face + [(x, cy)], 55, 2.6, 0.7, INK, 0.7, inset=0.4, wobble=0.3)
    p.line(Pen.bez((x - rx * 0.5, cy - ry * 0.1), (x - rx * 0.2, cy - ry * 0.6), (x + rx * 0.1, cy - ry * 0.2), 6), 0.8, INK_SOFT, hand=False)


def _pine(p: Pen, x, y, h, wash):
    w = h * 0.42
    p.line([(x, y), (x, y - h * 0.16)], 1.6, INK)
    pts = [(x - w / 2, y - h * 0.14), (x - w * 0.22, y - h * 0.40), (x - w * 0.36, y - h * 0.40), (x - w * 0.1, y - h * 0.68),
           (x - w * 0.24, y - h * 0.68), (x, y - h), (x + w * 0.24, y - h * 0.68), (x + w * 0.1, y - h * 0.68),
           (x + w * 0.36, y - h * 0.40), (x + w * 0.22, y - h * 0.40), (x + w / 2, y - h * 0.14)]
    p.shape(pts, PAPER, 1.3, amp=0.2)
    p.wash(pts, wash, 0.55)
    face = [(x, y - h), (x + w * 0.24, y - h * 0.68), (x + w * 0.36, y - h * 0.40), (x + w / 2, y - h * 0.14), (x, y - h * 0.14)]
    p.hatching(face, 70, 2.4, 0.7, INK, 0.75, inset=0.3, wobble=0.25)


def forest() -> str:
    p = Pen(3)
    p.wash(Pen.blob(120, 152, 106, 9, 18, 5), WASH["green"], 0.35)
    trees = [(30, 150, 62, "r"), (74, 146, 72, "p"), (118, 144, 84, "r"), (164, 146, 74, "p"), (208, 150, 62, "r"),
             (52, 164, 56, "r"), (98, 166, 60, "p"), (142, 166, 58, "r"), (186, 166, 54, "p")]
    for x, y, h, k in sorted(trees, key=lambda t: t[1]):
        (_round_tree if k == "r" else _pine)(p, x + p.r.uniform(-3, 3), y, h, WASH["green" if k == "r" else "dgreen"])
    return p.svg(240, 170)


def _palm(p: Pen, x, y, h, lean):
    tx, ty = x + lean, y - h
    trunk = Pen.bez((x, y), (x + lean * 0.1, y - h * 0.55), (tx, ty), 14)
    left = [(px - 2.6, py) for px, py in trunk]
    right = [(px + 2.6, py) for px, py in trunk]
    p.shape(left + right[::-1], PAPER, 1.3, amp=0.1)
    for i in range(2, 13, 2):
        px, py = trunk[i]
        p.line([(px - 2.6, py), (px + 2.6, py + 1.5)], 0.8, INK_SOFT, hand=False)
    for ang, ln in ((-165, 40), (-135, 44), (-100, 38), (-60, 44), (-28, 42), (-150, 30), (-45, 30)):
        a = math.radians(ang)
        ex, ey = tx + math.cos(a) * ln, ty + math.sin(a) * ln * 0.75 + ln * 0.3
        cx, cy = tx + math.cos(a) * ln * 0.55, ty + math.sin(a) * ln * 0.9 - 7
        top = Pen.bez((tx, ty), (cx, cy), (ex, ey), 8)
        bot = Pen.bez((ex, ey), (cx + 2, cy + 8), (tx, ty + 2), 8)
        frond = top + bot
        p.shape(frond, PAPER, 1.1, amp=0.1)
        p.wash(frond, WASH["dgreen"], 0.65)
        p.line(Pen.bez((tx, ty), (cx, cy + 3), (ex, ey), 8), 0.7, INK_SOFT, hand=False)
        for k in range(2, 7, 2):
            qx, qy = top[k]
            p.line([(qx, qy), (qx + math.cos(a + 1.2) * 4, qy + math.sin(a + 1.2) * 4 + 2)], 0.6, INK, op=0.7, hand=False)
    p.dot(tx - 3, ty + 5, 3, INK_SOFT)
    p.dot(tx + 3, ty + 6, 3, INK_SOFT)


def jungle() -> str:
    p = Pen(4)
    p.wash(Pen.blob(120, 158, 108, 10, 18, 6), WASH["dgreen"], 0.4)
    for x, y, h, lean in ((120, 152, 70, 2), (62, 150, 88, -14), (176, 150, 96, 14)):
        _palm(p, x, y, h, lean)
    # undergrowth: low scalloped bushes and big leaves
    for x, y, s in ((24, 162, 15), (92, 168, 14), (150, 166, 15), (210, 162, 14), (46, 168, 11), (190, 170, 11)):
        pts = []
        for i in range(25):
            a = math.pi + math.pi * i / 24
            bump = 1 + 0.2 * abs(math.sin(a * 3))
            pts.append((x + math.cos(a) * s * 1.2 * bump, y + math.sin(a) * s * 0.85 * bump))
        p.shape(pts, PAPER, 1.2, amp=0.1)
        p.wash(pts, WASH["green"], 0.6)
        p.hatching(pts, 60, 2.8, 0.7, INK, 0.65, inset=0.3, wobble=0.2)
    return p.svg(240, 175)


def swamp() -> str:
    p = Pen(5)
    pool = Pen.blob(120, 112, 100, 34, 18, 8, 0.1)
    p.shape(pool, PAPER, 1.5)
    p.wash(pool, WASH["blue"], 0.7)
    for y in (92, 104, 116, 128):
        x0 = 34 + abs(y - 110) * 0.6
        x1 = 206 - abs(y - 110) * 0.6
        pts = [(x0 + (x1 - x0) * i / 24, y + 2 * math.sin(i * 1.3 + y)) for i in range(25)]
        p.line(pts, 0.8, INK_SOFT, op=0.7, dash="9 5", hand=False)
    for x, y in ((24, 118), (60, 142), (118, 146), (176, 142), (216, 116), (48, 86), (190, 88), (120, 76)):
        for dx, dh in ((-4, 9), (0, 13), (4, 9)):
            p.line([(x, y), (x + dx, y - dh)], 1.0, INK)
        p.line([(x - 6, y + 1), (x + 6, y + 1)], 0.8, INK_SOFT, op=0.8)
    for x, y in ((38, 100), (206, 104), (150, 126)):          # bulrush
        p.line([(x, y + 8), (x + 1, y - 22)], 1.2, INK)
        p.shape(Pen.blob(x + 1, y - 26, 2.6, 6.5, 8, 9, 0.05), INK_SOFT, 1.0)
    return p.svg(240, 165)


def lake() -> str:
    p = Pen(6)
    shore = Pen.blob(120, 88, 104, 46, 22, 12, 0.09)
    outer = Pen.blob(120, 88, 109, 50, 22, 12, 0.09)
    p.line(outer, 0.8, INK_SOFT, op=0.7, close=True)
    p.shape(shore, PAPER, 1.7)
    p.wash(shore, WASH["blue"], 0.85)
    for i in range(9):                                       # shore ticks
        a = math.radians(200 + i * 17)
        x, y = 120 + math.cos(a) * 112, 88 + math.sin(a) * 53
        p.line([(x, y), (x + math.cos(a) * 5, y + math.sin(a) * 5)], 0.8, INK_SOFT, op=0.8)
    for row, (y, n) in enumerate(((60, 3), (78, 4), (96, 4), (114, 3))):
        for k in range(n):
            x = 120 + (k - (n - 1) / 2) * 46 + (row % 2) * 12
            pts = Pen.bez((x - 14, y), (x - 7, y - 6), (x, y), 6) + Pen.bez((x, y), (x + 7, y + 6), (x + 14, y), 6)[1:]
            p.line(pts, 0.9, INK, op=0.8, hand=False)
    return p.svg(240, 150)


def plains() -> str:
    p = Pen(7)
    p.wash(Pen.blob(120, 134, 108, 26, 20, 10, 0.1), WASH["sand"], 0.5)
    for _ in range(46):
        x, y = p.r.uniform(14, 226), p.r.uniform(108, 152)
        h = p.r.uniform(5, 9)
        p.line([(x, y), (x - 2.5, y - h)], 0.9, INK)
        p.line([(x, y), (x + 0.5, y - h - 2)], 0.9, INK)
        p.line([(x, y), (x + 3, y - h + 1)], 0.9, INK)
    for _ in range(26):                                      # the long dashes old maps use for open ground
        x, y = p.r.uniform(10, 214), p.r.uniform(104, 156)
        p.line([(x, y), (x + p.r.uniform(8, 16), y + p.r.uniform(-0.6, 0.6))], 0.8, INK_SOFT, op=0.55, hand=False)
    for x, y in ((58, 128), (126, 118), (190, 126)):         # sheaves of grain
        p.line([(x, y), (x, y - 30)], 1.2, INK)
        for i in range(5):
            yy = y - 30 + i * 5.5
            p.line([(x, yy + 3), (x - 6, yy - 2)], 1.1, INK)
            p.line([(x, yy + 3), (x + 6, yy - 2)], 1.1, INK)
        p.line([(x, y - 30), (x, y - 38)], 1.3, INK)
    return p.svg(240, 165)


# ------------------------------------------------------------------ features
def hut(flag=False) -> str:
    p = Pen(8)
    if flag:
        p.line([(60, 26), (60, -20)], 1.6, INK)
        p.shape([(60, -20), (82, -13), (60, -6)], RED, 1.2)
    wall = [(12, 66), (12, 40), (68, 40), (68, 66)]
    p.shape(wall, PAPER, 1.5)
    p.hatching([(40, 40), (68, 40), (68, 66), (40, 66)], 70, 3.0, 0.8, INK, 0.7, inset=0.4)
    roof = [(2, 42), (40, 6), (78, 42), (66, 38), (40, 34), (14, 38)]
    p.shape(roof, PAPER, 1.6)
    p.wash(roof, WASH["earth"], 0.7)
    p.hatching(roof, 80, 3.0, 0.8, INK, 0.75, inset=0.5, wobble=0.3)
    p.shape([(33, 66), (33, 48), (40, 43), (47, 48), (47, 66)], INK_SOFT, 1.3)
    if flag:
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 78" width="96" height="78">'
                f'<g transform="translate(0,26)">{"".join(p.parts)}</g></svg>')
    return p.svg(80, 78)


def empire() -> str:
    p = Pen(9)
    tiers = ((6, 114, 98), (16, 104, 80), (26, 94, 62), (36, 84, 46))
    for x0, x1, y0 in tiers:
        front = [(x0, y0), (x1, y0), (x1 - 4, y0 - 18), (x0 + 4, y0 - 18)]
        p.shape(front, PAPER, 1.6)
        side = [(x1 - 22, y0), (x1, y0), (x1 - 4, y0 - 18), (x1 - 20, y0 - 18)]
        p.wash(side, WASH["stone"], 0.7)
        p.hatching(side, 75, 3.0, 0.8, INK, 0.75, inset=0.4, wobble=0.3)
    for i in range(7):                                       # steps up the middle
        y = 98 - i * 7.5
        p.line([(52 + i * 1.2, y), (68 - i * 1.2, y)], 0.8, INK_SOFT, hand=False)
    p.shape([(46, 46), (74, 46), (74, 14), (46, 14)], PAPER, 1.6)
    p.hatching([(62, 14), (74, 14), (74, 46), (62, 46)], 75, 3.0, 0.8, INK, 0.75, inset=0.4)
    p.shape([(40, 16), (80, 16), (60, 0)], WASH["red"], 1.6)
    p.shape([(54, 46), (54, 30), (60, 24), (66, 30), (66, 46)], INK_SOFT, 1.2)
    p.line([(60, 0), (60, -16)], 1.5, INK)
    p.shape([(60, -16), (80, -11), (60, -6)], RED, 1.1)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 112" width="120" height="112"><g transform="translate(0,16)">{"".join(p.parts)}</g></svg>'


def cataract() -> str:
    p = Pen(10)
    water = Pen.blob(60, 31, 56, 21, 14, 13, 0.06)
    p.wash(water, WASH["blue"], 0.9)
    p.line(water, 1.2, INK, close=True)
    for row, y in enumerate((16, 28, 40)):
        pts = []
        for i in range(25):
            x = 10 + i * 4.0
            pts.append((x, y + (4 if i % 2 else -4) * (0.6 if row == 1 else 1)))
        p.line(pts, 1.0, INK, op=0.85, hand=False)
    for x, y, r in ((24, 31, 5), (60, 22, 4.5), (92, 33, 5), (44, 42, 3.5), (78, 14, 3.5)):
        rock = Pen.blob(x, y, r * 1.2, r, 9, int(x), 0.12)
        p.shape(rock, PAPER, 1.2, amp=0.1)
        p.hatching(rock, 60, 2.0, 0.7, INK, 0.7, inset=0.2, wobble=0.2)
    return p.svg(120, 62)


# ------------------------------------------------------------------ medallions
def medallion(inner: str, fill="#efdfb2") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">'
            f'<circle cx="32" cy="32" r="29" fill="{fill}" stroke="{INK}" stroke-width="2.2"/>'
            f'<circle cx="32" cy="32" r="25" fill="none" stroke="{INK}" stroke-width="0.9"/>'
            f'<circle cx="32" cy="32" r="27" fill="none" stroke="{INK_SOFT}" stroke-width="0.5" stroke-dasharray="1.5 2.2"/>'
            + inner + "</svg>")


def _poly(pts, fill="none", w=1.4, col=INK, close=True):
    d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + (" Z" if close else "")
    return f'<path d="{d}" fill="{fill}" stroke="{col}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>'


def _hatch_svg(poly, angle, spacing, w=0.8, op=0.8):
    segs = Pen.hatch(poly, angle, spacing, 0.3)
    return "".join(f'<path d="M{a[0]:.1f},{a[1]:.1f} L{b[0]:.1f},{b[1]:.1f}" stroke="{INK}" stroke-width="{w}" '
                   f'stroke-linecap="round" opacity="{op}"/>' for a, b in segs)


def interest_icons() -> dict[str, str]:
    out = {}
    pool = Pen.blob(32, 39, 16, 8, 12, 2, 0.05)
    s = _poly(pool, WASH["blue"], 1.5)
    s += "".join(f'<path d="M{x},{y} q3,-3 6,0 t6,0" fill="none" stroke="{INK}" stroke-width="0.9" stroke-linecap="round"/>'
                 for x, y in ((22, 38), (28, 42), (30, 35)))
    s += f'<circle cx="26" cy="26" r="6" fill="{OCHRE}" stroke="{INK}" stroke-width="1.4"/><circle cx="38" cy="24" r="6.5" fill="{OCHRE}" stroke="{INK}" stroke-width="1.4"/>'
    s += f'<path d="M23,24 q2,-3 5,-2 M35,22 q2,-3 5,-2" stroke="#fff6d0" stroke-width="1.2" fill="none" stroke-linecap="round"/>'
    out["lagos_de_oro"] = medallion(s)

    wall = [(15, 48), (15, 30), (22, 24), (28, 30), (32, 26), (38, 34), (44, 28), (49, 34), (49, 48)]
    s = _poly(wall, PAPER, 1.5) + _hatch_svg([(32, 28), (49, 34), (49, 48), (32, 48)], 70, 2.6)
    s += _poly([(28, 48), (28, 40), (32, 36), (36, 40), (36, 48)], INK_SOFT, 1.1)
    s += f'<path d="M23,10 V22 M18,15 H28" stroke="{INK}" stroke-width="2.4" stroke-linecap="round"/>'
    out["ruined_mission"] = medallion(s)

    body = [(13, 40), (14, 30), (20, 24), (28, 23), (34, 27), (42, 27), (48, 31), (48, 40), (45, 40), (44, 46), (41, 46), (40, 40),
            (24, 40), (23, 46), (20, 46), (19, 40)]
    s = _poly(body, PAPER, 1.5) + _hatch_svg(body, 70, 2.4)
    s += _poly([(44, 28), (52, 26), (54, 33), (49, 36)], PAPER, 1.4) + f'<path d="M50,26 l3,-5 M47,27 l1,-6" stroke="{INK}" stroke-width="1.6" stroke-linecap="round"/>'
    out["migration"] = medallion(s)

    star = []
    for i in range(16):
        a = -math.pi / 2 + i * math.pi / 8
        r = 21 if i % 2 == 0 else 8
        if i % 4 == 0:
            r = 24
        star.append((32 + math.cos(a) * r, 32 + math.sin(a) * r))
    s = _poly(star, OCHRE, 1.5) + _hatch_svg([(32, 32)] + [star[i] for i in range(4, 9)], 70, 2.0, 0.6)
    s += f'<circle cx="32" cy="32" r="4" fill="{PAPER}" stroke="{INK}" stroke-width="1.2"/>'
    out["natural_wonder"] = medallion(s)

    s = f'<circle cx="32" cy="32" r="12" fill="{INK}"/>'
    for i in range(16):
        a = i * math.pi / 8
        L = 20 if i % 2 == 0 else 16
        s += f'<path d="M{32 + math.cos(a) * 15:.1f},{32 + math.sin(a) * 15:.1f} L{32 + math.cos(a) * L:.1f},{32 + math.sin(a) * L:.1f}" stroke="{INK}" stroke-width="1.5" stroke-linecap="round"/>'
    s += f'<circle cx="32" cy="32" r="14" fill="none" stroke="{OCHRE}" stroke-width="1.6"/>'
    out["predict_eclipse"] = medallion(s)

    crown = [(15, 44), (16, 26), (24, 35), (32, 19), (40, 35), (48, 26), (49, 44)]
    s = _poly(crown, OCHRE, 1.6) + _hatch_svg([(32, 19), (40, 35), (48, 26), (49, 44), (32, 44)], 70, 2.4, 0.6)
    s += "".join(f'<circle cx="{x}" cy="{y}" r="2.4" fill="{RED}" stroke="{INK}" stroke-width="0.9"/>' for x, y in ((16, 24), (32, 17), (48, 24)))
    s += f'<path d="M16,40 H49" stroke="{INK}" stroke-width="1.2"/>'
    out["princess_kantyi"] = medallion(s)

    dome = Pen.bez((17, 36), (18, 10), (32, 12), 10) + Pen.bez((32, 12), (46, 10), (47, 36), 10)[1:]
    s = _poly(dome, "#c4bba7", 1.6) + _hatch_svg(dome, 72, 2.3)
    brim = Pen.bez((7, 33), (12, 46), (32, 44), 8) + Pen.bez((32, 44), (52, 46), (57, 33), 8)[1:] + Pen.bez((57, 33), (50, 38), (47, 36), 4)[1:] \
        + [(17, 36)] + Pen.bez((17, 36), (14, 38), (7, 33), 4)[1:]
    s += _poly(brim, "#d4ccb8", 1.6)
    s += _poly(Pen.bez((23, 20), (32, -1), (41, 20), 10) + Pen.bez((41, 20), (32, 6), (23, 20), 10)[1:], INK_SOFT, 1.2)
    s += f'<path d="M32,13 V37" stroke="{INK}" stroke-width="1.1"/>'
    s += f'<circle cx="21" cy="40" r="1.1" fill="{INK}"/><circle cx="43" cy="40" r="1.1" fill="{INK}"/>'
    out["diego_mendoza"] = medallion(s)

    s = f'<circle cx="28" cy="28" r="13" fill="{WASH["blue"]}" stroke="{INK}" stroke-width="3"/>'
    s += f'<path d="M38,38 L50,50" stroke="{INK}" stroke-width="6" stroke-linecap="round"/>'
    s += f'<path d="M21,26 q4,-7 11,-3" stroke="{PAPER}" stroke-width="2" fill="none" stroke-linecap="round"/>'
    out["_event_interest"] = medallion(s)
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    files = {"mountains": mountains(), "hills": hills(), "forest": forest(), "plains": plains(),
             "jungle": jungle(), "swamp": swamp(), "lake": lake(),
             "village": hut(False), "peaceful": hut(True), "empire": empire(), "cataract": cataract()}
    for k, v in interest_icons().items():
        files[("event_interest" if k == "_event_interest" else "interest_" + k)] = v
    for name, text in files.items():
        (OUT / f"{name}.svg").write_text(text, encoding="utf-8")
    print(f"wrote {len(files)} SVG files to {OUT}")


if __name__ == "__main__":
    main()
