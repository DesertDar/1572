"""Rule-by-rule tests.  Each test sets up a tiny scenario and drives the engine with exact dice."""
import pytest

from lost_expedition.hexmap import edge
from lost_expedition.requests import AssignWilds, Choice, InvalidAnswer, Roll, SelectDice
from lost_expedition.session import Session
from lost_expedition.state import Rules

from helpers import Rig, run


# ------------------------------------------------------------------ helpers
def fresh(expedition=4, rules=None):
    """A session waiting for the first Planning roll, with the given expedition type."""
    sess = Session(rules)
    assert isinstance(sess.request, Roll) and sess.request.purpose == "expedition"
    sess.answer([expedition])
    assert sess.request.purpose == "planning"
    return sess


def start_day(planning, expedition=4, setup=None, rules=None):
    sess = fresh(expedition, rules)
    if setup:
        setup(sess.state)
    sess.answer(planning)          # 5d6
    sess.answer([])                # keep all dice
    return sess


def wait_for(sess, purpose=None, kind=None, rig=None):
    """Advance (using default answers) until the engine asks for a roll `purpose` or a Choice `kind`."""
    def hit(s):
        r = s.request
        return (purpose and getattr(r, "purpose", None) == purpose) or \
               (kind and isinstance(r, Choice) and r.kind == kind)
    run(sess, rig or Rig(), until=hit)
    assert not sess.finished, f"game ended before reaching {purpose or kind}"
    return sess


def roll_table(sess, purpose, dice, accept=True):
    """Answer the table roll `purpose` with `dice`; accept the Musket/Diego prompt if one appears."""
    wait_for(sess, purpose)
    sess.answer(dice)
    if accept and isinstance(sess.request, Choice) and sess.request.kind == "roll_decision":
        sess.answer("accept")
    return sess


def text(sess):
    return "\n".join(e.text for e in sess.state.log)


# ------------------------------------------------------------------ validation
def test_invalid_answers_are_rejected_and_not_recorded():
    sess = Session()
    for bad in ([7], [1, 2], ["x"], None):
        with pytest.raises(InvalidAnswer):
            sess.answer(bad)
    assert sess.history == []
    sess.answer([3])
    assert sess.state.expedition == 3


# ------------------------------------------------------------------ planning
def test_four_of_a_kind_gains_a_conquistador():
    sess = fresh()
    sess.state.conquistadors = 4
    sess.answer([3, 3, 3, 3, 5])
    assert isinstance(sess.request, SelectDice)
    sess.answer([])
    assert sess.state.conquistadors == 5


def test_five_wilds_are_not_a_five_of_a_kind():
    sess = fresh()
    sess.state.conquistadors = 4
    sess.answer([1, 1, 1, 1, 1]); sess.answer([])
    assert isinstance(sess.request, AssignWilds) and sess.request.count == 5
    sess.answer([2, 2, 2, 2, 2])
    assert sess.state.conquistadors == 4


def test_extra_dice_add_plus_one_each_and_wilds_count_as_their_assigned_number():
    sess = fresh()
    sess.answer([2, 2, 1, 4, 5]); sess.answer([])
    sess.answer([2])                                   # wild -> 2: three 2s = Movement +2
    roll_table(sess, "movement", [4, 4])
    assert "extra 2s +2" in text(sess) and "= 9" in text(sess)    # 8 +2 -1 (mountains)


def test_planning_reroll_replaces_only_the_selected_dice():
    sess = fresh()
    sess.answer([2, 3, 4, 5, 6])
    sess.answer([0, 4])
    assert isinstance(sess.request, Roll) and sess.request.count == 2
    sess.answer([5, 5])
    assert "Final: 5 3 4 5 5" in text(sess)


def test_fever_breaks_with_three_wilds_which_are_used_up():
    sess = fresh()
    sess.state.fever = True
    sess.answer([1, 1, 1, 3, 3]); sess.answer([])
    assert not sess.state.fever and "used up" in text(sess)
    assert isinstance(sess.request, Choice) and sess.request.kind == "mapping_hex"   # no AssignWilds prompt


def test_fever_stays_if_too_few_wilds():
    sess = fresh()
    sess.state.fever = True
    sess.answer([1, 1, 3, 3, 3]); sess.answer([])
    assert sess.state.fever and "wasted" in text(sess)


def test_doctor_needs_only_two_wilds_but_swamp_blocks_recovery():
    sess = fresh(6)
    sess.state.fever = True
    sess.answer([1, 1, 3, 3, 3]); sess.answer([])
    assert not sess.state.fever
    sess = fresh(6)
    sess.state.fever = True
    sess.state.terrain["0,0"] = "swamp"
    sess.answer([1, 1, 1, 3, 3]); sess.answer([])
    assert sess.state.fever


# ------------------------------------------------------------------ movement / effects
def test_movement_gains_are_capped_at_six():
    sess = start_day([2, 3, 4, 5, 6], setup=lambda s: setattr(s, "progress", 5))
    roll_table(sess, "movement", [5, 6])               # 11 - 1 (mountains) = 10 -> +2
    assert sess.state.progress == 6


def test_movement_skull_costs_conquistador_but_doctor_loses_food():
    sess = start_day([2, 3, 3, 3, 3], expedition=4)
    roll_table(sess, "movement", [1, 1], accept=False)     # 2 - 1 = 1 -> skull; Musket decision pending
    sess.answer("accept")
    assert (sess.state.conquistadors, sess.state.food) == (5, 6)
    sess = start_day([2, 3, 3, 3, 3], expedition=6)
    roll_table(sess, "movement", [1, 1], accept=False)
    sess.answer("accept")
    assert (sess.state.conquistadors, sess.state.food) == (6, 5)


def test_musket_reroll_costs_a_musket_and_military_adds_two():
    sess = start_day([2, 3, 3, 3, 3], expedition=3)
    sess.state.progress = 0
    wait_for(sess, "movement")
    sess.answer([1, 1])                                  # skull -> decision
    assert isinstance(sess.request, Choice) and sess.request.kind == "roll_decision"
    assert {o.id for o in sess.request.options} == {"accept", "musket"}
    sess.answer("musket")
    assert sess.state.muskets == 5 and sess.request.purpose == "movement_reroll"
    sess.answer([3, 3])                                  # 6 - 1 + 2 (Military) = 7 -> +1, morale -1
    assert "Military +2" in text(sess)
    assert sess.state.progress == 1 and sess.state.morale == 5


def test_musket_not_offered_when_none_left_or_already_best_row():
    sess = start_day([2, 3, 3, 3, 3], setup=lambda s: setattr(s, "muskets", 0))
    wait_for(sess, "movement")
    sess.answer([1, 1])
    assert not (isinstance(sess.request, Choice) and sess.request.kind == "roll_decision")
    sess = start_day([2, 3, 3, 3, 3])
    wait_for(sess, "movement")
    sess.answer([6, 6])                                  # 12 - 1 = 11, not top row
    assert sess.request.kind == "roll_decision"
    sess.answer("accept")
    sess = start_day([2, 2, 2, 3, 3])
    wait_for(sess, "movement")
    sess.answer([6, 6])                                  # 12 + 2 - 1 = 13 -> top row (12+): no prompt
    assert not (isinstance(sess.request, Choice) and sess.request.kind == "roll_decision")


def test_diego_plus_one_is_offered_only_when_it_changes_the_result():
    sess = start_day([2, 3, 3, 3, 3], setup=lambda s: setattr(s, "diego", True))
    wait_for(sess, "movement")
    sess.answer([3, 3])                                  # 6 - 1 = 5 (4-5); +1 -> 6 (6-8)
    assert "diego" in [o.id for o in sess.request.options]
    sess.answer("diego")
    assert sess.state.diego_used
    assert sess.request.kind == "roll_decision" and "diego" not in [o.id for o in sess.request.options]
    sess.answer("accept")
    assert sess.state.morale == 5                        # 6 total -> [6-8]: +1 move, thumbs down


def test_fever_icon_costs_morale_and_sets_fever_unless_botany():
    sess = start_day([2, 3, 3, 3, 3], expedition=4)
    roll_table(sess, "movement", [2, 3])                 # 5 - 1 = 4 -> move +1, fever
    assert sess.state.fever and sess.state.morale == 5
    sess = start_day([2, 3, 3, 3, 3], expedition=2)
    roll_table(sess, "movement", [2, 3])
    assert not sess.state.fever and sess.state.morale == 6


# ------------------------------------------------------------------ mapping / cataracts
def test_mapping_picks_hex_rolls_terrain_and_same_as_current():
    sess = start_day([3, 4, 4, 4, 4])
    assert isinstance(sess.request, Choice) and sess.request.kind == "mapping_hex"
    target = sess.request.options[0].hex
    sess.answer(sess.request.options[0].id)
    sess.answer([3, 3])                                  # 6 -> same as current (mountains)
    assert sess.state.terrain[target] == "mountains"
    assert "Mapping" in text(sess)


def test_mapping_ignores_muskets_and_adds_no_terrain_modifier():
    sess = start_day([3, 4, 4, 4, 4])
    sess.answer(sess.request.options[0].id)
    sess.answer([1, 1])                                  # swamp, and no reroll prompt
    assert not (isinstance(sess.request, Choice) and sess.request.kind == "roll_decision")


def test_a_one_in_a_river_hex_places_a_cataract_downstream():
    def setup(s):
        s.pos = "1,1"
        s.terrain["1,1"] = "forest"
    sess = start_day([3, 4, 4, 4, 4], setup=setup)
    sess.answer(sess.request.options[0].id)
    sess.answer([1, 5])
    assert "1,1|2,2" in sess.state.cataracts


def test_no_cataract_outside_river_or_without_a_one():
    sess = start_day([3, 4, 4, 4, 4])
    sess.answer(sess.request.options[0].id)
    sess.answer([1, 5])
    assert not sess.state.cataracts                      # start hex is not a river hex


def test_cataract_blocks_travel_between_the_hexes():
    def setup(s):
        s.pos = "1,1"
        s.terrain.update({"1,1": "forest", "2,2": "forest", "2,0": "forest"})
        s.cataracts.add("1,1|2,2")
    sess = start_day([6, 6, 6, 6, 6], setup=setup)
    wait_for(sess, kind="travel")
    ids = [o.id for o in sess.request.options]
    assert "move:2,0" in ids and "move:2,2" not in ids


def test_cannot_travel_into_unmapped_hexes_by_default():
    sess = start_day([4, 4, 6, 6, 6], setup=lambda s: s.terrain.pop("0,2"))   # start hex now has no mapped neighbour
    run(sess, Rig(), until=lambda s: s.state.phase >= 12)
    assert "No move possible" in text(sess)


def test_the_house_rule_toggle_allows_travel_into_unmapped_hexes():
    sess = Session(Rules(must_map_before_moving=False))
    sess.answer([4])
    sess.state.terrain.pop("0,2")
    sess.answer([4, 4, 6, 6, 6]); sess.answer([])
    wait_for(sess, kind="travel")
    assert any("unmapped" in o.label for o in sess.request.options)


def test_start_hex_can_travel_south_into_the_pre_drawn_mountain_on_day_one():
    sess = start_day([4, 4, 6, 6, 6])
    wait_for(sess, kind="travel")
    assert "move:0,2" in [o.id for o in sess.request.options]


# ------------------------------------------------------------------ exploring / villages / trails
def _village_day(exp, terrain):
    sess = start_day([4, 5, 5, 5, 5], expedition=exp, setup=lambda s: s.terrain.__setitem__("0,0", terrain))
    roll_table(sess, "exploring", [3, 4])                # 7 (+terrain mods) -> village for these terrains
    return sess.state


def test_village_costs_progress_unless_religious():
    st = _village_day(4, "forest")
    assert st.progress == 5 and st.villages == {"0,0": 1} and not st.peaceful
    st = _village_day(5, "forest")
    assert st.progress == 6 and st.peaceful == {"0,0": 1} and not st.villages


def test_village_results_are_discarded_on_a_lake():
    st = _village_day(4, "lake")
    assert st.progress == 6 and not st.villages and not st.peaceful


def test_peaceful_villages_boost_hunting_and_stack():
    sess = start_day([6, 6, 6, 6, 3], setup=lambda s: s.peaceful.__setitem__("0,0", 2))
    sess.answer(sess.request.options[0].id); sess.answer([6, 6])      # mapping first
    wait_for(sess, "hunting")
    sess.answer([1, 1])
    assert "peaceful villages +2" in text(sess)


def test_botany_and_terrain_modify_hunting():
    sess = start_day([6, 3, 3, 3, 3], expedition=2)       # mountains +1, botany +1
    sess.answer(sess.request.options[0].id); sess.answer([6, 6])
    wait_for(sess, "hunting")
    sess.answer([1, 1])
    assert "terrain (mountains) +1" in text(sess) and "Botany +1" in text(sess)


def test_trail_result_asks_which_side_and_records_it():
    sess = start_day([4, 5, 5, 5, 5], setup=lambda s: s.terrain.__setitem__("1,-1", "hills"))
    roll_table(sess, "exploring", [4, 5])                # 9 -> trail; 1,-1 and the pre-drawn 0,2 are mapped, 1,1 is not
    assert isinstance(sess.request, Choice) and sess.request.kind == "trail"
    assert {o.id for o in sess.request.options} == {"trail:1,-1", "trail:0,2", "trail:1,1"}
    sess.answer("trail:1,-1")
    assert sess.state.trails == {"0,0|1,-1"}


def test_trail_may_lead_to_an_unmapped_hex_which_becomes_jungle():
    """Designer's ruling (BoardGameGeek thread): a trail can go between your hex and an unmapped hex; that hex is jungle."""
    sess = start_day([4, 5, 5, 5, 5], setup=lambda s: s.terrain.__setitem__("1,-1", "hills"))
    assert "1,1" not in sess.state.terrain
    mapped_before = sess.engine.mapped_count()
    roll_table(sess, "exploring", [4, 5])
    opt = next(o for o in sess.request.options if o.id == "trail:1,1")
    assert "unmapped" in opt.label and "jungle" in opt.label
    sess.answer("trail:1,1")
    assert sess.state.trails == {"0,0|1,1"}
    assert sess.state.terrain["1,1"] == "jungle"
    assert sess.engine.mapped_count() == mapped_before + 1          # the new jungle hex is on your map (1 point)
    assert "Hex 1,1 is mapped as jungle." in text(sess)


def test_trail_to_an_unmapped_hex_is_the_only_candidate_and_is_placed_automatically():
    sess = start_day([4, 5, 5, 5, 5], setup=lambda s: s.trails.update({"0,0|1,-1", "0,0|0,2"}))
    roll_table(sess, "exploring", [4, 5])
    assert sess.state.trails == {"0,0|1,-1", "0,0|0,2", "0,0|1,1"}
    assert sess.state.terrain["1,1"] == "jungle"


def test_a_trail_still_cannot_cross_a_cataract_even_to_an_unmapped_hex():
    sess = start_day([4, 5, 5, 5, 5], setup=lambda s: s.cataracts.add("0,0|1,1"))
    roll_table(sess, "exploring", [4, 5])
    assert {o.id for o in sess.request.options} == {"trail:1,-1", "trail:0,2"}


def test_older_rules_only_allowed_trails_to_mapped_hexes():
    sess = start_day([4, 5, 5, 5, 5], rules=Rules(trail_to_unmapped=False),
                     setup=lambda s: s.terrain.__setitem__("1,-1", "hills"))
    roll_table(sess, "exploring", [4, 5])
    assert {o.id for o in sess.request.options} == {"trail:1,-1", "trail:0,2"}


def test_saves_made_before_trails_to_unmapped_hexes_replay_the_old_way():
    import json
    data = json.loads(Session().to_json())
    del data["rules"]["trail_to_unmapped"]
    assert Session.from_json(json.dumps(data)).rules.trail_to_unmapped is False
    assert Session.from_json(Session().to_json()).rules.trail_to_unmapped is True


def test_trail_is_placed_automatically_when_there_is_only_one_candidate():
    def setup(s):
        s.terrain["1,1"] = "forest"
        s.trails.update({"0,0|1,-1", "0,0|0,2"})          # the other two sides already have trails
    sess = start_day([4, 5, 5, 5, 5], setup=setup)
    roll_table(sess, "exploring", [4, 5])
    assert sess.state.trails == {"0,0|1,-1", "0,0|0,2", "0,0|1,1"}


def test_trail_prompts_when_several_candidates():
    def setup(s):
        s.terrain.update({"1,-1": "hills", "1,1": "forest", "0,2": "mountains"})
    sess = start_day([4, 5, 5, 5, 5], setup=setup)
    roll_table(sess, "exploring", [4, 5])
    assert isinstance(sess.request, Choice) and sess.request.kind == "trail"
    assert len(sess.request.options) == 3
    sess.answer("trail:1,1")
    assert "0,0|1,1" in sess.state.trails


# ------------------------------------------------------------------ native contact
def test_eclipse_lets_player_choose_native_result():
    sess = start_day([5, 3, 3, 3, 3], setup=lambda s: setattr(s, "eclipse_charges", 2))
    sess.answer(sess.request.options[0].id); sess.answer([6, 6])
    wait_for(sess, kind="eclipse")
    sess.answer("row:5")                                  # 11+: cache + peaceful village
    assert sess.state.eclipse_charges == 1
    assert sess.state.peaceful == {"0,0": 1}


def test_native_contact_near_an_empire_uses_one_die():
    sess = start_day([5, 3, 3, 3, 3], setup=lambda s: s.empires.append("0,0"))
    sess.answer(sess.request.options[0].id); sess.answer([6, 6])
    wait_for(sess, "native")
    assert sess.request.count == 1
    far = start_day([5, 3, 3, 3, 3], setup=lambda s: s.empires.append("14,6"))
    far.answer(far.request.options[0].id); far.answer([6, 6])
    wait_for(far, "native")
    assert far.request.count == 2


def test_advanced_empire_result_records_a_city():
    sess = start_day([5, 3, 3, 3, 3])
    sess.answer(sess.request.options[0].id); sess.answer([6, 6])
    roll_table(sess, "native", [1, 1])                    # 2 + 0 -> 0-4 Advanced Empire
    assert sess.state.empires == ["0,0"]


def _kantyi_native(dice, rules=None):
    """A Kantyi game waiting for the Native Contact roll, then the roll `dice` entered."""
    sess = fresh()
    if rules is not None:
        sess = Session(rules)
        sess.answer([4])
    sess.state.kantyi = True
    sess.answer([5, 3, 3, 3, 3]); sess.answer([])
    sess.answer(sess.request.options[0].id); sess.answer([6, 6])
    wait_for(sess, "native")
    sess.answer(dice)
    return sess


def test_princess_kantyi_reroll_is_offered_and_can_be_taken():
    sess = _kantyi_native([1, 6])
    assert isinstance(sess.request, SelectDice) and sess.request.kind == "kantyi"
    assert sess.request.allowed == [0] and sess.request.dice == [1, 6]
    sess.answer([0])
    assert sess.request.purpose == "native_kantyi" and sess.request.count == 1
    sess.answer([5])
    assert "= 11" in text(sess)                           # 5 + 6


def test_princess_kantyi_reroll_can_be_declined():
    sess = _kantyi_native([1, 6])
    sess.answer([])
    assert getattr(sess.request, "purpose", "") != "native_kantyi"
    assert "= 7" in text(sess) and "keep the dice as rolled" in text(sess)


def test_princess_kantyi_may_reroll_just_one_of_two_eligible_dice():
    sess = _kantyi_native([1, 2])
    assert sess.request.allowed == [0, 1]
    sess.answer([1])                                      # reroll only the 2
    assert sess.request.purpose == "native_kantyi" and sess.request.count == 1
    sess.answer([6])
    assert "dice 1+6" in text(sess)                       # the kept 1 stays in place


def test_princess_kantyi_cannot_pick_dice_that_are_not_1_or_2():
    sess = _kantyi_native([1, 6])
    n = len(sess.history)
    with pytest.raises(InvalidAnswer):
        sess.answer([1])
    assert len(sess.history) == n                         # rejected answers are not recorded
    sess.answer([0])


def test_kantyi_only_offers_a_reroll_for_ones_and_twos():
    sess = _kantyi_native([3, 6])
    assert not isinstance(sess.request, SelectDice)
    assert getattr(sess.request, "purpose", "") != "native_kantyi"


def test_kantyi_forced_reroll_still_available_as_a_rule_setting():
    sess = _kantyi_native([1, 6], rules=Rules(kantyi_optional=False))
    assert sess.request.purpose == "native_kantyi" and sess.request.count == 1


def test_saves_made_before_the_option_existed_keep_the_old_forced_reroll():
    import json
    data = json.loads(Session().to_json())
    del data["rules"]["kantyi_optional"]                  # what a save file from before this option looks like
    assert Session.from_json(json.dumps(data)).rules.kantyi_optional is False
    assert Session.from_json(Session().to_json()).rules.kantyi_optional is True    # new games/saves: optional


def test_empire_influence_radius_is_exactly_two_hexes():
    for city, dice in (("2,0", 1), ("1,1", 1), ("3,1", 2)):          # distances 2, 1, 3 from the start hex
        sess = start_day([5, 3, 3, 3, 3], setup=lambda s, c=city: s.empires.append(c))
        sess.answer(sess.request.options[0].id); sess.answer([6, 6])
        wait_for(sess, "native")
        assert sess.request.count == dice, city


def test_hills_add_one_to_native_contact():
    sess = start_day([5, 3, 3, 3, 3], setup=lambda s: s.terrain.__setitem__("0,0", "hills"))
    sess.answer(sess.request.options[0].id); sess.answer([6, 6])
    roll_table(sess, "native", [2, 2])
    assert "terrain (hills) +1" in text(sess)


# ------------------------------------------------------------------ interests
def _interest_day(first_roll, setup=None, expedition=4):
    sess = start_day([4, 5, 5, 5, 5], expedition=expedition, setup=setup)
    roll_table(sess, "exploring", [5, 5])                 # 10 -> interest
    wait_for(sess, "interests")
    sess.answer(first_roll)
    return sess


def test_exploring_ten_queues_an_interest_for_phase_7():
    sess = _interest_day([4, 4])                          # 8 -> Natural Wonder
    assert sess.state.interests["0,0"] == "natural_wonder" and sess.state.natural_wonders == 1


def test_unique_interest_found_twice_becomes_natural_wonder():
    sess = _interest_day([5, 5], setup=lambda s: s.interests_seen.add("princess_kantyi"))
    assert sess.state.interests["0,0"] == "natural_wonder" and not sess.state.kantyi


def test_each_hex_holds_only_one_interest():
    sess = start_day([4, 5, 5, 5, 5], setup=lambda s: s.interests.__setitem__("0,0", "migration"))
    roll_table(sess, "exploring", [5, 5])
    run(sess, Rig(), until=lambda s: s.state.phase >= 8)
    assert "already has an Interest" in text(sess)
    assert sess.state.interests["0,0"] == "migration"


@pytest.mark.parametrize("dice,key", [([1, 2], "lagos_de_oro"), ([2, 2], "ruined_mission"), ([2, 3], "migration"),
                                      ([4, 4], "natural_wonder"), ([4, 5], "predict_eclipse"),
                                      ([5, 5], "princess_kantyi"), ([6, 6], "diego_mendoza")])
def test_interest_table_results(dice, key):
    sess = _interest_day(dice)
    assert sess.state.interests["0,0"] == key


def test_diego_mendoza_gives_conquistador_musket_and_flag():
    sess = start_day([4, 2, 3, 5, 6])
    roll_table(sess, "exploring", [5, 5])
    wait_for(sess, "interests")
    sess.state.conquistadors, sess.state.muskets = 4, 3      # known values just before the Interest resolves
    sess.answer([6, 6])
    assert (sess.state.conquistadors, sess.state.muskets, sess.state.diego) == (5, 4, True)


def test_ruined_mission_gives_five_muskets_capped_and_a_trail():
    def setup(s):
        s.muskets = 1
        s.terrain["1,-1"] = "hills"
    sess = _interest_day([2, 2], setup=setup)
    assert sess.state.muskets == 6
    assert isinstance(sess.request, Choice) and sess.request.kind == "trail"
    sess.answer("trail:1,-1")
    assert sess.state.trails == {"0,0|1,-1"}


def test_natural_wonder_adds_morale_and_score():
    sess = _interest_day([4, 4], setup=lambda s: setattr(s, "morale", 1))
    assert sess.state.morale == 6 and sess.state.natural_wonders == 1


def test_predict_eclipse_and_kantyi_flags():
    assert _interest_day([4, 5]).state.eclipse_charges == 2
    assert _interest_day([5, 5]).state.kantyi is True


def test_archeology_trail_to_a_different_terrain_hex_adds_an_interest():
    sess = start_day([4, 5, 5, 5, 5], expedition=4, setup=lambda s: s.terrain.__setitem__("1,-1", "hills"))
    roll_table(sess, "exploring", [4, 5])
    sess.answer("trail:1,-1")                            # hills != mountains
    assert sess.state.interest_queue == ["1,-1"]
    wait_for(sess, "interests"); sess.answer([4, 4])
    assert sess.state.interests["1,-1"] == "natural_wonder"


def test_archeology_does_nothing_if_terrain_is_the_same():
    sess = start_day([4, 5, 5, 5, 5], expedition=4, setup=lambda s: s.terrain.__setitem__("1,-1", "mountains"))
    roll_table(sess, "exploring", [4, 5])
    sess.answer("trail:1,-1")                            # mountains == mountains
    assert not sess.state.interest_queue


def test_other_expeditions_get_no_archeology_interest():
    sess = start_day([4, 5, 5, 5, 5], expedition=3, setup=lambda s: s.terrain.__setitem__("1,-1", "hills"))
    roll_table(sess, "exploring", [4, 5])
    sess.answer("trail:1,-1")
    assert not sess.state.interest_queue


def test_lagos_de_oro_builds_a_three_hex_lake_counted_as_one_hex():
    sess = _interest_day([1, 2])
    assert isinstance(sess.request, Choice) and sess.request.kind == "lagos"
    assert all(len(o.hexes) == 3 for o in sess.request.options)
    chosen = sess.request.options[0]
    sess.answer(chosen.id)
    st = sess.state
    assert st.lake_groups == [list(chosen.hexes)]
    assert all(st.terrain[h] == "lake" for h in chosen.hexes)
    assert sess.engine.mapped_count() == 1


def test_lagos_de_oro_gives_fever_immunity_inside_the_lake():
    sess = start_day([2, 3, 3, 3, 3], setup=lambda s: (s.lake_groups.append(["0,0", "1,-1", "1,1"]),
                                                       s.terrain.update({"0,0": "lake", "1,-1": "lake", "1,1": "lake"})))
    roll_table(sess, "movement", [1, 2])                  # 3 + 1 (lake) = 4 -> move +1, fever icon
    assert not sess.state.fever and "immune" in text(sess)


def test_fever_icon_costs_morale_even_when_already_feverish():
    """Rulebook: Fever = 'immediately lose 1 Morale', with no exception for a party that is already sick."""
    sess = Session()
    sess.answer([4])
    sess.state.fever = True
    sess.state.morale = 4
    sess.state.terrain["0,0"] = "plains"
    sess.answer([2, 3, 3, 3, 3]); sess.answer([])
    roll_table(sess, "movement", [1, 2])                  # 1+2 (+1 plains) = 4 -> Movement Progress +1, Fever
    assert sess.state.fever and sess.state.morale == 3


def test_lagos_does_not_overwrite_the_ends_of_the_journey():
    sess = _interest_day([1, 2])
    for o in sess.request.options:
        assert "14,6" not in o.hexes and "0,0" not in o.hexes


# ------------------------------------------------------------------ eat / travel / morale
def test_eating_consumes_food_and_starvation_costs_a_conquistador():
    sess = start_day([3, 3, 3, 3, 3], setup=lambda s: (setattr(s, "food", 3), setattr(s, "conquistadors", 4)))
    run(sess, Rig(), until=lambda s: s.state.phase >= 9)
    assert sess.state.food == 2 and sess.state.conquistadors == 5      # +1 for 5 of a kind, no hunting
    sess = start_day([3, 3, 3, 3, 3], setup=lambda s: (setattr(s, "food", 0), setattr(s, "conquistadors", 4)))
    run(sess, Rig(), until=lambda s: s.state.phase >= 9)
    assert sess.state.food == 0 and sess.state.conquistadors == 4 and "starvation" in text(sess)


def test_last_food_can_be_eaten_without_starving():
    sess = start_day([3, 3, 3, 3, 3], setup=lambda s: (setattr(s, "food", 1), setattr(s, "conquistadors", 4)))
    run(sess, Rig(), until=lambda s: s.state.phase >= 9)
    assert sess.state.food == 0 and sess.state.conquistadors == 5      # only the 5-of-a-kind bonus; nobody starves


def test_migration_skips_rations_and_can_refill_food_with_a_musket():
    sess = start_day([3, 3, 3, 3, 3], setup=lambda s: (setattr(s, "food", 1), setattr(s, "migration_hex", "1,1")))
    run(sess, Rig(), until=lambda s: isinstance(s.request, Choice) and s.request.kind == "fill_food")
    sess.answer("yes")
    assert (sess.state.food, sess.state.muskets) == (6, 5)
    far = start_day([3, 3, 3, 3, 3], setup=lambda s: (setattr(s, "food", 3), setattr(s, "migration_hex", "9,1")))
    run(far, Rig(), until=lambda s: far.state.phase >= 9)
    assert far.state.food == 2


def _travel_setup(s):
    s.pos = "1,1"
    s.terrain.update({"1,1": "forest", "2,2": "forest", "2,0": "forest"})
    s.progress = 6


def test_travel_cost_is_five_and_river_current_adds_one():
    sess = start_day([3, 3, 3, 3, 3], setup=_travel_setup)
    wait_for(sess, kind="travel")
    sess.state.log.clear()
    sess.answer("move:2,2")                              # downstream river hex: 6 - 5 + 1
    assert sess.state.pos == "2,2" and sess.state.progress == 2 and sess.state.last_dir == "SE"


def test_trail_cost_is_three():
    sess = start_day([3, 3, 3, 3, 3], setup=lambda s: (_travel_setup(s), s.trails.add("1,1|2,0")))
    wait_for(sess, kind="travel")
    labels = {o.id: o.label for o in sess.request.options}
    assert "cost 3" in labels["move:2,0"] and "cost 5" in labels["move:2,2"]
    sess.answer("move:2,0")                              # upstream-ish sideways move, not downstream
    assert sess.state.progress == 3


def test_not_enough_progress_means_no_travel_prompt():
    sess = start_day([3, 3, 3, 3, 3], setup=lambda s: setattr(s, "progress", 4))
    run(sess, Rig(), until=lambda s: s.state.phase >= 12)
    assert "No move possible" in text(sess)


def test_morale_follows_direction_of_travel_and_staying():
    sess = start_day([3, 3, 3, 3, 3], setup=lambda s: (_travel_setup(s), setattr(s, "morale", 2)))
    wait_for(sess, kind="travel"); sess.answer("move:2,2")        # SE: +3
    run(sess, Rig(), until=lambda s: s.state.phase >= 12)
    assert sess.state.morale == 5
    sess = start_day([3, 3, 3, 3, 3], setup=lambda s: (_travel_setup(s), setattr(s, "morale", 4)))
    wait_for(sess, kind="travel"); sess.answer("stay")
    run(sess, Rig(), until=lambda s: s.state.phase >= 12)
    assert sess.state.morale == 3


def test_northwest_travel_costs_three_morale():
    def setup(s):
        s.pos = "2,2"; s.progress = 6; s.morale = 5
        s.terrain.update({"2,2": "forest", "1,1": "forest"})
    sess = start_day([3, 3, 3, 3, 3], setup=setup)
    wait_for(sess, kind="travel"); sess.answer("move:1,1")
    run(sess, Rig(), until=lambda s: s.state.phase >= 12)
    assert sess.state.morale == 2


def test_zero_morale_at_end_of_phase_10_costs_a_conquistador():
    sess = start_day([3, 3, 3, 3, 3], setup=lambda s: (setattr(s, "morale", 0), setattr(s, "progress", 0), setattr(s, "conquistadors", 4)))
    run(sess, Rig(), until=lambda s: s.state.phase >= 12)
    assert sess.state.conquistadors == 4                 # +1 (5 of a kind) -1 (morale)


# ------------------------------------------------------------------ end of game
def test_day_limit_ends_the_game_as_a_loss():
    sess = Session(Rules(max_turns=2))
    rig = Rig(planning=[[3, 3, 3, 3, 3]] * 2, choices={"travel": "stay"})
    run(sess, rig)
    assert sess.state.over and not sess.state.won and "ran out of days" in sess.state.reason


def test_cartography_trail_at_end_of_day_once_per_hex():
    sess = start_day([6, 6, 6, 6, 6], expedition=1, setup=lambda s: (s.terrain.__setitem__("1,-1", "hills"),
                                                                     setattr(s, "progress", 4)))
    rig = Rig(choices={"travel": "stay"})
    run(sess, rig, until=lambda s: isinstance(s.request, Choice) and s.request.kind == "trail")
    assert {o.id for o in sess.request.options} == {"trail:1,-1", "trail:0,2", "trail:1,1"}
    sess.answer("trail:1,-1")
    assert sess.state.trails == {"0,0|1,-1"} and sess.state.cartography_used == {"0,0"}
    # next day, same hex, still 3+ progress: no second trail prompt
    run(sess, rig, until=lambda s: s.state.turn == 2 and s.state.phase >= 12 or s.state.over)
    assert len(sess.state.trails) == 1


def test_cartography_needs_three_progress():
    sess = start_day([6, 6, 6, 6, 6], expedition=1, setup=lambda s: (s.terrain.__setitem__("1,-1", "hills"),
                                                                     setattr(s, "progress", 2)))
    run(sess, Rig(choices={"travel": "stay"}), until=lambda s: s.state.turn == 2)
    assert not sess.state.trails


def test_rigged_game_reaches_the_delta_and_scores_correctly():
    rig = Rig(planning=[[2, 2, 3, 6, 6]] * 80,
              rolls={"movement": [6, 6], "mapping": [6, 6], "hunting": [6, 6]})
    sess = Session()
    run(sess, rig, max_steps=20000)
    st = sess.state
    assert st.over and st.won, st.reason
    assert st.pos == "14,6" and st.turn < 42
    assert st.score == sess.engine.mapped_count() + st.conquistadors + 2 * st.natural_wonders
    assert sess.finished


def test_losing_when_all_conquistadors_die():
    rig = Rig(planning=[[3, 3, 3, 3, 3]] * 100, choices={"travel": "stay"})
    sess = Session()
    sess.state.food = 0
    run(sess, rig, max_steps=20000)
    assert sess.state.over and not sess.state.won and sess.state.conquistadors == 0
    assert sess.state.score == sess.engine.mapped_count()


# ------------------------------------------------------------------ Lagos De Oro: moves that start from another lake hex
def _lake_party(st):
    st.lake_groups.append(["0,0", "1,-1", "1,1"])
    st.terrain.update({"0,0": "lake", "1,-1": "lake", "1,1": "lake"})


def test_lake_mapping_options_remember_which_lake_hex_they_start_from():
    sess = start_day([2, 3, 3, 3, 3], setup=_lake_party)
    wait_for(sess, kind="mapping_hex")
    req = sess.request
    board = sess.engine.board
    assert {o.hex for o in req.options} == {"2,0", "1,3"}          # both are only adjacent to the 1,1 lake hex
    for o in req.options:
        assert o.hex not in board.neighbors(sess.state.pos).values()   # not adjacent to the party's own hex
        assert o.origin in sess.state.lake_groups[0]
        assert board.are_adjacent(o.origin, o.hex)


def test_lake_travel_options_remember_their_origin():
    sess = start_day([2, 3, 3, 3, 3], setup=_lake_party)
    sess.state.progress = 5
    sess.state.terrain.update({"2,0": "plains", "1,3": "hills"})
    wait_for(sess, kind="travel")
    moves = [o for o in sess.request.options if o.id.startswith("move:")]
    assert moves
    board = sess.engine.board
    for o in moves:
        assert board.are_adjacent(o.origin, o.hex)


# ------------------------------------------------ Lagos De Oro: a Cataract/Trail sits on ONE side, not on the whole lake
def _lake_next_to_party(st, cataract_on=(), trail_on=()):
    """Lake = 1,-1 (NE of the party), 1,1 (SE of the party) and 2,0: the party's hex touches two lake hexes."""
    st.lake_groups.append(["1,-1", "1,1", "2,0"])
    st.terrain.update({"1,-1": "lake", "1,1": "lake", "2,0": "lake"})
    st.cataracts.update(edge("0,0", h) for h in cataract_on)
    st.trails.update(edge("0,0", h) for h in trail_on)
    st.progress = 5


def _travel_ids(setup):
    sess = start_day([2, 3, 3, 3, 3], setup=setup)
    wait_for(sess, kind="travel")
    return sess, {o.id: o for o in sess.request.options}


def test_cataract_on_one_lake_side_leaves_the_other_side_open():
    """Bug (Dec 2026): a Cataract between the river hex and the NE lake hex also blocked the SE lake hex."""
    sess, opts = _travel_ids(lambda st: _lake_next_to_party(st, cataract_on=["1,-1"]))
    assert "move:1,1" in opts and "move:1,-1" not in opts
    assert opts["move:1,1"].origin == "0,0"
    sess.answer("move:1,1")
    assert sess.state.pos == "1,1"


def test_lake_with_a_free_side_is_still_a_single_travel_option():
    sess, opts = _travel_ids(lambda st: _lake_next_to_party(st))
    assert len([i for i in opts if i in ("move:1,-1", "move:1,1")]) == 1


def test_cataract_on_every_side_of_the_lake_blocks_it():
    sess, opts = _travel_ids(lambda st: _lake_next_to_party(st, cataract_on=["1,-1", "1,1"]))
    assert "move:1,-1" not in opts and "move:1,1" not in opts


def test_trail_discount_applies_only_to_the_side_that_has_the_trail():
    sess, opts = _travel_ids(lambda st: _lake_next_to_party(st, trail_on=["1,1"]))
    assert "move:1,1" in opts and "cost 3" in opts["move:1,1"].label
    sess2, opts2 = _travel_ids(lambda st: _lake_next_to_party(st, trail_on=["1,-1"]))
    assert "move:1,-1" in opts2 and "cost 3" in opts2["move:1,-1"].label


def test_trail_can_go_on_the_open_side_of_a_lake():
    sess = start_day([4, 5, 5, 5, 5], setup=lambda st: (_lake_next_to_party(st, cataract_on=["1,-1"]),
                                                        st.trails.add(edge("0,0", "0,2")),
                                                        st.trails.add(edge("0,0", "1,-1"))))
    roll_table(sess, "exploring", [4, 5])                 # 9 -> trail: only the SE lake side is left (NE has a Cataract)
    assert edge("0,0", "1,1") in sess.state.trails
