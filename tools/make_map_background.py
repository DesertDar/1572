"""Builds the map-only background used by the GUI from the full printed board.

    python tools/make_map_background.py [path/to/Board.jpg]

Crops Board.jpg to the hex map, paints out the printed Morale chart and the text boxes below the coast, and writes
lost_expedition/gui/assets/map_background.jpg.  The app places it at ORIGIN (below) so every hex coordinate in map.json
stays valid.  Needs numpy, pillow and scipy (requirements-dev.txt).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lost_expedition.hexmap import Board          # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "lost_expedition" / "gui" / "assets" / "map_background.jpg"
ORIGIN = (0, 420)          # top-left of the crop, in Board.jpg pixels (keep in sync with gui/assets.py)
SIZE = (3300, 1080)        # crop size


def normalized_fill(img: np.ndarray, mask: np.ndarray, sigma: float = 14.0) -> np.ndarray:
    """Replace masked pixels by a smooth blend of the unmasked pixels around them."""
    out = img.astype(float).copy()
    w = (~mask).astype(float)
    for c in range(3):
        num = ndi.gaussian_filter(out[..., c] * w, sigma)
        den = ndi.gaussian_filter(w, sigma)
        fill = num / np.maximum(den, 1e-6)
        out[..., c] = np.where(mask & (den > 1e-3), fill, out[..., c])
    return out


def weighted_fill(img: np.ndarray, mask: np.ndarray, weight: np.ndarray, sigma: float) -> np.ndarray:
    """Fill `mask` from nearby pixels, trusting only those with weight > 0 (so white hexes cannot bleed in)."""
    out = img.astype(float).copy()
    w = weight.astype(float)
    for c in range(3):
        num = ndi.gaussian_filter(out[..., c] * w, sigma)
        den = ndi.gaussian_filter(w, sigma)
        out[..., c] = np.where(mask & (den > 1e-4), num / np.maximum(den, 1e-6), out[..., c])
    return out


def hex_mask(h: int, w: int, x0: int, y0: int, grow: int = 6) -> np.ndarray:
    """True inside every hex (grown by `grow` px so the printed outlines are included)."""
    board = Board()
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    for hid in board.hexes:
        d.polygon([(px - x0, py - y0) for px, py in board.polygon(hid)], fill=255)
    return ndi.binary_dilation(np.array(im) > 0, iterations=grow)


def main(board_path: Path):
    full = np.array(Image.open(board_path).convert("RGB"))
    x0, y0 = ORIGIN
    crop = full[y0:y0 + SIZE[1], x0:x0 + SIZE[0]].copy()
    h, w, _ = crop.shape

    hexes = hex_mask(h, w, x0, y0)

    # 1. the printed "Morale Adjustment" chart (top right, over plain sand) - never touch the hex outlines
    rx0, rx1, ry0, ry1 = 2770 - x0, 3268 - x0, 0, 690 - y0
    reg = crop[ry0:ry1, rx0:rx1]
    luma = reg.mean(axis=2)
    ink = luma < np.percentile(luma, 60) - 12
    ink = ndi.binary_dilation(ink, iterations=4)
    ring = np.zeros(crop.shape[:2], bool)
    ring[ry0:ry1, rx0:rx1] = ink
    ring &= ~hexes
    # iterate with growing blur so wider gaps get filled
    filled = crop.astype(float)
    for sigma in (10, 24, 60):
        filled = normalized_fill(filled, ring, sigma)
    crop = np.clip(filled, 0, 255).astype(np.uint8)

    # 1b. leftovers of the printed title lettering above the top-left hexes: repaint with plain sand
    sand = np.array([240, 217, 160])
    box = np.zeros((h, w), bool)
    box[:105, :560] = True            # stops above the peak of the printed start mountain
    sandlike = np.abs(crop.astype(int) - sand).sum(axis=2) < 70
    hexes_tight = hex_mask(h, w, x0, y0, grow=3)
    junk = ndi.binary_dilation(box & ~hexes_tight & ~sandlike, iterations=7) & box & ~hexes_tight
    trusted = box & sandlike & ~junk & ~hexes
    repaired = weighted_fill(crop, junk, trusted, 18)
    rng = np.random.default_rng(3)
    repaired += rng.normal(0, 2.2, crop.shape[:2])[..., None] * junk[..., None]       # keep the paper grain
    crop = np.clip(repaired, 0, 255).astype(np.uint8)

    # 1c. one letter also overlapped the top-left corner of hex 1,-1: clear it and redraw that bit of outline
    board = Board()
    poly = [(px - x0, py - y0) for px, py in board.polygon("1,-1")]
    inside = Image.new("L", (w, h), 0)
    ImageDraw.Draw(inside).polygon(poly, fill=255)
    inside = np.array(inside) > 0
    patch = np.zeros((h, w), bool)
    patch[:75, 255:375] = True
    dirty = ndi.binary_dilation(patch & ~sandlike & (crop.astype(int).sum(axis=2) < 740), iterations=5) & patch
    fill_out = weighted_fill(crop, dirty & ~inside, patch & sandlike & ~dirty & ~inside & ~hexes, 14)
    crop = np.where((dirty & inside)[..., None], 255, np.clip(fill_out, 0, 255)).astype(np.uint8)
    ink = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(ink)
    d.line([poly[3], poly[4], poly[5]], fill=255, width=3, joint="curve")
    ink = (np.array(ink) > 0) & patch
    ink = ndi.gaussian_filter(ink.astype(float), 0.7)[..., None]
    crop = np.clip(crop * (1 - ink) + np.array([143, 120, 78]) * ink, 0, 255).astype(np.uint8)

    # 2. text boxes under the coast: cover x < 2790, y >= 1395 (crop y 975) with sea
    band_y = 1395 - y0
    band_x1 = 2790 - x0
    # clean open-sea rows just above the text boxes (no coast), mirrored vertically then horizontally
    sea_top, sea_bot = 1345 - y0, 1395 - y0
    rows = crop[sea_top:sea_bot, 20:1000][::-1]                           # row 0 = nearest the band start
    need = h - band_y
    vt = np.concatenate([rows if i % 2 == 0 else rows[::-1] for i in range(need // rows.shape[0] + 2)], axis=0)[:need]
    sw = vt.shape[1]
    tile = np.concatenate([vt if i % 2 == 0 else vt[:, ::-1] for i in range(band_x1 // sw + 2)], axis=1)[:, :band_x1]
    tile = ndi.gaussian_filter(tile.astype(float), (1.2, 1.2, 0))
    alpha = np.ones(tile.shape[:2])
    f = 26                                                               # feather
    alpha[:f, :] = np.linspace(0, 1, f)[:, None]
    alpha[:, -90:] *= np.linspace(1, 0, 90)[None, :]
    band = crop[band_y:, :band_x1].astype(float)
    bh = min(band.shape[0], tile.shape[0])
    blend = band[:bh] * (1 - alpha[:bh, :, None]) + tile[:bh] * alpha[:bh, :, None]
    crop[band_y:band_y + bh, :band_x1] = np.clip(blend, 0, 255).astype(np.uint8)
    Image.fromarray(crop).save(OUT, quality=90)
    print("wrote", OUT, crop.shape[1], "x", crop.shape[0])


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "Board.jpg")
