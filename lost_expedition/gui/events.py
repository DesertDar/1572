"""Turns the engine's log lines into short "what just happened" events for the result pop-up.

No Qt in here: it only reads LogEntry objects (kind, text) and the rule tables, so it is easy to test.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import explain as ex

LABEL_TO_KEY = {"Conquistadors": "conquistadors", "Muskets": "muskets", "Food": "food", "Morale": "morale",
                "Movement Progress": "progress"}
_ROLL = re.compile(r"^(?P<title>.+?): (?P<parts>.*) = (?P<total>-?\d+)  ->  \[(?P<label>[^\]]+)\] (?P<desc>.*)$")
_CHANGE = re.compile(r"^(?P<lbl>[A-Za-z ]+?) (?P<a>\d+) -> (?P<b>\d+)(?: \((?P<why>.*)\))?$")
_CAPPED = re.compile(r"^(?P<lbl>[A-Za-z ]+?) stays at (?P<n>\d+)(?: \((?P<why>.*?)\))? \(already (?:at max|0)\)$")
_MOVE = re.compile(r"^The party moves (?P<dir>\w+) from (?P<a>\S+) to (?P<b>\S+) \((?P<terr>.*)\)\.$")
_MAPPED = re.compile(r"^Hex (?P<h>\S+) is mapped as (?P<t>\w+)\.$")
_INTEREST = re.compile(r"^Interest in (?P<h>\S+): (?P<name>.+?)\. (?P<text>.*)$")
_ECLIPSE = re.compile(r"^Eclipse: you choose \[(?P<label>[^\]]+)\] (?P<desc>.*)$")
_KIND = re.compile(r"^(?P<n>\d+)-of-a-kind! You gain a Conquistador\.$")
_REMAIN = re.compile(r"^A Conquistador is lost: (?P<why>.*)\. (?P<n>\d+) remain\.$")

TERRAIN_ICONS = {"mountains", "hills", "forest", "plains", "jungle", "swamp", "lake"}
CARRY_PREFIXES = ("Princess Kantyi:", "Within 2 hexes of an Advanced Empire")
IGNORED_PREFIXES = ("Tables this turn", "WILDs assigned to", "Mapping skipped", "Those WILDs are used up")
FEVER_PREFIXES = ("You cannot break a Fever", "Fever:", "You are still feverish")
NUMBER_WORDS = {4: "Four", 5: "Five", 6: "Six"}

# higher = more important when choosing the headline / icon of a table result
PRIORITY = {"skull": 100, "interest_result": 90, "empire": 80, "fever": 70, "cache": 60, "village": 55,
            "peaceful_village": 54, "trail": 50, "terrain": 45, "interest": 44, "move": 26, "food": 25, "thumbs_down": 22, "thumbs_up": 21}


@dataclass
class Event:
    icon: str                                   # asset name, e.g. "event_skull", "mountains", "interest_migration"
    title: str                                  # what was rolled / what happened: "Hunting"
    headline: str                               # the one-line result
    details: list[str] = field(default_factory=list)
    changes: list[tuple[str, int, str]] = field(default_factory=list)   # (tracker key, delta, reason); delta 0 = wasted
    dice: list[int] = field(default_factory=list)
    explain: list[str] = field(default_factory=list)   # plain-language "What this means" sentences for first-time players
    roll_note: str = ""                         # "dice 4+5, terrain (forest) +1 = 10"
    tone: str = "neutral"                       # good / bad / neutral
    minor: bool = False                         # routine things (a ration eaten, a move) - hidden in "die rolls only" mode


@dataclass
class _Group:
    kind: str                                   # table / travel / camp / morale / rations / recruit / fever
    title: str = ""
    lines: list[tuple[str, str]] = field(default_factory=list)
    row: object = None                          # tables.Row for table groups
    dice: list[int] = field(default_factory=list)
    roll_note: str = ""
    headline: str = ""
    icon: str = ""
    tone: str = "neutral"
    minor: bool = False
    superseded: bool = False                    # a Musket reroll replaced this roll


def parse_change(text: str):
    """'Food 4 -> 5 (hunting)' -> ('food', 1, 'hunting'); a wasted gain -> delta 0; None if not a tracker line."""
    m = _CHANGE.match(text)
    c = None if m else _CAPPED.match(text)
    if not (m or c):
        return None
    mm = m or c
    key = LABEL_TO_KEY.get(mm.group("lbl"))
    if key is None:
        return None
    delta = int(m.group("b")) - int(m.group("a")) if m else 0
    why = (mm.group("why") or "").strip()
    if not m:
        full = "already at max" if "at max" in text else "already at 0"
        why = f"{why}, {full}" if why else full
    return key, delta, why


def build_events(entries, tables) -> list[Event]:
    """Group a slice of the log into events, oldest first."""
    by_title = {t.title: t for t in tables.tables.values()}
    out: list[Event] = []
    cur: _Group | None = None
    carry: list[tuple[str, str]] = []

    def flush():
        nonlocal cur, carry
        g, cur = cur, None
        if g is None:
            return
        if g.superseded:
            carry = [(k, t) for k, t in g.lines if t.startswith("A Musket is spent")] + carry
            return
        ev = _finish(g, tables)
        if ev:
            out.append(ev)

    def begin(g: _Group):
        nonlocal cur
        flush()
        cur = g

    for e in entries:
        kind, text = e.kind, e.text
        if kind in ("turn", "journal"):
            flush()
            continue
        if kind == "roll":
            m = _ROLL.match(text)
            if not m:
                continue                         # planning dice are already on screen
            title = m.group("title")
            table = by_title.get(title)
            row = next((r for r in table.rows if r.label == m.group("label")), None) if table else None
            if cur and cur.kind == "table" and cur.title == title and not cur.lines and "Diego" in m.group("parts"):
                cur = None                       # Diego's +1 replaced that result
            flush()                              # (a Musket reroll leaves a note in `carry` for the new result)
            cur = _Group("table", title=title, row=row, dice=_dice(m.group("parts")),
                         roll_note=f"{m.group('parts')} = {m.group('total')}", lines=carry)
            carry = []
            continue
        if text.startswith(IGNORED_PREFIXES) or text.startswith("Day ") and text.endswith("ends.") \
                or text.endswith("the result is ignored."):
            flush()
            continue
        if text.startswith(CARRY_PREFIXES):
            carry.append((kind, text))
            continue
        if text.startswith("A Musket is spent to reroll") and cur is not None:
            cur.lines.append((kind, text))
            cur.superseded = True
            continue
        # -- things that start their own group -------------------------------
        mm = _MOVE.match(text)
        if mm:
            begin(_Group("travel", title="Travel", minor=True, lines=[(kind, text)]))
            continue
        if text.startswith("You make camp"):
            begin(_Group("camp", title="Camp", minor=True, headline="You make camp for the day", lines=[]))
            continue
        if text.startswith("No move possible"):
            begin(_Group("camp", title="Travel", minor=True, headline="No move possible",
                         lines=[(kind, text)]))
            continue
        if _KIND.match(text):
            begin(_Group("recruit", title="Planning", lines=[(kind, text)]))
            continue
        if text.endswith("the Fever breaks!") or text.startswith(FEVER_PREFIXES):
            begin(_Group("fever", title="Fever", minor=not text.endswith("the Fever breaks!"), lines=[(kind, text)]))
            continue
        em = _ECLIPSE.match(text)
        if em:
            native = by_title.get("Native Contact")
            row = next((r for r in native.rows if r.label == em.group("label")), None) if native else None
            begin(_Group("table", title="Native Contact", row=row, roll_note="Predicted Eclipse: you chose this result"))
            continue
        pc = parse_change(text)
        why = pc[2] if pc else ""
        if text.startswith("No food to eat") or text.startswith("Migration: the herds feed you") or why == "ration":
            begin(_Group("rations", title="Rations", minor=True, lines=[(kind, text)]))
            continue
        if pc and (why.startswith("travel ") or why == "did not move"):
            if cur is not None and cur.kind in ("travel", "camp"):
                cur.lines.append((kind, text))
            else:
                begin(_Group("morale", title="End of day", minor=True, lines=[(kind, text)]))
            continue
        if cur is not None:
            cur.lines.append((kind, text))
    flush()
    return out


def _dice(parts: str) -> list[int]:
    m = re.search(r"dice ([\d+]+)", parts)
    return [int(x) for x in m.group(1).split("+")] if m else []


# ---------------------------------------------------------------------------------------------------------------
def _finish(g: _Group, tables) -> Event | None:
    changes, notes = [], []
    for kind, text in g.lines:
        pc = parse_change(text)
        if pc:
            changes.append(pc)
        else:
            notes.append((kind, text))
    warns = [t for k, t in notes if k == "warn"]
    lost = next((m for m in (_REMAIN.match(t) for t in warns) if m), None)

    if g.kind == "table":
        return _table_event(g, tables, changes, notes, warns, lost)

    ev = Event(icon="event_dice", title=g.title, headline=g.headline, changes=changes, minor=g.minor)
    if g.kind == "travel":
        mv = _MOVE.match(notes[0][1]) if notes else None
        if mv:
            ev.headline = f"The party moves {mv.group('dir')} to hex {mv.group('b')}"
            ev.details.append(f"Terrain: {mv.group('terr')}")
            ev.explain = ex.travel_explanation(mv.group("terr").split()[0].lower())
            notes = notes[1:]
        ev.icon = "event_boot"
    elif g.kind == "camp":
        ev.icon = "event_camp"
        if g.headline == "No move possible":
            mp = re.search(r"Movement Progress (\d+)", next((t for k, t in g.lines if t.startswith("No move possible")), ""))
            ev.details.append(f"Movement Progress is only {mp.group(1)}; a move needs 5 (3 along a trail)." if mp
                              else "You do not have enough Movement Progress.")
            notes = [(k, t) for k, t in notes if not t.startswith("No move possible")]
            ev.explain = ex.camp_explanation(blocked=True)
        else:
            ev.explain = ex.camp_explanation()
    elif g.kind == "morale":
        d = sum(c[1] for c in changes if c[0] == "morale")
        ev.icon = "event_morale_up" if d > 0 else "event_morale_down"
        ev.headline = "Morale " + (f"{d:+d}" if d else "unchanged") + " for the day's travel"
        why = next((c[2] for c in changes if c[0] == "morale" and c[2].startswith("travel ")), "")
        ev.explain = ex.morale_explanation(why.split(" ", 1)[1] if why else "")
    elif g.kind == "rations":
        txt = notes[0][1] if notes else ""
        if txt.startswith("No food"):
            ev.icon, ev.headline, ev.tone, ev.minor = "event_starve", "No food to eat!", "bad", False
            ev.explain = ex.rations_explanation("starve")
            notes = notes[1:]
        elif txt.startswith("Migration"):
            ev.icon, ev.headline, ev.tone, ev.minor = "interest_migration", "The herds feed you", "good", False
            ev.explain = ex.rations_explanation("migration")
            notes = notes[1:]
        else:
            ev.icon, ev.headline, ev.tone = "event_food", "The party eats its ration", "neutral"
            ev.explain = ex.rations_explanation("eat")
    elif g.kind == "recruit":
        mk = _KIND.match(notes[0][1])
        n = int(mk.group("n"))
        ev.icon, ev.tone = "event_recruit", "good"
        ev.headline = f"{NUMBER_WORDS.get(n, str(n))}-of-a-kind: a new Conquistador joins you!"
        ev.explain = ex.recruit_explanation()
        notes = notes[1:]
    elif g.kind == "fever":
        txt = notes[0][1] if notes else ""
        ev.icon = "event_fever"
        broke = txt.endswith("the Fever breaks!")
        ev.tone = "good" if broke else "bad"
        ev.headline = "The Fever breaks!" if broke else ("Still feverish" if "still feverish" in txt else "Your WILDs are wasted")
        ev.details.append(txt)
        ev.explain = ex.fever_explanation("breaks" if broke else "still" if "still feverish" in txt else "wasted")
        notes = notes[1:]
    for k, t in notes:
        if k == "warn":
            ev.tone = "bad"
        lm = _REMAIN.match(t)
        if lm:
            if ev.headline:
                ev.details.insert(0, ev.headline)
            ev.headline = f"A Conquistador is lost: {lm.group('why')}"
            n = int(lm.group("n"))
            ev.details.append(f"{n} Conquistador{'s' if n != 1 else ''} remain")
            ev.icon, ev.tone, ev.minor = "event_skull", "bad", False
            ev.explain = ex.lost_explanation(lm.group("why"))
        else:
            ev.details.append(t)
    if ev.tone == "neutral" and g.kind in ("travel", "morale"):
        ev.tone = _tone_from_changes(changes)
    ev.details = [d for d in ev.details if d]
    return ev


def _tone_from_changes(changes) -> str:
    good = any(d > 0 for _, d, _ in changes)
    bad = any(d < 0 for _, d, _ in changes)
    return "mixed" if good and bad else "bad" if bad else "good" if good else "neutral"


def _table_event(g: _Group, tables, changes, notes, warns, lost) -> Event | None:
    effects = list(g.row.effects) if g.row is not None else []
    kinds = [e["effect"] for e in effects]
    ev = Event(icon="event_dice", title=g.title, headline="", changes=changes, dice=g.dice, roll_note=g.roll_note)
    details = [t for _, t in notes]
    notes_text = list(details)                          # the log lines before the headline logic uses them up
    phrases: list[tuple[int, str, str, bool]] = []      # (priority, text, icon, adds_info_beyond_the_chips)

    def take(prefix: str) -> str | None:
        for i, t in enumerate(details):
            if t.startswith(prefix):
                return details.pop(i)
        return None

    for e in sorted(effects, key=lambda x: -PRIORITY.get(x["effect"], 0)):
        t = e["effect"]
        pr = PRIORITY.get(t, 0)
        if t == "skull":
            if lost:
                phrases.append((pr, "A Conquistador is lost!", "event_skull", True))
            else:
                phrases.append((pr, "A death icon costs you Food instead (Doctor)", "event_skull", True))
        elif t == "fever":
            immune = take("Botany:") or take("Lagos De Oro:")
            if immune:
                phrases.append((pr, "Fever, but you are immune", "event_fever", True))
                ev.details.append(immune)
            else:
                phrases.append((pr, "You catch a Fever", "event_fever", True))
        elif t == "move":
            phrases.append((pr, f"Movement Progress {e['amount']:+d}", "event_boot" if e["amount"] > 0 else "event_boot_back", False))
        elif t == "thumbs_down":
            phrases.append((pr, "Morale drops", "event_morale_down", False))
        elif t == "thumbs_up":
            phrases.append((pr, "Morale rises", "event_morale_up", False))
        elif t == "food":
            phrases.append((pr, f"Food +{e['amount']}", "event_food", False))
        elif t == "cache":
            phrases.append((pr, "A supply cache: +1 Food, Musket and Morale", "event_cache", False))
        elif t in ("village", "peaceful_village"):
            line = take("Peaceful village") or take("Village")
            peaceful = t == "peaceful_village" or (line or "").startswith("Peaceful")
            if line and "discarded" in line:
                phrases.append((pr, "The village is discarded (lake)", "village", False))
            else:
                phrases.append((pr, "Peaceful village found" if peaceful else "Village discovered", "peaceful" if peaceful else "village", False))
            if line:
                mh = re.match(r"^Village discovered in (\S+) \(draw a dot\)\.$", line)
                ev.details.append(f"Draw a dot in hex {mh.group(1)}." if mh else line)
        elif t == "trail":
            line = take("Trail placed") or take("A trail could be placed")
            ok = line is None or line.startswith("Trail placed")
            phrases.append((pr, "A trail is blazed" if ok else "No trail possible", "event_trail", False))
            if line:
                ev.details.append(line)
        elif t == "empire":
            line = take("Advanced Empire!")
            phrases.append((pr, "You find an Advanced Empire", "empire", False))
            if line:
                ev.details.append(line)
        elif t == "terrain":
            line = next((d for d in details if _MAPPED.match(d)), None)
            mt = _MAPPED.match(line) if line else None
            if mt:
                details.remove(line)
                terr = mt.group("t")
                phrases.append((pr, f"Hex {mt.group('h')} is {terr}", terr if terr in TERRAIN_ICONS else "event_dice", False))
            else:
                phrases.append((pr, "A new hex is mapped", "event_dice", False))
        elif t == "interest":
            phrases.append((pr, "Something worth a closer look", "event_interest", False))
            ev.details.append("It will be investigated in the Interests phase.")
        elif t == "interest_result":
            line = next((d for d in details if _INTEREST.match(d)), None)
            mi = _INTEREST.match(line) if line else None
            key = e.get("key", "")
            if mi:
                details.remove(line)
                name = mi.group("name")
                key = next((k for k, v in tables.interests.items() if v["name"] == name), key)
                ev.details.append(mi.group("text"))
                phrases.append((pr, f"{name}!", f"interest_{key}", False))
            else:
                phrases.append((pr, tables.interests.get(key, {}).get("name", "Interest"), f"interest_{key}", False))
    if lost:
        details = [d for d in details if not _REMAIN.match(d)]
        n = int(lost.group("n"))
        ev.details.append(f"{n} Conquistador{'s' if n != 1 else ''} remain")
    # -- first-time-player explanation ---------------------------------------------------------------------------
    mapped = next((m.group("t") for m in (_MAPPED.match(d) for d in notes_text) if m), None)
    ikey = next((k for k, v in tables.interests.items() if any(f": {v['name']}." in d for d in notes_text)), "")
    ev.explain = ex.table_explanation(
        g.title, effects, mapped_terrain=mapped, interest_key=ikey,
        doctor=not lost and any(c[0] == "food" and "Doctor" in c[2] for c in changes),
        immune=any(d.startswith(("Botany:", "Lagos De Oro:")) for d in notes_text),
        cataract=any(d.startswith("A 1 was rolled in a river hex") for d in notes_text),
        one_die=any(d.startswith("Within 2 hexes of an Advanced Empire") for d in notes_text),
        trail_jungle=any(d.startswith("Hex ") and d.endswith("is mapped as jungle.") for d in notes_text))
    phrases.sort(key=lambda p: -p[0])
    if phrases:
        ev.headline, ev.icon = phrases[0][1], phrases[0][2]
        for _, text, _, adds in reversed(phrases[1:]):
            if adds:                                     # tracker effects are already shown as chips
                ev.details.insert(0, text)
    else:
        ev.headline = _row_text(g, tables) or "Result"
    ev.details = [d for d in details + ev.details if d]
    # tone
    bad = bool(warns) or any(k in ("skull", "thumbs_down", "village", "empire") for k in kinds) or \
        any(k == "move" and e["amount"] < 0 for k, e in zip(kinds, effects)) or \
        (("fever" in kinds) and ev.headline.startswith(("You catch", "Fever —")) and "immune" not in ev.headline)
    good = any(k in ("thumbs_up", "food", "cache", "peaceful_village", "trail", "interest_result", "interest") for k in kinds) or \
        any(k == "move" and e["amount"] > 0 for k, e in zip(kinds, effects))
    if "immune" in ev.headline:
        bad = bad and any(k in ("skull", "thumbs_down") for k in kinds)
    ev.tone = "mixed" if bad and good else "bad" if bad else "good" if good else "neutral"
    if ev.icon in ("event_skull",) or ev.headline.startswith("You catch"):
        ev.tone = "bad"
    return ev


def _row_text(g: _Group, tables) -> str:
    from ..engine import describe_row
    return describe_row(g.row) if g.row is not None else ""
