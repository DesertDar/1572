"""Headless GUI tests (skipped when PySide6 is not installed)."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtGui import QColor, QPixmap  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

from lost_expedition.drivers import PolicyDriver  # noqa: E402
from lost_expedition.gui import main_window as mw  # noqa: E402
from lost_expedition.gui.controller import Controller  # noqa: E402
from lost_expedition.requests import (AssignWilds, Choice, Journal, Notice, Roll, SelectDice)  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def blank_board():
    pm = QPixmap(3300, 2550)
    pm.fill(QColor("white"))
    return pm


@pytest.fixture
def win(app):
    ctl = Controller(seed=1, autosave=False)
    w = mw.MainWindow(ctl, blank_board())
    w.show()
    yield w
    w.close()


def buttons(w):
    return w.actions.findChildren(QPushButton)


def test_window_builds_and_renders(win):
    assert "Roll" in win.actions.current.label
    img = win.grab()
    assert not img.isNull()


def test_every_request_type_renders_during_a_full_game(win):
    """Drive a whole game through the controller; every change rebuilds the panel and repaints the map."""
    ctl = win.ctl
    drv = PolicyDriver(seed=4)
    seen = set()
    n = 0
    while ctl.request is not None and n < 4000:
        seen.add(type(ctl.request).__name__)
        assert ctl.answer(drv.respond(ctl.session, ctl.request)) is None
        if n % 25 == 0:
            win.grab()
        n += 1
    assert ctl.session.finished
    assert {"Roll", "Choice", "Journal"} <= seen


def test_typed_dice_roll_answers_the_request(win):
    ctl = win.ctl
    assert isinstance(ctl.request, Roll)
    win.actions.typed.setText("4")
    win.actions._use_typed(ctl.request)
    QTest.qWait(450)
    assert ctl.session.history == [[4]]
    assert ctl.state.expedition == 4


def test_typed_dice_rejects_bad_input(win):
    win.actions.typed.setText("9")
    win.actions._use_typed(win.ctl.request)
    assert win.actions.error_label.text()
    assert win.ctl.session.history == []


def test_animated_roll(win):
    win.actions.primary_action()
    QTest.qWait(1600)
    assert len(win.ctl.session.history) == 1


def _advance_to(win, pred, limit=3000):
    ctl, drv = win.ctl, PolicyDriver(seed=9)
    for _ in range(limit):
        if ctl.request is None or pred(ctl.request):
            return ctl.request
        ctl.answer(drv.respond(ctl.session, ctl.request))
    raise AssertionError("never reached")


def test_clicking_a_highlighted_hex_answers_the_choice(win):
    req = _advance_to(win, lambda r: isinstance(r, Choice) and r.kind == "mapping_hex")
    target = req.options[0]
    assert target.hex in win.board_view.overlay.highlights
    before = len(win.ctl.session.history)
    win._hex_clicked(target.hex)
    assert len(win.ctl.session.history) == before + 1
    assert isinstance(win.ctl.request, Roll)          # next comes the terrain roll for that hex
    win.ctl.answer([4] * win.ctl.request.count if win.ctl.request.count == 1 else [2, 2])
    assert target.hex in win.ctl.state.terrain


def test_clicking_other_hexes_does_nothing(win):
    req = _advance_to(win, lambda r: isinstance(r, Choice) and r.kind == "mapping_hex")
    before = len(win.ctl.session.history)
    win._hex_clicked("14,6")
    assert len(win.ctl.session.history) == before


def test_undo_and_override_buttons(win):
    ctl = win.ctl
    _advance_to(win, lambda r: isinstance(r, Choice) and r.kind == "roll_decision")
    food = ctl.state.food
    plus = [b for b in win.trackers.findChildren(QPushButton) if b.text() == "−"]
    assert plus
    win.trackers.minus["food"].click()
    assert ctl.state.food == food - 1
    ctl.undo()                         # removes the override
    assert ctl.state.food == food
    n = len(ctl.session.history)
    ctl.undo()
    assert len(ctl.session.history) == n - 1


def test_save_and_load_roundtrip(win, tmp_path):
    _advance_to(win, lambda r: isinstance(r, Choice) and r.kind == "roll_decision")
    win.ctl.override("morale", -4)
    p = tmp_path / "s.json"
    win.ctl.save_file(p)
    other = Controller(seed=5, autosave=False)
    other.load_file(p)
    assert other.state.morale == win.ctl.state.morale == 2
    assert other.session.history == win.ctl.session.history


def test_final_dialog_shown_at_game_end(win, monkeypatch):
    shown = []
    monkeypatch.setattr(mw.FinalScoreDialog, "exec", lambda self: shown.append(self.windowTitle()) or 0)
    ctl, drv = win.ctl, PolicyDriver(seed=4)
    while not isinstance(ctl.request, Notice):
        ctl.answer(drv.respond(ctl.session, ctl.request))
    QTest.qWait(500)
    assert len(shown) == 1


def test_lagos_preview_signal(win):
    # buttons for multi-hex options emit a preview on hover; just check the panel wiring exists
    got = []
    win.actions.previewHexes.connect(got.append)
    win.actions.previewHexes.emit(["1,1"])
    assert got == [["1,1"]]


# ---- reported bugs ---------------------------------------------------------
def test_wild_choice_is_visibly_marked(win):
    ctl = win.ctl
    drv = PolicyDriver(seed=2)
    while not isinstance(ctl.request, AssignWilds):
        ctl.answer(drv.respond(ctl.session, ctl.request))
    req = ctl.request
    checkable = [b for b in buttons(win) if b.isCheckable()]
    assert len(checkable) == req.count * len(req.targets)
    by_text = {b.text(): b for b in checkable[:len(req.targets)]}     # the first WILD's row
    assert set(by_text) == {str(t) for t in req.targets}
    confirm = [b for b in buttons(win) if b.text() == "Confirm"][0]
    assert not confirm.isEnabled()
    by_text["4"].click()
    assert by_text["4"].text() == "✓ 4" and by_text["4"].isChecked()
    assert by_text["3"].text() == "3"
    by_text["5"].click()           # changing your mind moves the mark
    assert by_text["5"].text() == "✓ 5" and by_text["4"].text() == "4"
    labels = " ".join(l.text() for l in win.actions.findChildren(type(win.header)))
    assert "WILD #1 → 5" in labels


def test_hunting_food_and_ration_are_both_reported(app):
    """Hunting adds Food and the ration takes 1 in the same step; the change chips must show both."""
    from lost_expedition.gui.controller import summarize_changes
    ctl = Controller(seed=1, autosave=False)
    drv = PolicyDriver(seed=6)
    found = 0
    while ctl.request is not None:
        n0 = len(ctl.state.log)
        food_before = ctl.state.food
        ctl.answer(drv.respond(ctl.session, ctl.request))
        new = ctl.state.log[n0:]
        hunted = any(e.kind == "roll" and e.text.startswith("Hunting") for e in new) and \
            any(e.kind == "effect" and e.text.startswith("Food") and "(ration)" not in e.text for e in new)
        ate = any(e.text.endswith("(ration)") for e in new)
        if hunted and ate:
            ch = ctl.changes.get("food", [])
            assert any(d > 0 for d, _ in ch) or any(d == 0 for d, _ in ch), ch
            assert any(d < 0 for d, why in ch if "ration" in why), ch
            net = sum(d for d, _ in ch)
            assert ctl.state.food == food_before + net
            found += 1
    assert found > 3


def test_changes_cleared_by_undo(app):
    ctl = Controller(seed=1, autosave=False)
    drv = PolicyDriver(seed=6)
    for _ in range(40):
        ctl.answer(drv.respond(ctl.session, ctl.request))
    ctl.undo()
    assert ctl.changes == {}


def test_tracker_chip_is_shown(win):
    ctl = win.ctl
    drv = PolicyDriver(seed=6)
    for _ in range(300):
        ctl.answer(drv.respond(ctl.session, ctl.request))
        if ctl.changes.get("food"):
            break
    assert win.trackers.chips["food"].text()
    assert not win.trackers.chips["food"].isHidden()


# ---- graphics styles -----------------------------------------------------------
def test_illustrated_assets_cover_everything(win):
    from lost_expedition.gui import assets
    pix = assets.load_illustrated_pixmaps()
    needed = {"mountains", "hills", "forest", "plains", "jungle", "swamp", "lake", "village", "peaceful", "empire",
              "cataract"} | {"interest_" + k for k in win.ctl.tables.interests}
    assert needed <= set(pix), needed - set(pix)
    assert all(not p.isNull() and p.width() > 20 for p in pix.values())
    classic = assets.load_terrain_pixmaps()
    assert {"mountains", "hills", "forest", "plains", "jungle", "swamp", "lake"} <= set(classic)


def test_vintage_assets_cover_everything(win):
    from lost_expedition.gui import assets
    pix = assets.load_vintage_pixmaps()
    needed = {"mountains", "hills", "forest", "plains", "jungle", "swamp", "lake", "village", "peaceful", "empire",
              "cataract", "event_interest"} | {"interest_" + k for k in win.ctl.tables.interests}
    assert needed <= set(pix), needed - set(pix)
    ill = assets.load_illustrated_pixmaps()
    for k in needed - {"event_interest"}:                    # same proportions as the illustrated set: layout code is shared
        a, b = pix[k], ill[k]
        assert abs(a.width() / a.height() - b.width() / b.height()) < 0.02, k


def test_graphics_style_menu_switches_and_remembers(win, monkeypatch):
    from lost_expedition.gui import assets
    saved = []
    monkeypatch.setattr(assets, "remember_graphics_style", saved.append)
    assert set(win.style_actions) == {"classic", "illustrated", "vintage"}
    win.style_actions["illustrated"].trigger()
    assert win.board_view.overlay.style == "illustrated" and saved == ["illustrated"]
    win.style_actions["vintage"].trigger()
    assert win.board_view.overlay.style == "vintage" and saved == ["illustrated", "vintage"]
    win.style_actions["classic"].trigger()
    assert win.board_view.overlay.style == "classic" and saved == ["illustrated", "vintage", "classic"]
    assert win.style_actions["classic"].isChecked() and not win.style_actions["vintage"].isChecked()


@pytest.mark.parametrize("style", ["classic", "illustrated", "vintage"])
def test_every_style_renders_a_whole_game(win, monkeypatch, style):
    from lost_expedition.gui import assets
    monkeypatch.setattr(assets, "remember_graphics_style", lambda s: None)
    win.set_graphics_style(style)
    ctl, drv = win.ctl, PolicyDriver(seed=8)
    n = 0
    while ctl.request is not None and n < 4000:
        ctl.answer(drv.respond(ctl.session, ctl.request))
        if n % 40 == 0:
            assert not win.board_view.grab().isNull()
        n += 1
    st = ctl.state
    assert st.terrain and st.route          # something was drawn on


def test_map_only_background(app):
    from lost_expedition.gui import assets
    mb = assets.load_map_background()
    assert mb is not None, "map_background.jpg should ship with the app"
    pix, origin = mb
    assert origin == assets.MAP_ORIGIN and pix.width() == 3300
    ctl = Controller(seed=1, autosave=False)
    w = mw.MainWindow(ctl, pix, origin)
    w.show()
    try:
        r = w.board_view.sceneRect()
        assert (r.x(), r.y(), r.width(), r.height()) == (0, origin[1], pix.width(), pix.height())
        # every hex centre must lie inside the cropped map
        for hid in ctl.board.hexes:
            cx, cy = ctl.board.center(hid)
            assert r.contains(cx, cy), hid
            for px, py in ctl.board.polygon(hid):
                assert r.adjusted(-2, -2, 2, 2).contains(px, py), (hid, px, py)
    finally:
        w.close()


# ---- result pop-up ------------------------------------------------------------------------------------------------
from PySide6.QtCore import Qt  # noqa: E402

from lost_expedition.gui.events import Event  # noqa: E402


def press(win, key):
    """Send a key to the window the way a player would (window shortcuts only fire in the active window)."""
    for _ in range(5):
        win.raise_()
        win.activateWindow()
        if QTest.qWaitForWindowActive(win, 400) and win.isActiveWindow():
            break
    assert win.isActiveWindow(), "headless platform would not activate the window"
    QTest.keyClick(win, key)


def _ev(title="Hunting", headline="Food +1", **kw):
    return Event(icon="event_food", title=title, headline=headline, dice=[3, 4], roll_note="dice 3+4 = 7", **kw)


def test_toast_space_and_click_dismiss(win):
    win.toast.show_events([_ev()])
    assert win.toast.active and win.toast.headline.text() == "Food +1"
    press(win, Qt.Key_Space)
    assert not win.toast.active
    win.toast.show_events([_ev()])
    QTest.mouseClick(win.toast, Qt.LeftButton)
    assert not win.toast.active


def test_toast_space_does_not_also_roll(win):
    before = len(win.ctl.state.log)
    win.toast.show_events([_ev()])
    press(win, Qt.Key_Space)
    assert len(win.ctl.state.log) == before and not win.actions._busy       # only dismissed the pop-up
    press(win, Qt.Key_Space)                                        # nothing showing: now it rolls
    assert win.actions._busy or len(win.ctl.state.log) > before


def test_toast_times_out(win):
    win.toast.duration_ms = 150
    win.toast.show_events([_ev()])
    assert win.toast.active
    QTest.qWait(450)
    assert not win.toast.active


def test_toast_queue_and_escape(win):
    win.toast.duration_ms = 60000
    win.toast.show_events([_ev(headline="first"), _ev(headline="second"), _ev(headline="third")])
    assert win.toast.headline.text() == "first" and "2 more" in win.toast.footer.text()
    press(win, Qt.Key_Space)
    assert win.toast.headline.text() == "second"
    press(win, Qt.Key_Escape)                                       # Esc clears the whole queue
    assert not win.toast.active and not win.toast.queue


def test_toast_shows_changes_and_details(win):
    win.toast.show_events([_ev(details=["Draw a dot."], changes=[("food", 1, "hunting"), ("morale", 0, "x, already at max")])])
    assert win.toast.details.text() == "Draw a dot."
    html = win.toast.chips.text()
    assert "Food +1" in html and "Morale: already at max" in html


def test_pop_up_follows_game_events_and_modes(win, monkeypatch):
    monkeypatch.setattr(assets_mod(), "remember_popup_mode", lambda m: None)
    win.toast.duration_ms = 60000
    seen = []
    win.ctl.eventsReady.connect(lambda evs: seen.append((win.ctl.request, evs)))
    drv = PolicyDriver(seed=4)
    win.set_popup_mode("rolls")
    for _ in range(80):
        win.ctl.answer(drv.respond(win.ctl.session, win.ctl.request))
        if win.toast.active:
            break
    assert win.toast.active, "a table roll should have produced a pop-up"
    assert not win.toast.current.minor
    for req, evs in seen:                                    # never while a Musket / Diego decision is pending
        assert not (isinstance(req, Choice) and req.kind == "roll_decision")
    win.set_popup_mode("off")
    assert not win.toast.active                              # switching off closes it
    n = len(seen)
    for _ in range(30):
        win.ctl.answer(drv.respond(win.ctl.session, win.ctl.request))
    assert len(seen) > n and not win.toast.active            # events still computed, nothing shown


def test_minor_events_only_in_everything_mode(win, monkeypatch):
    monkeypatch.setattr(assets_mod(), "remember_popup_mode", lambda m: None)
    win.set_popup_mode("rolls")
    win._on_events([_ev(title="Rations", minor=True)])
    assert not win.toast.active
    win.set_popup_mode("all")
    win._on_events([_ev(title="Rations", minor=True)])
    assert win.toast.active


def test_undo_closes_pop_up(win, monkeypatch):
    monkeypatch.setattr(assets_mod(), "remember_popup_mode", lambda m: None)
    win.set_popup_mode("all")
    drv = PolicyDriver(seed=4)
    for _ in range(40):
        win.ctl.answer(drv.respond(win.ctl.session, win.ctl.request))
        if win.toast.active:
            break
    assert win.toast.active
    win.ctl.undo()
    assert not win.toast.active


def test_auto_roll_waits_for_the_pop_up(win):
    win.ctl.auto_roll = True
    req = win.ctl.request
    assert isinstance(req, Roll)
    win.toast.duration_ms = 60000
    win.toast.show_events([_ev()])
    win.actions._auto_fire(req)
    assert not win.actions._busy                              # held back
    win.toast.dismiss_all()
    win.actions._auto_fire(req)
    assert win.actions._busy                                  # now it rolls


def test_toast_stays_inside_window_and_over_the_map(win, app):
    win.resize(1500, 950)                                     # font sizes differ between PCs: give the pop-up room
    app.processEvents()
    win.toast.show_events([_ev(details=["a long line " * 12])])
    r, board = win.toast.geometry(), win.board_view.geometry()
    assert win.rect().contains(r)
    assert r.top() >= board.top() - 2 and r.bottom() <= win.height()


def assets_mod():
    from lost_expedition.gui import assets
    return assets


def test_illustrated_style_has_its_own_map(app):
    from lost_expedition.gui import assets
    pix, origin = assets.load_map_background()
    alt = assets.load_illustrated_map()
    assert alt is not None and alt.size() == pix.size(), "map_background_illustrated.jpg must match the classic crop"
    w = mw.MainWindow(Controller(seed=1, autosave=False), pix, origin)
    w.show()
    try:
        bv = w.board_view
        bv.set_style("illustrated")
        assert bv.overlay.alt_map and bv._bg.pixmap().cacheKey() == bv._illus_bg.cacheKey()
        bv.set_style("classic")
        assert not bv.overlay.alt_map and bv._bg.pixmap().cacheKey() == bv._classic_bg.cacheKey()
        # the whole-board fallback has no painted twin, so Illustrated just keeps the board image
        w2 = mw.MainWindow(Controller(seed=1, autosave=False), blank_board())
        w2.board_view.set_style("illustrated")
        assert not w2.board_view.overlay.alt_map
        w2.close()
    finally:
        w.close()


def test_vintage_style_has_its_own_map(app):
    from lost_expedition.gui import assets
    pix, origin = assets.load_map_background()
    alt = assets.load_vintage_map()
    assert alt is not None and alt.size() == pix.size(), "map_background_vintage.jpg must match the classic crop"
    w = mw.MainWindow(Controller(seed=1, autosave=False), pix, origin)
    w.show()
    try:
        bv = w.board_view
        bv.set_style("vintage")
        assert bv.overlay.alt_map and bv.overlay.fancy
        assert bv._bg.pixmap().cacheKey() == bv._vintage_bg.cacheKey()
        assert bv.overlay.illus is bv.overlay.sets["vintage"]
        bv.set_style("illustrated")
        assert bv._bg.pixmap().cacheKey() == bv._illus_bg.cacheKey()
        bv.set_style("classic")
        assert not bv.overlay.alt_map and bv._bg.pixmap().cacheKey() == bv._classic_bg.cacheKey()
        w2 = mw.MainWindow(Controller(seed=1, autosave=False), blank_board())     # full-board fallback: no painted twin
        w2.board_view.set_style("vintage")
        assert not w2.board_view.overlay.alt_map
        w2.close()
    finally:
        w.close()


def test_unknown_saved_style_falls_back_to_classic(monkeypatch):
    from lost_expedition.gui import assets
    assets.settings().setValue("graphics_style", "sepia-deluxe")
    assert assets.graphics_style() == "classic"
    assets.remember_graphics_style("vintage")
    assert assets.graphics_style() == "vintage"


def test_selftest_used_to_verify_the_packaged_build_passes(app, capsys):
    from lost_expedition.gui import app as gui_app, assets
    pix, origin = assets.load_map_background()
    assert gui_app._selftest(Controller(seed=1, autosave=False), pix, origin, app) == 0
    assert "selftest OK" in capsys.readouterr().out
    assert (assets.ASSET_DIR / "app_icon.png").is_file() and (assets.ASSET_DIR / "app_icon.ico").is_file()


def test_lagos_de_oro_mapping_highlights_hexes_next_to_any_lake_hex(win):
    """Bug: from a lake hex the options touch another lake hex, so direction(party_pos, hex) used to raise
    and the map got no highlights / clicks."""
    from helpers import Rig
    ctl = win.ctl
    ctl.answer([4])                                  # expedition roll
    st = ctl.state
    st.lake_groups.append(["0,0", "1,-1", "1,1"])    # the party starts on the lake hex 0,0
    st.terrain.update({"0,0": "lake", "1,-1": "lake", "1,1": "lake"})
    ctl.answer([2, 3, 3, 3, 3])
    ctl.answer([])
    rig, n = Rig(), 0
    while not (isinstance(ctl.request, Choice) and ctl.request.kind == "mapping_hex") and n < 400:
        ctl.answer(rig.respond(ctl.session, ctl.request))
        n += 1
    assert ctl.state.pos == "0,0"
    req = ctl.request
    assert isinstance(req, Choice) and req.kind == "mapping_hex"
    assert any(o.origin != ctl.state.pos for o in req.options)      # some targets only touch another lake hex
    assert set(win.board_view.overlay.highlights) == {o.hex for o in req.options}
    for o in req.options:
        assert ctl.board.are_adjacent(o.origin, o.hex)
        title, _sub, text = ctl.describe_option(req, o)
        assert title.startswith("Map ") and o.hex in text
        assert win.board_view.overlay.highlights[o.hex][0] == title
    win.grab()
    target = req.options[-1].hex
    win._hex_clicked(target)                        # clicking a highlighted hex answers the choice
    assert ctl.request is not req


def test_kantyi_prompt_only_lets_you_pick_ones_and_twos(win):
    from lost_expedition.requests import SelectDice
    from PySide6.QtCore import QPointF, Qt
    ctl = win.ctl
    ctl.answer([4])
    ctl.state.kantyi = True
    ctl.answer([5, 3, 3, 3, 3]); ctl.answer([])
    drv = PolicyDriver(seed=5)
    n = 0
    while not (isinstance(ctl.request, Roll) and ctl.request.purpose == "native") and n < 400:
        ctl.answer(drv.respond(ctl.session, ctl.request))
        n += 1
    assert isinstance(ctl.request, Roll) and ctl.request.purpose == "native"
    ctl.answer([1, 6][:ctl.request.count] if ctl.request.count == 2 else [1] * ctl.request.count)
    req = ctl.request
    assert isinstance(req, SelectDice) and req.kind == "kantyi"
    row = win.actions.dice
    assert row.allowed == set(req.allowed) and row.selectable
    bad = [i for i in range(len(req.dice)) if i not in req.allowed]
    for i in bad:
        QTest.mouseClick(row, Qt.LeftButton, pos=row._rect(i).center().toPoint())
    assert row.selected == set()                    # dice that are not 1 or 2 cannot be toggled
    first = req.allowed[0]
    QTest.mouseClick(row, Qt.LeftButton, pos=row._rect(first).center().toPoint())
    assert row.selected == {first}
    keep = [b for b in buttons(win) if b.text().startswith("Keep dice as rolled")][0]
    keep.click()
    assert not (isinstance(ctl.request, SelectDice) and ctl.request.kind == "kantyi")


def test_toast_shows_what_this_means_and_it_can_be_switched_off(win):
    ev = _ev(explain=["Hunting phase: finding food.", "Food +1: Food stops at 6."])
    win.toast.show_events([ev])
    assert win.toast.explain.isVisible() and "What this means" in win.toast.explain.text()
    assert "Hunting phase" in win.toast.explain.text()
    long_total = win.toast._total
    assert long_total > win.toast.duration_ms                      # reading time was added
    win.toast.dismiss_all()
    win.explain_act.setChecked(False)                              # View > Result pop-ups > Explain...
    assert win.toast.explain_enabled is False
    win.toast.show_events([ev])
    assert not win.toast.explain.isVisible() and win.toast._total == win.toast.duration_ms
    win.toast.dismiss_all()
    win.explain_act.setChecked(True)
    win.toast.show_events([_ev()])                                 # an event with nothing to explain hides the box
    assert not win.toast.explain.isVisible()


def test_explain_setting_is_remembered(win):
    from lost_expedition.gui import assets
    assert assets.popup_explain() is True
    win.explain_act.setChecked(False)
    assert assets.popup_explain() is False
    win.explain_act.setChecked(True)
    assert assets.popup_explain() is True


def test_help_dialog_opens_every_section(win, app):
    from lost_expedition import guide
    for sid, _t, _f in guide.SECTIONS:
        win.open_guide(sid)
        app.processEvents()
        assert win.help_dlg.view.toPlainText().strip()
    win.guide_for_now()
    win.help_dlg.close()


def test_headsup_box_shows_goal_and_updates(win, app):
    assert "Goal: River Delta" in win.headsup.text()
    win.ctl.state.food = 0
    win.refresh()
    assert "No Food" in win.headsup.text()


def test_headsup_can_be_hidden_and_restored(win, app):
    was = win.headsup_act.isChecked()
    try:
        win.headsup_act.setChecked(False)
        win.refresh()
        assert win.headsup.isHidden()
    finally:
        win.headsup_act.setChecked(True)
    win.refresh()
    assert not win.headsup.isHidden()


def test_planning_page_shows_a_dice_preview(win, app):
    d = PolicyDriver(2)
    for _ in range(100):
        if isinstance(win.ctl.request, SelectDice):
            break
        win.ctl.answer(d.respond(win.ctl.session, win.ctl.request))
    assert isinstance(win.ctl.request, SelectDice)
    texts = " ".join(lb.text() for lb in win.actions.findChildren(__import__("PySide6.QtWidgets", fromlist=["QLabel"]).QLabel))
    assert "today you will roll" in texts


def test_help_menu_has_the_guide_and_shortcuts(win):
    h = [a for a in win.menuBar().actions() if a.text().replace("&", "") == "Help"][0].menu()
    keys = {a.text().replace("&", ""): a.shortcut().toString() for a in h.actions() if a.text()}
    assert keys["How to play (the rules)"] == "F1" and keys["What should I do now?"] == "F2"
    # no two actions in the whole menu bar share a shortcut (Qt would silently disable both)
    seen = []
    for top in win.menuBar().actions():
        for a in top.menu().actions():
            if not a.shortcut().isEmpty():
                seen.append(a.shortcut().toString())
    assert len(seen) == len(set(seen)), seen


def test_trail_choice_highlights_unmapped_hexes_too(win):
    """A trail may lead to an unmapped hex (it becomes jungle): that hex must be highlighted and clickable."""
    from helpers import Rig
    ctl = win.ctl
    ctl.answer([4])
    ctl.state.terrain["1,-1"] = "hills"
    ctl.answer([4, 5, 5, 5, 5]); ctl.answer([])
    rig, n = Rig(), 0
    while not (isinstance(ctl.request, Roll) and ctl.request.purpose == "exploring") and n < 100:
        ctl.answer(rig.respond(ctl.session, ctl.request)); n += 1
    ctl.answer([4, 5])
    n = 0
    while not (isinstance(ctl.request, Choice) and ctl.request.kind == "trail") and n < 5:
        ctl.answer(rig.respond(ctl.session, ctl.request)); n += 1       # e.g. "keep the roll" at the Musket prompt
    req = ctl.request
    assert isinstance(req, Choice) and req.kind == "trail"
    assert "1,1" in {o.hex for o in req.options} and "1,1" not in ctl.state.terrain
    assert set(win.board_view.overlay.highlights) == {o.hex for o in req.options}
    win._hex_clicked("1,1")
    assert ctl.state.terrain["1,1"] == "jungle" and "0,0|1,1" in ctl.state.trails
