"""The first-time-player guide, the Heads-up advice and the Planning dice preview (no Qt needed)."""
from lost_expedition import guide
from lost_expedition.engine import describe_row
from lost_expedition.session import Session
from lost_expedition.tables import Tables


def _adv(s):
    return guide.advice(s.state, s.engine.rules, s.engine.board)


def test_every_section_renders():
    for sid, _title, fn in guide.SECTIONS:
        html = fn()
        assert "<h2>" in html and len(html) > 300, sid
    assert {"goal", "mistakes", "planning", "tables", "travel"} <= {s[0] for s in guide.SECTIONS}


def test_every_phase_has_a_help_section():
    ids = {s[0] for s in guide.SECTIONS}
    assert set(guide.PHASE_SECTION.values()) <= ids
    assert set(guide.PHASE_SECTION) == set(range(13))


def test_tables_section_is_generated_from_the_data():
    html = guide.section_html("tables")
    t = Tables()
    for tab in t.tables.values():
        if tab.key == "interests":
            continue
        for row in tab.rows:
            assert describe_row(row) in html, (tab.key, row.label)
    t_html = guide.section_html("terrain")
    for terr in t.terrain_mods:
        assert terr.title() in t_html
    i_html = guide.section_html("interests")
    for v in t.interests.values():
        assert v["name"] in i_html


def test_rules_numbers_in_the_text_match_the_engine():
    g = guide.section_html("goal") + guide.section_html("travel") + guide.section_html("trackers")
    assert "42" in g and "5 Movement Progress" in g and "3" in g
    assert Session().state.progress == 6 and Session().state.food == 6
    morale = Tables().morale_by_direction
    t = guide.section_html("travel")
    assert f"{morale['SE']:+d}" in t and f"{morale['NW']:+d}" in t


def test_planning_preview_extra_dice_terrain_and_four_of_a_kind():
    out = guide.planning_preview([2, 2, 3, 5, 5], 0, None, "plains")
    texts = [t for _, t in out]
    assert "Movement: roll 2d6 +1 (extra 2s) +1 (plains)" in texts
    assert "Mapping: roll 2d6" in texts
    assert "Native Contact: roll 2d6 +1 (extra 5s)" in texts
    assert any("Not rolled today: Exploring, Hunting" in t for t in texts)
    four = [t for _, t in guide.planning_preview([4, 4, 4, 4, 6], 0)]
    assert any("gain a Conquistador" in t for t in four)
    assert not any("gain a Conquistador" in t for _, t in guide.planning_preview([4, 4, 4, 6, 6], 0))


def test_planning_preview_wilds():
    assert any("2 WILDs" in t for _, t in guide.planning_preview([3, 4, 5], 2))
    after = [t for _, t in guide.planning_preview([3, 4, 5], 0, [3, 3])]
    assert "Mapping: roll 2d6 +2 (extra 3s)" in after


def test_advice_starts_with_the_goal_and_a_fresh_game_is_quiet():
    a = _adv(Session())
    assert a[0][0] == "goal" and "River Delta" in a[0][1] and "day 1 of 42" in a[0][1]
    assert all(lv in ("goal", "note") for lv, _ in a)        # nothing alarming on day 1


def test_advice_warns_about_food_morale_fever_and_conquistadors():
    s = Session()
    st = s.state
    st.food, st.morale, st.fever, st.conquistadors = 0, 1, True, 1
    texts = " ".join(t for _, t in _adv(s))
    assert "No Food" in texts and "Morale is 1" in texts and "Fever" in texts and "Only 1 Conquistador" in texts


def test_advice_knows_when_the_delta_is_out_of_reach():
    s = Session()
    s.state.turn = 41
    assert any("no longer reach" in t for _, t in _adv(s))


def test_advice_movement_progress_notes():
    s = Session()
    s.state.progress = 2
    assert any("cannot enter a hex" in t for _, t in _adv(s))
    s.state.progress = 4
    assert any("only for a trail" in t for _, t in _adv(s))


def test_planning_preview_includes_botany_and_peaceful_village_bonuses():
    out = [t for _, t in guide.planning_preview([6, 6], 0, None, "forest", expedition=2, peaceful=2)]
    assert "Hunting: roll 2d6 +1 (extra 6s) +1 (forest) +1 (Botany) +2 (peaceful villages)" in out
    plain = [t for _, t in guide.planning_preview([6], 0, None, None, expedition=1)]
    assert "Hunting: roll 2d6" in plain
