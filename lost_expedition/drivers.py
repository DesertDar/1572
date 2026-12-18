"""Automatic players, used for tests, fuzzing and the CLI's --auto mode."""
from __future__ import annotations

import random

from .requests import AssignWilds, Choice, Journal, Notice, Roll, SelectDice
from .session import Session


class PolicyDriver:
    """Plays a whole game.  `smart=True` heads for the delta; otherwise decisions are random."""

    def __init__(self, seed: int = 0, smart: bool = True):
        self.rng = random.Random(seed)
        self.smart = smart

    def respond(self, session: Session, req):
        rng = self.rng
        if isinstance(req, Roll):
            return [rng.randint(1, req.sides) for _ in range(req.count)]
        if isinstance(req, SelectDice) and req.kind == "kantyi":
            if self.smart:
                return list(req.allowed)
            return [i for i in req.allowed if rng.random() < 0.6]
        if isinstance(req, SelectDice):
            if self.smart:   # keep 1s (WILD) and 2s (Movement); reroll the rest
                return [i for i, d in enumerate(req.dice) if d not in (1, 2)]
            return [i for i in range(len(req.dice)) if rng.random() < 0.4]
        if isinstance(req, AssignWilds):
            if self.smart:   # Movement is the bottleneck
                return [2] * req.count
            return [rng.choice(req.targets) for _ in range(req.count)]
        if isinstance(req, Journal):
            return "" if rng.random() < 0.7 else "A day in the jungle."
        if isinstance(req, Notice):
            return None
        if isinstance(req, Choice):
            return self._choose(session, req)
        raise TypeError(req)

    def _choose(self, session, req: Choice):
        rng = self.rng
        board = session.engine.board
        if self.smart and req.kind in ("travel", "mapping_hex"):
            moves = [o for o in req.options if o.hex]
            if moves:
                best = min(moves, key=lambda o: (board.distance(o.hex, board.delta), rng.random()))
                if req.kind == "mapping_hex" or rng.random() < 0.9:
                    return best.id
        if self.smart and req.kind == "roll_decision":
            ids = [o.id for o in req.options]
            bad = any(w in req.context.get("result", "") for w in ("Accident", "Fever"))
            if "diego" in ids:
                return "diego"
            return "musket" if "musket" in ids and bad else "accept"
        return rng.choice(req.options).id

    def play(self, session: Session, max_steps: int = 20000) -> Session:
        for _ in range(max_steps):
            if session.finished:
                return session
            session.answer(self.respond(session, session.request))
        raise RuntimeError("game did not finish")
