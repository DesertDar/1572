"""Entry point: python -m lost_expedition.gui"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from ..session import Session
from . import assets
from .controller import Controller, autosave_path
from .main_window import MainWindow


def main(argv=None):
    ap = argparse.ArgumentParser(description="1572: The Lost Expedition (GUI)")
    ap.add_argument("--board", help="use this full Board.jpg instead of the built-in map-only background")
    ap.add_argument("--load", help="open a saved game")
    ap.add_argument("--seed", type=int, help="seed for the dice")
    ap.add_argument("--new", action="store_true", help="start a new game (don't offer to resume)")
    ap.add_argument("--selftest", action="store_true",
                    help="open the window, check the bundled data and graphics, and exit (used to verify a packaged copy)")
    args = ap.parse_args(argv)

    app = QApplication(sys.argv[:1])
    app.setApplicationName("1572 The Lost Expedition")
    icon = assets.ASSET_DIR / "app_icon.png"
    if icon.is_file():
        app.setWindowIcon(QIcon(str(icon)))

    origin = (0, 0)
    pix = None
    if not args.board:                                   # normal case: the map-only background that ships with the app
        mb = assets.load_map_background()
        if mb:
            pix, origin = mb
    if pix is None:                                      # fallback: the full printed board
        board_path = assets.find_board_image(args.board)
        if board_path is None:
            QMessageBox.information(None, "Board image needed",
                                    "I couldn't find the map background or Board.jpg. Please select Board.jpg (it will be remembered).")
            p, _ = QFileDialog.getOpenFileName(None, "Select Board.jpg", str(Path.home()), "Images (*.jpg *.jpeg *.png)")
            if not p:
                return 1
            board_path = Path(p)
            assets.remember_board_path(board_path)
        pix = QPixmap(str(board_path))
        if pix.isNull():
            QMessageBox.critical(None, "Board image", f"Could not read {board_path}")
            return 1

    ctl = Controller(seed=args.seed, autosave=not args.selftest)
    if args.selftest:
        return _selftest(ctl, pix, origin, app)
    if args.load:
        ctl.load_file(args.load)
    elif not args.new:
        ap_path = autosave_path()
        if ap_path.exists():
            try:
                sess = Session.from_json(ap_path.read_text(encoding="utf-8"))
                if not sess.finished and sess.history:
                    r = QMessageBox.question(None, "Resume?",
                                             f"A game in progress was found (Day {sess.state.turn}).\n\nResume it?",
                                             QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
                    if r == QMessageBox.Yes:
                        ctl.new_game(None, sess)
            except Exception:
                pass
    win = MainWindow(ctl, pix, origin)
    win.show()
    QTimer.singleShot(400, win.maybe_welcome)
    return app.exec()


def _selftest(ctl, pix, origin, app) -> int:
    """Everything a packaged copy needs: tables, map data, all three graphics sets, the window itself."""
    problems = []
    if pix is None or pix.isNull() or origin != assets.MAP_ORIGIN:
        problems.append("map background missing")
    for name, loader in (("illustrated map", assets.load_illustrated_map), ("vintage map", assets.load_vintage_map)):
        if loader() is None:
            problems.append(f"{name} missing")
    for name, loader, need in (("illustrated", assets.load_illustrated_pixmaps, 25), ("vintage", assets.load_vintage_pixmaps, 19)):
        if len(loader()) < need:
            problems.append(f"{name} graphics incomplete")
    win = MainWindow(ctl, pix, origin)
    win.show()
    for style in assets.STYLES:
        win.set_graphics_style(style)
        app.processEvents()
    try:
        from .. import guide
        for sid, _title, fn in guide.SECTIONS:
            if len(fn()) < 200:
                problems.append(f"guide section {sid} is empty")
        win.open_guide("goal")
        win.help_dlg.close()
    except Exception as exc:                                    # pragma: no cover
        problems.append(f"help guide: {exc}")
    win.close()
    print("selftest FAILED: " + "; ".join(problems) if problems else "selftest OK")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
