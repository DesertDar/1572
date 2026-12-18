"""Test helpers: drive a Session with scripted / rigged answers."""
from lost_expedition.requests import AssignWilds, Choice, Journal, Notice, Roll, SelectDice
from lost_expedition.session import Session


class Rig:
    """Answers requests from a rule table.  Anything not covered gets a sensible default."""

    def __init__(self, rolls=None, planning=None, choices=None, wilds=None, reroll=None, kantyi=None):
        self.rolls = rolls or {}          # purpose -> list of dice (repeats the last list if reused) or callable
        self.planning = list(planning or [])   # queue of planning rolls, one per day
        self.choices = choices or {}      # kind -> id or callable(req)->id
        self.wilds = wilds
        self.reroll = reroll or []
        self.kantyi = kantyi              # None = reroll every eligible 1/2; else a list of dice positions or callable(req)
        self.seen = []

    def respond(self, sess, req):
        self.seen.append(req)
        if isinstance(req, Roll):
            if req.purpose == "planning" and self.planning:
                return list(self.planning.pop(0))
            v = self.rolls.get(req.purpose)
            if callable(v):
                return v(req)
            if v is not None:
                return list(v)[: req.count] if len(v) >= req.count else [6] * req.count
            return [6] * req.count if req.purpose != "expedition" else [1]
        if isinstance(req, SelectDice) and req.kind == "kantyi":
            if callable(self.kantyi):
                return self.kantyi(req)
            return list(req.allowed) if self.kantyi is None else list(self.kantyi)
        if isinstance(req, SelectDice):
            return list(self.reroll)
        if isinstance(req, AssignWilds):
            return list(self.wilds) if self.wilds else [2] * req.count
        if isinstance(req, Journal):
            return ""
        if isinstance(req, Notice):
            return None
        if isinstance(req, Choice):
            c = self.choices.get(req.kind)
            if callable(c):
                return c(req)
            if c is not None:
                return c
            if req.kind == "travel":
                return nearest_move(sess, req)
            if req.kind == "mapping_hex":
                return nearest_move(sess, req)
            if req.kind == "roll_decision":
                return "accept"
            return req.options[0].id
        raise TypeError(req)


def nearest_move(sess, req):
    board = sess.engine.board
    moves = [o for o in req.options if o.hex]
    return min(moves, key=lambda o: board.distance(o.hex, board.delta)).id


def run(sess: Session, rig: Rig, until=None, max_steps=5000):
    """Answer requests until `until(sess)` is true (checked before each answer) or the game ends."""
    for _ in range(max_steps):
        if sess.finished or (until and until(sess)):
            return sess
        sess.answer(rig.respond(sess, sess.request))
    raise RuntimeError("did not stop")


def run_to_day(sess, rig, day):
    """Stop when the engine asks for the Planning roll of `day`."""
    return run(sess, rig, until=lambda s: s.state.turn == day and getattr(s.request, "purpose", "") == "planning")
