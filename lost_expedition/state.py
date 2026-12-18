"""Game state (plain data, so it is easy to display, test and snapshot)."""
from __future__ import annotations

from dataclasses import dataclass, field

MAX_TRACK = 6

PHASE_NAMES = {
    0: "Setup", 1: "Planning", 2: "Movement", 3: "Mapping", 4: "Exploring",
    5: "Native Contact", 6: "Hunting", 7: "Interests", 8: "Eat Rations",
    9: "Map Travel", 10: "Morale", 11: "Track Day", 12: "Journal",
}


@dataclass
class LogEntry:
    turn: int
    phase: int
    kind: str     # roll | effect | info | warn | journal | turn
    text: str

    def __str__(self) -> str:
        return self.text


@dataclass
class Rules:
    """Interpretations of ambiguous rules; see RULES_INTERPRETATIONS.md."""
    max_turns: int = 42
    must_map_before_moving: bool = True
    count_prefilled_in_score: bool = False
    fever_break_consumes_all_wilds: bool = True
    trail_to_unmapped: bool = True   # a trail may lead to an unmapped hex, which then becomes jungle (False = old mapped-only behaviour)
    kantyi_optional: bool = True     # Princess Kantyi's reroll is the player's choice (False = old always-reroll behaviour)


@dataclass
class GameState:
    turn: int = 1
    phase: int = 0
    # trackers (each 0..6)
    conquistadors: int = 6
    muskets: int = 6
    food: int = 6
    morale: int = 6
    progress: int = 6
    expedition: int | None = None
    # map
    pos: str = ""
    terrain: dict = field(default_factory=dict)        # hex -> terrain (absent = unmapped)
    prefilled: set = field(default_factory=set)
    entered: set = field(default_factory=set)
    route: list = field(default_factory=list)   # hexes visited in order (for drawing the route)
    villages: dict = field(default_factory=dict)       # hex -> count
    peaceful: dict = field(default_factory=dict)       # hex -> count
    trails: set = field(default_factory=set)           # edge ids
    cataracts: set = field(default_factory=set)        # edge ids
    interests: dict = field(default_factory=dict)      # hex -> interest key
    interests_seen: set = field(default_factory=set)
    interest_queue: list = field(default_factory=list)
    lake_groups: list = field(default_factory=list)    # lists of 3 hex ids
    empires: list = field(default_factory=list)        # hexes holding an Advanced Empire city
    migration_hex: str | None = None
    natural_wonders: int = 0
    # status / persistent effects
    fever: bool = False
    eclipse_charges: int = 0
    kantyi: bool = False
    diego: bool = False
    diego_used: bool = False
    cartography_used: set = field(default_factory=set)
    moved: bool = False
    last_dir: str | None = None
    # outcome
    over: bool = False
    won: bool = False
    reason: str = ""
    score: int = 0
    log: list = field(default_factory=list)

    def tracker(self, name: str) -> int:
        return getattr(self, name)
