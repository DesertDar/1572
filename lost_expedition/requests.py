"""Requests the engine yields to whoever is driving it (CLI, GUI, tests).

The engine never rolls dice or makes player decisions itself.  It yields one
of these objects and receives the answer back.  Because *every* random value
and *every* decision flows through here, a game is fully described by its
list of answers -- that is what makes save/load and undo trivial.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class InvalidAnswer(ValueError):
    pass


@dataclass
class Roll:
    """Roll `count` dice.  Answer: list of ints (1-6)."""
    label: str
    count: int
    purpose: str = ""          # e.g. "planning", "movement", "expedition"
    sides: int = 6

    def validate(self, answer):
        try:
            vals = [int(v) for v in answer]
        except (TypeError, ValueError):
            raise InvalidAnswer("Dice must be a list of whole numbers")
        if len(vals) != self.count:
            raise InvalidAnswer(f"Need exactly {self.count} dice, got {len(vals)}")
        if any(not 1 <= v <= self.sides for v in vals):
            raise InvalidAnswer(f"Each die must be between 1 and {self.sides}")
        return vals


@dataclass
class SelectDice:
    """Planning reroll: pick which dice (by index) to reroll.  Answer: list of ints, may be empty."""
    label: str
    dice: list
    kind: str = "planning"          # "planning" or "kantyi"
    allowed: list | None = None     # positions that may be picked (None = any); Kantyi: only the 1s and 2s

    def validate(self, answer):
        try:
            idx = sorted({int(i) for i in answer})
        except (TypeError, ValueError):
            raise InvalidAnswer("Answer must be a list of dice positions")
        if any(not 0 <= i < len(self.dice) for i in idx):
            raise InvalidAnswer("Dice position out of range")
        if self.allowed is not None and any(i not in self.allowed for i in idx):
            raise InvalidAnswer("Only dice showing a 1 or 2 can be rerolled")
        return idx


@dataclass
class AssignWilds:
    """Assign each WILD (1) to a number.  Answer: list of ints, one per wild."""
    label: str
    count: int
    targets: list = field(default_factory=lambda: [2, 3, 4, 5, 6])
    current: dict = field(default_factory=dict)   # number -> natural dice already showing

    def validate(self, answer):
        try:
            vals = [int(v) for v in answer]
        except (TypeError, ValueError):
            raise InvalidAnswer("Answer must be a list of numbers")
        if len(vals) != self.count:
            raise InvalidAnswer(f"Assign exactly {self.count} WILD(s)")
        if any(v not in self.targets for v in vals):
            raise InvalidAnswer(f"Each WILD must become one of {self.targets}")
        return vals


@dataclass
class Option:
    id: str
    label: str
    hex: str | None = None       # board hex this option refers to (for highlighting)
    hexes: tuple = ()            # several hexes (Lagos De Oro)
    detail: str = ""
    origin: str | None = None    # the hex the move/map/trail starts from; differs from the party's hex inside a Lagos De Oro lake


@dataclass
class Choice:
    """Pick exactly one option.  Answer: the option id (str)."""
    prompt: str
    options: list
    kind: str = "generic"        # roll_decision, mapping_hex, travel, trail, lagos, eclipse, fill_food, generic
    context: dict = field(default_factory=dict)

    def validate(self, answer):
        ids = [o.id for o in self.options]
        if answer not in ids:
            raise InvalidAnswer(f"Choose one of: {ids}")
        return answer


@dataclass
class Journal:
    """Optional journal text.  Answer: str (may be empty)."""
    prompt: str

    def validate(self, answer):
        return "" if answer is None else str(answer)


@dataclass
class Notice:
    """Informational stop (e.g. game over).  Answer: ignored."""
    text: str
    kind: str = "info"

    def validate(self, answer):
        return None


Request = Roll | SelectDice | AssignWilds | Choice | Journal | Notice
