"""One-time tool: read Board.jpg and write lost_expedition/data/map.json.

It (1) fits the hex lattice to the white hex interiors, (2) traces the river
(teal line) from its source to the delta and lists the hexes it passes through
in downstream order.

Usage (needs numpy, pillow, scipy -- see requirements-dev.txt):
    python tools/extract_map.py Board.jpg lost_expedition/data/map.json
"""
import json
import sys
from collections import deque

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

# Lattice calibrated against Board.jpg (3300 x 2550).
X0, DX = 168.0, 206.5          # centre of col 0, column pitch
Y0, DY_HALF = 663.5, 114.4     # centre of row 0, half-hex vertical step
HEX_R = 137.7                  # centre-to-corner (flat-topped hexes)
MAX_Y = 1400                   # everything below is sea / the player sheet

PREFILLED = {"0,0": "mountains", "0,2": "mountains", "2,2": "mountains"}
START, DELTA, INTEREST_ICON = "0,0", "14,6", "6,0"


def find_hexes(mn):
    hexes = []
    h, w = mn.shape
    for k in range(15):
        cx = X0 + k * DX
        for j in range(-8, 14):
            if (j % 2) != (k % 2):
                continue
            cy = Y0 + j * DY_HALF
            if cy < 250 or cy > MAX_Y:
                continue
            y_lo, y_hi = max(0, int(cy - 100)), int(cy + 100)
            x_lo, x_hi = max(0, int(cx - 100)), int(cx + 100)
            sub = mn[y_lo:y_hi, x_lo:x_hi]
            yy, xx = np.ogrid[y_lo:y_hi, x_lo:x_hi]
            mask = (xx - cx) ** 2 + (yy - cy) ** 2 < 90 ** 2
            if (sub[mask] > 225).mean() > 0.5:
                hexes.append((k, j, cx, cy))
    return hexes


def trace_river(a, hexes):
    h, w, _ = a.shape
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    teal = (b - r > 45) & (g - r > 35) & (r < 140) & (g > 110) & (b > 120)
    teal[MAX_Y:, :] = False
    lab, _ = ndi.label(ndi.binary_dilation(teal, iterations=3))
    keep = np.zeros((h, w), bool)
    for i, sl in enumerate(ndi.find_objects(lab)):
        x0, x1, y0 = sl[1].start, sl[1].stop, sl[0].start
        # the river is the big component plus the two small pieces at its source
        if (x0 >= 227 and y0 >= 760 and x1 >= 255 and x0 <= 605) or x0 == 605:
            keep |= lab == i + 1
    rv = keep & ndi.binary_dilation(teal, iterations=3)
    bridge = ndi.binary_dilation(rv, iterations=14)
    ys, xs = np.nonzero(rv)
    i = int(np.argmin(xs))
    src = (int(ys[i]), int(xs[i]))
    dist = -np.ones((h, w), np.int32)
    dist[src] = 0
    dq = deque([src])
    while dq:
        y, x = dq.popleft()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and bridge[ny, nx] and dist[ny, nx] < 0:
                    dist[ny, nx] = dist[y, x] + 1
                    dq.append((ny, nx))
    ry, rx = np.nonzero((dist >= 0) & rv)
    pts = np.stack([rx, ry], 1)
    hc = np.array([(x, y) for _, _, x, y in hexes])
    nearest = ((((pts[:, None, :] - hc[None]) * np.array([1.0, 1.04])) ** 2).sum(2)).argmin(1)
    first = {}
    for idx, (k, j, _, _) in enumerate(hexes):
        sel = nearest == idx
        if sel.sum() > 40:
            first[f"{k},{j}"] = int(dist[ry[sel], rx[sel]].min())
    order = [hid for hid, _ in sorted(first.items(), key=lambda kv: kv[1])]
    return order, [src[1], src[0]]


def main(img_path, out_path):
    im = Image.open(img_path).convert("RGB")
    a = np.asarray(im).astype(int)
    hexes = find_hexes(a.min(axis=2))
    river, src_px = trace_river(a, hexes)
    data = {
        "image": "Board.jpg",
        "image_size": [im.width, im.height],
        "geometry": {"x0": X0, "dx": DX, "y0": Y0, "dy_half": DY_HALF, "radius": HEX_R},
        "start": START,
        "delta": DELTA,
        "interest_icon": INTEREST_ICON,
        "prefilled": PREFILLED,
        "river": river,
        "river_source_px": src_px,
        "hexes": [{"id": f"{k},{j}", "col": k, "row": j, "x": round(x, 1), "y": round(y, 1)}
                  for k, j, x, y in hexes],
    }
    with open(out_path, "w") as f:
        json.dump(data, f, indent=1)
    print(f"{len(hexes)} hexes, river = {' -> '.join(river)}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
