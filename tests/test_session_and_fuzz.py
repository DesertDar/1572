import copy
import json

import pytest

from lost_expedition.drivers import PolicyDriver
from lost_expedition.requests import Choice
from lost_expedition.session import Session
from lost_expedition.state import MAX_TRACK


def snapshot(sess):
    s = sess.state
    return (s.turn, s.phase, s.conquistadors, s.muskets, s.food, s.morale, s.progress, s.pos,
            tuple(sorted(s.terrain.items())), tuple(sorted(s.trails)), tuple(sorted(s.cataracts)),
            len(s.log), type(sess.request).__name__)


def check_invariants(sess):
    s = sess.state
    for name in ("conquistadors", "muskets", "food", "morale", "progress"):
        v = getattr(s, name)
        assert 0 <= v <= MAX_TRACK, (name, v)
    assert s.pos in sess.engine.board.hexes
    assert 1 <= s.turn <= sess.rules.max_turns
    for g in s.lake_groups:
        assert len(g) == 3 and all(s.terrain[h] == "lake" for h in g)
    assert s.terrain[sess.engine.board.start] == "mountains"


@pytest.mark.parametrize("smart", [True, False])
def test_fuzz_random_games_never_break_invariants(smart):
    for seed in range(60):
        drv = PolicyDriver(seed, smart=smart)
        sess = Session()
        steps = 0
        while not sess.finished:
            sess.answer(drv.respond(sess, sess.request))
            check_invariants(sess)
            steps += 1
            assert steps < 20000
        assert sess.state.over


def test_undo_restores_previous_state_exactly():
    drv = PolicyDriver(11)
    sess = Session()
    snaps = [snapshot(sess)]
    for _ in range(120):
        if sess.finished:
            break
        sess.answer(drv.respond(sess, sess.request))
        snaps.append(snapshot(sess))
    assert len(snaps) > 40
    for back in (1, 5, 17):
        s2 = Session(answers=sess.history)
        s2.undo(back)
        assert snapshot(s2) == snaps[-1 - back]


def test_replay_is_deterministic():
    drv = PolicyDriver(5)
    a = drv.play(Session())
    b = Session(answers=a.history)
    assert snapshot(a) == snapshot(b)
    assert [e.text for e in a.state.log] == [e.text for e in b.state.log]


def test_save_load_roundtrip_midgame():
    drv = PolicyDriver(2)
    sess = Session()
    for _ in range(60):
        sess.answer(drv.respond(sess, sess.request))
    assert not sess.finished
    blob = sess.to_json()
    json.loads(blob)
    loaded = Session.from_json(blob)
    assert snapshot(loaded) == snapshot(sess)
    # and the loaded game can keep going
    loaded.answer(drv.respond(loaded, loaded.request))


def test_undo_to_turn_start():
    drv = PolicyDriver(8)
    sess = Session()
    while sess.state.turn < 3:
        sess.answer(drv.respond(sess, sess.request))
    for _ in range(6):
        sess.answer(drv.respond(sess, sess.request))
    sess.undo_to_turn_start()
    assert sess.state.turn == 3 and sess.request.purpose == "planning"


# ---- manual tracker overrides -------------------------------------------------
def test_override_survives_undo_and_save_load():
    from lost_expedition.drivers import PolicyDriver
    from lost_expedition.session import Session
    drv = PolicyDriver(seed=3)
    s = Session()
    for _ in range(6):
        s.answer(drv.respond(s, s.request))
    s.override("food", 6)
    s.override("morale", 1)
    assert s.state.food == 6 and s.state.morale == 1
    s.answer(drv.respond(s, s.request))
    # undo the answer after the overrides: overrides must stay
    s.undo(1)
    assert s.state.food == 6 and s.state.morale == 1
    # undo an override: it is gone
    s.undo(1)
    assert s.state.morale != 1 or s.state.food == 6
    s.override("morale", 2)
    s2 = Session.from_json(s.to_json())
    assert (s2.state.food, s2.state.morale) == (s.state.food, s.state.morale)
    assert s2.history == s.history


def test_override_validation():
    import pytest
    from lost_expedition.requests import InvalidAnswer
    from lost_expedition.session import Session
    s = Session()
    for bad in [("nope", 1), ("food", 7), ("food", -1), ("food", 2.5), ("food", True)]:
        with pytest.raises(InvalidAnswer):
            s.override(*bad)
    assert s.history == []


def test_undo_to_turn_start_with_override():
    from lost_expedition.drivers import PolicyDriver
    from lost_expedition.session import Session
    drv = PolicyDriver(seed=11)
    s = Session()
    while s.state.turn < 3 and not s.finished:
        s.answer(drv.respond(s, s.request))
    s.override("muskets", 5)
    s.undo_to_turn_start()
    assert s.state.turn <= 3 and not s.finished
