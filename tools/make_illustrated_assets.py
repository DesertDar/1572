"""Generates the 'illustrated' graphics set (SVG) used by the GUI's Illustrated style.

    python tools/make_illustrated_assets.py

Output: lost_expedition/gui/assets/illustrated/*.svg   (deterministic; edit and re-run to restyle)
"""
from __future__ import annotations

import math
import random
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "lost_expedition" / "gui" / "assets" / "illustrated"
INK = "#3b2a1a"


def svg(w: int, h: int, body: str, defs: str = "") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">'
            f"<defs>{defs}</defs>{body}</svg>")


def lin(id_: str, c1: str, c2: str, vertical=True) -> str:
    x2, y2 = ("0", "1") if vertical else ("1", "0")
    return (f'<linearGradient id="{id_}" x1="0" y1="0" x2="{x2}" y2="{y2}">'
            f'<stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient>')


def shadow(cx, cy, rx, ry, op=0.22) -> str:
    return f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="#3b2a1a" opacity="{op}"/>'


# ------------------------------------------------------------------ terrain
def mountains() -> str:
    defs = lin("a", "#a3adbb", "#6f7a8a") + lin("b", "#9aa5b4", "#6a7585") + lin("c", "#b2bbc8", "#7d8797")
    s = shadow(120, 158, 105, 11)

    def peak(pts, snow, shade, grad):
        x = f'<polygon points="{pts}" fill="url(#{grad})" stroke="{INK}" stroke-width="2.2" stroke-linejoin="round"/>'
        x += f'<polygon points="{shade}" fill="#3b4656" opacity="0.28"/>'
        x += f'<polygon points="{snow}" fill="#f7fafc" stroke="{INK}" stroke-width="1.6" stroke-linejoin="round"/>'
        return x
    s += peak("2,152 50,92 98,152", "50,92 63,113 55,109 50,120 44,109 36,114", "50,92 98,152 62,152 54,118", "c")
    s += peak("128,152 180,68 232,152", "180,68 195,96 187,91 180,104 172,92 164,98",
              "180,68 232,152 192,152 184,106", "b")
    s += peak("36,152 106,36 176,152", "106,36 124,74 114,68 106,84 97,69 87,77",
              "106,36 176,152 126,152 114,92", "a")
    s += '<path d="M60,128 Q80,112 96,128 M122,118 Q138,104 152,120" stroke="#e9eef4" stroke-width="2" fill="none" opacity=".7"/>'
    s += '<path d="M10,154 Q40,146 70,154 Q120,162 170,154 Q205,148 232,154" fill="#5f7a48" stroke="%s" stroke-width="2"/>' % INK
    for x, y in ((28, 150), (92, 156), (150, 152), (204, 150)):
        s += f'<ellipse cx="{x}" cy="{y}" rx="7" ry="4" fill="#8b8f96" stroke="{INK}" stroke-width="1.4"/>'
    return svg(240, 175, s, defs)


def hills() -> str:
    defs = lin("a", "#d6c26a", "#a99a45") + lin("b", "#c4b45a", "#8ea04e") + lin("c", "#a9b95f", "#6f8b42")
    s = shadow(120, 150, 108, 10)
    s += f'<path d="M0,128 Q40,52 100,100 Q120,118 130,128 Z" fill="url(#a)" stroke="{INK}" stroke-width="2.2"/>'
    s += f'<path d="M80,132 Q140,36 200,92 Q222,110 238,132 Z" fill="url(#b)" stroke="{INK}" stroke-width="2.2"/>'
    s += f'<path d="M-4,152 Q60,92 130,128 Q165,146 190,152 Z" fill="url(#c)" stroke="{INK}" stroke-width="2.2"/>'
    s += '<path d="M24,104 Q46,84 70,96 M110,92 Q150,58 186,84 M44,146 Q80,122 118,142" stroke="#f3ecb0" stroke-width="3" fill="none" stroke-linecap="round" opacity=".75"/>'
    rnd = random.Random(7)
    for _ in range(26):
        x, y = rnd.randint(14, 220), rnd.randint(110, 150)
        s += f'<path d="M{x},{y} l-2,-7 M{x},{y} l1,-8 M{x},{y} l4,-6" stroke="#4d6b2e" stroke-width="1.6" stroke-linecap="round" fill="none"/>'
    return svg(240, 165, s, defs)


def conifer(x, y, h, shade=0) -> str:
    w = h * 0.55
    g1, g2, g3 = ("#2f7a45", "#256a3a", "#1c5530") if not shade else ("#27663a", "#1f5632", "#17472a")
    t = f'<rect x="{x - 2.5}" y="{y - h * 0.16}" width="5" height="{h * 0.16}" fill="#5a3b22" stroke="{INK}" stroke-width="1"/>'
    for i, g in enumerate((g1, g2, g3)):
        top = y - h * (0.16 + 0.84) + i * h * 0.0
        base = y - h * 0.16 - i * h * 0.24
        tip = y - h * 0.62 - i * h * 0.24 - h * 0.15 * (1 if i == 2 else 0)
        wi = w * (1 - i * 0.22)
        t += (f'<polygon points="{x - wi / 2},{base} {x},{tip} {x + wi / 2},{base}" fill="{g}" stroke="{INK}" '
              f'stroke-width="1.5" stroke-linejoin="round"/>')
    return t


def forest() -> str:
    s = shadow(120, 156, 108, 10)
    s += '<path d="M6,150 Q60,138 120,146 Q180,152 234,146 L230,160 Q120,170 10,160 Z" fill="#6f9a4a" stroke="%s" stroke-width="2"/>' % INK
    rnd = random.Random(3)
    trees = [(34, 138, 62), (78, 134, 70), (122, 132, 82), (168, 134, 72), (208, 138, 60),
             (56, 154, 54), (100, 156, 60), (146, 156, 58), (188, 156, 52)]
    for i, (x, y, h) in enumerate(sorted(trees, key=lambda t: t[1])):
        s += conifer(x + rnd.randint(-3, 3), y + 8, h, shade=i % 2)
    return svg(240, 170, s)


def palm(x, y, h, lean) -> str:
    tx, ty = x + lean, y - h
    s = (f'<path d="M{x},{y} Q{x + lean * 0.2},{y - h * 0.5} {tx},{ty}" stroke="{INK}" stroke-width="7" fill="none" stroke-linecap="round"/>'
         f'<path d="M{x},{y} Q{x + lean * 0.2},{y - h * 0.5} {tx},{ty}" stroke="#a7783f" stroke-width="4.2" fill="none" stroke-linecap="round"/>')
    for ang, ln in ((-160, 40), (-125, 44), (-90, 34), (-55, 44), (-20, 40), (-142, 30), (-38, 30)):
        a = math.radians(ang)
        ex, ey = tx + math.cos(a) * ln, ty + math.sin(a) * ln * 0.8 + ln * 0.22
        cx, cy = tx + math.cos(a) * ln * 0.55, ty + math.sin(a) * ln * 0.9 - 8
        s += (f'<path d="M{tx},{ty} Q{cx},{cy} {ex},{ey} Q{cx + 3},{cy + 9} {tx},{ty + 3} Z" fill="#35a04a" '
              f'stroke="{INK}" stroke-width="1.5" stroke-linejoin="round"/>')
    s += f'<circle cx="{tx - 4}" cy="{ty + 6}" r="4" fill="#7a4a22" stroke="{INK}" stroke-width="1"/>'
    s += f'<circle cx="{tx + 4}" cy="{ty + 7}" r="4" fill="#7a4a22" stroke="{INK}" stroke-width="1"/>'
    return s


def leaf(x, y, size, rot, col="#2c8c3e") -> str:
    return (f'<g transform="translate({x},{y}) rotate({rot})"><path d="M0,0 Q{size * 0.5},{-size * 0.5} 0,{-size} '
            f'Q{-size * 0.5},{-size * 0.5} 0,0 Z" fill="{col}" stroke="{INK}" stroke-width="1.4"/>'
            f'<path d="M0,0 L0,{-size * 0.9}" stroke="{INK}" stroke-width="1" opacity=".6"/></g>')


def jungle() -> str:
    s = shadow(120, 158, 108, 10)
    s += '<path d="M4,148 Q60,132 120,142 Q180,152 236,142 L232,162 Q120,172 8,162 Z" fill="#3f8f45" stroke="%s" stroke-width="2"/>' % INK
    s += palm(62, 150, 88, -14) + palm(176, 150, 96, 14) + palm(120, 154, 70, 2)
    for x, y, sz, rot, c in ((28, 158, 36, -35, "#2c8c3e"), (46, 160, 40, 20, "#3aa24a"), (96, 164, 34, -20, "#3aa24a"),
                             (150, 162, 38, 25, "#2c8c3e"), (208, 160, 36, -25, "#3aa24a"), (222, 158, 30, 30, "#2c8c3e")):
        s += leaf(x, y, sz, rot, c)
    s += '<circle cx="84" cy="146" r="4" fill="#e8483a" stroke="%s" stroke-width="1"/><circle cx="160" cy="150" r="4" fill="#f0b43a" stroke="%s" stroke-width="1"/>' % (INK, INK)
    return svg(240, 175, s)


def swamp() -> str:
    defs = lin("w", "#6fa59c", "#3f736d")
    s = shadow(120, 150, 108, 10, 0.18)
    s += f'<path d="M6,118 Q30,84 80,92 Q120,70 168,90 Q222,92 234,120 Q226,152 170,150 Q120,162 70,152 Q16,150 6,118 Z" fill="url(#w)" stroke="{INK}" stroke-width="2.2"/>'
    s += '<path d="M30,116 Q60,108 90,116 M118,104 Q150,96 184,106 M60,136 Q96,128 130,138 M150,128 Q184,122 212,130" stroke="#d8efe9" stroke-width="2.4" fill="none" stroke-linecap="round" opacity=".7"/>'
    for x, y, r in ((52, 124, 12), (112, 118, 10), (186, 122, 13), (150, 140, 10)):
        s += (f'<path d="M{x},{y} m{r},0 A{r},{r * 0.55} 0 1 1 {x + r * 0.35},{y - r * 0.5} Z" fill="#6fbf5a" stroke="{INK}" stroke-width="1.4"/>')
    for x in (26, 40, 196, 214, 78, 164):
        h = 44 + (x * 7) % 22
        yb = 118 + (x * 3) % 20
        s += f'<path d="M{x},{yb} q-3,{-h * 0.5} 3,{-h}" stroke="{INK}" stroke-width="3.2" fill="none"/>'
        s += f'<path d="M{x},{yb} q-3,{-h * 0.5} 3,{-h}" stroke="#7fa24a" stroke-width="1.8" fill="none"/>'
        s += f'<rect x="{x - 0.5}" y="{yb - h - 9}" width="6" height="13" rx="3" fill="#7a4a22" stroke="{INK}" stroke-width="1.2" transform="rotate(8 {x} {yb - h})"/>'
    s += '<path d="M20,64 Q60,50 100,62 M130,54 Q170,44 214,58" stroke="#cfe4df" stroke-width="3" fill="none" stroke-linecap="round" opacity=".45"/>'
    return svg(240, 165, s, defs)


def lake() -> str:
    defs = lin("w", "#7cc3e8", "#3a86bb")
    s = shadow(120, 126, 100, 9, 0.15)
    s += f'<path d="M12,86 Q22,40 84,36 Q130,26 176,40 Q230,52 228,92 Q222,128 160,130 Q110,142 62,128 Q8,122 12,86 Z" fill="url(#w)" stroke="{INK}" stroke-width="2.4"/>'
    s += '<path d="M40,80 Q58,70 76,80 T112,80 M126,62 Q144,52 162,62 T198,62 M70,108 Q88,98 106,108 T142,108 M152,92 Q168,84 184,92 T212,92" stroke="#f1fbff" stroke-width="3" fill="none" stroke-linecap="round" opacity=".85"/>'
    s += '<path d="M30,60 Q60,44 96,46" stroke="#e8f7ff" stroke-width="4" fill="none" stroke-linecap="round" opacity=".5"/>'
    return svg(240, 150, s, defs)


def plains() -> str:
    defs = lin("g", "#e8d77a", "#c8b24f")
    s = shadow(120, 150, 108, 10, 0.16)
    s += f'<path d="M4,128 Q60,100 120,112 Q180,120 236,104 L236,150 Q120,166 4,150 Z" fill="url(#g)" stroke="{INK}" stroke-width="2.2"/>'
    rnd = random.Random(11)
    for _ in range(60):
        x, y = rnd.randint(14, 226), rnd.randint(118, 152)
        h = rnd.randint(7, 13)
        c = rnd.choice(("#8ea64a", "#a7b85a", "#74903f"))
        s += f'<path d="M{x},{y} l-3,-{h} M{x},{y} l1,-{h + 3} M{x},{y} l4,-{h - 1}" stroke="{c}" stroke-width="1.8" stroke-linecap="round" fill="none"/>'
    for x, y in ((58, 126), (128, 118), (190, 124)):
        s += f'<path d="M{x},{y} v-34" stroke="{INK}" stroke-width="2.4"/>'
        for i in range(5):
            yy = y - 36 + i * 6
            s += f'<ellipse cx="{x - 4}" cy="{yy}" rx="2.6" ry="5" fill="#e0a93a" stroke="{INK}" stroke-width="1" transform="rotate(-28 {x - 4} {yy})"/>'
            s += f'<ellipse cx="{x + 4}" cy="{yy + 2}" rx="2.6" ry="5" fill="#e0a93a" stroke="{INK}" stroke-width="1" transform="rotate(28 {x + 4} {yy + 2})"/>'
        s += f'<ellipse cx="{x}" cy="{y - 40}" rx="2.6" ry="5.5" fill="#e0a93a" stroke="{INK}" stroke-width="1"/>'
    for x, y in ((36, 140), (92, 146), (160, 142), (214, 140)):
        s += f'<circle cx="{x}" cy="{y}" r="2.6" fill="#e8584a"/><circle cx="{x + 8}" cy="{y - 3}" r="2.4" fill="#fff"/>'
    return svg(240, 165, s, defs)


# ------------------------------------------------------------------ features
def hut(flag=False) -> str:
    defs = lin("r", "#d9ad55", "#b08235") + lin("wl", "#d7b384", "#a98153")
    s = shadow(40, 66, 30, 5, 0.25)
    s += f'<path d="M12,64 L12,38 Q40,30 68,38 L68,64 Q40,72 12,64 Z" fill="url(#wl)" stroke="{INK}" stroke-width="2.2"/>'
    s += f'<path d="M4,40 L40,6 L76,40 Q40,32 4,40 Z" fill="url(#r)" stroke="{INK}" stroke-width="2.2" stroke-linejoin="round"/>'
    s += '<path d="M14,36 L40,12 M26,37 L44,14 M40,36 L48,16 M54,37 L52,17 M66,36 L56,16" stroke="#8a6325" stroke-width="1.4" opacity=".7"/>'
    s += f'<path d="M33,64 L33,46 Q40,40 47,46 L47,65 Z" fill="#4b321d" stroke="{INK}" stroke-width="1.6"/>'
    if flag:
        s += f'<path d="M66,10 V-22" stroke="{INK}" stroke-width="2.4"/><path d="M66,-22 L88,-15 L66,-8 Z" fill="#fff" stroke="{INK}" stroke-width="1.6" stroke-linejoin="round"/>'
        return svg(96, 78, f'<g transform="translate(0,26)">{s}</g>', defs)
    return svg(80, 78, s, defs)


def empire() -> str:
    defs = lin("s", "#e1c590", "#b8935c") + lin("t", "#d6b27a", "#a88353")
    s = shadow(60, 100, 52, 7, 0.28)
    for i, (x0, x1, y0) in enumerate(((6, 114, 98), (16, 104, 80), (26, 94, 62), (36, 84, 46))):
        s += (f'<path d="M{x0},{y0} L{x1},{y0} L{x1 - 4},{y0 - 18} L{x0 + 4},{y0 - 18} Z" fill="url(#s)" '
              f'stroke="{INK}" stroke-width="2.2" stroke-linejoin="round"/>')
    s += f'<rect x="46" y="14" width="28" height="32" fill="url(#t)" stroke="{INK}" stroke-width="2.2"/>'
    s += f'<path d="M42,16 H78 L60,2 Z" fill="#b5493a" stroke="{INK}" stroke-width="2.2" stroke-linejoin="round"/>'
    s += f'<path d="M54,46 V30 Q60,24 66,30 V46 Z" fill="#4b321d" stroke="{INK}" stroke-width="1.6"/>'
    s += f'<path d="M60,2 V-14" stroke="{INK}" stroke-width="2.2"/><path d="M60,-14 L78,-9 L60,-4 Z" fill="#c5352a" stroke="{INK}" stroke-width="1.4"/>'
    s += '<path d="M46,88 H74 M44,70 H76" stroke="#8a6a3c" stroke-width="2" opacity=".6"/>'
    return svg(120, 112, f'<g transform="translate(0,16)">{s}</g>', defs)


def cataract() -> str:
    defs = lin("w", "#5aa6d3", "#2d6f9d", vertical=False)
    s = f'<rect x="4" y="14" width="112" height="32" rx="14" fill="url(#w)" stroke="{INK}" stroke-width="2.2"/>'
    for i, x in enumerate((20, 44, 68, 92)):
        s += f'<path d="M{x},18 q-6,6 0,12 t0,12" stroke="#fff" stroke-width="3.4" fill="none" stroke-linecap="round"/>'
    for x, y in ((12, 10), (36, 8), (62, 10), (88, 8), (108, 12), (24, 52), (52, 54), (80, 52), (104, 50)):
        s += f'<circle cx="{x}" cy="{y}" r="4" fill="#fff" stroke="#2d6f9d" stroke-width="1.2"/>'
    return svg(120, 62, s, defs)


def badge(inner: str, ring="#c9962f", fill="#f6ecd0") -> str:
    s = shadow(32, 60, 22, 4, 0.3)
    s += f'<circle cx="32" cy="32" r="27" fill="{ring}" stroke="{INK}" stroke-width="2.4"/>'
    s += f'<circle cx="32" cy="32" r="22" fill="{fill}" stroke="{INK}" stroke-width="1.6"/>'
    return svg(64, 64, s + inner)


def interest_icons() -> dict[str, str]:
    out = {}
    out["lagos_de_oro"] = badge(
        '<ellipse cx="32" cy="38" rx="15" ry="8" fill="#4d9ccc" stroke="%s" stroke-width="1.6"/>'
        '<circle cx="26" cy="28" r="6" fill="#f2c230" stroke="%s" stroke-width="1.4"/><circle cx="37" cy="26" r="6" fill="#f2c230" stroke="%s" stroke-width="1.4"/>'
        '<path d="M22,38 q4,-3 8,0 t8,0" stroke="#fff" stroke-width="1.6" fill="none"/>' % (INK, INK, INK))
    out["ruined_mission"] = badge(
        '<path d="M16,48 V30 L26,22 L34,28 L44,20 V48 Z" fill="#cdb98e" stroke="%s" stroke-width="1.8" stroke-linejoin="round"/>'
        '<path d="M32,12 V26 M26,17 H38" stroke="%s" stroke-width="2.6"/><path d="M28,48 V38 Q32,33 36,38 V48" fill="#4b321d"/>' % (INK, INK))
    out["migration"] = badge(
        '<path d="M16,40 q2,-12 12,-12 h10 q8,0 8,8 v10 h-4 v-6 h-4 v6 h-4 v-6 h-8 v6 h-4 v-6 h-4 Z" fill="#8b5a2b" stroke="%s" stroke-width="1.6" stroke-linejoin="round"/>'
        '<path d="M42,28 l4,-8 l3,3 M44,26 l6,-3" stroke="%s" stroke-width="1.8" fill="none" stroke-linecap="round"/>' % (INK, INK))
    out["natural_wonder"] = badge(
        '<path d="M32,12 l5,13 l14,1 l-11,9 l4,14 l-12,-8 l-12,8 l4,-14 l-11,-9 l14,-1 Z" fill="#f2c230" stroke="%s" stroke-width="1.8" stroke-linejoin="round"/>' % INK)
    out["predict_eclipse"] = badge(
        '<circle cx="32" cy="32" r="14" fill="#2b2f45" stroke="%s" stroke-width="1.8"/>'
        '<circle cx="32" cy="32" r="18" fill="none" stroke="#f2c230" stroke-width="2.4" stroke-dasharray="3 3"/>' % INK, fill="#e9dfc6")
    out["princess_kantyi"] = badge(
        '<path d="M16,44 L18,26 L25,35 L32,20 L39,35 L46,26 L48,44 Z" fill="#f2c230" stroke="%s" stroke-width="1.8" stroke-linejoin="round"/>'
        '<circle cx="18" cy="24" r="2.6" fill="#d0453a"/><circle cx="32" cy="18" r="2.6" fill="#d0453a"/><circle cx="46" cy="24" r="2.6" fill="#d0453a"/>' % INK)
    out["diego_mendoza"] = badge(
        '<path d="M14,38 Q16,18 32,16 Q48,18 50,38 Z" fill="#aeb6c0" stroke="%s" stroke-width="1.8" stroke-linejoin="round"/>'
        '<path d="M10,40 H54 M32,16 Q36,10 40,14" stroke="%s" stroke-width="2.4" fill="none" stroke-linecap="round"/>'
        '<path d="M20,44 H44 L40,50 H24 Z" fill="#8a919b" stroke="%s" stroke-width="1.6"/>' % (INK, INK, INK))
    return out


def event_icons() -> dict[str, str]:
    """Round badges for the result pop-ups (skull, fever, ...)."""
    out = {}
    I = INK
    out["skull"] = badge(
        f'<path d="M20,34 Q20,14 32,14 Q44,14 44,34 Q44,38 41,40 V46 H23 V40 Q20,38 20,34 Z" fill="#f4efe4" stroke="{I}" stroke-width="2" stroke-linejoin="round"/>'
        f'<ellipse cx="26.5" cy="31" rx="4" ry="4.6" fill="{I}"/><ellipse cx="37.5" cy="31" rx="4" ry="4.6" fill="{I}"/>'
        f'<path d="M32,36 l-2.4,4.4 h4.8 Z" fill="{I}"/><path d="M27,46 V41 M32,46 V41 M37,46 V41" stroke="{I}" stroke-width="1.6"/>',
        ring="#8f3b32", fill="#ead9cf")
    out["fever"] = badge(
        f'<rect x="28" y="12" width="8" height="28" rx="4" fill="#fffaf0" stroke="{I}" stroke-width="2"/>'
        f'<circle cx="32" cy="43" r="8" fill="#d0453a" stroke="{I}" stroke-width="2"/>'
        f'<rect x="30.4" y="22" width="3.2" height="20" fill="#d0453a"/>'
        f'<path d="M38,18 h6 M38,24 h4 M38,30 h6" stroke="{I}" stroke-width="1.6" stroke-linecap="round"/>',
        ring="#b8602c", fill="#f6e2cf")
    out["boot"] = badge(
        f'<path d="M22,14 H34 V30 Q34,34 40,36 Q48,38 48,44 V47 H22 Z" fill="#8b5a2b" stroke="{I}" stroke-width="2" stroke-linejoin="round"/>'
        f'<path d="M22,43 H48" stroke="{I}" stroke-width="2"/><path d="M22,14 H34 V20 H22 Z" fill="#6f4520" stroke="{I}" stroke-width="1.6"/>'
        f'<path d="M26,26 h5 M26,31 h5" stroke="#f1d9a8" stroke-width="1.6" stroke-linecap="round"/>', ring="#3f7d63", fill="#e6efdc")
    out["boot_back"] = badge(
        f'<path d="M22,14 H34 V30 Q34,34 40,36 Q48,38 48,44 V47 H22 Z" fill="#8b5a2b" stroke="{I}" stroke-width="2" stroke-linejoin="round"/>'
        f'<path d="M22,43 H48" stroke="{I}" stroke-width="2"/><path d="M8,26 H20 M12,22 L8,26 L12,30" stroke="#8f3b32" stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round"/>',
        ring="#8f3b32", fill="#ead9cf")
    out["trail"] = badge(
        f'<path d="M14,46 Q22,34 30,40 T50,18" stroke="#8b5a2b" stroke-width="4" fill="none" stroke-linecap="round" stroke-dasharray="1 6"/>'
        f'<path d="M14,46 Q22,34 30,40 T50,18" stroke="{I}" stroke-width="1.6" fill="none" stroke-linecap="round" stroke-dasharray="6 5"/>'
        f'<path d="M46,14 l8,8 M54,14 l-8,8" stroke="#d0453a" stroke-width="3" stroke-linecap="round"/>', ring="#3f7d63", fill="#e6efdc")
    out["cache"] = badge(
        f'<rect x="16" y="28" width="32" height="18" rx="2" fill="#8b5a2b" stroke="{I}" stroke-width="2"/>'
        f'<path d="M16,28 Q16,16 32,16 Q48,16 48,28 Z" fill="#a8703a" stroke="{I}" stroke-width="2"/>'
        f'<rect x="29" y="26" width="6" height="8" fill="#f2c230" stroke="{I}" stroke-width="1.4"/>'
        f'<path d="M16,36 H48" stroke="{I}" stroke-width="1.4"/><circle cx="24" cy="12" r="2.2" fill="#f2c230"/><circle cx="40" cy="11" r="2.2" fill="#f2c230"/>',
        ring="#c9962f", fill="#f6ecd0")
    out["food"] = badge(
        f'<path d="M14,36 Q14,22 30,22 H40 Q52,22 52,32 Q52,42 40,42 H28 Q14,44 14,36 Z" fill="#c98a3a" stroke="{I}" stroke-width="2" stroke-linejoin="round"/>'
        f'<path d="M24,24 l4,14 M32,23 l4,15 M40,24 l3,13" stroke="#8b5a2b" stroke-width="2" stroke-linecap="round"/>', ring="#c9962f", fill="#f6ecd0")
    out["hunt"] = badge(
        f'<path d="M20,22 Q18,34 26,38 L30,44 L34,40 Q44,40 46,30 Q48,22 38,20 Q28,16 20,22 Z" fill="#b9732f" stroke="{I}" stroke-width="2" stroke-linejoin="round"/>'
        f'<path d="M36,22 l6,-8 M40,22 l8,-4" stroke="{I}" stroke-width="2.4" stroke-linecap="round"/><circle cx="29" cy="28" r="1.8" fill="{I}"/>',
        ring="#c9962f", fill="#f6ecd0")
    for name, up in (("morale_up", True), ("morale_down", False)):
        mouth = '<path d="M23,36 Q32,46 41,36" stroke="%s" stroke-width="2.6" fill="none" stroke-linecap="round"/>' if up else \
                '<path d="M23,42 Q32,32 41,42" stroke="%s" stroke-width="2.6" fill="none" stroke-linecap="round"/>'
        out[name] = badge(
            f'<circle cx="32" cy="32" r="16" fill="#f7d65a" stroke="{I}" stroke-width="2"/>'
            f'<circle cx="26" cy="27" r="2.4" fill="{I}"/><circle cx="38" cy="27" r="2.4" fill="{I}"/>' + (mouth % I),
            ring="#3f7d63" if up else "#8f3b32", fill="#e6efdc" if up else "#ead9cf")
    out["recruit"] = badge(
        f'<path d="M14,38 Q16,18 30,16 Q44,18 46,38 Z" fill="#aeb6c0" stroke="{I}" stroke-width="1.8" stroke-linejoin="round"/>'
        f'<path d="M10,40 H50 M30,16 Q34,10 38,14" stroke="{I}" stroke-width="2.4" fill="none" stroke-linecap="round"/>'
        f'<circle cx="47" cy="19" r="9" fill="#3f9d5b" stroke="{I}" stroke-width="1.8"/><path d="M47,14 V24 M42,19 H52" stroke="#fff" stroke-width="2.8" stroke-linecap="round"/>',
        ring="#3f7d63", fill="#e6efdc")
    out["camp"] = badge(
        f'<path d="M12,46 L32,16 L52,46 Z" fill="#d7c08f" stroke="{I}" stroke-width="2" stroke-linejoin="round"/>'
        f'<path d="M32,16 L32,46 M26,46 L32,34 L38,46" stroke="{I}" stroke-width="1.8" fill="#4b321d"/>'
        f'<path d="M48,14 a6,6 0 1 0 6,8 a5,5 0 1 1 -6,-8 Z" fill="#f2c230" stroke="{I}" stroke-width="1.2"/>', ring="#2f6f86", fill="#dcebf1")
    out["dice"] = badge(
        f'<rect x="14" y="22" width="22" height="22" rx="4" fill="#fffaf0" stroke="{I}" stroke-width="2" transform="rotate(-10 25 33)"/>'
        f'<rect x="30" y="20" width="22" height="22" rx="4" fill="#fffaf0" stroke="{I}" stroke-width="2" transform="rotate(8 41 31)"/>'
        f'<g fill="{I}"><circle cx="20" cy="28" r="2" /><circle cx="30" cy="38" r="2"/><circle cx="25" cy="33" r="2"/>'
        f'<circle cx="37" cy="27" r="2"/><circle cx="46" cy="36" r="2"/><circle cx="41.500" cy="31.500" r="2"/></g>', ring="#c9962f", fill="#f6ecd0")
    out["interest"] = badge(
        f'<circle cx="28" cy="28" r="12" fill="#dcebf1" stroke="{I}" stroke-width="3"/>'
        f'<path d="M37,37 L48,48" stroke="{I}" stroke-width="5.5" stroke-linecap="round"/>'
        f'<path d="M22,26 q4,-6 10,-2" stroke="#fff" stroke-width="2.2" fill="none" stroke-linecap="round"/>', ring="#c9962f", fill="#f6ecd0")
    out["starve"] = badge(
        f'<ellipse cx="32" cy="38" rx="17" ry="6" fill="#b9b2a4" stroke="{I}" stroke-width="2"/>'
        f'<ellipse cx="32" cy="35" rx="13" ry="4" fill="#f4efe4" stroke="{I}" stroke-width="1.4"/>'
        f'<path d="M24,22 l16,0 M27,18 l10,0" stroke="{I}" stroke-width="0" /><path d="M22,16 L42,30 M42,16 L22,30" stroke="#8f3b32" stroke-width="3.4" stroke-linecap="round"/>',
        ring="#8f3b32", fill="#ead9cf")
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    files = {"mountains": mountains(), "hills": hills(), "forest": forest(), "plains": plains(),
             "jungle": jungle(), "swamp": swamp(), "lake": lake(),
             "village": hut(False), "peaceful": hut(True), "empire": empire(), "cataract": cataract()}
    for k, v in interest_icons().items():
        files["interest_" + k] = v
    for k, v in event_icons().items():
        files["event_" + k] = v
    for name, text in files.items():
        (OUT / f"{name}.svg").write_text(text, encoding="utf-8")
    print(f"wrote {len(files)} SVG files to {OUT}")


if __name__ == "__main__":
    main()
