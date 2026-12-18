"""The 'what just happened' summaries behind the result pop-up (no Qt needed)."""
from pathlib import Path

from lost_expedition.drivers import PolicyDriver
from lost_expedition.gui.events import build_events, parse_change
from lost_expedition.requests import Choice, Roll
from lost_expedition.session import Session
from lost_expedition.state import LogEntry
from lost_expedition.tables import Tables

TABLES = Tables()
ILLUSTRATED = Path(__file__).resolve().parents[1] / "lost_expedition" / "gui" / "assets" / "illustrated"


def L(*pairs):
    return [LogEntry(1, 2, k, t) for k, t in pairs]


def test_parse_change():
    assert parse_change("Food 4 -> 5 (hunting)") == ("food", 1, "hunting")
    assert parse_change("Morale 3 -> 2") == ("morale", -1, "")
    assert parse_change("Movement Progress stays at 6 (movement) (already at max)") == ("progress", 0, "movement, already at max")
    assert parse_change("Morale stays at 0 (did not move) (already 0)") == ("morale", 0, "did not move, already at 0")
    assert parse_change("Hex 1,1 is mapped as hills.") is None


def test_hunting_result_with_changes():
    ev, = build_events(L(
        ("roll", "Hunting: dice 3+4, terrain (forest) +1 = 8  ->  [6-8] Food +1"),
        ("effect", "Food 2 -> 3")), TABLES)
    assert (ev.title, ev.headline, ev.icon, ev.tone) == ("Hunting", "Food +1", "event_food", "good")
    assert ev.dice == [3, 4] and ev.changes == [("food", 1, "")] and not ev.minor


def test_skull_loses_conquistador():
    ev, = build_events(L(
        ("roll", "Movement: dice 1+2 = 3  ->  [3 or less] Accident / death / desertion"),
        ("warn", "A Conquistador is lost: accident, death, or desertion. 4 remain.")), TABLES)
    assert ev.icon == "event_skull" and ev.tone == "bad"
    assert "lost" in ev.headline and "4 Conquistadors remain" in ev.details


def test_mapping_shows_terrain_icon():
    ev, = build_events(L(
        ("roll", "Mapping: dice 4+5 = 9  ->  [6-9] Terrain: same"),
        ("info", "Hex 2,1 is mapped as forest.")), TABLES)
    assert ev.icon == "forest" and "forest" in ev.headline and "2,1" in ev.headline


def test_interest_uses_its_own_icon_and_text():
    ev, = build_events(L(
        ("roll", "Interests: dice 3+4 = 7  ->  [6-8] Natural Wonder"),
        ("info", "Interest in 3,2: Natural Wonder. +5 Morale. +2 victory points if you win."),
        ("effect", "Morale 1 -> 6 (Natural Wonder)")), TABLES)
    assert ev.icon == "interest_natural_wonder" and ev.headline == "Natural Wonder!"
    assert ev.changes == [("morale", 5, "Natural Wonder")]


def test_two_effects_headline_is_the_important_one():
    ev, = build_events(L(
        ("roll", "Movement: dice 2+3 = 5  ->  [4-5] Movement Progress +1, Fever"),
        ("effect", "Movement Progress 1 -> 2 (movement)"),
        ("effect", "Morale 4 -> 3 (Fever)"),
        ("warn", "You have a Fever. WILDs are useless until it breaks (3 WILDs; 2 for the Doctor).")), TABLES)
    assert ev.icon == "event_fever" and ev.tone == "bad"
    assert ("progress", 1, "movement") in ev.changes and ("morale", -1, "Fever") in ev.changes


def test_musket_reroll_shows_only_the_final_result():
    evs = build_events(L(
        ("roll", "Hunting: dice 1+1 = 2  ->  [3 or less] Accident / death / desertion"),
        ("effect", "A Musket is spent to reroll (2 left)."),
        ("roll", "Hunting: dice 5+4 = 9  ->  [9-10] Food +2"),
        ("effect", "Food 1 -> 3")), TABLES)
    assert len(evs) == 1 and evs[0].headline == "Food +2"
    assert any("Musket" in d for d in evs[0].details)


def test_diego_replaces_the_first_total():
    evs = build_events(L(
        ("roll", "Exploring: dice 2+3 = 5  ->  [4-5] Movement Progress -1"),
        ("roll", "Exploring: dice 2+3, Diego +1 = 6  ->  [6-7] Village"),
        ("info", "Village discovered in 0,0 (draw a dot)."),
        ("effect", "Movement Progress 3 -> 2 (village)")), TABLES)
    assert len(evs) == 1 and evs[0].headline == "Village discovered"


def test_routine_moves_and_rations_are_minor():
    evs = build_events(L(
        ("effect", "Food 3 -> 2 (ration)"),
        ("info", "The party moves SE from 0,0 to 0,1 (hills)."),
        ("effect", "Movement Progress 6 -> 1 (travel)"),
        ("effect", "Morale 2 -> 5 (travel SE)"),
        ("info", "Day 1 of 42 ends.")), TABLES)
    assert [e.title for e in evs] == ["Rations", "Travel"] and all(e.minor for e in evs)
    assert "0,1" in evs[1].headline and ("morale", 3, "travel SE") in evs[1].changes


def test_starvation_is_not_minor():
    ev, = build_events(L(
        ("warn", "No food to eat!"),
        ("warn", "A Conquistador is lost: starvation. 3 remain.")), TABLES)
    assert not ev.minor and ev.icon == "event_skull" and "starvation" in ev.headline


def test_kantyi_note_is_carried_to_the_next_roll():
    ev, = build_events(L(
        ("info", "Princess Kantyi: rerolling 1 die/dice showing 1 or 2."),
        ("roll", "Native Contact: dice 6+5 = 11  ->  [11+] Cache (+1 Food, Muskets, Morale), Peaceful Village"),
        ("effect", "Food 2 -> 3 (cache)")), TABLES)
    assert ev.icon == "event_cache" and any("Kantyi" in d for d in ev.details)


def test_planning_dice_alone_make_no_event_but_of_a_kind_does():
    assert build_events(L(("roll", "Planning roll: 3 4 4 6 2"), ("info", "Tables this turn: Mapping x1")), TABLES) == []
    ev, = build_events(L(("info", "4-of-a-kind! You gain a Conquistador."),
                         ("effect", "Conquistadors 5 -> 6 (of-a-kind bonus)")), TABLES)
    assert ev.icon == "event_recruit" and ev.tone == "good" and ev.headline.startswith("Four-of-a-kind")


def test_whole_games_never_produce_unusable_events():
    """Every event has text and an icon that exists as an SVG, across many random games."""
    icons = {p.stem for p in ILLUSTRATED.glob("*.svg")}
    seen = set()
    for seed in range(12):
        s, drv, cursor = Session(), PolicyDriver(seed, smart=seed % 2 == 0), 0
        for _ in range(4000):
            if s.finished:
                break
            s.answer(drv.respond(s, s.request))
            req = s.request
            if (isinstance(req, Choice) and req.kind == "roll_decision") or \
                    (isinstance(req, Roll) and req.purpose.endswith(("_reroll", "_kantyi"))):
                continue
            log = s.state.log
            new, cursor = log[cursor:], len(log)
            for ev in build_events(new, s.engine.tables):
                assert ev.title and ev.headline, ev
                assert ev.icon in icons, ev.icon
                assert ev.tone in ("good", "bad", "mixed", "neutral")
                seen.add(ev.icon)
    assert {"event_skull", "event_food", "event_boot"} <= seen


# ---- "What this means" text for first-time players ------------------------------------------------------------
import json  # noqa: E402

from lost_expedition.gui import explain  # noqa: E402


def test_every_table_effect_and_interest_has_an_explanation():
    data = json.loads((Path(__file__).resolve().parents[1] / "lost_expedition" / "data" / "tables.json").read_text())
    assert set(explain.PHASE_LEAD) == {t.title for t in TABLES.tables.values()}
    assert set(explain.INTEREST_NOTE) == set(data["interests"])
    assert explain.MORALE_BY_DIRECTION == data["morale_by_direction"]
    assert set(explain.TERRAIN_NOTE) == set(data["terrain_modifiers"])
    for t in TABLES.tables.values():
        for row in t.rows:
            for e in row.effects:
                if e["effect"] in ("terrain", "interest_result"):
                    continue                                   # these are explained by terrain / interest name
                assert explain.effect_note(e), (t.title, e)


def test_explanation_for_a_normal_roll_names_the_phase_and_the_result():
    ev, = build_events(L(
        ("roll", "Hunting: dice 3+4, terrain (forest) +1 = 8  ->  [6-8] Food +1"),
        ("effect", "Food 2 -> 3")), TABLES)
    assert ev.explain[0].startswith("Hunting phase")
    assert any("Food +1" in x for x in ev.explain)


def test_explanation_mentions_terrain_effects_and_interest_effects():
    ev, = build_events(L(
        ("roll", "Mapping: dice 4+5 = 9  ->  [6-9] Terrain: same"),
        ("info", "Hex 2,1 is mapped as jungle.")), TABLES)
    assert any(x.startswith("Jungle: -1 to Movement") for x in ev.explain)
    ev, = build_events(L(
        ("roll", "Interests: dice 3+4 = 7  ->  [6-8] Natural Wonder"),
        ("info", "Interest in 3,2: Natural Wonder. +5 Morale. +2 victory points if you win."),
        ("effect", "Morale 1 -> 6 (Natural Wonder)")), TABLES)
    assert any("+2 points" in x for x in ev.explain)


def test_explanation_for_fever_immunity_and_skulls():
    ev, = build_events(L(
        ("roll", "Exploring: dice 1+2 = 3  ->  [3] Fever"),
        ("info", "Botany: you are immune to fever icons.")), TABLES)
    assert any("immune to Fever" in x for x in ev.explain) and not any(x.startswith("A Fever costs") for x in ev.explain)
    ev, = build_events(L(
        ("roll", "Movement: dice 1+2 = 3  ->  [3 or less] Accident / death / desertion"),
        ("warn", "A Conquistador is lost: accident, death, or desertion. 4 remain.")), TABLES)
    assert any("lose 1 Conquistador" in x for x in ev.explain)


def test_explanations_for_the_everyday_events():
    evs = build_events(L(
        ("info", "The party moves SE from 0,0 to 1,1 (mountains)."),
        ("effect", "Morale 3 -> 6 (travel SE)")), TABLES)
    assert any("southeast is best" in x for x in evs[0].explain)
    ev, = build_events(L(("info", "You make camp for the day"),
                         ("effect", "Morale 3 -> 2 (did not move)")), TABLES)
    assert any("1 Morale" in x for x in ev.explain)
    ev, = build_events(L(("warn", "No food to eat!"),
                         ("warn", "A Conquistador is lost: starvation. 3 remain.")), TABLES)
    assert any("no Food" in x for x in ev.explain)


def test_whole_games_give_every_table_roll_and_event_an_explanation():
    checked = 0
    for seed in range(4):
        s = Session()
        d = PolicyDriver(seed, smart=seed % 2 == 0)
        for _ in range(4000):
            if s.finished:
                break
            s.answer(d.respond(s, s.request))
        for ev in build_events(s.state.log, TABLES):
            checked += 1
            assert ev.explain, (ev.title, ev.headline)
            assert all(len(x) <= 330 for x in ev.explain), ev.explain
            assert len(ev.explain) <= 5
    assert checked > 50


def test_trail_explanation_mentions_the_jungle_when_a_hex_was_mapped_by_it():
    ev, = build_events(L(
        ("roll", "Exploring: dice 4+5 = 9  ->  [9] Trail"),
        ("info", "Trail placed between 0,0 and 1,1: moving between them now costs 3."),
        ("info", "Hex 1,1 is mapped as jungle.")), TABLES)
    assert any("now mapped as jungle" in x for x in ev.explain)
