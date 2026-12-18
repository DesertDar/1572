"""Hex board geometry.

Hexes are flat-topped, laid out in columns.  A hex id is the string "col,row"
where ``row`` counts *half* hex heights (so neighbouring columns are offset by
one row).  The six neighbours are therefore:

    N (0,-2)   NE (+1,-1)   SE (+1,+1)   S (0,+2)   SW (-1,+1)   NW (-1,-1)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

DIRS = {"N": (0, -2), "NE": (1, -1), "SE": (1, 1), "S": (0, 2), "SW": (-1, 1), "NW": (-1, -1)}
_DELTA_TO_DIR = {v: k for k, v in DIRS.items()}

DATA_DIR = Path(__file__).parent / "data"


def hid(col: int, row: int) -> str:
    return f"{col},{row}"


def parse(h: str) -> tuple[int, int]:
    c, r = h.split(",")
    return int(c), int(r)


def edge(a: str, b: str) -> str:
    """Canonical id for the side shared by two hexes."""
    return "|".join(sorted((a, b)))


class Board:
    def __init__(self, data: dict | None = None):
        if data is None:
            with open(DATA_DIR / "map.json") as f:
                data = json.load(f)
        self.data = data
        self.hexes: dict[str, dict] = {h["id"]: h for h in data["hexes"]}
        self.start: str = data["start"]
        self.delta: str = data["delta"]
        self.interest_icon: str = data["interest_icon"]
        self.prefilled: dict[str, str] = dict(data["prefilled"])
        self.river: list[str] = list(data["river"])
        self._river_index = {h: i for i, h in enumerate(self.river)}
        self.radius: float = data["geometry"]["radius"]
        self.half_height: float = data["geometry"]["dy_half"]

    # ---- adjacency -------------------------------------------------
    def neighbors(self, h: str) -> dict[str, str]:
        """direction -> neighbouring hex id (only hexes that exist on the board)."""
        c, r = parse(h)
        out = {}
        for d, (dc, dr) in DIRS.items():
            n = hid(c + dc, r + dr)
            if n in self.hexes:
                out[d] = n
        return out

    def are_adjacent(self, a: str, b: str) -> bool:
        return b in self.neighbors(a).values()

    def direction(self, a: str, b: str) -> str:
        """Compass direction of travel from a to b (adjacent hexes)."""
        (ca, ra), (cb, rb) = parse(a), parse(b)
        return _DELTA_TO_DIR[(cb - ca, rb - ra)]

    def distance(self, a: str, b: str) -> int:
        (ca, ra), (cb, rb) = parse(a), parse(b)
        dx, dy = abs(ca - cb), abs(ra - rb)
        return dx + max(0, (dy - dx) // 2)

    # ---- river -----------------------------------------------------
    def is_river(self, h: str) -> bool:
        return h in self._river_index

    def river_index(self, h: str) -> int | None:
        return self._river_index.get(h)

    def downstream(self, h: str) -> str | None:
        i = self._river_index.get(h)
        if i is None or i + 1 >= len(self.river):
            return None
        return self.river[i + 1]

    def is_downstream_move(self, a: str, b: str) -> bool:
        ia, ib = self._river_index.get(a), self._river_index.get(b)
        return ia is not None and ib is not None and ib > ia

    # ---- pixels ----------------------------------------------------
    def center(self, h: str) -> tuple[float, float]:
        d = self.hexes[h]
        return d["x"], d["y"]

    def polygon(self, h: str) -> list[tuple[float, float]]:
        """Corner points of the hex in board-image pixels."""
        x, y = self.center(h)
        r, hh = self.radius, self.half_height
        return [(x + r, y), (x + r / 2, y + hh), (x - r / 2, y + hh),
                (x - r, y), (x - r / 2, y - hh), (x + r / 2, y - hh)]

    def hex_at(self, px: float, py: float) -> str | None:
        """Which hex contains this image pixel (None if outside all hexes)."""
        best, best_d = None, 1e18
        for h in self.hexes:
            x, y = self.center(h)
            d = (px - x) ** 2 + (py - y) ** 2
            if d < best_d:
                best, best_d = h, d
        if best is None:
            return None
        x, y = self.center(best)
        dx, dy = abs(px - x), abs(py - y)
        r, hh = self.radius, self.half_height
        if dy <= hh and dx <= r - (r / 2) * (dy / hh):
            return best
        return None

    # ---- groups of three mutually adjacent hexes (Lagos De Oro) -----
    def triangles(self) -> list[tuple[str, str, str]]:
        found = set()
        for a in self.hexes:
            na = set(self.neighbors(a).values())
            for b in na:
                for c in na & set(self.neighbors(b).values()):
                    found.add(tuple(sorted((a, b, c))))
        return sorted(found)

    def midpoint_px(self, a: str, b: str) -> tuple[float, float]:
        (xa, ya), (xb, yb) = self.center(a), self.center(b)
        return (xa + xb) / 2, (ya + yb) / 2

    def pixel_distance(self, p: tuple[float, float], h: str) -> float:
        x, y = self.center(h)
        return math.hypot(p[0] - x, p[1] - y)
