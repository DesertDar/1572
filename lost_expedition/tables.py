"""Dice tables loaded from data/tables.json."""
from __future__ import annotations

import json
from dataclasses import dataclass

from .hexmap import DATA_DIR


@dataclass(frozen=True)
class Row:
    lo: int | None
    hi: int | None
    effects: tuple

    @property
    def label(self) -> str:
        if self.lo is None:
            return f"{self.hi} or less"
        if self.hi is None:
            return f"{self.lo}+"
        return str(self.lo) if self.lo == self.hi else f"{self.lo}-{self.hi}"

    def contains(self, total: int) -> bool:
        return (self.lo is None or total >= self.lo) and (self.hi is None or total <= self.hi)


class Table:
    def __init__(self, key: str, data: dict):
        self.key = key
        self.title: str = data["title"]
        self.musket_allowed: bool = data["musket"]
        self.rows = [Row(r["lo"], r["hi"], tuple(r["effects"])) for r in data["rows"]]

    def lookup(self, total: int) -> Row:
        for row in self.rows:
            if row.contains(total):
                return row
        raise ValueError(f"{self.key}: no row for {total}")

    @property
    def top_row(self) -> Row:
        return self.rows[-1]


class Tables:
    def __init__(self, data: dict | None = None):
        if data is None:
            with open(DATA_DIR / "tables.json") as f:
                data = json.load(f)
        self.data = data
        self.tables = {k: Table(k, v) for k, v in data["tables"].items()}
        self.planning = {int(k): v for k, v in data["planning"].items()}
        self.terrain_mods: dict = data["terrain_modifiers"]
        self.morale_by_direction: dict = data["morale_by_direction"]
        self.expedition_types: dict = data["expedition_types"]
        self.interests: dict = data["interests"]

    def __getitem__(self, key: str) -> Table:
        return self.tables[key]

    def terrain_mod(self, terrain: str | None, phase: str) -> int:
        return self.terrain_mods.get(terrain or "", {}).get(phase, 0)
