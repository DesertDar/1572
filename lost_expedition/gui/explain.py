"""Plain-language "What this means" text for the result pop-ups (no Qt in here, so it is easy to test).

The wording follows the rulebook (RuleBook.pdf) and RULES_INTERPRETATIONS.md.  Each function returns a short list of
sentences; the pop-up shows them in one "What this means" box, so a first-time player learns what each roll or event
does without any extra dialog.  Keep every sentence short.
"""
from __future__ import annotations

# --- table phases -------------------------------------------------------------------------------------------------
# (what the phase is for, which extra matching Planning dice add +1 to its roll)
PHASE_LEAD = {
    "Movement": "Movement phase: builds the Movement Progress you spend to enter a new hex (5 per hex, 3 along a trail). "
                "Each extra 2 from Planning adds +1 to the roll.",
    "Mapping": "Mapping phase: reveals the terrain of the adjacent hex you chose. Every mapped hex is worth 1 point. "
               "Each extra 3 from Planning adds +1.",
    "Exploring": "Exploring phase: searches around your hex for dangers, villages, trails and Interests. "
                 "Each extra 4 from Planning adds +1.",
    "Native Contact": "Native Contact phase: your dealings with the local peoples, from a deadly empire to friendly help. "
                      "Each extra 5 from Planning adds +1.",
    "Hunting": "Hunting phase: finding food. You eat 1 Food every day, and starve at 0. "
               "Each extra 6 from Planning adds +1.",
    "Interests": "Interests phase: a special feature in this hex. Each kind is unique; a repeat becomes a Natural Wonder.",
}

TERRAIN_NOTE = {
    "mountains": "Mountains: -1 to Movement rolls here, +1 to Hunting.",
    "hills": "Hills: -1 to Movement rolls here, +1 to Native Contact.",
    "forest": "Forest: +1 to Hunting rolls here.",
    "plains": "Plains: +1 to Movement rolls here.",
    "jungle": "Jungle: -1 to Movement and -1 to Exploring rolls here.",
    "swamp": "Swamp: -1 to Movement rolls here, and a Fever cannot be broken here.",
    "lake": "Lake: +1 to Movement rolls here; villages found here are discarded.",
}

# interest key -> what it does for you, in one or two short sentences
INTEREST_NOTE = {
    "lagos_de_oro": "A 3-hex lake appears between you and the River Delta; you will be asked where. The three hexes count "
                    "as one hex, and you are immune to Fever there.",
    "ruined_mission": "Muskets let you reroll dice, so 5 of them is a big boost (the tracker stops at 6). You will be "
                      "asked where to add a free trail next to this hex.",
    "migration": "While you are in this hex or next to it, you do not eat a ration. You may also pay 1 Musket to refill "
                 "Food to 6.",
    "natural_wonder": "+5 Morale now, and +2 points at the end if you win. Duplicate Interests also turn into Natural "
                      "Wonders.",
    "predict_eclipse": "For your next two Native Contact rolls you pick the result you want instead of rolling.",
    "princess_kantyi": "From now on, whenever you roll Native Contact, you may reroll any die showing a 1 or 2. You "
                       "choose which ones.",
    "diego_mendoza": "A free Conquistador and Musket. Once per turn you may add +1 to a roll total in phases 2-7 (the game "
                     "offers it when it would help).",
}

MORALE_BY_DIRECTION = {"N": -1, "NE": 1, "SE": 3, "S": 1, "SW": -1, "NW": -3, "STAY": -1}


def effect_note(e: dict, *, doctor: bool = False) -> str:
    """One sentence for one table effect (the interest_result and terrain effects have their own functions)."""
    t = e["effect"]
    amount = e.get("amount", 0)
    if t == "skull":
        return ("A death icon costs you 1 Food instead of a Conquistador (Doctor)." if doctor else
                "A skull means an accident, death or desertion: you lose 1 Conquistador. Lose all six and the "
                "expedition is over.")
    if t == "fever":
        return ("A Fever costs 1 Morale right away. While it lasts, your WILD dice (1s) in Planning do not help your "
                "other rolls. Roll three or more WILDs in one Planning roll to break it (two for the Doctor); you "
                "cannot break it in a swamp.")
    if t == "move":
        if amount > 0:
            if amount == 1:
                return ("Movement Progress is what you spend to enter a new hex (5, or 3 along a trail). It stops "
                        "at 6, so a gain can be wasted.")
            return "Big progress: more Movement Progress to spend on entering a new hex (it stops at 6)."
        return "Lost Movement Progress (it cannot go below 0) means a harder time reaching the 5 you need to enter a new hex."
    if t == "thumbs_down":
        return "Morale drops by 1. If Morale is 0 at the end of the day, you lose a Conquistador."
    if t == "thumbs_up":
        return "Morale rises by 1 (it stops at 6). Keep it above 0 so no Conquistador deserts."
    if t == "food":
        return f"Food +{amount}: Food stops at 6, and you eat 1 every day."
    if t == "cache":
        return "A supply cache: +1 Food, +1 Musket and +1 Morale (each stops at 6)."
    if t == "village":
        return ("A village: draw a thick dot in your hex. Each village found costs 1 Movement Progress. (Religious "
                "expeditions turn all villages peaceful, except the empire.)")
    if t == "peaceful_village":
        return ("A peaceful village (circled dot): +1 to your Exploring and Hunting rolls whenever you are in this hex, "
                "and it costs no Movement Progress. Several in one hex stack.")
    if t == "trail":
        return ("A trail makes travel between two hexes cost only 3 Movement Progress instead of 5. You choose the side, "
                "and it may lead to an unmapped hex, which becomes jungle. Trails cannot cross a Cataract.")
    if t == "empire":
        return ("An Advanced Empire is dangerous: whenever you are within 2 hexes of its city, Native Contact is rolled "
                "with only 1 die, so results come out much lower. Its reach is the dashed border.")
    if t == "interest":
        return "An Interest is a special feature in the hex. It is investigated in the Interests phase (phase 7)."
    return ""


def table_explanation(title: str, effects: list[dict], *, mapped_terrain: str | None = None, doctor: bool = False,
                      immune: bool = False, cataract: bool = False, one_die: bool = False,
                      interest_key: str = "", trail_jungle: bool = False) -> list[str]:
    """Lines for a table-roll pop-up: what the phase is, what the result means, and any side effects."""
    out: list[str] = []
    lead = PHASE_LEAD.get(title)
    if lead:
        out.append(lead)
    for e in effects:
        t = e["effect"]
        if t == "terrain":
            if mapped_terrain in TERRAIN_NOTE:
                out.append(TERRAIN_NOTE[mapped_terrain])
        elif t == "interest_result":
            key = interest_key or e.get("key", "")
            if key in INTEREST_NOTE:
                out.append(INTEREST_NOTE[key])
        elif t == "fever" and immune:
            out.append("You are immune to Fever (Botany expedition, or at Lagos De Oro), so the Fever icon does nothing to you.")
        else:
            note = effect_note(e, doctor=doctor)
            if note:
                out.append(note)
            if t == "trail" and trail_jungle:
                out.append("The trail led to a hex you had not mapped, so that hex is now mapped as jungle (1 point). "
                           + TERRAIN_NOTE["jungle"])
    if cataract:
        out.append("A Cataract (waterfall) now blocks the river between your hex and the next one downstream: you "
                   "cannot move or use a trail across it.")
    if one_die:
        out.append("You were within 2 hexes of an Advanced Empire, so only 1 die was rolled.")
    seen, lines = set(), []
    for x in out:                                   # no duplicates (two effects can share a note)
        if x not in seen:
            seen.add(x)
            lines.append(x)
    return lines[:5]


# --- everything that is not a table roll ----------------------------------------------------------------------------
def travel_explanation(terrain: str = "") -> list[str]:
    out = ["Entering a new hex costs Movement Progress: 5, or 3 along a trail. Moving into a downstream river hex from "
           "an upstream one gives +1."]
    if terrain in TERRAIN_NOTE:
        out.append(TERRAIN_NOTE[terrain])
    out.append("The direction you travel sets Morale at the end of the day: southeast is best (+3), northwest worst (-3).")
    return out


def camp_explanation(blocked: bool = False) -> list[str]:
    if blocked:
        return ["You cannot move yet: a move needs 5 Movement Progress (3 along a trail). Staying put costs 1 Morale."]
    return ["You stayed in the same hex, which costs 1 Morale. A new hex needs 5 Movement Progress (3 along a trail)."]


def morale_explanation(direction: str = "") -> list[str]:
    d = direction.upper()
    out = []
    if d in MORALE_BY_DIRECTION:
        out.append(f"Heading {d} changes Morale by {MORALE_BY_DIRECTION[d]:+d}.")
    out.append("Morale by direction: SE +3, NE and S +1, N and SW -1, NW -3, and staying put -1.")
    out.append("If Morale is 0 at the end of the day, you lose a Conquistador.")
    return out


def rations_explanation(kind: str) -> list[str]:
    if kind == "starve":
        return ["Every day the party eats 1 Food. With none left, a Conquistador starves instead. Hunt, or look for a "
                "Migration or a village that can help."]
    if kind == "migration":
        return ["The Migration Interest feeds you while you are in or next to its hex: no ration is eaten."]
    return ["Every day the party eats 1 Food. At 0 Food, a Conquistador starves instead."]


def recruit_explanation() -> list[str]:
    return ["Four or five matching dice in Planning (WILDs do not count) win you a new Conquistador. You can have at most 6."]


def fever_explanation(kind: str) -> list[str]:
    if kind == "breaks":
        return ["Three or more WILDs in one Planning roll (two for the Doctor) cured the Fever. Those WILDs are used "
                "up today; from the next day WILDs count normally again."]
    if kind == "still":
        return ["While feverish, your WILD dice (1s) do not help your other rolls. Roll three or more in one Planning "
                "roll to break it (two for the Doctor)."]
    return ["You are feverish, so your WILD dice are wasted. Three or more WILDs in one Planning roll break the Fever "
            "(two for the Doctor). It cannot be broken in a swamp."]


def lost_explanation(why: str) -> list[str]:
    if why.startswith("starvation"):
        return ["You had no Food to eat. Keep Food above 0 by hunting; every day costs 1."]
    if why.startswith("morale"):
        return ["Morale was 0 at the end of the day, so someone deserted. Heading southeast raises Morale; staying put "
                "or going northwest lowers it."]
    return ["Accidents, death and desertion each cost 1 Conquistador. If all six are lost, the expedition ends."]
