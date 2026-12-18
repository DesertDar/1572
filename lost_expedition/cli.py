"""Text-mode player: `python -m lost_expedition.cli`

Everything you can do in the GUI later, you can do here, so you can check
the rules against your paper sheet.  At any prompt you can also type:
    u  undo last answer       U  undo to start of this day
    s  save                   status  show trackers and map summary
    q  quit
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

from .requests import AssignWilds, Choice, Journal, Notice, Roll, SelectDice
from .session import Session
from .state import PHASE_NAMES

SAVE_DEFAULT = "savegame.json"


def print_status(sess: Session):
    s = sess.state
    b = sess.engine.board
    print(f"\n  Day {s.turn}/{sess.rules.max_turns}  |  at hex {s.pos} ({s.terrain.get(s.pos)})"
          f"  |  distance to delta: {b.distance(s.pos, b.delta)}")
    print(f"  Conquistadors {s.conquistadors}  Muskets {s.muskets}  Food {s.food}  "
          f"Morale {s.morale}  Movement {s.progress}" + ("   ** FEVER **" if s.fever else ""))
    extras = []
    if s.diego: extras.append("Diego (+1 once/turn)")
    if s.kantyi: extras.append("Princess Kantyi")
    if s.eclipse_charges: extras.append(f"Eclipse x{s.eclipse_charges}")
    if extras: print("  Effects: " + ", ".join(extras))
    mapped = {h: t for h, t in s.terrain.items()}
    print(f"  Mapped hexes: {sess.engine.mapped_count()}   " + ", ".join(f"{h}={t[:3]}" for h, t in sorted(mapped.items())))
    print(f"  Trails: {len(s.trails)}  Cataracts: {len(s.cataracts)}  Interests: "
          + (", ".join(f"{h}:{k}" for h, k in s.interests.items()) or "none"))
    print()


class Cli:
    def __init__(self, sess: Session, save_path: str, auto: bool, seed: int | None):
        self.sess, self.save_path, self.auto = sess, save_path, auto
        self.rng = random.Random(seed)
        self.printed = 0

    def flush_log(self):
        log = self.sess.state.log
        for e in log[self.printed:]:
            tag = {"turn": "\n", "warn": "  !! ", "roll": "  [dice] ", "journal": "  [journal] "}.get(e.kind, "  ")
            if e.kind == "turn":
                print(f"\n{e.text}")
            else:
                print(f"{tag}{e.text}")
        self.printed = len(log)

    def run(self):
        sess = self.sess
        while not sess.finished:
            self.flush_log()
            req = sess.request
            try:
                self.handle(req)
            except RewindDone:
                self.printed = min(self.printed, len(sess.state.log))
                # after an undo the log may be shorter than what we printed
                self.printed = len(sess.state.log)
                print("  (undone)")
        self.flush_log()
        print("\nGame over. (Type 's' at any prompt during play to save.)")

    # -- prompts ----------------------------------------------------
    def ask(self, prompt: str) -> str:
        while True:
            text = input(prompt).strip()
            low = text.lower()
            if text == "u":
                if self.sess.can_undo():
                    self.sess.undo()
                    raise RewindDone
                print("  Nothing to undo.")
            elif text == "U":
                self.sess.undo_to_turn_start()
                raise RewindDone
            elif low == "s":
                Path(self.save_path).write_text(self.sess.to_json())
                print(f"  Saved to {self.save_path}")
            elif low == "status":
                print_status(self.sess)
            elif low == "q":
                Path(self.save_path).write_text(self.sess.to_json())
                print(f"  Saved to {self.save_path}. Goodbye!")
                sys.exit(0)
            else:
                return text

    def handle(self, req):
        sess = self.sess
        if isinstance(req, Roll):
            if self.auto:
                sess.answer([self.rng.randint(1, req.sides) for _ in range(req.count)])
                return
            while True:
                text = self.ask(f"{req.label} -- press Enter to roll, or type the dice (e.g. '3 5'): ")
                if not text:
                    vals = [self.rng.randint(1, req.sides) for _ in range(req.count)]
                else:
                    try:
                        vals = [int(x) for x in text.replace(",", " ").split()]
                        req.validate(vals)
                    except Exception as e:
                        print(f"  {e}")
                        continue
                print(f"  -> {' '.join(map(str, vals))}")
                sess.answer(vals)
                return
        if isinstance(req, SelectDice):
            kantyi = req.kind == "kantyi"
            if self.auto:
                sess.answer(list(req.allowed) if kantyi else [])
                return
            if kantyi:
                print(f"  {req.label}")
            print(f"  Dice: {'  '.join(f'[{i + 1}]={d}' for i, d in enumerate(req.dice))}" +
                  (f"   (you may reroll only {', '.join(str(i + 1) for i in req.allowed)})" if kantyi else "   (1 = WILD)"))
            while True:
                text = self.ask("  Reroll which dice (e.g. '1 3 4'), or Enter to keep all: ")
                try:
                    idx = [int(x) - 1 for x in text.replace(",", " ").split()]
                    sess.answer(idx)
                    return
                except Exception as e:
                    print(f"  {e}")
        if isinstance(req, AssignWilds):
            if self.auto:
                sess.answer([2] * req.count)
                return
            print(f"  {req.label}   (natural dice so far: {req.current})")
            while True:
                text = self.ask(f"  Assign {req.count} WILD(s) to numbers {req.targets}, e.g. '2 2': ")
                try:
                    sess.answer([int(x) for x in text.replace(",", " ").split()])
                    return
                except Exception as e:
                    print(f"  {e}")
        if isinstance(req, Choice):
            if self.auto:
                sess.answer(req.options[0].id if req.kind != "travel" else req.options[-1].id)
                return
            print(f"\n  {req.prompt}" if req.kind != "roll_decision" else "")
            for i, o in enumerate(req.options, 1):
                print(f"    {i}. {o.label}" + (f"  -- {o.detail}" if o.detail else ""))
            while True:
                text = self.ask("  Your choice: ")
                try:
                    sess.answer(req.options[int(text) - 1].id)
                    return
                except Exception:
                    print("  Please type one of the numbers above.")
        if isinstance(req, Journal):
            if self.auto:
                sess.answer("")
                return
            sess.answer(self.ask("  Journal (optional, Enter to skip): "))
            return
        if isinstance(req, Notice):
            if not (self.sess.state.log and self.sess.state.log[-1].text == req.text and self.printed >= len(self.sess.state.log)):
                print(f"\n*** {req.text}")
            else:
                print("\n*** GAME OVER ***")
            sess.answer(None)
            return
        raise TypeError(req)


class RewindDone(Exception):
    pass


def main(argv=None):
    ap = argparse.ArgumentParser(description="1572: The Lost Expedition (text mode)")
    ap.add_argument("--load", nargs="?", const=SAVE_DEFAULT, help="load a saved game")
    ap.add_argument("--save-path", default=SAVE_DEFAULT)
    ap.add_argument("--seed", type=int, default=None, help="seed for the dice")
    ap.add_argument("--auto", action="store_true", help="play automatically with trivial choices (smoke test)")
    args = ap.parse_args(argv)
    sess = Session.from_json(Path(args.load).read_text()) if args.load else Session()
    print(__doc__)
    cli = Cli(sess, args.save_path, args.auto, args.seed)
    cli.run()


if __name__ == "__main__":
    main()
