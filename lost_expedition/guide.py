"""The first-time-player guide for 1572: plain-English rules, a live "Heads-up" about likely mistakes, and a dice preview.

Pure Python (no Qt).  Every table is generated from data/tables.json (via tables.py), so it cannot drift from what the engine does.
The prose is a summary of RuleBook.pdf (v r0120) and RULES_INTERPRETATIONS.md.  Text marked "Suggestion" is play advice, not a rule.
"""
from __future__ import annotations

from collections import Counter

from .engine import describe_row
from .state import MAX_TRACK
from .tables import Tables

TH = "bgcolor='#e2d8c0'"
_T: Tables | None = None


def _tables() -> Tables:
    global _T
    if _T is None:
        _T = Tables()
    return _T


def _table(header: list[str], rows: list[list[str]]) -> str:
    out = ["<table border='1' cellspacing='0' cellpadding='4' width='100%' style='border-color:#b9b19b'>"]
    out.append("<tr>" + "".join(f"<th {TH} align='left'>{h}</th>" for h in header) + "</tr>")
    for r in rows:
        out.append("<tr>" + "".join(f"<td valign='top'>{c}</td>" for c in r) + "</tr>")
    out.append("</table>")
    return "".join(out)


def _box(kind: str, text: str) -> str:
    colour = {"tip": "#e4efd9", "warn": "#f6dcd6", "note": "#efe8cf"}[kind]
    return f"<table width='100%' cellpadding='7' style='margin:6px 0'><tr><td bgcolor='{colour}'>{text}</td></tr></table>"


TABLE_FOR_DIE = {2: "movement", 3: "mapping", 4: "exploring", 5: "native", 6: "hunting"}
TABLE_NAME = {"movement": "Movement", "mapping": "Mapping", "exploring": "Exploring", "native": "Native Contact", "hunting": "Hunting"}
TABLE_PURPOSE = {
    "movement": "builds the Movement Progress you spend to enter a new hex",
    "mapping": "reveals the terrain of an adjacent hex (each mapped hex is a point)",
    "exploring": "looks around your hex: dangers, villages, trails, Interests",
    "native": "your dealings with local peoples, from a deadly empire to friendly help",
    "hunting": "finds food",
}


# ------------------------------------------------------------------------------------------------ sections
def _goal() -> str:
    t = _tables()
    return f"""
<h2>The goal, in one minute</h2>
<p>Your commander and company were killed in an ambush in the mountains. Six conquistadors survive. You must get down the mountain and across the
jungle to the coast, where you can signal a ship for help. You start in the <b>northwest</b> and the <b>River Delta</b> is in the
<b>southeast</b>.</p>
{_box('tip', "<b>To win:</b> move your party into the <b>River Delta</b> hex.<br>"
             "<b>You lose if:</b> all six <b>Conquistadors</b> are lost (accidents, starvation, desertion), or you have not reached the Delta by "
             "<b>day 42</b>.")}
<p><b>Score:</b> 1 point for each hex you mapped. If you win you also get 1 point per surviving Conquistador and 2 points per Natural Wonder.</p>
<p><b>The two jobs every day:</b></p>
<ol>
<li><b>Keep the party alive.</b> You eat 1 Food a day, Morale can collapse, and rolls can kill people.</li>
<li><b>Keep moving south-east.</b> You can only enter one hex a day, and it costs <b>5 Movement Progress</b> (3 along a trail).
    The Delta is a long way off, so wasted days add up.</li>
</ol>
<p>The map starts blank: you <b>map</b> an adjacent hex before you can walk into it. Everything else (Muskets, villages, Interests) is help or hazard along the way.</p>
"""


def _day() -> str:
    rows = [
        ["1", "Planning", "Roll 5 dice, reroll once if you like. The numbers decide <b>which of phases 2-6 you roll today</b> and how strong each roll is."],
        ["2", "Movement", "Roll the Movement table to gain <b>Movement Progress</b> (if you rolled any 2s)."],
        ["3", "Mapping", "Pick an adjacent unmapped hex and roll for its terrain (if you rolled any 3s)."],
        ["4", "Exploring", "Look around: villages, trails, dangers, Interests (if you rolled any 4s)."],
        ["5", "Native Contact", "Meet the locals: help or trouble (if you rolled any 5s)."],
        ["6", "Hunting", "Find food (if you rolled any 6s)."],
        ["7", "Interests", "Resolve any Interest found today."],
        ["8", "Eat Rations", "Lose 1 Food. If you have none, lose a Conquistador."],
        ["9", "Map Travel", "Optionally spend Movement Progress to enter an adjacent <b>mapped</b> hex."],
        ["10", "Morale", "Morale changes by the direction you travelled (staying put costs 1)."],
        ["11", "Track Day", "Mark off the day. After day 42 you lose."],
        ["12", "Journal", "Optional: write a line about the day."],
    ]
    return ("<h2>A day, step by step</h2><p>Every day has twelve phases, but phases 2-6 only happen if you rolled that number in Planning. "
            "The app runs them in order and the header always shows where you are.</p>" + _table(["#", "Phase", "What happens"], rows))


def _planning() -> str:
    t = _tables()
    rows = [[f"<b>{d}</b>", TABLE_NAME[k], TABLE_PURPOSE[k]] for d, k in TABLE_FOR_DIE.items()]
    return f"""
<h2>Phase 1: Planning (the dice)</h2>
<p>Roll <b>five dice</b>. You may <b>reroll any or all of them once</b>. Then your dice decide what happens today:</p>
{_table(["Die", "You roll the...", "...which"], rows)}
<ul>
<li><b>You must roll every table you have a die for</b>, even if you do not need it (a 6 means you hunt even when you are full).
    You skip a table only when you rolled none of that number.</li>
<li><b>Extra dice add +1.</b> Each additional die of the same number (beyond the first) adds +1 to that table's total.
    Three 4s means Exploring at +2.</li>
<li>A <b>1 is a WILD</b>: you choose what number it counts as (2-6) after the reroll. WILDs can add that +1 to a table, but they never count
    toward a four- or five-of-a-kind.</li>
<li><b>Four or five of a kind</b> (not counting WILDs): gain a <b>Conquistador</b>.</li>
<li>Terrain also adjusts several tables (see the Terrain section).</li>
</ul>
{_box('warn', "<b>Fever:</b> while you have a Fever, WILDs are useless unless you roll <b>three WILDs</b> (two for the Doctor) in one Planning "
              "roll. They then break the Fever and cannot be used any other way that day. A Fever <b>cannot be broken in a Swamp</b>.")}
{_box('tip', "<b>Suggestion:</b> decide before you reroll which tables you most need. Hungry? Keep 6s. Low on Movement Progress? Keep 2s. "
             "A WILD is flexible, so it is usually worth keeping. The app shows a live <b>preview</b> of which tables your current dice give.")}
<p><b>Real dice?</b> Tick the option to type your own dice in the Roll panel.</p>
"""


def _trackers() -> str:
    rows = [
        ["<b>Conquistadors</b>", "6", "Your party. <b>At 0 you lose.</b> Lost to death icons, starvation (no Food at Eat) and Morale collapse."],
        ["<b>Muskets</b>", "6", "Spend 1 to <b>reroll both dice</b> of Movement, Exploring, Native Contact or Hunting. Not for Mapping or Interests."],
        ["<b>Food</b>", "6", "You eat 1 a day (Phase 8). Gained by hunting, caches and Migration. At 0 at Eat you lose a Conquistador."],
        ["<b>Morale</b>", "6", "Changes with fevers, villages and your direction of travel. <b>If it falls below 1 after Phase 10 you lose a Conquistador.</b>"],
        ["<b>Movement Progress</b>", "6", "Your walking budget. Costs <b>5</b> to enter a hex (<b>3</b> along a trail). It never goes below 0."],
    ]
    return f"""
<h2>Your five numbers</h2>
{_table(["Tracker", "Starts", "What it does"], rows)}
<p>Every tracker is capped at <b>{MAX_TRACK}</b>: anything above that is lost. The small -/+ buttons next to each tracker are for correcting a slip (they are logged).</p>
"""


def _table_html(key: str) -> str:
    tab = _tables()[key]
    rows = []
    for r in tab.rows:
        txt = describe_row(r)
        low = any(w in txt for w in ("Accident", "Fever", "Empire", "Morale -1", "Progress -1"))
        colour = "#b3261e" if low else "#1f1b16"
        rows.append([f"<b>{r.label}</b>", f"<span style='color:{colour}'>{txt}</span>"])
    musket = "You <b>may</b> spend a Musket to reroll both dice." if tab.musket_allowed else "No Musket reroll."
    return f"<h3>{tab.title} (2 dice)</h3><p>{musket}</p>" + _table(["Roll", "Result"], rows)


def _tables_section() -> str:
    t = _tables()
    parts = ["<h2>The five tables</h2>",
             "<p>Each table is rolled with <b>two dice</b>. Add your modifiers (extra Planning dice, terrain, peaceful villages, Diego, "
             "Expedition bonuses) to the total, then read the row. Red rows are the bad ones.</p>"]
    for k in ("movement", "mapping", "exploring", "native", "hunting"):
        parts.append(_table_html(k))
    parts.append("<p>Native Contact uses <b>one die</b> instead of two when you are within 2 hexes of an Advanced Empire.</p>")
    return "".join(parts)


def _terrain() -> str:
    t = _tables()
    names = {"movement": "Movement", "mapping": "Mapping", "exploring": "Exploring", "native": "Native Contact", "hunting": "Hunting"}
    rows = []
    for terr, mods in t.terrain_mods.items():
        txt = ", ".join(f"{names[k]} {v:+d}" for k, v in mods.items())
        extra = {"swamp": "A Fever cannot be broken here.", "lake": "Villages found here are discarded."}.get(terr, "")
        rows.append([f"<b>{terr.title()}</b>", txt, extra])
    return f"""
<h2>Terrain</h2>
<p>The terrain of the hex you are standing in adjusts your rolls. It does <i>not</i> change how many Movement Progress you need to enter it.</p>
{_table(["Terrain", "Modifiers to your rolls here", "Also"], rows)}
{_box('tip', "<b>Suggestion:</b> Plains help Movement; Forest and Mountains help Hunting; Hills help Native Contact. "
             "Swamp, Jungle and Mountains slow you down.")}
"""


def _travel() -> str:
    t = _tables()
    mrows = [[f"<b>{k}</b>", f"{v:+d}"] for k, v in t.morale_by_direction.items()]
    mrows[-1][0] = "<b>Did not move</b>"
    return f"""
<h2>Phases 8-12: eating, travelling, Morale</h2>
<ul>
<li><b>Eat (8):</b> lose 1 Food. With no Food you lose a Conquistador. (Within one hex of a Migration you skip this.)</li>
<li><b>Map Travel (9):</b> you may move <b>one hex</b> per day, into an adjacent <b>mapped</b> hex, paying <b>5 Movement Progress</b> (<b>3</b> if a trail joins
    the two hexes). You cannot go below 0. Cataracts block movement and trails. Entering a downstream river hex from an upstream river hex gives <b>+1</b> Movement Progress.
    Entering the <b>River Delta</b> wins at once.</li>
<li><b>Morale (10):</b> changes by the direction you moved (below). If you did not move, it drops by 1.</li>
<li><b>Track Day (11):</b> the day is marked. After day 42 you have lost.</li>
</ul>
<h3>Morale by direction of travel</h3>
{_table(["Direction", "Morale"], mrows)}
{_box('warn', "<b>Heading north-west costs 3 Morale; south-east gains 3.</b> You want to go south-east anyway, which is why the Delta is where it is. "
              "If Morale is 1 and you stay put, it drops to 0 and you lose a Conquistador.")}
"""


def _interests() -> str:
    t = _tables()
    rows = [[f"<b>{v['name']}</b>", v["text"]] for v in t.interests.values()]
    return f"""
<h2>Interests</h2>
<p>An Interest is found when you roll one on the Exploring table, or the first time you step into the printed Interest hex. Each Interest is unique:
rolling a second copy turns it into a <b>Natural Wonder</b>. A hex can hold only one Interest.</p>
{_table(["Interest", "Effect"], rows)}
{_table(["Roll (2 dice)", "Interest"], [[f"<b>{r.label}</b>", describe_row(r)] for r in t["interests"].rows])}
"""


def _expedition() -> str:
    t = _tables()
    rows = [[f"<b>{k}</b>", f"<b>{v['name']}</b>", v["text"]] for k, v in t.expedition_types.items()]
    return f"""
<h2>Your Expedition type</h2>
<p>At the start of the game you roll one die to see what kind of expedition you belong to. It gives you a permanent bonus.</p>
{_table(["Die", "Type", "Bonus"], rows)}
"""


def _villages() -> str:
    return """
<h2>Villages, trails, Cataracts and Empires</h2>
<ul>
<li><b>Village:</b> each one you discover costs <b>1 Movement Progress</b>. (Villages found on a Lake are discarded.)</li>
<li><b>Peaceful Village:</b> gives <b>+1 to Exploring and Hunting</b> rolls in that hex, per village. The Religious Expedition makes every village peaceful (except the Empire).</li>
<li><b>Trail:</b> joins your hex to an adjacent hex. Walking along it costs only <b>3</b> Movement Progress. You choose the side. If the hex at the other end is still unmapped, it becomes a <b>jungle</b> hex (mapped, 1 point). Trails cannot cross a Cataract.</li>
<li><b>Cataract:</b> if a <b>1</b> shows on a Mapping roll while you stand in a river hex, a Cataract blocks the river downstream of you.</li>
<li><b>Advanced Empire:</b> a city appears in your hex. For 2 hexes around it, Native Contact uses only <b>one</b> die.</li>
<li><b>Cache:</b> +1 Food, +1 Muskets and +1 Morale.</li>
</ul>
"""


def _mistakes() -> str:
    return """
<h2>How not to make a stupid mistake</h2>
<p><i>Suggestions based on the rules. The yellow "Heads-up" box in the app warns you about most of these as they come up.</i></p>
<ol>
<li><b>You can only move one hex a day, and it costs 5 Movement Progress</b> (3 on a trail). Rolling 2s in Planning is how you earn it. If you
    ignore Movement for a few days you will be stuck with nothing to spend.</li>
<li><b>Map toward the south-east first.</b> You cannot walk into a hex you have not mapped. Choose an adjacent hex in the direction you want
    to go, then step into it.</li>
<li><b>Food is a daily bill.</b> You eat 1 a day. At 0 you lose a Conquistador, and a Conquistador is your life total. Keep at least 2 Food
    in hand, and roll Hunting (6s) when you run low.</li>
<li><b>Direction matters for Morale.</b> South-east is +3, south and north-east +1, north and south-west -1, north-west -3.
    Staying put costs 1 every day. Do not wander north-west.</li>
<li><b>Muskets are your reroll insurance.</b> Save them for the roll that really matters (a bad Movement, an Empire, a death icon). They do not work on Mapping or Interests.</li>
<li><b>Fever needs three WILDs to break</b> and cannot break in a Swamp. Until it does, your WILDs are wasted. Avoid ending the day in a Swamp while feverish.</li>
<li><b>Four of a kind gives a free Conquistador</b>, but 1s do not count toward it. Do not reroll a set of four.</li>
<li><b>Villages cost Movement Progress.</b> A village discovered when you have little Movement Progress can leave you stranded.</li>
<li><b>Look at your tables before you reroll.</b> Every die you keep decides which tables you will roll. The app shows a live preview.</li>
<li><b>Use Undo</b> (Ctrl+Z) while you are learning. It steps back one decision; Ctrl+Shift+Z goes back to the start of the day.</li>
</ol>
"""


def _first_game() -> str:
    return """
<h2>A sensible plan for your first game</h2>
<p><i>Suggestions, not rules.</i></p>
<ol>
<li><b>Days 1-3:</b> Learn the rhythm. Keep some 2s (Movement), a 3 (Mapping) and a 6 (Hunting) so you can map, build Movement Progress and eat.</li>
<li><b>Early game:</b> Map south-east and step into the hex you mapped as soon as you have 5 Movement Progress. Trails (3 each) make later hexes cheaper, so a Trail result is worth taking.</li>
<li><b>Mid game:</b> Watch Food and Morale together. If Morale is low, move south-east rather than resting. If Food is low, aim for 6s and Forest/Mountains.</li>
<li><b>Late game:</b> Check the "Goal" line in the Heads-up box: hexes to the Delta against days left. Each hex needs a day, so if the days left are fewer than the hexes to go, you cannot make it.</li>
</ol>
<p>Many first games end early. That is normal: the jungle is deadly. The goal of game one is to see how each phase plays.</p>
"""


def _glossary() -> str:
    rows = [["WILD", "A 1 on a Planning die: you choose what number it counts as."],
            ["Extra die", "A second die of the same number in Planning: +1 to that table."],
            ["Movement Progress", "Your walking budget; 5 to enter a hex, 3 along a trail."],
            ["Mapped", "A hex whose terrain you have drawn. You can only walk into mapped hexes."],
            ["Interest", "A special feature found in a hex (Lagos De Oro, Migration, ...)."],
            ["Trail", "A link between two adjacent hexes that costs 3 to cross."],
            ["Cataract", "A waterfall that blocks movement and trails along the river."],
            ["Musket reroll", "Spend 1 Musket to reroll both dice of a table (not Mapping or Interests)."],
            ["River Delta", "The hex in the south-east you must reach to win."]]
    return "<h2>Glossary</h2>" + _table(["Term", "Meaning"], rows)


SECTIONS: list[tuple[str, str, callable]] = [
    ("goal", "Start here: the goal", _goal),
    ("mistakes", "How not to make a stupid mistake", _mistakes),
    ("firstgame", "A plan for your first game", _first_game),
    ("day", "A day, step by step", _day),
    ("planning", "Phase 1: Planning (dice)", _planning),
    ("tables", "Phases 2-6: the five tables", _tables_section),
    ("terrain", "Terrain modifiers", _terrain),
    ("trackers", "Your five numbers", _trackers),
    ("travel", "Phases 8-12: eat, travel, Morale", _travel),
    ("interests", "Interests", _interests),
    ("villages", "Villages, trails, Cataracts", _villages),
    ("expedition", "Your Expedition type", _expedition),
    ("glossary", "Glossary", _glossary),
]

# which section "What should I do now?" opens for each phase (0 = setup)
PHASE_SECTION = {0: "expedition", 1: "planning", 2: "tables", 3: "tables", 4: "tables", 5: "tables", 6: "tables", 7: "interests",
                 8: "travel", 9: "travel", 10: "travel", 11: "travel", 12: "day"}


def section_html(sec_id: str) -> str:
    for sid, _title, fn in SECTIONS:
        if sid == sec_id:
            return fn()
    raise KeyError(sec_id)


# ------------------------------------------------------------------------------------------------ live help
def planning_preview(natural: list[int], wilds: int = 0, assigned: list[int] | None = None, terrain: str | None = None,
                     expedition: int | None = None, peaceful: int = 0) -> list[tuple[str, str]]:
    """What a set of Planning dice means: [(level, text)] with level 'good' | 'bad' | 'info'.

    `natural` are the non-1 dice; `wilds` the number of 1s; `assigned` what the WILDs were turned into (None = not yet chosen)."""
    t = _tables()
    counts = Counter(natural)
    if assigned:
        counts.update(assigned)
    out: list[tuple[str, str]] = []
    for die in (2, 3, 4, 5, 6):
        n = counts.get(die, 0)
        if not n:
            continue
        key = TABLE_FOR_DIE[die]
        bonus = n - 1
        terr = t.terrain_mod(terrain, key) if terrain else 0
        bits = [f"+{bonus} (extra {die}s)"] if bonus else []
        if terr:
            bits.append(f"{terr:+d} ({terrain})")
        if key == "hunting" and expedition == 2:
            bits.append("+1 (Botany)")
        if key in ("exploring", "hunting") and peaceful:
            bits.append(f"+{peaceful} (peaceful village{'s' if peaceful != 1 else ''})")
        mod = (" " + " ".join(bits)) if bits else ""
        out.append(("good" if bonus else "info", f"{TABLE_NAME[key]}: roll 2d6{mod}"))
    if not out and not wilds:
        out.append(("info", "No tables today"))
    if natural and max(Counter(natural).values()) >= 4:
        out.append(("good", "Four or more of a kind: gain a Conquistador"))
    if wilds:
        out.append(("info", f"{wilds} WILD{'s' if wilds != 1 else ''}: you will choose what each becomes"))
    skipped = [TABLE_NAME[TABLE_FOR_DIE[d]] for d in (2, 3, 4, 5, 6) if not counts.get(d)]
    if skipped and len(skipped) < 5:
        out.append(("info", "Not rolled today: " + ", ".join(skipped)))
    return out


def advice(state, rules=None, board=None, phase_hint: int | None = None) -> list[tuple[str, str]]:
    """The Heads-up box: [(level, text)], level 'warn' | 'note' | 'goal'.  Always starts with the 'goal' line."""
    s = state
    max_turns = getattr(rules, "max_turns", 42)
    days_left = max(0, max_turns - s.turn + 1)
    goal = "Goal: River Delta"
    dist = None
    if board is not None:
        dist = board.distance(s.pos, board.delta)
        goal += f" is {dist} hex{'es' if dist != 1 else ''} away"
    goal += f"  ·  {s.conquistadors} Conquistador{'s' if s.conquistadors != 1 else ''}  ·  day {s.turn} of {max_turns}"
    out: list[tuple[str, str]] = [("goal", goal)]
    if s.over:
        return out
    ph = phase_hint if phase_hint is not None else s.phase
    if s.conquistadors <= 1:
        out.append(("warn", "Only 1 Conquistador left: the next death, hunger or Morale collapse ends the game."))
    if ph <= 8 and s.food == 0:
        out.append(("warn", "No Food: you lose a Conquistador when you Eat tonight. Hunt (6s) or find Food."))
    elif ph <= 8 and s.food == 1:
        out.append(("note", "1 Food left: tonight's meal uses it. Hunt (6s) soon."))
    if ph <= 10:
        if s.morale <= 1:
            out.append(("warn", f"Morale is {s.morale}: staying put (-1) or heading north-west would drop it below 1 and cost a Conquistador. Go south-east."))
        elif s.morale <= 3:
            out.append(("note", f"Morale is low ({s.morale}). South-east gives +3; north-west costs 3."))
    if s.fever:
        out.append(("warn", "You have a Fever: you need 3 WILDs (1s) in one Planning roll to break it (2 if you are the Doctor), and not in a Swamp."))
    if ph <= 9:
        if s.progress < 3:
            out.append(("note", f"Movement Progress is {s.progress}: you cannot enter a hex (5, or 3 on a trail). Roll 2s in Planning."))
        elif s.progress < 5:
            out.append(("note", f"Movement Progress is {s.progress}: enough only for a trail hex (3). A normal hex needs 5."))
    if s.muskets == 0 and ph <= 6:
        out.append(("note", "No Muskets: you cannot reroll Movement, Exploring, Native Contact or Hunting."))
    if dist is not None and dist > 0 and ph <= 11 and days_left < dist:
        out.append(("warn", f"{days_left} days left but the Delta is {dist} hexes away and you move one hex a day: you can no longer reach it. "
                            "Map as many hexes as you can for points."))
    elif dist is not None and dist > 0 and days_left <= dist + 4:
        out.append(("note", f"Time is short: {dist} hexes to go in {days_left} days, and each hex takes a day."))
    if ph == 1:
        out.append(("note", "Planning: your dice decide which tables you roll today. Keep the numbers you need; 1s are WILD."))
    return out
