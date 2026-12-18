"""Glue between the Qt widgets and the Session (rules engine + history)."""
from __future__ import annotations

import random
import re
from pathlib import Path

from PySide6.QtCore import QObject, QStandardPaths, Signal

from ..requests import Choice, InvalidAnswer, Notice, Roll
from ..session import TRACKERS, Session
from ..state import MAX_TRACK
from .events import build_events

LABEL_TO_KEY = {"Conquistadors": "conquistadors", "Muskets": "muskets", "Food": "food", "Morale": "morale",
                "Movement Progress": "progress"}
_CHANGE = re.compile(r"^(?P<lbl>[A-Za-z ]+?) (?P<a>\d+) -> (?P<b>\d+)(?: \((?P<why>.*)\))?$")
_CAPPED = re.compile(r"^(?P<lbl>[A-Za-z ]+?) stays at (?P<n>\d+)(?: \((?P<why>.*?)\))? \(already (?:at max|0)\)$")


def summarize_changes(entries) -> dict[str, list[tuple[int, str]]]:
    """Per-tracker list of (delta, reason) from a slice of the event log. delta 0 = gain wasted at the maximum."""
    out: dict[str, list[tuple[int, str]]] = {}
    source = ""
    for e in entries:
        if e.kind == "roll":
            source = e.text.split(":")[0].replace(" roll", "").strip()
            continue
        m = _CHANGE.match(e.text)
        capped = None if m else _CAPPED.match(e.text)
        if not (m or capped):
            continue
        key = LABEL_TO_KEY.get((m or capped).group("lbl"))
        if key is None:
            continue
        why = ((m or capped).group("why") or "").strip() or source or "effect"
        delta = int(m.group("b")) - int(m.group("a")) if m else 0
        out.setdefault(key, []).append((delta, why))
    return out


def autosave_path() -> Path:
    base = Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation) or Path.home())
    d = base / "LostExpedition1572"
    d.mkdir(parents=True, exist_ok=True)
    return d / "autosave.json"


class Controller(QObject):
    changed = Signal()
    eventsReady = Signal(list)       # list[events.Event]: what the last answer(s) did, for the result pop-up
    eventsReset = Signal()           # undo / new game / load: close any pop-up

    def __init__(self, session: Session | None = None, seed: int | None = None, autosave: bool = True):
        super().__init__()
        self.autosave = autosave
        self.changes: dict[str, list[tuple[int, str]]] = {}
        self.auto_roll = False
        self.suppress_auto = False      # set after undo so the game doesn't instantly re-roll
        self.path: Path | None = None   # file the user last saved to / opened
        self.new_game(seed, session)

    # -- lifecycle ---------------------------------------------------
    def new_game(self, seed: int | None = None, session: Session | None = None):
        self.seed = seed if seed is not None else random.SystemRandom().randrange(1, 10**9)
        self.rng = random.Random(self.seed)
        self.session = session or Session()
        self.path = None
        self.suppress_auto = False
        self.changes = {}
        self._toast_cursor = len(self.session.state.log)
        self._emit()
        self.eventsReset.emit()

    def load_file(self, path: str | Path):
        sess = Session.from_json(Path(path).read_text(encoding="utf-8"))
        self.new_game(None, sess)
        self.path = Path(path)

    def save_file(self, path: str | Path):
        Path(path).write_text(self.session.to_json(), encoding="utf-8")
        self.path = Path(path)

    # -- accessors -----------------------------------------------------
    @property
    def state(self):
        return self.session.state

    @property
    def request(self):
        return self.session.request

    @property
    def board(self):
        return self.session.engine.board

    @property
    def tables(self):
        return self.session.engine.tables

    @property
    def rules(self):
        return self.session.rules

    # -- dice ----------------------------------------------------------
    def roll_dice(self, count: int, sides: int = 6) -> list[int]:
        return [self.rng.randint(1, sides) for _ in range(count)]

    # -- actions ---------------------------------------------------------
    def answer(self, value) -> str | None:
        """Returns an error message, or None on success."""
        n0 = len(self.state.log)
        try:
            self.session.answer(value)
        except InvalidAnswer as e:
            return str(e)
        self.suppress_auto = False
        self.changes = summarize_changes(self.state.log[n0:])
        self._emit()
        self._emit_events()
        return None

    def override(self, name: str, delta: int) -> str | None:
        if name not in TRACKERS:
            return "unknown tracker"
        new = getattr(self.state, name) + delta
        if not 0 <= new <= MAX_TRACK:
            return None
        try:
            self.session.override(name, new)
        except InvalidAnswer as e:
            return str(e)
        self._toast_cursor = len(self.state.log)
        self._emit()
        return None

    def undo(self):
        if self.session.can_undo():
            self.session.undo()
            self.suppress_auto = True
            self.changes = {}
            self._toast_cursor = len(self.state.log)
            self._emit()
            self.eventsReset.emit()

    def undo_day(self):
        if self.session.can_undo():
            self.session.undo_to_turn_start()
            self.suppress_auto = True
            self.changes = {}
            self._toast_cursor = len(self.state.log)
            self._emit()
            self.eventsReset.emit()

    def _emit_events(self):
        """Tell the GUI what just happened - but not while a roll is still waiting for a Musket / Diego decision."""
        req = self.request
        if isinstance(req, Choice) and req.kind == "roll_decision":
            return
        if isinstance(req, Roll) and req.purpose.endswith(("_reroll", "_kantyi")):
            return                      # the result being rerolled is superseded; wait for the new roll
        log = self.state.log
        new, self._toast_cursor = log[self._toast_cursor:], len(log)
        if isinstance(req, Notice):
            return                      # victory / defeat have their own dialog
        evs = build_events(new, self.tables)
        if evs:
            self.eventsReady.emit(evs)

    def _emit(self):
        if self.autosave:
            try:
                autosave_path().write_text(self.session.to_json(), encoding="utf-8")
            except OSError:
                pass
        self.changed.emit()

    # -- presentation helpers -----------------------------------------------
    def describe_option(self, req: Choice, opt) -> tuple[str, str, str]:
        """(badge title, badge subtitle, button text) for an option."""
        st, b = self.state, self.board
        src = opt.origin or st.pos      # inside a Lagos De Oro lake the move starts from the lake hex touching the target
        if req.kind == "travel" and opt.id.startswith("move:") and opt.hex:
            d = b.direction(src, opt.hex)
            md = self.tables.morale_by_direction[d]
            m = re.search(r"cost (\d+)", opt.label)
            cost = m.group(1) if m else "?"
            terr = st.terrain.get(opt.hex) or "unmapped"
            extra = ""
            if b.is_downstream_move(src, opt.hex):
                extra = " · river +1"
            title = f"{d} · morale {md:+d}"
            sub = f"cost {cost}{extra}"
            return title, sub, f"Move {d} to {opt.hex} ({terr}) — cost {cost}, Morale {md:+d}{extra}"
        if req.kind == "travel" and opt.id == "stay":
            return "", "", f"Stay here and make camp (Morale {self.tables.morale_by_direction['STAY']:+d})"
        if req.kind == "mapping_hex" and opt.hex:
            d = b.direction(src, opt.hex)
            return f"Map {d}", "", f"Map the hex to the {d} ({opt.hex})"
        if req.kind == "trail" and opt.hex:
            d = b.direction(src, opt.hex)
            return f"Trail {d}", "", opt.label
        return "", "", opt.label + (f"  —  {opt.detail}" if opt.detail else "")

    def hex_info(self, h: str) -> str:
        st, b = self.state, self.board
        parts = [f"Hex {h}"]
        t = st.terrain.get(h)
        parts.append(t.capitalize() if t else "unmapped")
        if h == b.start:
            parts.append("start")
        if h == b.delta:
            parts.append("River Delta")
        if b.is_river(h):
            parts.append("river")
        if h == b.interest_icon:
            parts.append("Interest icon")
        if h in st.villages:
            parts.append(f"village x{st.villages[h]}")
        if h in st.peaceful:
            parts.append(f"peaceful village x{st.peaceful[h]}")
        if h in st.interests:
            parts.append(st.interests[h].replace("_", " "))
        if h in st.empires:
            parts.append("Advanced Empire")
        if any(h in g for g in st.lake_groups):
            parts.append("Lagos De Oro lake")
        if h == st.pos:
            parts.append("PARTY HERE")
        parts.append(f"distance to delta {b.distance(h, b.delta)}")
        return "  ·  ".join(parts)
