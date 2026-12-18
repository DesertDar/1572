"""The action panel: shows whatever the engine is currently asking and sends the answer back."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QTimer, Signal, Qt
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
                               QPushButton, QScrollArea, QVBoxLayout, QWidget)

from .. import guide
from ..requests import AssignWilds, Choice, Journal, Notice, Roll, SelectDice
from . import theme
from .dice_widget import DiceRow


class HoverButton(QPushButton):
    hovered = Signal(bool)

    def enterEvent(self, e):
        self.hovered.emit(True)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.hovered.emit(False)
        super().leaveEvent(e)


class ActionPanel(QScrollArea):
    answered = Signal(object)
    previewHexes = Signal(object)          # list of hexes to preview on the map

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.ctl = controller
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self._body = QWidget()
        self.setWidget(self._body)
        self._lay = QVBoxLayout(self._body)
        self._lay.setAlignment(Qt.AlignTop)
        self._primary: QPushButton | None = None
        self._busy = False
        self.hold = lambda: False        # set by the main window: True while a result pop-up is showing
        self.last_roll_text = ""
        self.dice: DiceRow | None = None
        self.error_label: QLabel | None = None
        self.typed: QLineEdit | None = None
        self.current = None

    # -- helpers -------------------------------------------------------
    def _clear(self):
        self._primary = None
        self.dice = None
        self.typed = None
        self.error_label = None
        self._busy = False
        self.previewHexes.emit([])
        self._purge(self._lay)

    def _purge(self, lay):
        while lay.count():
            it = lay.takeAt(0)
            w = it.widget()
            if w:
                w.setParent(None)
                w.deleteLater()
            elif it.layout():
                self._purge(it.layout())

    def _label(self, text: str, *, bold=False, sub=False, wrap=True) -> QLabel:
        lb = QLabel(text)
        lb.setWordWrap(wrap)
        lb.setTextFormat(Qt.RichText)
        if bold:
            lb.setObjectName("header")
        if sub:
            lb.setObjectName("sub")
        self._lay.addWidget(lb)
        return lb

    def _preview_html(self, natural, wilds=0, assigned=None, title="If you keep these dice, today you will roll:") -> str:
        colours = {"good": theme.GREEN, "bad": theme.RED, "info": "#5a5148"}
        st = self.ctl.state
        terrain = st.terrain.get(st.pos)
        lines = "".join(f"<div style='color:{colours[lv]}'>• {t}</div>"
                        for lv, t in guide.planning_preview(natural, wilds, assigned, terrain, st.expedition, st.peaceful.get(st.pos, 0)))
        return f"<b>{title}</b>{lines}"

    def _error(self):
        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color:#a8321f;font-weight:bold;")
        self.error_label.setWordWrap(True)
        self._lay.addWidget(self.error_label)

    def _send(self, value):
        err = self.ctl.answer(value)
        if err and self.error_label:
            self.error_label.setText(err)

    def primary_action(self):
        """Enter / Space pressed: do the obvious thing (roll the dice, confirm...)."""
        if self._primary is not None and self._primary.isEnabled() and not self._busy:
            self._primary.click()

    # -- build -------------------------------------------------------
    def show_request(self, req):
        self._clear()
        self.current = req
        if req is None:
            self._label("The game is over.", bold=True)
            self._label("Use <b>Game → New game</b> to play again, or <b>Edit → Undo</b> to step back.", sub=True)
            return
        if isinstance(req, Roll):
            self._build_roll(req)
        elif isinstance(req, SelectDice):
            self._build_select(req)
        elif isinstance(req, AssignWilds):
            self._build_wilds(req)
        elif isinstance(req, Choice):
            self._build_choice(req)
        elif isinstance(req, Journal):
            self._build_journal(req)
        elif isinstance(req, Notice):
            self._build_notice(req)
        if self.last_roll_text and not isinstance(req, (Journal, Notice)):
            self._label(f"<span style='color:#5a5148'>Last roll: {self.last_roll_text}</span>")
        self._lay.addStretch(1)

    # Roll ---------------------------------------------------------------
    def _build_roll(self, req: Roll):
        self._label(req.label, bold=True)
        self.dice = DiceRow(64)
        self.dice.set_values([None] * req.count)
        self._lay.addWidget(self.dice)
        row = QHBoxLayout()
        btn = QPushButton(f"Roll {req.count} {'die' if req.count == 1 else 'dice'}   (Enter)")
        btn.setObjectName("primary")
        btn.clicked.connect(lambda: self._do_roll(req))
        self._primary = btn
        row.addWidget(btn)
        row.addStretch(1)
        self._lay.addLayout(row)
        typed_row = QHBoxLayout()
        typed_row.addWidget(QLabel("or type the dice:"))
        self.typed = QLineEdit()
        self.typed.setPlaceholderText(" ".join(["3"] * req.count))
        self.typed.setMaximumWidth(160)
        self.typed.returnPressed.connect(lambda: self._use_typed(req))
        typed_row.addWidget(self.typed)
        use = QPushButton("Use")
        use.clicked.connect(lambda: self._use_typed(req))
        typed_row.addWidget(use)
        typed_row.addStretch(1)
        self._lay.addLayout(typed_row)
        self._error()
        auto = QCheckBox("Auto-roll (roll automatically; I'll only be asked for decisions)")
        auto.setChecked(self.ctl.auto_roll)
        auto.toggled.connect(self._set_auto)
        self._lay.addWidget(auto)
        if self.ctl.auto_roll and not self.ctl.suppress_auto:
            QTimer.singleShot(450, lambda r=req: self._auto_fire(r))

    def _set_auto(self, on: bool):
        self.ctl.auto_roll = on
        if on and isinstance(self.current, Roll) and not self._busy:
            QTimer.singleShot(150, lambda r=self.current: self._auto_fire(r))

    def _auto_fire(self, req):
        if self.current is req and not self._busy and self.ctl.auto_roll:
            if self.hold():                                   # a result pop-up is showing: wait for it
                QTimer.singleShot(200, lambda: self._auto_fire(req))
                return
            self._do_roll(req)

    def _do_roll(self, req: Roll):
        if self._busy or self.dice is None:
            return
        self._busy = True
        vals = self.ctl.roll_dice(req.count, req.sides)
        dice = self.dice
        dice.animationFinished.connect(lambda: QTimer.singleShot(380, lambda: self._finish_roll(req, vals)))
        dice.animate_to(vals)

    def _use_typed(self, req: Roll):
        if self._busy or self.typed is None:
            return
        try:
            vals = [int(x) for x in self.typed.text().replace(",", " ").split()]
            req.validate(vals)
        except Exception as e:
            if self.error_label:
                self.error_label.setText(str(e))
            return
        self._busy = True
        self.dice.set_values(vals)
        QTimer.singleShot(250, lambda: self._finish_roll(req, vals))

    def _finish_roll(self, req, vals):
        if self.current is not req:
            return
        self.last_roll_text = f"{req.label}: <b>{' '.join(map(str, vals))}</b>"
        self._send(vals)

    # SelectDice ---------------------------------------------------------
    def _build_select(self, req: SelectDice):
        kantyi = req.kind == "kantyi"
        self._label(req.label, bold=True)
        if kantyi:
            self._label("Click the 1s and 2s you want to reroll (the other dice are fixed), or keep them as rolled.",
                        sub=True)
        else:
            self._label("Click the dice you want to reroll. A <b style='color:#a8321f'>1</b> is a WILD.", sub=True)
        self.dice = DiceRow(64)
        self.dice.set_values(req.dice, selectable=True, wild_ones=not kantyi, allowed=req.allowed)
        self._lay.addWidget(self.dice)
        if not kantyi:
            self._label(self._preview_html([d for d in req.dice if d != 1], list(req.dice).count(1)),
                        sub=True)
        row = QHBoxLayout()
        reroll = QPushButton("Reroll selected")
        reroll.setObjectName("primary")
        reroll.setEnabled(False)
        keep = QPushButton("Keep dice as rolled   (Enter)" if kantyi else "Keep all dice   (Enter)")
        sel_all = QPushButton("Select all 1s and 2s" if kantyi else "Select all")
        pickable = list(req.allowed) if kantyi else list(range(len(req.dice)))
        self.dice.toggled.connect(lambda _i: (reroll.setEnabled(bool(self.dice.selected)),
                                              reroll.setText(f"Reroll {len(self.dice.selected)} selected")))
        reroll.clicked.connect(lambda: self._send(sorted(self.dice.selected)))
        keep.clicked.connect(lambda: self._send([]))

        def all_():
            self.dice.selected = set(pickable)
            self.dice.update()
            reroll.setEnabled(True)
            reroll.setText(f"Reroll {len(pickable)} selected")
        sel_all.clicked.connect(all_)
        for b in (reroll, keep, sel_all):
            row.addWidget(b)
        row.addStretch(1)
        self._lay.addLayout(row)
        self._primary = keep
        self._error()

    # AssignWilds ---------------------------------------------------------
    def _build_wilds(self, req: AssignWilds):
        self._label(req.label, bold=True)
        cur = ", ".join(f"{k}: {v}" for k, v in sorted(req.current.items())) or "none"
        self._label(f"Dice already showing — {cur}", sub=True)
        groups, chosen = [], {}
        confirm = QPushButton("Confirm")
        confirm.setObjectName("primary")
        confirm.setEnabled(False)
        summary = QLabel("")
        summary.setObjectName("sub")
        natural = [k for k, v in req.current.items() for _ in range(v)]
        preview = QLabel(self._preview_html(natural, req.count, None, "With your dice so far, today you will roll:"))
        preview.setTextFormat(Qt.RichText)
        preview.setWordWrap(True)
        preview.setObjectName("sub")
        for i in range(req.count):
            row = QHBoxLayout()
            row.addWidget(QLabel(f"WILD #{i + 1} becomes:"))
            grp = QButtonGroup(self)
            grp.setExclusive(True)
            for t in req.targets:
                b = QPushButton(str(t))
                b.setCheckable(True)
                b.setFixedWidth(52)
                grp.addButton(b, t)
                row.addWidget(b)
            row.addStretch(1)
            groups.append(grp)
            self._lay.addLayout(row)

            def on(_b, i=i, grp=grp):
                chosen[i] = grp.checkedId()
                for b in grp.buttons():
                    b.setText(("✓ " if b.isChecked() else "") + str(grp.id(b)))
                confirm.setEnabled(len(chosen) == req.count)
                summary.setText("Chosen: " + ", ".join(f"WILD #{j + 1} → {chosen[j]}" for j in sorted(chosen)))
                left = req.count - len(chosen)
                preview.setText(self._preview_html(natural, left, list(chosen.values()), "With these choices, today you will roll:"))
            grp.buttonClicked.connect(on)
        confirm.clicked.connect(lambda: self._send([chosen[i] for i in range(req.count)]))
        self._lay.addWidget(summary)
        self._lay.addWidget(preview)
        self._lay.addWidget(confirm)
        self._error()

    # Choice -------------------------------------------------------------
    def _build_choice(self, req: Choice):
        if req.kind == "roll_decision":
            ctx = req.context
            self._label("Result of your roll", bold=True)
            if ctx.get("dice"):
                d = DiceRow(48)
                d.set_values(ctx["dice"])
                self._lay.addWidget(d)
            self._label(req.prompt)
        else:
            self._label(req.prompt, bold=True)
            if any(o.hex for o in req.options):
                self._label("Click a highlighted hex on the map, or use the buttons.", sub=True)
        first = True
        for o in req.options:
            _, _, text = self.ctl.describe_option(req, o)
            b = HoverButton(text)
            b.setStyleSheet("text-align:left; padding:6px 10px;")
            if req.kind == "roll_decision" and o.id == "accept":
                b.setObjectName("primary")
                self._primary = b
                b.setText(text + "   (Enter)")
            b.clicked.connect(lambda _=False, oid=o.id: self._send(oid))
            hexes = list(o.hexes) or ([o.hex] if o.hex else [])
            if o.hexes:
                b.hovered.connect(lambda on, hx=hexes: self.previewHexes.emit(hx if on else []))
            self._lay.addWidget(b)
            first = False
        self._error()

    # Journal ------------------------------------------------------------
    def _build_journal(self, req: Journal):
        self._label("Journal entry (optional)", bold=True)
        self._label("A line or two about what happened today. It goes into the log and the exported journal.", sub=True)
        box = QPlainTextEdit()
        box.setFixedHeight(90)
        box.setPlaceholderText("We finally left the mountains...")
        self._lay.addWidget(box)
        row = QHBoxLayout()
        ok = QPushButton("Save entry and end the day")
        ok.setObjectName("primary")
        ok.clicked.connect(lambda: self._send(box.toPlainText().strip()))
        skip = QPushButton("Skip")
        skip.clicked.connect(lambda: self._send(""))
        row.addWidget(ok)
        row.addWidget(skip)
        row.addStretch(1)
        self._lay.addLayout(row)
        self._error()
        self._primary = None
        box.setFocus()

    # Notice -------------------------------------------------------------
    def _build_notice(self, req: Notice):
        head = {"victory": "You made it!", "defeat": "The expedition is lost"}.get(req.kind, "Notice")
        self._label(head, bold=True)
        self._label(req.text.replace("\n", "<br>"))
        ok = QPushButton("Continue")
        ok.setObjectName("primary")
        ok.clicked.connect(lambda: self._send(None))
        self._lay.addWidget(ok)
        self._primary = ok
        self._error()
