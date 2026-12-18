"""Makes the application icon (assets/app_icon.png for the window, assets/app_icon.ico for the .exe) from the vintage
'natural wonder' medallion.     python tools/make_app_icon.py     (needs PySide6 and pillow)"""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QBuffer, QIODevice, QRectF
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ASSETS = Path(__file__).resolve().parents[1] / "lost_expedition" / "gui" / "assets"


def main():
    app = QGuiApplication([])
    r = QSvgRenderer(str(ASSETS / "vintage" / "interest_natural_wonder.svg"))
    img = QImage(512, 512, QImage.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    r.render(p, QRectF(8, 8, 496, 496))
    p.end()
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    big = Image.open(io.BytesIO(bytes(buf.data()))).convert("RGBA")
    big.resize((256, 256), Image.LANCZOS).save(ASSETS / "app_icon.png")
    big.save(ASSETS / "app_icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("wrote app_icon.png and app_icon.ico")
    del app


if __name__ == "__main__":
    main()
