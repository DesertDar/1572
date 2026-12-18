"""Paints the 'Illustrated' version of the map background (parchment land, watercolour sea, soft hex grid, river).

    python tools/make_illustrated_map.py

It reuses the coastline and the river course of the classic map-only background, so every hex stays exactly where
map.json says it is, and writes lost_expedition/gui/assets/map_background_illustrated.jpg (same size and origin as the
classic one).  The things the printed board draws by hand (start mountains, "Start Here", the magnifier) are painted
by the GUI itself in Illustrated mode.  Needs numpy, pillow and scipy (requirements-dev.txt).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lost_expedition.hexmap import Board          # noqa: E402

SRC = ROOT / "lost_expedition" / "gui" / "assets" / "map_background.jpg"
OUT = ROOT / "lost_expedition" / "gui" / "assets" / "map_background_illustrated.jpg"
ORIGIN = (0, 420)                                  # keep in sync with make_map_background.py / gui/assets.py
SS = 2                                             # supersampling for hex outlines

rng = np.random.default_rng(1572)


def noise(shape, sigma):
    n = ndi.gaussian_filter(rng.standard_normal(shape), sigma)
    return n / n.std()


def blend(base, col, alpha):
    return base * (1 - alpha[..., None]) + np.asarray(col, float) * alpha[..., None]


def masks(src: np.ndarray):
    r, g, b = (src[..., i].astype(int) for i in range(3))
    sea = ndi.binary_opening((b - r > 15) & (r < 215), iterations=4)
    lab, n = ndi.label(sea)
    sizes = ndi.sum(sea, lab, range(1, n + 1))
    sea = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s > 20000])
    land = ~sea
    lab, n = ndi.label(land)                                    # specks of "land" inside the sea are noise
    sizes = ndi.sum(land, lab, range(1, n + 1))
    land = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s > 1500])
    river = (b - r > 35) & (g - r > 20) & (r < 120)
    lab, n = ndi.label(river, structure=np.ones((3, 3)))             # drop stray specks of "river"
    sizes = ndi.sum(river, lab, range(1, n + 1))
    river = np.isin(lab, [i + 1 for i, sz in enumerate(sizes) if sz > 300])
    river = ndi.binary_closing(river, iterations=7)
    river = bridge_gaps(river, 45)
    return ~land, river


def bridge_gaps(mask: np.ndarray, reach: int) -> np.ndarray:
    """Join pieces of the river that the colour threshold split (a faint patch of the printed line)."""
    lab, n = ndi.label(mask, structure=np.ones((3, 3)))
    pts = [np.argwhere(lab == i + 1) for i in range(n) if (lab == i + 1).sum() > 400]
    im = Image.fromarray(mask.astype(np.uint8) * 255)
    d = ImageDraw.Draw(im)
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            a = pts[i][::7]
            b = pts[j][::7]
            dist = np.hypot(a[:, None, 0] - b[None, :, 0], a[:, None, 1] - b[None, :, 1])
            k = np.unravel_index(dist.argmin(), dist.shape)
            if dist[k] < reach:
                d.line([(a[k[0]][1], a[k[0]][0]), (b[k[1]][1], b[k[1]][0])], fill=255, width=3)
                print("bridged river gap of", round(float(dist[k])), "px")
    return np.array(im) > 0


def wobble(p, q, amp, key):
    """A slightly hand-drawn line from p to q; the same edge always wobbles the same way."""
    r = np.random.default_rng(abs(hash(key)) % (2 ** 32))
    (x0, y0), (x1, y1) = p, q
    L = float(np.hypot(x1 - x0, y1 - y0))
    nx, ny = -(y1 - y0) / L, (x1 - x0) / L
    t = np.linspace(0, 1, max(8, int(L / 6)))
    off = sum(a * np.sin(2 * np.pi * f * t + ph) for a, f, ph in
              ((amp, 2.3, r.uniform(0, 6.3)), (amp * 0.6, 5.1, r.uniform(0, 6.3)), (amp * 0.3, 11.0, r.uniform(0, 6.3))))
    off *= np.sin(np.pi * t) ** 0.5                              # corners stay put
    return [(x0 + (x1 - x0) * ti + nx * o, y0 + (y1 - y0) * ti + ny * o) for ti, o in zip(t, off)]


def main():
    src = np.array(Image.open(SRC).convert("RGB"))
    h, w, _ = src.shape
    sea, river = masks(src)
    d_sea = ndi.distance_transform_edt(sea)                      # sea pixels: distance to the shore
    d_land = ndi.distance_transform_edt(~sea)                    # land pixels: distance to the shore
    sea_alpha = np.clip((ndi.gaussian_filter(sea.astype(float), 2.2) - 0.5) * 5 + 0.5, 0, 1)

    # ---- land: warm parchment with fibres, darker toward the edges --------------------------------------------------
    land = np.ones((h, w, 3)) * np.array([238, 222, 176], float)
    land *= (1 + 0.016 * noise((h, w), 45) + 0.012 * noise((h, w), 9))[..., None]
    fibres = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fibres)
    for _ in range(9000):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        ang, ln = rng.uniform(0, np.pi), rng.uniform(5, 20)
        col = (255, 250, 232, 46) if rng.random() < 0.55 else (150, 118, 62, 30)
        fd.line([(x, y), (x + np.cos(ang) * ln, y + np.sin(ang) * ln)], fill=col, width=1)
    fa = np.array(fibres).astype(float)
    land = land * (1 - fa[..., 3:4] / 255) + fa[..., :3] * fa[..., 3:4] / 255
    # beach: lighter sand along the shore with a darker waterline
    beach = np.exp(-d_land / 30) * 0.9
    land = blend(land, (248, 236, 190), beach * (d_land < 70))
    rim = np.exp(-((d_land - 3.0) / 2.0) ** 2) * (~sea)
    land = blend(land, (172, 136, 78), rim * 0.85)
    vy, vx = np.mgrid[0:h, 0:w]
    vig = 1 - 0.06 * np.clip((np.hypot((vx - w / 2) / (w / 2), (vy - h / 2) / (h / 2)) - 0.55) / 0.6, 0, 1) ** 1.5
    land *= vig[..., None]

    # ---- sea: shallow turquoise -> deeper teal, wave lines, foam ------------------------------------------------------
    t = 1 - np.exp(-d_sea / 120)
    shallow, deep = np.array([150, 214, 214], float), np.array([66, 146, 176], float)
    seac = shallow[None, None] * (1 - t[..., None]) + deep[None, None] * t[..., None]
    seac *= (1 + 0.04 * noise((h, w), 50) + 0.02 * noise((h, w), 7))[..., None]
    field = d_sea + 9 * noise((h, w), 45)
    band = np.mod(field, 44)
    dashes = noise((h, w), 16) > -0.25
    waves = ((band < 2.2) & (d_sea > 40) & dashes).astype(float)
    waves = ndi.gaussian_filter(waves, 0.8)
    seac = blend(seac, (226, 246, 244), waves * 0.34)
    foam = np.exp(-d_sea / 6.0) * (0.75 + 0.25 * noise((h, w), 3))
    seac = blend(seac, (252, 252, 244), np.clip(foam, 0, 1) * 0.8)
    img = land * (1 - sea_alpha[..., None]) + seac * sea_alpha[..., None]

    # ---- hex grid -------------------------------------------------------------------------------------------------------
    board = Board()
    ox, oy = ORIGIN
    polys = {hid: [(px - ox, py - oy) for px, py in board.polygon(hid)] for hid in board.hexes}
    fill = Image.new("L", (w * SS, h * SS), 0)
    fd = ImageDraw.Draw(fill)
    edges = {}
    for hid, pts in polys.items():
        for i in range(6):
            a, b = pts[i], pts[(i + 1) % 6]
            key = tuple(sorted((tuple(np.round(a, 1)), tuple(np.round(b, 1)))))
            p, q = (a, b) if (round(a[0], 1), round(a[1], 1)) <= (round(b[0], 1), round(b[1], 1)) else (b, a)
            edges.setdefault(key, wobble(p, q, 1.5, key))
    for hid, pts in polys.items():                              # fill the wobbled outline, not the ideal hexagon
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
    shadow = ndi.gaussian_filter(ndi.shift(hexa, (4, 3), order=1), 5) * (1 - hexa)
    img = blend(img, (70, 48, 22), shadow * 0.30)
    cream = np.ones((h, w, 3)) * np.array([252, 246, 226], float)
    cream *= (1 + 0.012 * noise((h, w), 30) + 0.010 * noise((h, w), 4))[..., None]
    img = img * (1 - hexa[..., None]) + cream * hexa[..., None]

    lines = Image.new("L", (w * SS, h * SS), 0)
    ld = ImageDraw.Draw(lines)
    for pts in edges.values():
        ld.line([(x * SS, y * SS) for x, y in pts], fill=255, width=int(3.6 * SS), joint="curve")
    la = ndi.gaussian_filter(np.array(lines.resize((w, h), Image.LANCZOS)).astype(float) / 255, 0.5)
    la *= 0.80 + 0.2 * (noise((h, w), 2.5) > -0.6)              # a little uneven ink
    img = blend(img, (122, 92, 52), np.clip(la, 0, 1) * 0.92)

    # ---- river ----------------------------------------------------------------------------------------------------------
    rv = river.astype(float)
    glow = ndi.gaussian_filter(ndi.binary_dilation(river, iterations=9).astype(float), 2.5)
    img = blend(img, (176, 224, 232), glow * 0.55)
    edge = ndi.gaussian_filter(ndi.binary_dilation(river, iterations=4).astype(float), 1.0)
    img = blend(img, (36, 100, 132), np.clip(edge, 0, 1) * 0.95)
    core = ndi.gaussian_filter(ndi.binary_dilation(river, iterations=2).astype(float), 0.9)
    img = blend(img, (70, 160, 192), np.clip(core, 0, 1))
    hi = ndi.gaussian_filter(rv, 0.8)
    img = blend(img, (176, 226, 238), np.clip(hi, 0, 1) * 0.55)
    # the spring where the river starts
    sx, sy = (board.data["river_source_px"][0] - ox, board.data["river_source_px"][1] - oy)
    sp = Image.new("L", (w * SS, h * SS), 0)
    sd = ImageDraw.Draw(sp)
    for rad, wd in ((19, 3), (12, 3)):
        sd.ellipse([(sx - rad) * SS, (sy - rad) * SS, (sx + rad) * SS, (sy + rad) * SS], outline=255, width=wd * SS)
    sp = np.array(sp.resize((w, h), Image.LANCZOS)).astype(float) / 255
    img = blend(img, (36, 100, 132), sp * 0.9)
    disc = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(disc).ellipse([(sx - 7) * SS, (sy - 7) * SS, (sx + 7) * SS, (sy + 7) * SS], fill=255)
    img = blend(img, (70, 160, 192), np.array(disc.resize((w, h), Image.LANCZOS)).astype(float) / 255)

    img += rng.normal(0, 1.6, (h, w))[..., None]                 # paper grain over everything
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(OUT, quality=92)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
