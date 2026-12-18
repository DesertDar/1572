"""Locating and loading images (the board, terrain sketches, tracker icons)."""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

ASSET_DIR = Path(__file__).parent / "assets"
TERRAIN_DIR = ASSET_DIR / "terrain"
PROJECT_ROOT = Path(__file__).resolve().parents[2]
BOARD_NAME = "Board.jpg"
MAP_BG = ASSET_DIR / "map_background.jpg"   # map-only crop of Board.jpg, made by tools/make_map_background.py
MAP_BG_ILLUSTRATED = ASSET_DIR / "map_background_illustrated.jpg"   # painted version for the Illustrated style
MAP_ORIGIN = (0, 420)                       # where that crop sits in Board.jpg pixel coordinates

MAP_BG_VINTAGE = ASSET_DIR / "map_background_vintage.jpg"   # aged-chart version for the Vintage style
STYLES = ("classic", "illustrated", "vintage")

ILLUSTRATED_DIR = ASSET_DIR / "illustrated"   # SVGs made by tools/make_illustrated_assets.py
VINTAGE_DIR = ASSET_DIR / "vintage"           # SVGs made by tools/make_vintage_assets.py
ICON_DIR = ASSET_DIR / "icons"   # tracker icons, cut from the printed board (transparent PNGs)


def settings() -> QSettings:
    """The player's saved options.  Normally the per-user store (Windows registry); the tests point the environment
    variable LOSTEXPEDITION_SETTINGS_FILE at a throw-away .ini file so they can never read or change the real options."""
    path = os.environ.get("LOSTEXPEDITION_SETTINGS_FILE")
    if path:
        return QSettings(path, QSettings.IniFormat)
    return QSettings("LostExpedition", "1572")


def find_board_image(explicit: str | None = None) -> Path | None:
    """Look for Board.jpg: explicit argument, env var, saved setting, project root, assets dir, cwd."""
    cands = []
    if explicit:
        cands.append(Path(explicit))
    if os.environ.get("LOST_EXPEDITION_BOARD"):
        cands.append(Path(os.environ["LOST_EXPEDITION_BOARD"]))
    saved = settings().value("board_path", "")
    if saved:
        cands.append(Path(saved))
    cands += [PROJECT_ROOT / BOARD_NAME, ASSET_DIR / BOARD_NAME, Path.cwd() / BOARD_NAME,
              PROJECT_ROOT.parent / BOARD_NAME]
    for c in cands:
        if c.is_file():
            return c
    return None


def load_map_background() -> tuple[QPixmap, tuple[int, int]] | None:
    """The map-only background and its top-left position in Board.jpg coordinates, or None if it is missing."""
    if not MAP_BG.is_file():
        return None
    pix = QPixmap(str(MAP_BG))
    return None if pix.isNull() else (pix, MAP_ORIGIN)


def load_illustrated_map() -> QPixmap | None:
    """The painted map background for the Illustrated style (same size and origin as the classic one), or None."""
    if not MAP_BG_ILLUSTRATED.is_file():
        return None
    pix = QPixmap(str(MAP_BG_ILLUSTRATED))
    return None if pix.isNull() else pix


def load_vintage_map() -> QPixmap | None:
    """The aged-chart map background for the Vintage style (same size and origin as the classic one), or None."""
    if not MAP_BG_VINTAGE.is_file():
        return None
    pix = QPixmap(str(MAP_BG_VINTAGE))
    return None if pix.isNull() else pix


def remember_board_path(p: Path) -> None:
    settings().setValue("board_path", str(p))


def load_terrain_pixmaps() -> dict[str, QPixmap]:
    out = {}
    for f in TERRAIN_DIR.glob("*.png"):
        out[f.stem] = QPixmap(str(f))
    return out


def load_tracker_icons() -> dict[str, QPixmap]:
    return {f.stem: QPixmap(str(f)) for f in ICON_DIR.glob("*.png")}


def _svg_pixmap(path: Path, scale: float = 3.0) -> QPixmap:
    r = QSvgRenderer(str(path))
    sz = r.defaultSize()
    img = QImage(int(sz.width() * scale), int(sz.height() * scale), QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    r.render(p)
    p.end()
    return QPixmap.fromImage(img)


def load_illustrated_pixmaps() -> dict[str, QPixmap]:
    """Terrain ('mountains', ...), 'village', 'peaceful', 'empire', 'cataract', 'interest_<key>'."""
    return {f.stem: _svg_pixmap(f) for f in ILLUSTRATED_DIR.glob("*.svg")}


def load_vintage_pixmaps() -> dict[str, QPixmap]:
    """Same keys as load_illustrated_pixmaps() (terrain, 'village', 'cataract', 'interest_<key>', 'event_interest', ...)."""
    return {f.stem: _svg_pixmap(f) for f in VINTAGE_DIR.glob("*.svg")}


def graphics_style() -> str:
    v = settings().value("graphics_style", "classic")
    return v if v in STYLES else "classic"


def remember_graphics_style(style: str) -> None:
    settings().setValue("graphics_style", style)


def popup_mode() -> str:
    v = settings().value("popup_mode", "rolls")
    return v if v in ("rolls", "all", "off") else "rolls"


def remember_popup_mode(mode: str) -> None:
    settings().setValue("popup_mode", mode)


def popup_explain() -> bool:
    """Show the 'What this means' box in result pop-ups (default on)."""
    v = settings().value("popup_explain", True)
    return str(v).lower() not in ("false", "0", "no")


def remember_popup_explain(on: bool) -> None:
    settings().setValue("popup_explain", bool(on))


def popup_seconds() -> int:
    try:
        v = int(settings().value("popup_seconds", 5))
    except (TypeError, ValueError):
        v = 5
    return v if v in (3, 5, 8, 12) else 5


def remember_popup_seconds(n: int) -> None:
    settings().setValue("popup_seconds", int(n))
