"""Colours, fonts and the Qt style sheet (parchment + teal, matching Board.jpg)."""
from PySide6.QtGui import QColor

PARCHMENT = "#f3e6c4"
PARCHMENT_DARK = "#e4d3a6"
INK = "#2b2520"
TEAL = "#2a6b7a"
TEAL_DARK = "#1d4f5b"
SEPIA = "#6b4a1f"
RED = "#a8321f"
GREEN = "#3f7d3a"

# terrain tint (RGBA alpha applied when drawing)
TERRAIN_TINT = {
    "mountains": "#8c8274",
    "hills": "#b99a5b",
    "forest": "#4f8a4b",
    "plains": "#e3cf6e",
    "jungle": "#2f6e3a",
    "swamp": "#5d8a7a",
    "lake": "#4a90c2",
}
TERRAIN_NAME = {k: k.capitalize() for k in TERRAIN_TINT}

# event-log colours by kind
LOG_COLOURS = {
    "roll": "#1d4f5b",
    "effect": "#2b2520",
    "info": "#5a5148",
    "warn": "#a8321f",
    "journal": "#6b4a1f",
    "turn": "#1d4f5b",
}

STYLE = f"""
QMainWindow, QWidget#root {{ background: {PARCHMENT}; }}
QWidget {{ color: {INK}; font-family: 'Segoe UI', 'Palatino Linotype', sans-serif; font-size: 10.5pt; }}
QGroupBox {{ border: 1px solid {SEPIA}; border-radius: 4px; margin-top: 10px; background: {PARCHMENT}; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 8px; padding: 0 4px; color: {TEAL_DARK}; font-weight: bold; }}
QPushButton {{ background: {TEAL}; color: white; border: 1px solid {TEAL_DARK}; border-radius: 4px; padding: 5px 12px; }}
QPushButton:hover {{ background: #357f90; }}
QPushButton:pressed {{ background: {TEAL_DARK}; }}
QPushButton:disabled {{ background: #a9b8bb; border-color: #8c9ea1; color: #eef3f3; }}
QPushButton:checked {{ background: {SEPIA}; border: 3px solid #e8a400; color: white; font-weight: bold; }}
QPushButton[flat="true"] {{ background: transparent; color: {TEAL_DARK}; border: none; }}
QPushButton#pm {{ padding: 0px; min-width: 20px; max-width: 20px; min-height: 20px; max-height: 20px; font-weight: bold; }}
QPushButton#primary {{ background: {SEPIA}; border-color: #4a3210; font-weight: bold; padding: 7px 18px; }}
QPushButton#primary:hover {{ background: #835b27; }}
QLineEdit, QTextEdit, QPlainTextEdit {{ background: #fbf5e2; border: 1px solid {SEPIA}; border-radius: 3px; }}
QStatusBar {{ background: {PARCHMENT_DARK}; }}
QLabel#header {{ font-size: 14pt; font-weight: bold; color: {TEAL_DARK}; }}
QLabel#sub {{ color: #5a5148; }}
QMenuBar {{ background: {PARCHMENT_DARK}; }}
QMenu {{ background: {PARCHMENT}; border: 1px solid {SEPIA}; }}
QMenu::item:selected {{ background: {TEAL}; color: white; }}
"""


def qcolor(hexstr: str, alpha: int = 255) -> QColor:
    c = QColor(hexstr)
    c.setAlpha(alpha)
    return c
