"""Paints the 'Vintage' version of the map background: an aged, hand-coloured sixteenth-century chart.

    python tools/make_vintage_map.py

Like make_illustrated_map.py it reuses the coastline and river course of the classic map-only background, so every hex
stays exactly where map.json says it is, and it writes lost_expedition/gui/assets/map_background_vintage.jpg (same size
and origin as the classic one).  What it paints: stained vellum, a coloured coastal band, a verdigris sea engraved
with echoing shore lines and wave marks, a ruled hex grid pinned at its corners, a hatched river, and - in the open
water - a compass rose, galleons, a sea serpent and a dated ribbon.  Needs numpy, pillow and scipy (requirements-dev.txt).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lost_expedition.hexmap import Board          # noqa: E402
from make_illustrated_map import bridge_gaps, masks, wobble   # noqa: E402,F401  (same land/sea/river detection)

SRC = ROOT / "lost_expedition" / "gui" / "assets" / "map_background.jpg"
OUT = ROOT / "lost_expedition" / "gui" / "assets" / "map_background_vintage.jpg"
ORIGIN = (0, 420)                                  # keep in sync with make_map_background.py / gui/assets.py
SS = 2                                             # supersampling for lines
DS = 3                                             # supersampling for the decorations

INK = (58, 38, 24)
INK_BLUE = (48, 62, 70)
RED = (168, 56, 42)
OCHRE = (214, 170, 76)
PAPER = (241, 227, 189)                            # hex fill; the vintage glyph SVGs use the same colour
FONTS = [Path("/usr/share/fonts/truetype/google-fonts/ofl/cardo/Cardo-Regular.ttf"),
         Path("C:/Windows/Fonts/pala.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf")]

rng = np.random.default_rng(1572)


def noise(shape, sigma):
    n = ndi.gaussian_filter(rng.standard_normal(shape), sigma)
    return n / n.std()


def blend(base, col, alpha):
    return base * (1 - alpha[..., None]) + np.asarray(col, float) * alpha[..., None]


def font(size):
    for f in FONTS:
        if f.is_file():
            return ImageFont.truetype(str(f), size)
    return ImageFont.load_default()


# ------------------------------------------------------------------ decorations (drawn big, shrunk for smooth lines)
class Patch:
    """A transparent RGBA drawing sheet centred on (cx, cy), `half` pixels either side."""

    def __init__(self, half: int):
        self.half = half
        n = 2 * half * DS
        self.im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def p(self, x, y):                       # local coordinates (centre = 0,0, 1 unit = 1 final pixel)
        return ((x + self.half) * DS, (y + self.half) * DS)

    def poly(self, pts, fill=None, outline=INK, w=1.6):
        P = [self.p(x, y) for x, y in pts]
        if fill is not None:
            self.d.polygon(P, fill=fill + (255,) if len(fill) == 3 else fill)
        if outline is not None:
            self.d.line(P + [P[0]], fill=outline + (255,), width=max(1, int(w * DS)), joint="curve")

    def line(self, pts, col=INK, w=1.4, alpha=255):
        self.d.line([self.p(x, y) for x, y in pts], fill=col + (alpha,), width=max(1, int(w * DS)), joint="curve")

    def disc(self, x, y, r, fill=None, outline=INK, w=1.4):
        (x0, y0), (x1, y1) = self.p(x - r, y - r), self.p(x + r, y + r)
        self.d.ellipse([x0, y0, x1, y1], fill=None if fill is None else fill + (255,),
                       outline=None if outline is None else outline + (255,), width=max(1, int(w * DS)))

    def hatch(self, poly, angle, spacing, w=0.9, alpha=200, col=INK):
        a = math.radians(angle)
        dx, dy = math.cos(a), math.sin(a)
        nx, ny = -dy, dx
        cs = [nx * x + ny * y for x, y in poly]
        c = min(cs) + spacing / 2
        while c < max(cs):
            hits = []
            for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
                da, db = nx * x0 + ny * y0 - c, nx * x1 + ny * y1 - c
                if da * db < 0:
                    t = da / (da - db)
                    x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
                    hits.append((dx * x + dy * y, x, y))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self.line([(hits[i][1], hits[i][2]), (hits[i + 1][1], hits[i + 1][2])], col, w, alpha)
            c += spacing

    def text(self, x, y, s, size, fill=INK, spacing=0.0, anchor="mm"):
        f = font(int(size * DS))
        total = sum(self.d.textlength(ch, font=f) for ch in s) + spacing * DS * (len(s) - 1)
        px, py = self.p(x, y)
        px -= total / 2
        for ch in s:
            self.d.text((px, py), ch, font=f, fill=fill + (255,), anchor="lm")
            px += self.d.textlength(ch, font=f) + spacing * DS

    def result(self):
        n = 2 * self.half
        return np.array(self.im.resize((n, n), Image.LANCZOS)).astype(float) / 255


def bez(p0, p1, p2, n=12):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in (i / n for i in range(n + 1))]


def compass_rose(R=100):
    P = Patch(R + 12)
    P.disc(0, 0, R, fill=(236, 218, 176), outline=INK, w=2.2)
    P.disc(0, 0, R - 5, fill=None, outline=INK, w=1.0)
    for i in range(96):
        a = 2 * math.pi * i / 96
        L = 12 if i % 8 == 0 else (8 if i % 4 == 0 else 4.5)
        P.line([(math.cos(a) * (R - 5), math.sin(a) * (R - 5)), (math.cos(a) * (R - 5 - L), math.sin(a) * (R - 5 - L))], INK, 0.9)
    P.disc(0, 0, R * 0.60, fill=None, outline=INK, w=1.0)
    P.disc(0, 0, R * 0.56, fill=None, outline=INK, w=0.6)

    def point(angle, length, width, left_col, right_col):
        a = math.radians(angle)
        tip = (math.cos(a) * length, math.sin(a) * length)
        base = R * 0.09
        l = (math.cos(a - math.pi / 2) * width + math.cos(a) * base, math.sin(a - math.pi / 2) * width + math.sin(a) * base)
        r = (math.cos(a + math.pi / 2) * width + math.cos(a) * base, math.sin(a + math.pi / 2) * width + math.sin(a) * base)
        P.poly([(0, 0), l, tip], left_col, INK, 1.1)
        P.poly([(0, 0), r, tip], right_col, INK, 1.1)

    light, dark = (246, 236, 206), INK
    for k in range(8):                                      # sixteen-point star: minor, then intercardinal, then cardinal
        point(-90 + 22.5 + 45 * k, R * 0.50, R * 0.045, light, (150, 120, 84))
    for k in range(4):
        point(-90 + 45 + 90 * k, R * 0.72, R * 0.085, light, dark)
    for k in range(4):
        point(-90 + 90 * k, R * 0.96 if k == 0 else R * 0.88, R * 0.115, RED if k % 2 == 0 else light, dark if k % 2 else (122, 36, 28))
    P.disc(0, 0, R * 0.07, fill=OCHRE, outline=INK, w=1.2)
    # north is marked with a fleur-de-lis-ish trefoil and a letter, as on the old charts
    P.disc(0, -R * 1.06, 0.045 * R, fill=INK, outline=None)
    P.disc(-0.07 * R, -R * 1.02, 0.035 * R, fill=INK, outline=None)
    P.disc(0.07 * R, -R * 1.02, 0.035 * R, fill=INK, outline=None)
    return P.result(), R + 12


def galleon(S=1.0, flip=False):
    half = int(120 * S)
    P = Patch(half)

    def T(pts):
        return [((-x if flip else x) * S, y * S) for x, y in pts]
    # hull and castles
    hull = T([(-92, 20), (-96, 8), (-80, 6), (-80, -12), (-62, -12), (-62, 4), (60, 4), (84, -6), (104, -10), (96, 10), (78, 26),
              (40, 34), (-52, 34), (-84, 30)])
    P.poly(hull, (214, 190, 140), INK, 1.8)
    P.hatch(T([(-90, 22), (-86, 30), (40, 34), (78, 26), (96, 10), (60, 4), (-62, 4)]), 8, 3.0, 0.7, 150)
    P.line(T([(-88, 16), (96, 4)]), INK, 1.0)
    for x in (-40, -20, 0, 20, 40):                         # gun ports
        pts = T([(x - 3, 16), (x + 3, 16), (x + 3, 22), (x - 3, 22)])
        P.poly(pts, INK, None)
    P.poly(T([(-80, -12), (-80, -20), (-62, -20), (-62, -12)]), (214, 190, 140), INK, 1.4)
    P.line(T([(104, -10), (126, -22)]), INK, 2.0)              # bowsprit
    masts = [(-52, -86, 38), (-4, -126, 52), (46, -100, 44)]
    for mx, top, sw in masts:
        P.line(T([(mx, 4), (mx, top)]), INK, 2.2)
        base = top + 26
        # main course and topsail: billowed squares, the largest one with a red cross
        for k, (y0, y1, wd) in enumerate(((base + 10, 0, sw), (top + 4, base + 6, sw * 0.7))):
            curve_l = bez((mx - wd, y0), (mx - wd - 4, (y0 + y1) / 2), (mx - wd + 2, y1), 6)
            curve_r = bez((mx + wd, y1), (mx + wd + 6, (y0 + y1) / 2), (mx + wd, y0), 6)
            sail = T(curve_l + curve_r)
            P.poly(sail, (248, 240, 214), INK, 1.5)
            P.hatch(T([(mx + wd * 0.2, y0), (mx + wd, y0), (mx + wd + 4, (y0 + y1) / 2), (mx + wd, y1), (mx + wd * 0.2, y1)]), 80, 3.2, 0.6, 110)
            P.line(T([(mx - wd - 2, y0), (mx + wd + 2, y0)]), INK, 1.6)
            if k == 0 and mx == -4:
                cx, cy = mx, (y0 + y1) / 2
                for dx, dy in ((0, 1), (1, 0)):
                    P.line(T([(cx - dx * 14, cy - dy * 17), (cx + dx * 14, cy + dy * 17)]), RED, 5.0)
        P.line(T([(mx, top), (mx + 2, top - 10)]), INK, 1.6)
        P.poly(T([(mx + 2, top - 10), (mx + 22, top - 5), (mx + 2, top)]), RED, INK, 1.0)
    for k in range(-3, 4):                                  # rigging
        P.line(T([(-4, -118), (-4 + k * 34, 4)]), INK, 0.6, 140)
    # waves under the keel
    for i in range(7):
        x = -120 + i * 36
        P.line(T(bez((x, 38), (x + 9, 28), (x + 18, 38), 6) + bez((x + 18, 38), (x + 27, 48), (x + 36, 38), 6)[1:]), INK_BLUE, 1.3)
    return P.result(), half


def serpent(S=1.0):
    half = int(115 * S)
    P = Patch(half)
    base = 36 * S

    def hump(cx, w, h, thick):
        outer = [(cx + math.cos(a) * w, base - math.sin(a) * h) for a in np.linspace(math.pi, 0, 24)]
        inner = [(cx + math.cos(a) * (w - thick), base - math.sin(a) * (h - thick)) for a in np.linspace(0, math.pi, 24)]
        pts = [(x, y) for x, y in outer + inner]
        P.poly(pts, (170, 160, 104), INK, 1.8)
        P.hatch(pts, 55, 3.2, 0.7, 150)
        for k in range(0, 24, 3):                           # scales
            x, y = outer[k]
            P.line([(x - 3, y + 4), (x, y + 8), (x + 3, y + 4)], INK, 0.8, 190)
    hump(-12 * S, 24 * S, 28 * S, 12 * S)
    hump(40 * S, 22 * S, 24 * S, 11 * S)
    # tail with a fin
    P.poly([(60 * S, base), (72 * S, base - 8 * S), (92 * S, base - 24 * S), (84 * S, base - 6 * S), (100 * S, base - 8 * S),
            (80 * S, base + 4 * S)], (170, 160, 104), INK, 1.6)
    # neck and head, rising on the left
    neck_out = bez((-36 * S, base), (-48 * S, base - 36 * S), (-70 * S, base - 74 * S), 12)
    neck_in = bez((-60 * S, base), (-66 * S, base - 30 * S), (-84 * S, base - 56 * S), 12)
    P.poly(neck_out + neck_in[::-1], (170, 160, 104), INK, 1.8)
    P.hatch(neck_out + neck_in[::-1], 50, 3.0, 0.7, 150)
    hx, hy = -86 * S, base - 68 * S
    head = [(hx + 12 * S, hy + 4 * S), (hx + 4 * S, hy - 12 * S), (hx - 14 * S, hy - 14 * S), (hx - 34 * S, hy - 4 * S),
            (hx - 30 * S, hy + 4 * S), (hx - 16 * S, hy + 2 * S), (hx - 6 * S, hy + 10 * S)]
    P.poly(head, (180, 170, 110), INK, 1.8)
    P.line([(hx - 32 * S, hy - 1 * S), (hx - 14 * S, hy - 3 * S)], INK, 1.2)                  # mouth
    P.line([(hx - 30 * S, hy + 1 * S), (hx - 44 * S, hy + 8 * S), (hx - 38 * S, hy + 2 * S)], RED, 1.6)   # tongue
    P.disc(hx - 8 * S, hy - 7 * S, 2.4 * S, fill=INK, outline=None)
    for k in range(4):                                       # spines along the neck
        t = 0.15 + k * 0.22
        x = neck_out[int(t * 12)][0]
        y = neck_out[int(t * 12)][1]
        P.poly([(x, y), (x - 4 * S, y - 9 * S), (x + 3 * S, y - 3 * S)], RED, INK, 0.9)
    for i in range(6):                                       # water
        x = -112 * S + i * 40 * S
        P.line(bez((x, base + 4 * S), (x + 10, base - 6 * S), (x + 20 * S, base + 4 * S), 6) + bez((x + 20 * S, base + 4 * S), (x + 30 * S, base + 14 * S), (x + 40 * S, base + 4 * S), 6)[1:], INK_BLUE, 1.3)
    return P.result(), half


def ribbon(text="ANNO · M · D · LXXII", w=250, h=36):
    half = int(w / 2 + 50)
    P = Patch(half)
    top, bot = -h / 2, h / 2
    P.poly([(-w / 2 - 30, top + 12), (-w / 2 + 4, top + 12), (-w / 2 + 4, bot + 12), (-w / 2 - 30, bot + 12), (-w / 2 - 18, top / 2 + bot / 2 + 12)],
           (226, 204, 150), INK, 1.5)
    P.poly([(w / 2 + 30, top + 12), (w / 2 - 4, top + 12), (w / 2 - 4, bot + 12), (w / 2 + 30, bot + 12), (w / 2 + 18, top / 2 + bot / 2 + 12)],
           (226, 204, 150), INK, 1.5)
    P.poly([(-w / 2, top), (w / 2, top), (w / 2, bot), (-w / 2, bot)], (247, 238, 210), INK, 1.8)
    P.poly([(-w / 2 + 4, bot), (-w / 2 + 4, bot + 12), (-w / 2, bot)], (170, 140, 96), INK, 1.1)
    P.poly([(w / 2 - 4, bot), (w / 2 - 4, bot + 12), (w / 2, bot)], (170, 140, 96), INK, 1.1)
    P.line([(-w / 2 + 8, top + 4), (w / 2 - 8, top + 4)], INK, 0.7)
    P.line([(-w / 2 + 8, bot - 4), (w / 2 - 8, bot - 4)], INK, 0.7)
    P.text(0, 0, text, 17, INK, spacing=2.2)
    return P.result(), half


def label(text, size, spacing, w=1.0):
    half = int(len(text) * (size * 0.72 + spacing) / 2) + 20
    P = Patch(half)
    P.text(0, 0, text, size, INK_BLUE, spacing=spacing)
    return P.result(), half


# ------------------------------------------------------------------ the map
def main():
    src = np.array(Image.open(SRC).convert("RGB"))
    h, w, _ = src.shape
    sea, river = masks(src)
    board = Board()
    ox, oy = ORIGIN

    # hexes first: we need their footprint to keep decorations off them
    polys = {hid: [(px - ox, py - oy) for px, py in board.polygon(hid)] for hid in board.hexes}
    edges = {}
    for hid, pts in polys.items():
        for i in range(6):
            a, b = pts[i], pts[(i + 1) % 6]
            key = tuple(sorted((tuple(np.round(a, 1)), tuple(np.round(b, 1)))))
            p, q = (a, b) if (round(a[0], 1), round(a[1], 1)) <= (round(b[0], 1), round(b[1], 1)) else (b, a)
            edges.setdefault(key, wobble(p, q, 1.9, key))
    fill = Image.new("L", (w * SS, h * SS), 0)
    fd = ImageDraw.Draw(fill)
    for hid, pts in polys.items():
        ring = []
        for i in range(6):
            a, b = pts[i], pts[(i + 1) % 6]
            key = tuple(sorted((tuple(np.round(a, 1)), tuple(np.round(b, 1)))))
            seg = edges[key]
            if (round(a[0], 1), round(a[1], 1)) > (round(b[0], 1), round(b[1], 1)):
                seg = seg[::-1]
            ring += seg
        fd.polygon([(x * SS, y * SS) for x, y in ring], fill=255)
    hexa = np.array(fill.resize((w, h), Image.LANCZOS)).astype(float) / 255

    d_sea = ndi.distance_transform_edt(sea)
    d_land = ndi.distance_transform_edt(~sea)
    sea_alpha = np.clip((ndi.gaussian_filter(sea.astype(float), 2.0) - 0.5) * 5 + 0.5, 0, 1)

    # ---- vellum -----------------------------------------------------------------------------------------------------------
    vy, vx = np.mgrid[0:h, 0:w]
    base = np.ones((h, w, 3)) * np.array([226, 203, 152], float)
    base *= (1 + 0.035 * noise((h, w), 80) + 0.022 * noise((h, w), 22) + 0.012 * noise((h, w), 4))[..., None]
    stains = np.clip(noise((h, w), 120) - 0.9, 0, None)                      # tea-coloured blotches
    base = blend(base, (170, 124, 70), np.clip(stains * 0.16, 0, 0.3))
    fib = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fdw = ImageDraw.Draw(fib)
    for _ in range(7000):                                                    # fibres
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        ang, ln = rng.uniform(0, np.pi), rng.uniform(4, 16)
        col = (255, 246, 220, 40) if rng.random() < 0.5 else (120, 84, 44, 34)
        fdw.line([(x, y), (x + math.cos(ang) * ln, y + math.sin(ang) * ln)], fill=col, width=1)
    fa = np.array(fib).astype(float)
    base = base * (1 - fa[..., 3:4] / 255) + fa[..., :3] * fa[..., 3:4] / 255

    # ---- land: coast-hugging colour wash, ink coastline, stippled shore -----------------------------------------------------
    land = base.copy()
    coast_band = np.exp(-d_land / 38.0) * (d_land < 140)
    land = blend(land, (206, 148, 96), coast_band * 0.42 * (0.7 + 0.3 * (noise((h, w), 20) > -0.3)))
    land = blend(land, (186, 146, 84), np.exp(-d_land / 90.0) * 0.18)
    stip = (rng.random((h, w)) < 0.050 * np.exp(-d_land / 55.0)) & (~sea)
    stip = ndi.binary_dilation(stip, iterations=0 if False else 1) & (rng.random((h, w)) < 0.7)
    land = blend(land, INK, stip.astype(float) * 0.55)

    # ---- sea: verdigris wash, echoing shore lines, wave marks ----------------------------------------------------------------
    t = 1 - np.exp(-d_sea / 170)
    shallow, deep = np.array([176, 198, 178], float), np.array([112, 148, 152], float)
    seac = shallow[None, None] * (1 - t[..., None]) + deep[None, None] * t[..., None]
    seac *= (base / np.array([226, 203, 152], float)) ** 1.0                    # the vellum shows through the wash
    seac *= (1 + 0.04 * noise((h, w), 40) + 0.025 * noise((h, w), 6))[..., None]
    dw = d_sea + 8 * noise((h, w), 26) + 3.0 * noise((h, w), 7)
    k = 0.95                                                                  # shore lines drift apart with distance
    u = k * np.sqrt(np.clip(dw, 0, None))
    spacing = np.maximum(2 * u / (k * k), 4.0)
    frac = np.abs(u - np.round(u))
    echo = ((frac * spacing < 0.95) & (np.round(u) >= 3)).astype(float)
    echo *= np.clip(1.15 - d_sea / 330, 0, 1) * (noise((h, w), 14) > -1.1)
    echo = ndi.gaussian_filter(echo, 0.7)
    seac = blend(seac, INK_BLUE, np.clip(echo * 1.5, 0, 0.75))
    img = land * (1 - sea_alpha[..., None]) + seac * sea_alpha[..., None]

    # wave marks in the open water (little rolling ~ strokes in staggered rows)
    wv = Image.new("L", (w * SS, h * SS), 0)
    wd = ImageDraw.Draw(wv)
    r2 = np.random.default_rng(15)
    row = 0
    for y in range(40, h - 20, 23):
        x = 20 + (row % 2) * 24
        while x < w - 30:
            xi, yi = int(x), int(y)
            if sea[min(h - 1, yi), min(w - 1, xi)] and d_sea[yi, xi] > 70 and r2.random() < 0.8:
                L = r2.uniform(24, 42)
                amp = r2.uniform(3.0, 4.6)
                pts = [(x + k, y + amp * math.sin(k / L * 2 * math.pi * 1.5)) for k in np.linspace(0, L, 14)]
                wd.line([(px * SS, py * SS) for px, py in pts], fill=int(r2.uniform(150, 235)), width=int(1.7 * SS), joint="curve")
            x += r2.uniform(46, 76)
        row += 1
    wa = ndi.gaussian_filter(np.array(wv.resize((w, h), Image.LANCZOS)).astype(float) / 255, 0.5)

    # ---- decorations in the open sea ------------------------------------------------------------------------------------------
    free = sea.copy()
    free[:34, :] = free[-34:, :] = free[:, :34] = free[:, -34:] = False
    free &= (ndi.distance_transform_edt(~(hexa > 0.5)) > 24)
    free &= ~ndi.binary_dilation(river, iterations=24)
    dfree = ndi.distance_transform_edt(free)
    placed: list[tuple[int, int, float]] = []
    layers = []
    wants = [("compass", 118, None, lambda: compass_rose(100)), ("galleon", 92, None, lambda: galleon(0.72)),
             ("serpent", 100, None, lambda: serpent(1.15)), ("ribbon", 0, (270, 62), lambda: ribbon()),
             ("galleon2", 74, None, lambda: galleon(0.52, True))]
    free_f = free.astype(float)
    for name, need, rect, make in wants:
        if rect:                                                             # a wide item: its whole rectangle must be open sea
            ok = ndi.uniform_filter(free_f, size=(rect[1], rect[0])) > 0.995
            score = np.where(ok, dfree, 0)
        else:
            score = dfree.copy()
        for (px, py, pr) in placed:
            score[(vx - px) ** 2 + (vy - py) ** 2 < (pr + (rect[0] / 2 if rect else need) + 10) ** 2] = 0
        k = int(score.argmax())
        cy, cx = divmod(k, w)
        if score[cy, cx] < (need * 0.9 if not rect else 1):
            print("no room for", name)
            continue
        arr, half = make()
        placed.append((cx, cy, need if not rect else rect[0] / 2))
        layers.append((name, cx, cy, arr, half))
        print("placed", name, "at", cx, cy)
        wa[(vx - cx) ** 2 + (vy - cy) ** 2 < (half * 0.9) ** 2] *= 0.0       # clear the wave marks under it
    img = blend(img, INK_BLUE, wa * 0.62 * sea_alpha)
    for name, cx, cy, arr, half in layers:
        x0, y0 = cx - half, cy - half
        xs0, ys0 = max(0, x0), max(0, y0)
        xs1, ys1 = min(w, x0 + 2 * half), min(h, y0 + 2 * half)
        sub = arr[ys0 - y0:ys1 - y0, xs0 - x0:xs1 - x0]
        a = sub[..., 3]
        if name in ("galleon", "galleon2", "serpent"):                       # a soft shadow on the water
            sh = ndi.gaussian_filter(ndi.shift(a, (5, 4), order=1), 3)
            img[ys0:ys1, xs0:xs1] = blend(img[ys0:ys1, xs0:xs1], (40, 56, 56), sh * 0.28 * (1 - a))
        img[ys0:ys1, xs0:xs1] = img[ys0:ys1, xs0:xs1] * (1 - a[..., None]) + sub[..., :3] * 255 * a[..., None]

    # ---- hex grid: vellum tiles, ruled in ink, pinned at the corners ----------------------------------------------------------
    shadow = ndi.gaussian_filter(ndi.shift(hexa, (4, 3), order=1), 5) * (1 - hexa)
    img = blend(img, (60, 40, 20), shadow * 0.26)
    tile = np.ones((h, w, 3)) * np.array(PAPER, float)
    tile *= (1 + 0.016 * noise((h, w), 34) + 0.012 * noise((h, w), 5))[..., None]
    img = img * (1 - hexa[..., None]) + tile * hexa[..., None]
    lines = Image.new("L", (w * SS, h * SS), 0)
    ld = ImageDraw.Draw(lines)
    for pts in edges.values():
        ld.line([(x * SS, y * SS) for x, y in pts], fill=255, width=int(3.4 * SS), joint="curve")
    verts = {}
    for pts in polys.values():
        for x, y in pts:
            verts[(round(x / 4), round(y / 4))] = (x, y)
    for x, y in verts.values():
        ld.ellipse([(x - 4.2) * SS, (y - 4.2) * SS, (x + 4.2) * SS, (y + 4.2) * SS], fill=255)
    la = ndi.gaussian_filter(np.array(lines.resize((w, h), Image.LANCZOS)).astype(float) / 255, 0.5)
    la *= 0.78 + 0.22 * (noise((h, w), 2.2) > -0.7)
    img = blend(img, (96, 66, 38), np.clip(la, 0, 1) * 0.92)

    # ---- ink coastline (drawn over the land and under the river) --------------------------------------------------------------
    coast = np.exp(-((d_land - 1.6) / 1.5) ** 2) * (~sea) * (hexa < 0.5)
    coast += np.exp(-((d_sea - 1.6) / 1.5) ** 2) * sea * (hexa < 0.5)
    img = blend(img, INK, np.clip(coast, 0, 1) * 0.9)

    # ---- river: double-lined, hatched, with the spring where it rises ---------------------------------------------------------
    edge_o = ndi.gaussian_filter(ndi.binary_dilation(river, iterations=6).astype(float), 0.9)
    edge_i = ndi.gaussian_filter(ndi.binary_dilation(river, iterations=3).astype(float), 0.9)
    img = blend(img, INK_BLUE, np.clip(edge_o, 0, 1) * 0.92)
    img = blend(img, (168, 196, 196), np.clip(edge_i, 0, 1) * 0.97)
    core = ndi.gaussian_filter(ndi.binary_dilation(river, iterations=1).astype(float), 0.8)
    cross = (np.mod(vx * 0.55 + vy * 0.83, 9.0) < 1.5).astype(float)           # engraved current marks across the stream
    img = blend(img, INK_BLUE, np.clip(edge_i, 0, 1) * cross * 0.45)
    img = blend(img, (96, 130, 138), np.clip(core, 0, 1) * 0.55)
    sx, sy = (board.data["river_source_px"][0] - ox, board.data["river_source_px"][1] - oy)
    sp = Image.new("L", (w * SS, h * SS), 0)
    sd = ImageDraw.Draw(sp)
    for rad, wd_ in ((18, 3), (11, 3)):
        sd.ellipse([(sx - rad) * SS, (sy - rad) * SS, (sx + rad) * SS, (sy + rad) * SS], outline=255, width=wd_ * SS)
    sd.ellipse([(sx - 4.5) * SS, (sy - 4.5) * SS, (sx + 4.5) * SS, (sy + 4.5) * SS], fill=255)
    sp = np.array(sp.resize((w, h), Image.LANCZOS)).astype(float) / 255
    img = blend(img, INK_BLUE, sp * 0.92)

    # ---- ageing: folds, foxing, burnt edges, grain ----------------------------------------------------------------------------
    for fx in (w * 0.33, w * 0.66):
        fold = np.exp(-((vx - fx - 14 * np.sin(vy / 140)) / 2.2) ** 2)
        img = blend(img, (255, 248, 226), fold * 0.14)
        img = blend(img, (90, 60, 30), np.exp(-((vx - fx - 3 - 14 * np.sin(vy / 140)) / 2.6) ** 2) * 0.07)
    fold = np.exp(-((vy - h * 0.5 - 6 * np.sin(vx / 220)) / 2.0) ** 2)
    img = blend(img, (255, 248, 226), fold * 0.12)
    fox = np.clip(noise((h, w), 3.0) - 2.9, 0, None)
    img = blend(img, (140, 92, 44), np.clip(fox * 1.4, 0, 0.55))
    ed = np.minimum.reduce([vx, vy, w - 1 - vx, h - 1 - vy]).astype(float)
    burn = np.exp(-ed / 55) * (0.55 + 0.45 * np.clip(noise((h, w), 30) * 0.5 + 0.5, 0, 1))
    img = blend(img, (112, 72, 34), np.clip(burn * 0.42, 0, 0.5))
    vig = 1 - 0.10 * np.clip((np.hypot((vx - w / 2) / (w / 2), (vy - h / 2) / (h / 2)) - 0.55) / 0.6, 0, 1) ** 1.4
    img *= vig[..., None]
    img += rng.normal(0, 2.0, (h, w))[..., None]
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(OUT, quality=92)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
