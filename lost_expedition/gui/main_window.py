"""The main window."""
from __future__ import annotations

from html import escape
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QGuiApplication, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
                               QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QSplitter, QTextBrowser,
                               QVBoxLayout, QWidget)

from .. import guide
from ..engine import describe_row
from ..requests import Choice, Notice
from . import assets, theme
from .actions import ActionPanel
from .board_view import BoardView
from .toast import ResultToast
from .controller import Controller, autosave_path
from .help_dialog import HelpDialog
from .panels import LogView, TrackerPanel, header_text


class FinalScoreDialog(QDialog):
    def __init__(self, ctl: Controller, notice: Notice, parent=None):
        super().__init__(parent)
        st = ctl.state
        won = notice.kind == "victory"
        self.setWindowTitle("Victory!" if won else "The expedition is lost")
        self.new_game = False
        lay = QVBoxLayout(self)
        head = QLabel("You reached the ship!" if won else "The expedition has failed")
        head.setObjectName("header")
        lay.addWidget(head)
        body = QLabel(escape(notice.text).replace("\n", "<br>"))
        body.setWordWrap(True)
        lay.addWidget(body)
        mapped = ctl.session.engine.mapped_count()
        rows = [("Days used", f"{st.turn} of {ctl.rules.max_turns}"),
                ("Conquistadors alive", str(st.conquistadors)),
                ("Hexes mapped", str(mapped)),
                ("Natural wonders", str(st.natural_wonders)),
                ("Final score", f"<b>{st.score}</b>" if won else f"{st.score} (no victory bonus)")]
        t = "".join(f"<tr><td style='padding-right:18px'>{a}</td><td>{b}</td></tr>" for a, b in rows)
        tbl = QLabel(f"<table>{t}</table>")
        lay.addWidget(tbl)
        btns = QHBoxLayout()
        new = QPushButton("New game")
        new.setObjectName("primary")
        close = QPushButton("Close")
        new.clicked.connect(self._new)
        close.clicked.connect(self.accept)
        btns.addStretch(1)
        btns.addWidget(new)
        btns.addWidget(close)
        lay.addLayout(btns)
        self.setMinimumWidth(420)

    def _new(self):
        self.new_game = True
        self.accept()


class MainWindow(QMainWindow):
    def __init__(self, controller: Controller, board_pixmap: QPixmap, origin: tuple[int, int] = (0, 0)):
        super().__init__()
        self.ctl = controller
        self.setStyleSheet(theme.STYLE)
        self.resize(1560, 980)
        self._last_notice = None
        self._log_game_id = None

        board = controller.board
        self.board_view = BoardView(board, board_pixmap, assets.load_terrain_pixmaps(), assets.load_illustrated_pixmaps(), origin,
                                    assets.load_illustrated_map() if origin == assets.MAP_ORIGIN else None,
                                    assets.load_vintage_pixmaps(),
                                    assets.load_vintage_map() if origin == assets.MAP_ORIGIN else None)
        self.board_view.set_style(assets.graphics_style())
        self.toast = ResultToast(self, assets.load_illustrated_pixmaps())
        self.toast.anchor = self.board_view
        self.popup_mode = assets.popup_mode()
        self.toast.duration_ms = assets.popup_seconds() * 1000
        self.toast.explain_enabled = assets.popup_explain()
        icons = assets.load_tracker_icons()
        self.header = QLabel()
        self.header.setObjectName("header")
        self.subheader = QLabel()
        self.subheader.setObjectName("sub")
        self.headsup = QLabel()
        self.headsup.setTextFormat(Qt.RichText)
        self.headsup.setWordWrap(True)
        self.headsup.setStyleSheet("background:#efe8cf; border:1px solid #b9b19b; border-radius:4px; padding:4px 6px;")
        self.help_dlg = None
        self.trackers = TrackerPanel(icons)
        self.actions = ActionPanel(controller)
        self.log = LogView()

        root = QWidget()
        root.setObjectName("root")
        lay = QVBoxLayout(root)
        lay.setContentsMargins(6, 6, 6, 4)
        top = QVBoxLayout()
        top.addWidget(self.header)
        top.addWidget(self.subheader)
        top.addWidget(self.headsup)
        lay.addLayout(top)

        split = QSplitter(Qt.Vertical)
        split.addWidget(self.board_view)
        bottom = QWidget()
        bl = QHBoxLayout(bottom)
        bl.setContentsMargins(0, 0, 0, 0)
        self.trackers.setMinimumWidth(330)
        self.trackers.setMaximumWidth(400)
        bl.addWidget(self.trackers, 3)
        bl.addWidget(self.actions, 5)
        bl.addWidget(self.log, 4)
        split.addWidget(bottom)
        split.setStretchFactor(0, 5)
        split.setStretchFactor(1, 4)
        split.setSizes([520, 360])
        lay.addWidget(split, 1)
        self.setCentralWidget(root)
        self.hex_label = QLabel("")
        self.statusBar().addWidget(self.hex_label, 1)
        self.seed_label = QLabel("")
        self.statusBar().addPermanentWidget(self.seed_label)

        self._make_menus()
        self._wire()
        for key in (Qt.Key_Return, Qt.Key_Enter):
            sc = QShortcut(key, self)
            sc.activated.connect(self._enter_shortcut)
        QShortcut(Qt.Key_Space, self).activated.connect(self._space_shortcut)
        QShortcut(Qt.Key_Escape, self).activated.connect(self._escape_shortcut)
        self.refresh(reset_log=True)
        QTimer.singleShot(0, self.board_view.fit_map)

    # -- setup -----------------------------------------------------------
    def _act(self, menu, text, slot, shortcut=None, checkable=False, checked=False):
        a = QAction(text, self)
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
        if checkable:
            a.setCheckable(True)
            a.setChecked(checked)
            a.toggled.connect(slot)
        else:
            a.triggered.connect(lambda _=False: slot())
        menu.addAction(a)
        return a

    def _make_menus(self):
        mb = self.menuBar()
        g = mb.addMenu("&Game")
        self._act(g, "&New game…", self.new_game, "Ctrl+N")
        self._act(g, "&Open…", self.open_file, "Ctrl+O")
        self._act(g, "&Save", self.save, "Ctrl+S")
        self._act(g, "Save &as…", self.save_as, "Ctrl+Shift+S")
        g.addSeparator()
        self._act(g, "&Export log and journal…", self.export_log)
        g.addSeparator()
        self._act(g, "&Quit", self.close, "Ctrl+Q")
        e = mb.addMenu("&Edit")
        self.undo_act = self._act(e, "&Undo last step", self.ctl.undo, "Ctrl+Z")
        self.undo_day_act = self._act(e, "Undo to start of &day", self.ctl.undo_day, "Ctrl+Shift+Z")
        v = mb.addMenu("&View")
        self._act(v, "&Fit map", self.board_view.fit_map, "F")
        gs = v.addMenu("&Graphics style")
        self.style_group = QActionGroup(self)
        self.style_group.setExclusive(True)
        self.style_actions = {}
        cur = assets.graphics_style()
        for key, label in (("classic", "&Classic pencil sketches"), ("illustrated", "&Illustrated"),
                           ("vintage", "&Vintage inked chart")):
            a = QAction(label, self)
            a.setCheckable(True)
            a.setChecked(key == cur)
            a.triggered.connect(lambda _=False, k=key: self.set_graphics_style(k))
            self.style_group.addAction(a)
            gs.addAction(a)
            self.style_actions[key] = a
        pm = v.addMenu("&Result pop-ups")
        self.popup_group = QActionGroup(self)
        self.popup_group.setExclusive(True)
        self.popup_actions = {}
        self.explain_act = QAction("Explain what each result &means", self)
        self.explain_act.setCheckable(True)
        self.explain_act.setChecked(assets.popup_explain())
        self.explain_act.toggled.connect(self.set_popup_explain)
        pm.addAction(self.explain_act)
        pm.addSeparator()
        for key, label in (("rolls", "Die &rolls and events"), ("all", "&Everything (also moves, camping, rations)"),
                           ("off", "&Off")):
            a = QAction(label, self)
            a.setCheckable(True)
            a.setChecked(key == self.popup_mode)
            a.triggered.connect(lambda _=False, k=key: self.set_popup_mode(k))
            self.popup_group.addAction(a)
            pm.addAction(a)
            self.popup_actions[key] = a
        pm.addSeparator()
        self.secs_group = QActionGroup(self)
        self.secs_group.setExclusive(True)
        self.secs_actions = {}
        for secs in (3, 5, 8, 12):
            a = QAction(f"Stay for {secs} seconds", self)
            a.setCheckable(True)
            a.setChecked(secs == assets.popup_seconds())
            a.triggered.connect(lambda _=False, n=secs: self.set_popup_seconds(n))
            self.secs_group.addAction(a)
            pm.addAction(a)
            self.secs_actions[secs] = a
        self._act(v, "Terrain &tints", self.board_view.set_tint, checkable=True, checked=True)
        self._act(v, "Hex &coordinates (debug)", self.board_view.set_coords, checkable=True)
        self.auto_act = self._act(v, "&Auto-roll dice", self._set_auto, "A", checkable=True)
        v.addSeparator()
        self._act(v, "&Reference tables…", self.show_tables, "F3")
        h = mb.addMenu("&Help")
        self._act(h, "&How to play (the rules)", lambda: self.open_guide("goal"), "F1")
        self._act(h, "&What should I do now?", self.guide_for_now, "F2")
        self._act(h, "How not to make a &mistake", lambda: self.open_guide("mistakes"))
        self._act(h, "The five &tables (what each roll does)", lambda: self.open_guide("tables"))
        self._act(h, "&Reference tables…", self.show_tables)
        self.headsup_act = self._act(h, "Show the &Heads-up box", self._toggle_headsup, checkable=True,
                                     checked=assets.settings().value("headsup", True, type=bool))
        h.addSeparator()
        self._act(h, "&About", self.about)

    def _wire(self):
        self.ctl.changed.connect(self.refresh)
        self.ctl.eventsReady.connect(self._on_events)
        self.ctl.eventsReset.connect(self.toast.dismiss_all)
        self.actions.hold = lambda: self.toast.active          # no auto-roll while a result is on screen
        self.actions.answered.connect(self.ctl.answer)
        self.actions.previewHexes.connect(self.board_view.set_preview)
        self.trackers.adjust.connect(self.ctl.override)
        self.board_view.hexClicked.connect(self._hex_clicked)
        self.board_view.hexHovered.connect(self._hex_hovered)

    # -- help ---------------------------------------------------------------
    def maybe_welcome(self):
        """First launch only: offer the guide to a first-time player."""
        cfg = assets.settings()
        if cfg.value("welcome_seen", False, type=bool):
            return
        cfg.setValue("welcome_seen", True)
        box = QMessageBox(self)
        box.setWindowTitle("Welcome to 1572: The Lost Expedition")
        box.setIcon(QMessageBox.Question)
        box.setText("<b>New to the game?</b>")
        box.setInformativeText("A short guide explains what you need to win, what each phase does, and how to avoid the common mistakes. "
                               "You can open it any time from the Help menu (F1).")
        yes = box.addButton("Show me how to play", QMessageBox.AcceptRole)
        box.addButton("I know the game", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is yes:
            self.open_guide("goal")

    def open_guide(self, section: str = "goal"):
        if self.help_dlg is None:
            self.help_dlg = HelpDialog(self)
        self.help_dlg.show_section(section)

    def guide_for_now(self):
        self.open_guide(guide.PHASE_SECTION.get(self.ctl.state.phase, "goal"))

    def _toggle_headsup(self, on=None):
        assets.settings().setValue("headsup", self.headsup_act.isChecked())
        self._refresh_headsup()

    def _refresh_headsup(self):
        if not self.headsup_act.isChecked():
            self.headsup.setVisible(False)
            return
        icons = {"warn": ("⚠", theme.RED), "note": ("ℹ", "#6b4a1f")}
        parts = []
        for level, text in guide.advice(self.ctl.state, self.ctl.rules, self.ctl.board):
            if level == "goal":
                parts.append(f"<b>{escape(text)}</b>")
            else:
                ic, col = icons[level]
                parts.append(f"<span style='color:{col}'>{ic} {escape(text)}</span>")
        parts.append("<span style='color:#7a7466; font-size:9pt'>F1: how to play · F2: help for this step · F3: tables</span>")
        self.headsup.setText("<br>".join(parts))
        self.headsup.setVisible(True)

    # -- refresh ------------------------------------------------------------
    def refresh(self, reset_log: bool = False):
        st, req = self.ctl.state, self.ctl.request
        h, sub = header_text(st, self.ctl.rules, self.ctl.board)
        self.header.setText(h)
        self.subheader.setText(sub)
        self._refresh_headsup()
        self.setWindowTitle(f"1572: The Lost Expedition — Day {st.turn}")
        self.trackers.refresh(st, self.ctl.tables, enabled=req is not None, changes=self.ctl.changes)
        self.board_view.set_state(st)
        hl = {}
        if isinstance(req, Choice):
            for o in req.options:
                if o.hex and not o.hexes:
                    t, s, _ = self.ctl.describe_option(req, o)
                    hl[o.hex] = (t, s)
        self.board_view.set_highlights(hl)
        self.actions.show_request(req)
        self.log.refresh(st.log, reset=reset_log or self._log_game_id is not id(self.ctl.session))
        self._log_game_id = id(self.ctl.session)
        self.undo_act.setEnabled(self.ctl.session.can_undo())
        self.undo_day_act.setEnabled(self.ctl.session.can_undo())
        self.seed_label.setText(f"Dice seed {self.ctl.seed}")
        if isinstance(req, Notice) and req.kind in ("victory", "defeat") and self._last_notice is not req:
            self._last_notice = req
            QTimer.singleShot(250, lambda r=req: self._final_dialog(r))

    def _final_dialog(self, notice):
        if self.ctl.request is not notice:
            return
        dlg = FinalScoreDialog(self.ctl, notice, self)
        dlg.exec()
        if dlg.new_game:
            self.new_game()

    # -- interaction --------------------------------------------------------------
    def _typing(self) -> bool:
        return isinstance(QApplication.focusWidget(), (QLineEdit, QPlainTextEdit, QTextBrowser))

    def _primary_shortcut(self):
        if not self._typing():
            self.actions.primary_action()

    def _space_shortcut(self):
        """Space closes the result pop-up if one is showing; otherwise it does the obvious thing (roll, confirm)."""
        if self._typing():
            return
        if self.toast.active:
            self.toast.dismiss()
        else:
            self.actions.primary_action()

    def _enter_shortcut(self):
        """Enter closes every pop-up and goes straight on."""
        if self._typing():
            return
        self.toast.dismiss_all()
        self.actions.primary_action()

    def _escape_shortcut(self):
        self.toast.dismiss_all()

    def _on_events(self, events):
        if self.popup_mode == "off":
            return
        if self.popup_mode == "rolls":
            events = [e for e in events if not e.minor]
        if events:
            self.toast.show_events(events)

    def set_popup_mode(self, mode: str):
        self.popup_mode = mode
        self.popup_actions[mode].setChecked(True)
        assets.remember_popup_mode(mode)
        if mode == "off":
            self.toast.dismiss_all()

    def set_popup_explain(self, on: bool):
        self.toast.explain_enabled = bool(on)
        assets.remember_popup_explain(bool(on))

    def set_popup_seconds(self, secs: int):
        self.toast.duration_ms = secs * 1000
        self.secs_actions[secs].setChecked(True)
        assets.remember_popup_seconds(secs)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.toast.active:
            self.toast.place()

    def _hex_clicked(self, h: str):
        req = self.ctl.request
        if isinstance(req, Choice):
            matches = [o for o in req.options if o.hex == h and not o.hexes]
            if len(matches) == 1:
                self.ctl.answer(matches[0].id)

    def _hex_hovered(self, h):
        self.hex_label.setText(self.ctl.hex_info(h) if h else "")

    def set_graphics_style(self, style: str):
        self.board_view.set_style(style)
        self.style_actions[style].setChecked(True)
        assets.remember_graphics_style(style)

    def _set_auto(self, on: bool):
        self.ctl.auto_roll = on
        self.actions.show_request(self.ctl.request)

    # -- game / files ----------------------------------------------------------------
    def new_game(self):
        text, ok = QInputDialog.getText(self, "New game", "Dice seed (leave blank for a random game):")
        if not ok:
            return
        seed = None
        if text.strip():
            try:
                seed = int(text.strip())
            except ValueError:
                seed = abs(hash(text.strip())) % (10 ** 9)
        self.ctl.new_game(seed)

    def _dir(self) -> str:
        return assets.settings().value("last_dir", str(Path.home()))

    def _remember_dir(self, p: str):
        assets.settings().setValue("last_dir", str(Path(p).parent))

    def open_file(self):
        p, _ = QFileDialog.getOpenFileName(self, "Open saved game", self._dir(), "Saved games (*.json)")
        if not p:
            return
        try:
            self.ctl.load_file(p)
            self._remember_dir(p)
        except Exception as e:
            QMessageBox.warning(self, "Could not open", str(e))

    def save(self):
        if self.ctl.path is None:
            return self.save_as()
        self.ctl.save_file(self.ctl.path)
        self.statusBar().showMessage(f"Saved to {self.ctl.path}", 4000)

    def save_as(self):
        p, _ = QFileDialog.getSaveFileName(self, "Save game", str(Path(self._dir()) / "savegame.json"),
                                           "Saved games (*.json)")
        if p:
            self.ctl.save_file(p)
            self._remember_dir(p)
            self.statusBar().showMessage(f"Saved to {p}", 4000)

    def export_log(self):
        p, _ = QFileDialog.getSaveFileName(self, "Export log", str(Path(self._dir()) / "expedition-log.txt"),
                                           "Text files (*.txt)")
        if not p:
            return
        lines = []
        for e in self.ctl.state.log:
            if e.kind == "turn":
                lines.append("")
            lines.append(("✎ " if e.kind == "journal" else "") + e.text)
        Path(p).write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
        self.statusBar().showMessage(f"Log exported to {p}", 4000)

    def show_tables(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Reference tables")
        dlg.resize(760, 720)
        lay = QVBoxLayout(dlg)
        tb = QTextBrowser()
        t = self.ctl.tables
        html = []
        for key, tab in t.tables.items():
            rows = "".join(f"<tr><td style='padding-right:14px'><b>{r.label}</b></td><td>{escape(describe_row(r))}</td></tr>"
                           for r in tab.rows)
            html.append(f"<h3>{escape(tab.title)}</h3><table>{rows}</table>")
        html.append("<h3>Expedition types (Planning die 1-6)</h3><table>" + "".join(
            f"<tr><td style='padding-right:14px'><b>{k}. {escape(v['name'])}</b></td><td>{escape(v['text'])}</td></tr>"
            for k, v in t.expedition_types.items()) + "</table>")
        html.append("<h3>Morale by direction of travel</h3><table>" + "".join(
            f"<tr><td style='padding-right:14px'><b>{k}</b></td><td>{v:+d}</td></tr>"
            for k, v in t.morale_by_direction.items()) + "</table>")
        tb.setHtml("".join(html))
        lay.addWidget(tb)
        dlg.exec()

    def about(self):
        QMessageBox.about(self, "About", "1572: The Lost Expedition — solo companion app.\n\n"
                          "A fan-made play aid for the print-and-play game by Mike Heiman, "
                          "published with his permission. Not an official product.")
