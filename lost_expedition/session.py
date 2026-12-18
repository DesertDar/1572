"""A play session: wraps the engine, records every answer, supports undo and save/load."""
from __future__ import annotations

import json
from dataclasses import asdict

from . import ENGINE_VERSION
from .engine import Engine
from .requests import InvalidAnswer
from .state import LogEntry, MAX_TRACK, Rules

TRACKERS = ("conquistadors", "muskets", "food", "morale", "progress")


class Session:
    def __init__(self, rules: Rules | None = None, answers: list | None = None):
        self.rules = rules or Rules()
        self.history: list = []
        self._boot()
        for a in (answers or []):
            self._apply_entry(a)

    # -- internals ---------------------------------------------------
    def _boot(self):
        self.engine = Engine(rules=self.rules)
        self.request = self.engine.start()

    # -- public API --------------------------------------------------
    @property
    def state(self):
        return self.engine.state

    @property
    def finished(self) -> bool:
        return self.request is None

    def answer(self, value):
        """Give the answer to the current request; returns the next request (None when the game is over)."""
        if self.request is None:
            raise InvalidAnswer("The game is over")
        checked = self.request.validate(value)
        self.history.append(_jsonable(checked))
        self.request = self.engine.send(checked)
        return self.request

    def override(self, name: str, value: int):
        """Manually set a tracker (for correcting a mistake or house rules). Recorded in the history, so
        it survives undo, replay and save/load."""
        if name not in TRACKERS:
            raise InvalidAnswer(f"Unknown tracker: {name}")
        if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= MAX_TRACK:
            raise InvalidAnswer(f"{name} must be a whole number from 0 to {MAX_TRACK}")
        if self.request is None:
            raise InvalidAnswer("The game is over")
        self.history.append({"_override": [name, value]})
        self._do_override(name, value)

    def _do_override(self, name, value):
        st = self.state
        old = getattr(st, name)
        setattr(st, name, value)
        st.log.append(LogEntry(st.turn, st.phase, "warn", f"Manual change: {name} {old} -> {value}"))

    def _apply_entry(self, entry):
        if isinstance(entry, dict) and "_override" in entry:
            name, value = entry["_override"]
            if name not in TRACKERS:
                raise ValueError(f"Bad override in save: {name}")
            self.history.append({"_override": [name, value]})
            self._do_override(name, value)
        else:
            self.answer(entry)

    def can_undo(self) -> bool:
        return bool(self.history)

    def undo(self, steps: int = 1):
        """Go back `steps` answers (replays the game from the start)."""
        keep = self.history[: max(0, len(self.history) - steps)]
        self.history = []
        self._boot()
        for a in keep:
            self._apply_entry(a)
        return self.request

    def undo_to_turn_start(self):
        """Rewind to the first request of the current day (or the previous day if already there)."""
        target_turn = self.state.turn
        n = len(self.history)
        # replay prefixes until we find the shortest prefix that is still in this turn's Planning roll
        probe = Session(self.rules)
        best = 0
        for i, a in enumerate(self.history):
            if probe.state.turn == target_turn and probe.state.phase in (0, 1) and \
                    getattr(probe.request, "purpose", "") == "planning":
                best = i
                break
            probe._apply_entry(a)
        else:
            best = n
        return self.undo(n - best) if best < n else self.request

    # -- save / load -------------------------------------------------
    def to_json(self) -> str:
        return json.dumps({"engine_version": ENGINE_VERSION, "rules": asdict(self.rules),
                           "answers": self.history}, indent=1)

    @classmethod
    def from_json(cls, text: str) -> "Session":
        data = json.loads(text)
        if data.get("engine_version") != ENGINE_VERSION:
            raise ValueError("This save was made by a different engine version")
        rules = dict(data["rules"])
        rules.setdefault("kantyi_optional", False)      # saves made before the option existed replay the old way
        rules.setdefault("trail_to_unmapped", False)
        return cls(Rules(**rules), data["answers"])


def _jsonable(v):
    if isinstance(v, (list, tuple)):
        return [_jsonable(x) for x in v]
    return v
