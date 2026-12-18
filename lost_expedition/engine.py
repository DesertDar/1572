"""The rules engine.

`Engine` is a generator-driven state machine.  It yields requests (see
requests.py) and is sent answers.  It performs no I/O and has no randomness.
"""
from __future__ import annotations

from collections import Counter

from . import hexmap
from .hexmap import Board, edge
from .requests import (AssignWilds, Choice, Journal, Notice, Option, Roll,
                       SelectDice)
from .state import MAX_TRACK, GameState, LogEntry, Rules
from .tables import Row, Tables

TRACKER_LABELS = {"conquistadors": "Conquistadors", "muskets": "Muskets", "food": "Food",
                  "morale": "Morale", "progress": "Movement Progress"}


class GameOver(Exception):
    def __init__(self, won: bool, reason: str):
        super().__init__(reason)
        self.won = won
        self.reason = reason


def describe_effect(e: dict) -> str:
    t = e["effect"]
    amount = e.get("amount")
    return {
        "skull": "Accident / death / desertion",
        "move": f"Movement Progress {amount:+d}" if amount is not None else "",
        "fever": "Fever",
        "thumbs_down": "Morale -1",
        "thumbs_up": "Morale +1",
        "food": f"Food +{amount}" if amount else "Food",
        "cache": "Cache (+1 Food, Muskets, Morale)",
        "village": "Village",
        "peaceful_village": "Peaceful Village",
        "trail": "Trail",
        "interest": "Interest",
        "empire": "Advanced Empire",
        "terrain": f"Terrain: {e.get('terrain')}",
        "interest_result": e.get("key", "").replace("_", " ").title(),
    }.get(t, t)


def describe_row(row: Row) -> str:
    return ", ".join(describe_effect(e) for e in row.effects)


class Engine:
    def __init__(self, board: Board | None = None, tables: Tables | None = None,
                 rules: Rules | None = None):
        self.board = board or Board()
        self.tables = tables or Tables()
        self.rules = rules or Rules()
        s = self.s = GameState()
        s.pos = self.board.start
        s.terrain = dict(self.board.prefilled)
        s.prefilled = set(self.board.prefilled)
        s.entered = {self.board.start}
        s.route = [self.board.start]
        self._gen = self._run()

    @property
    def state(self) -> GameState:
        return self.s

    # ------------------------------------------------------------------
    # driving
    # ------------------------------------------------------------------
    def start(self):
        return next(self._gen)

    def send(self, answer):
        try:
            return self._gen.send(answer)
        except StopIteration:
            return None

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def log(self, kind: str, text: str):
        self.s.log.append(LogEntry(self.s.turn, self.s.phase, kind, text))

    def _roll(self, label: str, count: int, purpose: str):
        vals = yield Roll(label=label, count=count, purpose=purpose)
        return list(vals)

    def _track(self, name: str, delta: int, why: str = ""):
        s = self.s
        old = getattr(s, name)
        new = max(0, min(MAX_TRACK, old + delta))
        setattr(s, name, new)
        label = TRACKER_LABELS[name]
        suffix = f" ({why})" if why else ""
        if new != old:
            self.log("effect", f"{label} {old} -> {new}{suffix}")
        elif delta:
            self.log("effect", f"{label} stays at {new}{suffix}" + (" (already at max)" if delta > 0 else " (already 0)"))

    def _lose_conquistador(self, why: str):
        s = self.s
        s.conquistadors -= 1
        self.log("warn", f"A Conquistador is lost: {why}. {s.conquistadors} remain.")
        if s.conquistadors <= 0:
            raise GameOver(False, "All of your Conquistadors are lost.")

    @property
    def terrain_here(self) -> str | None:
        return self.s.terrain.get(self.s.pos)

    def _cell(self, h: str) -> tuple:
        for g in self.s.lake_groups:
            if h in g:
                return tuple(g)
        return (h,)

    def _adjacent_moves(self, pos: str) -> list[tuple[str, str]]:
        """(from_member, to_hex) for each distinct neighbouring cell of pos's cell."""
        here = self._cell(pos)
        out, seen = [], set()
        for m in here:
            for n in self.board.neighbors(m).values():
                if n in here:
                    continue
                key = self._cell(n)
                if key in seen:
                    continue
                seen.add(key)
                out.append((m, n))
        return out

    def _sides(self, pos: str) -> list[list[tuple[str, str]]]:
        """For each neighbouring cell of pos's cell, EVERY side (from_member, to_hex) the two cells share.
        A cell is one hex, or the 3-hex Lagos De Oro lake; a river hex can touch two lake hexes, and a Cataract or a
        Trail sits on one particular side, so the other side must stay usable."""
        here = self._cell(pos)
        groups: dict[tuple, list] = {}
        for m in here:
            for n in self.board.neighbors(m).values():
                if n not in here:
                    groups.setdefault(self._cell(n), []).append((m, n))
        return list(groups.values())

    def _edge_between(self, edges: set, a: str, b: str) -> bool:
        ca, cb = self._cell(a), self._cell(b)
        return any(edge(x, y) in edges for x in ca for y in cb if self.board.are_adjacent(x, y))

    def _in_lagos(self) -> bool:
        return any(self.s.pos in g for g in self.s.lake_groups)

    def _near_empire(self) -> bool:
        return any(self.board.distance(self.s.pos, c) <= 2 for c in self.s.empires)

    def _peaceful_here(self) -> int:
        return self.s.peaceful.get(self.s.pos, 0)

    # ------------------------------------------------------------------
    # main loop
    # ------------------------------------------------------------------
    def _run(self):
        s = self.s
        try:
            yield from self._setup()
            while True:
                yield from self._turn()
                s.turn += 1
        except GameOver as g:
            s.over, s.won, s.reason = True, g.won, g.reason
            s.score = self.compute_score()
            self.log("warn" if not g.won else "info", g.reason)
            summary = self._final_text()
            self.log("info", summary)
            yield Notice(summary, kind="victory" if g.won else "defeat")

    def _setup(self):
        s = self.s
        s.phase = 0
        self.log("turn", "1572: The Lost Expedition begins. Six conquistadors survive the ambush.")
        vals = yield from self._roll("Roll 1d6 for your Expedition Type", 1, "expedition")
        s.expedition = vals[0]
        et = self.tables.expedition_types[str(s.expedition)]
        self.log("info", f"Expedition type {s.expedition}: {et['name']}. {et['text']}")

    def _turn(self):
        s = self.s
        s.diego_used = False
        s.moved = False
        s.last_dir = None
        self.log("turn", f"--- Day {s.turn} of {self.rules.max_turns} ---")
        counts = yield from self._phase_planning()
        for num in (2, 3, 4, 5, 6):
            n = counts.get(num, 0)
            if n > 0:
                yield from getattr(self, "_phase_" + self.tables.planning[num])(n - 1)
        yield from self._phase_interests()
        yield from self._phase_eat()
        yield from self._phase_travel()
        self._phase_morale()
        self._phase_day()
        yield from self._phase_journal()

    # ------------------------------------------------------------------
    # Phase 1: Planning
    # ------------------------------------------------------------------
    def _phase_planning(self):
        s = self.s
        s.phase = 1
        dice = yield from self._roll("Planning: roll 5d6", 5, "planning")
        self.log("roll", f"Planning roll: {' '.join(map(str, dice))}")
        sel = yield SelectDice("You may reroll any or all of your dice once.", dice=list(dice))
        if sel:
            new = yield from self._roll(f"Reroll {len(sel)} dice", len(sel), "planning_reroll")
            for i, v in zip(sel, new):
                dice[i] = v
            self.log("roll", f"Rerolled {len(sel)} dice. Final: {' '.join(map(str, dice))}")

        wilds = dice.count(1)
        natural = Counter(d for d in dice if d != 1)
        assigned = []

        if s.fever and wilds:
            need = 2 if s.expedition == 6 else 3
            if self.terrain_here == "swamp":
                self.log("warn", "You cannot break a Fever in the Swamp; your WILDs are wasted.")
            elif wilds >= need:
                s.fever = False
                self.log("info", f"{wilds} WILDs rolled: the Fever breaks!")
                leftover = 0 if self.rules.fever_break_consumes_all_wilds else wilds - need
                if leftover:
                    assigned = yield AssignWilds(
                        f"The Fever broke using {need} WILDs. Assign the other {leftover} (2-6).",
                        count=leftover, current=dict(natural))
                else:
                    self.log("info", "Those WILDs are used up breaking the Fever.")
            else:
                self.log("warn", f"Fever: {wilds} WILD(s) rolled, {need} needed to break it. WILDs are wasted.")
        elif s.fever:
            self.log("warn", "You are still feverish (no WILDs rolled to break it).")
        elif wilds:
            assigned = yield AssignWilds(
                f"You rolled {wilds} WILD(s). Assign each to a number (2-6).",
                count=wilds, current=dict(natural))
            self.log("info", "WILDs assigned to: " + ", ".join(map(str, assigned)))

        counts = Counter(natural)
        counts.update(assigned)

        if natural and max(natural.values()) >= 4:
            kind = max(natural.values())
            self.log("info", f"{kind}-of-a-kind! You gain a Conquistador.")
            self._track("conquistadors", +1, "of-a-kind bonus")
        summary = ", ".join(f"{self.tables.planning[n].title()} x{c}" for n, c in sorted(counts.items()))
        self.log("info", f"Tables this turn: {summary or 'none'}")
        return counts

    # ------------------------------------------------------------------
    # generic table roll with Musket / Diego decisions
    # ------------------------------------------------------------------
    def _table_roll(self, key: str, mods: list[tuple[str, int]], dice_count: int = 2, roller=None):
        s = self.s
        table = self.tables[key]
        if roller is None:
            roller = self._plain_roller
        dice = yield from roller(f"{table.title}: roll {dice_count}d6", dice_count, key)
        extra, extra_labels = 0, []
        reroll_used = False
        while True:
            base = sum(dice)
            total = base + sum(v for _, v in mods) + extra
            row = table.lookup(total)
            opts = [Option("accept", "Accept this result")]
            if s.diego and not s.diego_used and table.lookup(total + 1) is not row:
                opts.append(Option("diego", "Use Diego Mendoza's +1 (once per turn)",
                                   detail=f"changes the result to {describe_row(table.lookup(total + 1))}"))
            if table.musket_allowed and s.muskets > 0 and not reroll_used and row is not table.top_row:
                opts.append(Option("musket", f"Spend a Musket to reroll ({s.muskets} left)"))
            parts = [f"dice {'+'.join(map(str, dice))}"] + [f"{lbl} {v:+d}" for lbl, v in mods if v] + \
                    [f"{lbl} {v:+d}" for lbl, v in extra_labels]
            msg = f"{table.title}: {', '.join(parts)} = {total}  ->  [{row.label}] {describe_row(row)}"
            self.log("roll", msg)
            if len(opts) == 1:
                break
            answer = yield Choice(
                prompt=msg, options=opts, kind="roll_decision",
                context={"table": key, "dice": list(dice), "total": total, "row": row.label,
                         "result": describe_row(row)})
            if answer == "accept":
                break
            if answer == "diego":
                s.diego_used = True
                extra += 1
                extra_labels.append(("Diego", +1))
                continue
            if answer == "musket":
                s.muskets -= 1
                reroll_used = True
                self.log("effect", f"A Musket is spent to reroll ({s.muskets} left).")
                dice = yield from roller(f"{table.title}: reroll {dice_count}d6", dice_count, key + "_reroll")
                extra, extra_labels = 0, []
                if s.expedition == 3:
                    extra += 2
                    extra_labels.append(("Military", +2))
                continue
        return dice, total, row

    def _plain_roller(self, label, count, purpose):
        vals = yield from self._roll(label, count, purpose)
        return vals

    def _native_roller(self, label, count, purpose):
        vals = yield from self._roll(label, count, purpose)
        if self.s.kantyi:
            again = [i for i, v in enumerate(vals) if v in (1, 2)]
            if again and self.rules.kantyi_optional:
                again = yield SelectDice(
                    "Princess Kantyi: reroll any of your 1s and 2s? (optional)", dice=list(vals),
                    kind="kantyi", allowed=list(again))
                if not again:
                    self.log("info", "Princess Kantyi: you keep the dice as rolled.")
            if again:
                self.log("info", f"Princess Kantyi: rerolling {len(again)} die/dice showing 1 or 2.")
                new = yield from self._roll("Princess Kantyi: reroll 1s and 2s", len(again), purpose + "_kantyi")
                for i, v in zip(again, new):
                    vals[i] = v
        return vals

    # ------------------------------------------------------------------
    # effects
    # ------------------------------------------------------------------
    def _apply_row(self, row: Row):
        for e in row.effects:
            yield from self._apply_effect(e)

    def _apply_effect(self, e: dict):
        s = self.s
        t = e["effect"]
        if t == "skull":
            if s.expedition == 6:
                self._track("food", -1, "Doctor: death icon costs Food instead")
            else:
                self._lose_conquistador("accident, death, or desertion")
        elif t == "move":
            self._track("progress", e["amount"], "movement")
        elif t == "fever":
            if s.expedition == 2:
                self.log("info", "Botany: you are immune to the Fever icon.")
            elif self._in_lagos():
                self.log("info", "Lagos De Oro: you are immune to Fever here.")
            else:
                s.fever = True
                self._track("morale", -1, "Fever")
                self.log("warn", "You have a Fever. WILDs are useless until it breaks (3 WILDs; 2 for the Doctor).")
        elif t == "thumbs_down":
            self._track("morale", -1)
        elif t == "thumbs_up":
            self._track("morale", +1)
        elif t == "food":
            self._track("food", e["amount"])
        elif t == "cache":
            for name in ("food", "muskets", "morale"):
                self._track(name, +1, "cache")
        elif t == "village":
            self._add_village(peaceful=(s.expedition == 5))
        elif t == "peaceful_village":
            self._add_village(peaceful=True)
        elif t == "trail":
            yield from self._place_trail("trail")
        elif t == "interest":
            self._queue_interest(s.pos)
        elif t == "empire":
            s.empires.append(s.pos)
            self.log("info", f"Advanced Empire! Draw its city in hex {s.pos} and a dashed border 2 hexes around it. "
                             "Native Contact within 2 hexes uses 1 die instead of 2.")
        elif t == "interest_result":
            pass  # handled by _resolve_interest
        else:
            raise ValueError(f"unknown effect {t}")

    def _add_village(self, peaceful: bool):
        s = self.s
        if self.terrain_here == "lake":
            self.log("info", "Village results are discarded on a Lake.")
            return
        if peaceful:
            s.peaceful[s.pos] = s.peaceful.get(s.pos, 0) + 1
            self.log("info", f"Peaceful village in {s.pos}: +1 to Exploring and Hunting here "
                             f"(now x{s.peaceful[s.pos]}).")
        else:
            s.villages[s.pos] = s.villages.get(s.pos, 0) + 1
            self.log("info", f"Village discovered in {s.pos} (draw a dot).")
            self._track("progress", -1, "village")

    def _queue_interest(self, h: str):
        if h not in self.s.interest_queue:
            self.s.interest_queue.append(h)

    def _place_trail(self, source: str, from_hex: str | None = None):
        s = self.s
        here = from_hex or s.pos
        cands = []
        for sides in self._sides(here):                  # one candidate per neighbouring hex/lake: its first usable side
            for m, n in sides:
                if s.terrain.get(n) is None and not self.rules.trail_to_unmapped:
                    continue
                if edge(m, n) in s.trails or edge(m, n) in s.cataracts:
                    continue
                cands.append((m, n))
                break
        if not cands:
            self.log("info", "A trail could be placed here, but there is no eligible adjacent hex.")
            return None
        if len(cands) == 1:
            m, n = cands[0]
        else:
            opts = [Option(f"trail:{n}", f"Trail to hex {n} ({s.terrain.get(n) or 'unmapped: becomes jungle'}) "
                                         f"going {self.board.direction(m, n)}", hex=n, origin=m)
                    for m, n in cands]
            ans = yield Choice("Place a trail on which side of your hex? (A trail to an unmapped hex maps it as jungle.)",
                               opts, kind="trail")
            n = ans.split(":", 1)[1]
            m = next(mm for mm, nn in cands if nn == n)
        s.trails.add(edge(m, n))
        self.log("info", f"Trail placed between {m} and {n}: moving between them now costs 3.")
        if s.terrain.get(n) is None:                      # designer's ruling: the unmapped hex becomes jungle
            s.terrain[n] = "jungle"
            self.log("info", f"Hex {n} is mapped as jungle.")
        if s.expedition == 4 and s.terrain.get(n) != s.terrain.get(m) and n not in s.interests:
            self.log("info", "Archeology: the trail leads to an Interest!")
            self._queue_interest(n)
        return n

    # ------------------------------------------------------------------
    # Phases 2-6: table phases
    # ------------------------------------------------------------------
    def _phase_movement(self, bonus: int):
        self.s.phase = 2
        mods = [("extra 2s", bonus), (f"terrain ({self.terrain_here})", self.tables.terrain_mod(self.terrain_here, "movement"))]
        _, _, row = yield from self._table_roll("movement", mods)
        yield from self._apply_row(row)

    def _phase_mapping(self, bonus: int):
        s = self.s
        s.phase = 3
        targets = [(m, n) for m, n in self._adjacent_moves(s.pos) if s.terrain.get(n) is None]
        if not targets:
            self.log("info", "Mapping skipped: every adjacent hex is already mapped.")
            return
        if len(targets) == 1:
            target = targets[0][1]
        else:
            opts = [Option(f"map:{n}", f"Map hex {n} (to the {self.board.direction(m, n)})", hex=n, origin=m) for m, n in targets]
            ans = yield Choice("Choose an adjacent unmapped hex to map.", opts, kind="mapping_hex")
            target = ans.split(":", 1)[1]
        dice, _, row = yield from self._table_roll("mapping", [("extra 3s", bonus)])
        terr = row.effects[0]["terrain"]
        if terr == "same":
            terr = self.terrain_here
        s.terrain[target] = terr
        self.log("info", f"Hex {target} is mapped as {terr}.")
        if self.board.is_river(s.pos) and 1 in dice:
            down = self.board.downstream(s.pos)
            if down and edge(s.pos, down) not in s.cataracts:
                s.cataracts.add(edge(s.pos, down))
                self.log("info", f"A 1 was rolled in a river hex: a Cataract blocks the river between {s.pos} and {down} "
                                 "(movement and trails are blocked between them).")

    def _phase_exploring(self, bonus: int):
        self.s.phase = 4
        mods = [("extra 4s", bonus), (f"terrain ({self.terrain_here})", self.tables.terrain_mod(self.terrain_here, "exploring")),
                ("peaceful villages", self._peaceful_here())]
        _, _, row = yield from self._table_roll("exploring", mods)
        yield from self._apply_row(row)

    def _phase_native(self, bonus: int):
        s = self.s
        s.phase = 5
        mods = [("extra 5s", bonus), (f"terrain ({self.terrain_here})", self.tables.terrain_mod(self.terrain_here, "native"))]
        table = self.tables["native"]
        if s.eclipse_charges > 0:
            opts = [Option(f"row:{i}", f"{r.label}: {describe_row(r)}") for i, r in enumerate(table.rows)]
            ans = yield Choice(f"Predicted Eclipse ({s.eclipse_charges} left): choose any Native Contact result.",
                               opts, kind="eclipse")
            s.eclipse_charges -= 1
            row = table.rows[int(ans.split(":")[1])]
            self.log("info", f"Eclipse: you choose [{row.label}] {describe_row(row)}")
        else:
            n = 1 if self._near_empire() else 2
            if n == 1:
                self.log("info", "Within 2 hexes of an Advanced Empire: roll only 1 die.")
            _, _, row = yield from self._table_roll("native", mods, dice_count=n, roller=self._native_roller)
        yield from self._apply_row(row)

    def _phase_hunting(self, bonus: int):
        s = self.s
        s.phase = 6
        mods = [("extra 6s", bonus), (f"terrain ({self.terrain_here})", self.tables.terrain_mod(self.terrain_here, "hunting")),
                ("peaceful villages", self._peaceful_here()), ("Botany", 1 if s.expedition == 2 else 0)]
        _, _, row = yield from self._table_roll("hunting", mods)
        yield from self._apply_row(row)

    # ------------------------------------------------------------------
    # Phase 7: Interests
    # ------------------------------------------------------------------
    def _phase_interests(self):
        s = self.s
        s.phase = 7
        while s.interest_queue:
            h = s.interest_queue.pop(0)
            yield from self._resolve_interest(h)

    def _resolve_interest(self, h: str):
        s = self.s
        if h in s.interests:
            self.log("info", f"Hex {h} already has an Interest; the result is ignored.")
            return
        _, _, row = yield from self._table_roll("interests", [])
        key = row.effects[0]["key"]
        if key != "natural_wonder" and key in s.interests_seen:
            self.log("info", f"{self.tables.interests[key]['name']} was already found: this becomes a Natural Wonder.")
            key = "natural_wonder"
        if key != "natural_wonder":
            s.interests_seen.add(key)
        s.interests[h] = key
        info = self.tables.interests[key]
        self.log("info", f"Interest in {h}: {info['name']}. {info['text']}")
        yield from self._interest_effect(key, h)

    def _interest_effect(self, key: str, h: str):
        s = self.s
        if key == "lagos_de_oro":
            yield from self._place_lagos()
        elif key == "ruined_mission":
            self._track("muskets", +5, "Ruined Mission")
            yield from self._place_trail("mission")
        elif key == "migration":
            s.migration_hex = h
        elif key == "natural_wonder":
            s.natural_wonders += 1
            self._track("morale", +5, "Natural Wonder")
        elif key == "predict_eclipse":
            s.eclipse_charges += 2
        elif key == "princess_kantyi":
            s.kantyi = True
        elif key == "diego_mendoza":
            s.diego = True
            self._track("conquistadors", +1, "Diego Mendoza joins you")
            self._track("muskets", +1, "Diego Mendoza")

    def _place_lagos(self):
        s = self.s
        b = self.board
        grouped = {m for g in s.lake_groups for m in g}
        mid = b.midpoint_px(s.pos, b.delta)

        def ok(t, strict):
            if b.delta in t or s.pos in t or any(x in grouped for x in t):
                return False
            return not strict or all(x not in s.terrain for x in t)

        tris = [t for t in b.triangles() if ok(t, True)] or [t for t in b.triangles() if ok(t, False)]
        if not tris:
            self.log("warn", "No room on the map for the Lagos De Oro lake.")
            return

        def key(t):
            cx = sum(b.center(x)[0] for x in t) / 3
            cy = sum(b.center(x)[1] for x in t) / 3
            return (cx - mid[0]) ** 2 + (cy - mid[1]) ** 2

        tris = sorted(tris, key=key)[:4]
        if len(tris) == 1:
            pick = tris[0]
        else:
            opts = [Option(f"lake:{'/'.join(t)}", "Lake on hexes " + ", ".join(t), hexes=tuple(t)) for t in tris]
            ans = yield Choice("Lagos De Oro: choose the 3-hex lake (halfway between you and the River Delta).",
                               opts, kind="lagos")
            pick = tuple(ans.split(":", 1)[1].split("/"))
        for x in pick:
            s.terrain[x] = "lake"
        s.lake_groups.append(list(pick))
        self.log("info", f"Lagos De Oro appears on hexes {', '.join(pick)} (they count as one hex).")

    # ------------------------------------------------------------------
    # Phase 8: Eat rations
    # ------------------------------------------------------------------
    def _phase_eat(self):
        s = self.s
        s.phase = 8
        if s.migration_hex and self.board.distance(s.pos, s.migration_hex) <= 1:
            self.log("info", "Migration: the herds feed you. Rations phase skipped.")
            if s.muskets > 0 and s.food < MAX_TRACK:
                ans = yield Choice("Spend 1 Musket to fill your Food to 6?",
                                   [Option("no", "No"), Option("yes", "Yes, spend a Musket")], kind="fill_food")
                if ans == "yes":
                    self._track("muskets", -1, "Migration hunt")
                    self._track("food", MAX_TRACK - s.food, "Migration hunt")
            return
        if s.food >= 1:
            self._track("food", -1, "ration")
        else:
            self.log("warn", "No food to eat!")
            self._lose_conquistador("starvation")

    # ------------------------------------------------------------------
    # Phase 9: Map travel
    # ------------------------------------------------------------------
    def _phase_travel(self):
        s = self.s
        s.phase = 9
        moves = []
        for sides in self._sides(s.pos):                 # one option per neighbouring hex/lake, using its best usable side
            best = None
            for m, n in sides:
                if s.terrain.get(n) is None and self.rules.must_map_before_moving:
                    continue
                if edge(m, n) in s.cataracts:            # a Cataract blocks only ITS side; another side of a lake may be open
                    continue
                cost = 3 if edge(m, n) in s.trails else 5
                rank = (cost, not self.board.is_downstream_move(m, n))
                if best is None or rank < best[0]:
                    best = (rank, m, n, cost)
            if best and s.progress >= best[3]:
                moves.append((best[1], best[2], best[3]))
        if not moves:
            self.log("info", f"No move possible this turn (Movement Progress {s.progress}).")
            return
        opts = [Option("stay", "Stay in this hex (Morale -1)")]
        for m, n, cost in moves:
            d = self.board.direction(m, n)
            opts.append(Option(f"move:{n}", f"Move {d} to hex {n} ({s.terrain.get(n) or 'unmapped'}), cost {cost}", hex=n, origin=m))
        ans = yield Choice(f"Map Travel: you have {s.progress} Movement Progress. Move?", opts, kind="travel")
        if ans == "stay":
            self.log("info", "You make camp and stay put.")
            return
        to = ans.split(":", 1)[1]
        m, _, cost = next(x for x in moves if x[1] == to)
        old = s.pos
        self._track("progress", -cost, "travel")
        first_visit = to not in s.entered
        s.pos = to
        s.entered.add(to)
        s.route.append(to)
        s.moved = True
        s.last_dir = self.board.direction(m, to)
        self.log("info", f"The party moves {s.last_dir} from {old} to {to} ({s.terrain.get(to) or 'unmapped'}).")
        if self.board.is_downstream_move(m, to):
            self._track("progress", +1, "river current")
        if to == self.board.delta:
            raise GameOver(True, "You reach the River Delta and signal the ship. You are saved!")
        if to == self.board.interest_icon and first_visit and to not in s.interests:
            self.log("info", "You discover an Interest as you first enter this hex!")
            yield from self._resolve_interest(to)

    # ------------------------------------------------------------------
    # Phases 10-12
    # ------------------------------------------------------------------
    def _phase_morale(self):
        s = self.s
        s.phase = 10
        key = s.last_dir if s.moved else "STAY"
        delta = self.tables.morale_by_direction[key]
        self._track("morale", delta, f"travel {key}" if s.moved else "did not move")
        if s.morale < 1:
            self._lose_conquistador("morale has collapsed")

    def _phase_day(self):
        s = self.s
        s.phase = 11
        self.log("info", f"Day {s.turn} of {self.rules.max_turns} ends.")
        if s.turn >= self.rules.max_turns:
            raise GameOver(False, "The trade winds have died and the last ship has gone. You ran out of days.")

    def _phase_journal(self):
        s = self.s
        s.phase = 12
        text = yield Journal("Journal entry for this day (optional).")
        if text.strip():
            self.log("journal", text.strip())
        if s.expedition == 1 and s.progress >= 3 and s.pos not in s.cartography_used:
            placed = yield from self._place_trail("cartography")
            if placed:
                s.cartography_used.add(s.pos)

    # ------------------------------------------------------------------
    # scoring
    # ------------------------------------------------------------------
    def mapped_count(self) -> int:
        s = self.s
        cells = set()
        for h in s.terrain:
            if h in s.prefilled and not self.rules.count_prefilled_in_score:
                continue
            cells.add(self._cell(h))
        return len(cells)

    def compute_score(self) -> int:
        s = self.s
        score = self.mapped_count()
        if s.won:
            score += s.conquistadors + 2 * s.natural_wonders
        return score

    def _final_text(self) -> str:
        s = self.s
        lines = [("VICTORY! " if s.won else "DEFEAT. ") + s.reason,
                 f"Hexes mapped: {self.mapped_count()}"]
        if s.won:
            lines.append(f"Surviving Conquistadors: {s.conquistadors}")
            lines.append(f"Natural Wonders: {s.natural_wonders} (x2 = {2 * s.natural_wonders})")
        lines.append(f"Final score: {s.score}")
        return "  ".join(lines)
