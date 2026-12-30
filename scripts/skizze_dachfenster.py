#!/usr/bin/env python3
"""Zeichnet docs/bilder/dachfenster-geometrie.svg.

Die Skizze erklärt die Größen, die man für die Blueprints braucht:
Ausrichtung A_f und Sonnenazimut A_s (Draufsicht), Neigung β, Sonnenhöhe h und
Einfallswinkel θ (Schnitt), die Umrechnung PV-Leistung → Einstrahlung → Helligkeit
und die Maße für die Fleck-Regel mit Boden- und Tisch-Ziel (Schnitt und Grundriss des Raums) aus
docs/ENTWURF.md (Abschnitt 4.3). Die Regeln selbst zeigt flow-beschattung.svg.

Aufruf (nur Standardbibliothek, keine weitere Abhängigkeit):
    uv run python scripts/skizze_dachfenster.py
    uv run python scripts/skizze_dachfenster.py --ziel /tmp/test.svg

Alle Zahlen sind Beispielwerte, keine Werte aus einem echten Haus. Ändern sich
Formeln oder Startwerte in docs/ENTWURF.md, hier nachziehen, STAND anpassen und
die SVG-Datei neu erzeugen.
"""

from __future__ import annotations

import argparse
from math import atan2, cos, degrees, radians, sin, tan
from pathlib import Path
from xml.sax.saxutils import escape

STAND = "05.12.2026"
BREITE, HOEHE = 1680, 1180
WURZEL = Path(__file__).resolve().parent.parent
ZIEL = WURZEL / "docs" / "bilder" / "dachfenster-geometrie.svg"

SCHRIFT = "Arial, 'Helvetica Neue', Helvetica, 'Liberation Sans', sans-serif"
MONO = "Consolas, 'DejaVu Sans Mono', 'Liberation Mono', monospace"

# Zeichenbreiten in 1/1000 em, gemessen an Liberation Sans (gleiche Maße wie Arial).
# Nur für die Breite der Kästchen in der Fußleiste; fehlende Zeichen zählen 0,56 em.
_BREITE_NORMAL = {
    " ": 278, "%": 889, "(": 333, ")": 333, "-": 333, ".": 278, "/": 278, ":": 278,
    "0": 556, "1": 556, "2": 556, "3": 556, "4": 556, "5": 556, "6": 556, "7": 556,
    "8": 556, "9": 556, "A": 667, "B": 667, "C": 722, "D": 722, "E": 667, "F": 611,
    "G": 778, "H": 722, "I": 278, "K": 667, "L": 556, "M": 833, "N": 722, "O": 778,
    "P": 667, "R": 722, "S": 667, "T": 611, "U": 722, "V": 667, "W": 944, "Z": 611,
    "a": 556, "b": 556, "c": 500, "d": 556, "e": 556, "f": 278, "g": 556, "h": 556,
    "i": 222, "j": 222, "k": 500, "l": 222, "m": 833, "n": 556, "o": 556, "p": 556,
    "r": 333, "s": 500, "t": 278, "u": 556, "v": 500, "w": 722, "x": 500, "z": 500,
    "ä": 556, "ö": 556, "ü": 556, "ß": 611, "°": 400, "·": 333, ",": 278, "_": 556,
    "y": 500, "q": 556,
}
_BREITE_FETT = {
    " ": 278, "%": 889, "/": 278, ".": 278, "0": 556, "1": 556, "2": 556, "3": 556,
    "4": 556, "5": 556, "6": 556, "7": 556, "8": 556, "9": 556, "C": 722, "E": 667,
    "a": 556, "b": 611, "c": 556, "d": 611, "e": 556, "f": 333, "g": 611, "h": 611,
    "i": 278, "l": 278, "m": 889, "n": 611, "o": 611, "p": 611, "r": 389, "s": 556,
    "t": 333, "u": 611, "x": 556, "ä": 556, "ö": 611, "ü": 611, "°": 400, "A": 722,
    "D": 722, "L": 611, "M": 833, "S": 667, ",": 278, "_": 556, "k": 556, "v": 556,
    "w": 778, "y": 556, "z": 500,
}


def textbreite(text: str, groesse: float, fett: bool = False) -> float:
    tabelle = _BREITE_FETT if fett else _BREITE_NORMAL
    return sum(tabelle.get(z, 560) for z in text) * groesse / 1000


def monobreite(text: str, groesse: float) -> float:
    """Breite in Monospace mit 0,6 em je Zeichen (DejaVu Sans Mono; Consolas ist etwas schmaler)."""
    return len(text) * groesse * 0.602


teile: list[str] = []


def f(z: float) -> str:
    return f"{z:.1f}".rstrip("0").rstrip(".")


def text(x, y, s, groesse=12.0, fett=False, farbe="#37474F", anker="start", halo=False, familie=None):
    attr = [f'x="{f(x)}"', f'y="{f(y)}"', f'font-family="{familie or SCHRIFT}"',
            f'font-size="{f(groesse)}"']
    if fett:
        attr.append('font-weight="bold"')
    attr += [f'fill="{farbe}"', f'text-anchor="{anker}"', 'dominant-baseline="central"']
    if halo:
        attr.append('stroke="#FFFFFF" stroke-width="4" stroke-linejoin="round" paint-order="stroke"')
    teile.append(f"<text {' '.join(attr)}>{escape(s)}</text>")


def linie(punkte, farbe="#37474F", breite=1.4, strich=None, pfeil=None, kappe="butt"):
    d = "M" + " L".join(f"{f(x)},{f(y)}" for x, y in punkte)
    attr = (f'd="{d}" fill="none" stroke="{farbe}" stroke-width="{f(breite)}" '
            f'stroke-linecap="{kappe}" stroke-linejoin="round"')
    if strich:
        attr += f' stroke-dasharray="{strich}"'
    if pfeil:
        attr += f' marker-end="url(#{pfeil})"'
    teile.append(f"<path {attr}/>")


def rechteck(x, y, b, h, fuellung, rand="none", breite=1.0, rund=0.0):
    teile.append(f'<rect x="{f(x)}" y="{f(y)}" width="{f(b)}" height="{f(h)}" rx="{f(rund)}" '
                 f'fill="{fuellung}" stroke="{rand}" stroke-width="{f(breite)}"/>')


def bogen(mx, my, r, w1, w2, farbe="#5D4037", breite=1.5):
    """Kreisbogen um (mx, my) von w1 nach w2 in Grad (Bildschirm: 0 = rechts, 90 = unten)."""
    x1, y1 = mx + r * cos(radians(w1)), my + r * sin(radians(w1))
    x2, y2 = mx + r * cos(radians(w2)), my + r * sin(radians(w2))
    richtung = 1 if w2 > w1 else 0
    teile.append(f'<path d="M{f(x1)},{f(y1)} A{f(r)},{f(r)} 0 0 {richtung} {f(x2)},{f(y2)}" '
                 f'fill="none" stroke="{farbe}" stroke-width="{f(breite)}"/>')


def sonne(cx, cy):
    for i in range(8):
        w = radians(i * 45)
        linie([(cx + 17 * cos(w), cy + 17 * sin(w)), (cx + 24 * cos(w), cy + 24 * sin(w))],
              "#F9A825", 2.5, kappe="round")
    teile.append(f'<circle cx="{f(cx)}" cy="{f(cy)}" r="13" fill="#FBC02D" stroke="#F9A825" stroke-width="1.5"/>')


def kompass(cx, cy):
    teile.append(f'<circle cx="{f(cx)}" cy="{f(cy)}" r="38" fill="#FFFFFF" stroke="#8D6E63" stroke-width="1.5"/>')
    for i in range(8):
        w = radians(i * 45 - 90)
        linie([(cx + 29 * cos(w), cy + 29 * sin(w)), (cx + 38 * cos(w), cy + 38 * sin(w))], "#8D6E63", 1.2)
    teile.append(f'<path d="M{f(cx)},{f(cy - 28)} L{f(cx + 7)},{f(cy)} L{f(cx)},{f(cy + 6)} '
                 f'L{f(cx - 7)},{f(cy)} z" fill="#B71C1C"/>')
    teile.append(f'<path d="M{f(cx)},{f(cy + 28)} L{f(cx + 7)},{f(cy)} L{f(cx)},{f(cy - 6)} '
                 f'L{f(cx - 7)},{f(cy)} z" fill="#90A4AE"/>')
    text(cx, cy - 50, "N · 0°", fett=True, farbe="#3E2723", anker="middle")
    text(cx, cy + 51, "S · 180°", fett=True, farbe="#3E2723", anker="middle")
    text(cx + 46, cy, "O · 90°", fett=True, farbe="#3E2723")
    text(cx - 46, cy, "W · 270°", fett=True, farbe="#3E2723", anker="end")


def kasten(x, y, b, h, fuellung, rand, titel, untertitel, titelfarbe):
    rechteck(x, y, b, h, fuellung, rand, 2, 10)
    teile.append(f'<path d="M{x},{y + 10} a10,10 0 0 1 10,-10 h{b - 20} a10,10 0 0 1 10,10 '
                 f'v38 h-{b} z" fill="{rand}"/>')
    text(x + 14, y + 17, titel, 17, True, titelfarbe)
    text(x + 14, y + 36, untertitel, 12, False, titelfarbe)


def zeichnen() -> str:
    teile.clear()
    teile.append(f'<rect x="0" y="0" width="{BREITE}" height="{HOEHE}" fill="#ffffff"/>')
    text(30, 38, "Dachfenster: Ausrichtung, Neigung und Sonneneinfall", 26, True, "#1f2933")
    text(30, 66, f"Stand {STAND} · schematisch, Beispielwerte · Werte je Fläche in die Instanz des "
         "Blueprints eintragen · Kompass: 0 = Nord, 90 = Ost, 180 = Süd, 270 = West", 13, False, "#455A64")
    draufsicht()
    schnitt()
    helligkeit()
    masse()
    return zusammensetzen()


def draufsicht():
    """Kasten 1: Ausrichtung A_f, Sonnenazimut A_s und ihre Differenz Δ."""
    kasten(30, 110, 520, 600, "#FFFDE7", "#F9A825", "Ausrichtung der Dachfläche",
           "Draufsicht · Beispiel: Dachfläche nach Süden", "#3E2723")
    rechteck(80, 230, 250, 120, "#ECEFF1", "#90A4AE", 1.2)
    rechteck(80, 350, 250, 120, "#FFF9C4", "#F9A825", 1.5)
    linie([(80, 350), (330, 350)], "#78909C", 3)
    text(205, 290, "Nordseite", 12, True, "#90A4AE", "middle")
    text(338, 350, "First", 11.5, False, "#546E7A")
    text(86, 482, "Traufe", 11.5, False, "#546E7A")
    linie([(80, 464), (330, 464)], TUERKIS, 3)
    text(86, 455, "Kniestock (innen)", 11, True, TUERKIS_TEXT, halo=True)
    text(200, 369, "Dachfenster", 11.5, True, "#37474F", "middle", halo=True)
    rechteck(180, 383, 40, 40, "#90CAF9", "#42A5F5", 1.5, 2)
    for spalte in range(2):
        for zeile in range(2):
            x, y = 240 + spalte * 44, 378 + zeile * 32
            rechteck(x, y, 40, 28, "#455A64", "#263238", 1, 1)
            linie([(x + 20, y + 2), (x + 20, y + 26)], "#78909C", 0.8)
    text(282, 452, "PV, gleiche Fläche", 11.5, True, "#37474F", "middle", halo=True)
    # Ausrichtung: rechtwinklig zur Traufe nach draußen
    linie([(200, 403), (200, 585)], "#3E2723", 3, pfeil="pfeil-braun")
    text(212, 520, "A_f  Ausrichtung der Fläche", 12.5, True, "#3E2723", halo=True)
    text(212, 538, "= Blick nach draußen", 12.5, False, "#3E2723", halo=True)
    text(212, 556, "hier: Süden = 180°", 12.5, False, "#3E2723", halo=True)
    # Sonne im Südsüdwesten (Bildschirmwinkel 120° = 30° von Süd Richtung West)
    ws = radians(120)
    sx, sy = 200 + 190 * cos(ws), 403 + 190 * sin(ws)
    linie([(sx - 17 * cos(ws), sy - 17 * sin(ws)), (200, 403)], "#F9A825", 2, "5 4")
    sonne(sx, sy)
    text(44, sy + 42, "A_s  Sonnenazimut = 210°", 12, True, "#5D4037", halo=True)
    bogen(200, 403, 92, 90, 120)
    text(200 + 116 * cos(radians(105)), 403 + 116 * sin(radians(105)), "Δ = 30°", 11.5, True,
         "#5D4037", "middle", halo=True)
    kompass(448, 238)
    # Formel
    rechteck(350, 376, 190, 88, "#FFFFFF", "#F9A825", 1.2, 8)
    text(362, 394, "Δ = A_s − A_f", 12.5, True, "#3E2723", familie=MONO)
    text(362, 414, "Δ = 0°: Sonne genau von vorn", 11.5, False, "#5D4037")
    text(362, 432, "Δ = ±90°: Sonne von der Seite", 11.5, False, "#5D4037")
    text(362, 450, "A_s, A_f ab Nord im Uhrzeigersinn", 11, False, "#5D4037")
    text(44, 652, "A_f: rechtwinklig zur Traufe, Blick nach draußen.", 12)
    text(44, 670, "Steht meist in der PV-Planung oder der Prognose-Integration.", 12)
    text(44, 688, "A_s liefert Home Assistant laufend über sun.sun (Attribut azimuth).", 12)


def schnitt():
    """Kasten 2: Neigung β, Sonnenhöhe h, Flächennormale und Einfallswinkel θ."""
    kasten(570, 110, 580, 600, "#ECEFF1", "#546E7A", "Schnitt durch die Dachfläche",
           "Neigung β, Sonnenhöhe h und Einfallswinkel θ", "#ffffff")
    beta, hoehe = 40.0, 20.0  # Beispiel: Sonne von vorn (Δ = 0) → θ = 90° − (h + β) = 30°
    ex, ey = 680.0, 600.0
    ux, uy = cos(radians(beta)), -sin(radians(beta))
    nx, ny = -sin(radians(beta)), -cos(radians(beta))  # Flächennormale, nach draußen
    sxr, syr = -cos(radians(hoehe)), -sin(radians(hoehe))  # Richtung zur Sonne

    def am_dach(t, laenge=380.0):
        return ex + t * laenge * ux, ey + t * laenge * uy

    rx, ry = am_dach(1.0)
    cx, cy = am_dach(0.51)
    linie([(ex, ey), (ex, 640)], "#546E7A", 3)
    linie([(ex, 640), (1135, 640)], "#546E7A", 3)
    text(ex - 8, 634, "Kniestock", 11.5, True, TUERKIS_TEXT, "end")
    text(1132, 624, "Raum", 12, True, "#90A4AE", "end")
    text(590, 560, "draußen", 12, True, "#90A4AE")
    linie([(ex - 28 * ux, ey - 28 * uy), (rx, ry)], "#B0BEC5", 16)
    linie([(ex - 28 * ux, ey - 28 * uy), (rx, ry)], "#78909C", 1)
    linie([am_dach(0.40), am_dach(0.62)], "#90CAF9", 9)
    linie([am_dach(0.40), am_dach(0.62)], "#42A5F5", 1)
    r1, r2 = am_dach(0.55), am_dach(0.62)
    linie([(r1[0] + 12 * nx, r1[1] + 12 * ny), (r2[0] + 12 * nx, r2[1] + 12 * ny)], "#FB8C00", 7)
    linie([(904, 377), (r2[0] + 14 * nx + 4, r2[1] + 14 * ny + 2)], "#E65100", 1)
    text(907, 377, "Solar-Rollladen (außen)", 11.5, False, "#E65100", halo=True)
    text(rx, ry - 16, "First", 11.5, False, "#546E7A", "middle")
    text(cx - 5, cy + 42, "Dachfenster", 11.5, True, "#37474F", "middle", halo=True)
    # Neigung β gegen die Waagerechte
    linie([(ex, ey), (ex + 110, ey)], "#546E7A", 1.2, "4 4")
    bogen(ex, ey, 66, 0, -beta)
    text(ex + 80, ey - 26, "β  Neigung = Dachneigung", 12, True, "#5D4037", halo=True)
    teile.append(f'<circle cx="{f(ex)}" cy="{f(ey)}" r="4.5" fill="{TUERKIS}" stroke="#FFFFFF" stroke-width="1.5"/>')
    # Flächennormale
    nx_e, ny_e = cx + 165 * nx, cy + 165 * ny
    linie([(cx, cy), (nx_e, ny_e)], "#37474F", 1.6, pfeil="pfeil-grau")
    text(nx_e, ny_e - 32, "Flächennormale", 12, True, "#37474F", "middle", halo=True)
    text(nx_e, ny_e - 16, "senkrecht zur Scheibe", 11.5, False, "#546E7A", "middle", halo=True)
    # Sonnenstrahl, Sonnenhöhe h
    sonne_x, sonne_y = cx + 205 * sxr, cy + 205 * syr
    linie([(sonne_x - 18 * sxr, sonne_y - 18 * syr), (cx - 4 * sxr, cy - 4 * syr)], "#F9A825", 2.2,
          pfeil="pfeil-gelb")
    linie([(cx, cy), (cx - 260 * sxr, cy - 260 * syr)], "#F9A825", 1.5, "5 4")
    sonne(sonne_x, sonne_y)
    text(668, 396, "Sonnenstrahl", 11.5, False, "#E65100", halo=True)
    linie([(cx, cy), (cx - 140, cy)], "#546E7A", 1.2, "4 4")
    w_sonne = degrees(atan2(syr, sxr)) % 360
    bogen(cx, cy, 115, 180, w_sonne)
    text(cx - 146, cy - 12, "h  Sonnenhöhe", 12, True, "#5D4037", "end", halo=True)
    # Einfallswinkel θ zwischen Flächennormale und Richtung zur Sonne
    w_normale = degrees(atan2(ny, nx)) % 360
    bogen(cx, cy, 62, w_normale, w_sonne, "#B71C1C", 2)
    wm = radians((w_normale + w_sonne) / 2)
    text(cx + 84 * cos(wm), cy + 84 * sin(wm), "θ", 15, True, "#B71C1C", "middle", halo=True)
    # Formel
    rechteck(832, 172, 304, 122, "#FFFFFF", "#90A4AE", 1.2, 8)
    text(846, 192, "cos θ = sin h · cos β", 12, True, "#263238", familie=MONO)
    text(846 + 43, 212, "+ cos h · sin β · cos Δ", 12, True, "#263238", familie=MONO)
    text(846, 236, "θ Einfallswinkel: Sonnenstrahl ↔ Flächennormale", 11.5, False, "#37474F")
    text(846, 258, "Sonne trifft die Scheibe:", 12, False, "#37474F")
    text(846, 276, "h > 0 und cos θ > 0", 12.5, True, "#B71C1C")
    text(584, 664, "θ = 0°: senkrecht auf die Scheibe · 90°: streifend · über 90°: Sonne hinter der Fläche",
         11.5)
    text(584, 682, "Beispiel im Bild: β = 40°, Sonne von vorn (Δ = 0°) mit h = 20° → θ = 30°", 11.5)
    text(584, 700, "β z. B. aus der Prognose-Integration · h liefert Home Assistant über sun.sun (Attribut elevation)", 11.5)


def helligkeit():
    """Kasten 3: PV-Leistung → Einstrahlung G → Helligkeit E."""
    kasten(1170, 110, 480, 600, "#FFF4E6", "#E65100", "Helligkeit aus der PV",
           "Die PV liegt in derselben Ebene und misst, was auf die Scheibe fällt", "#ffffff")
    for y, titel, wert, betont in [
        (185, "PV-Leistung (DC) der Fensterseite", "P = 4,25 kW (Beispiel bei 10 kWp)", False),
        (300, "Einstrahlung auf die Fläche", "G = P / (kWp · PR) · 1000 = 500 W/m²", False),
        (415, "Helligkeit auf der Fläche", "E ≈ G · 110 = 55 000 lx", True),
    ]:
        rechteck(1200, y, 420, 60, "#FFFFFF", "#E65100", 1.4, 6)
        text(1214, y + 19, titel, 13, True, "#263238")
        text(1214, y + 41, wert, 13.5, betont, "#BF360C" if betont else "#37474F")
    for y, zeile1, zeile2 in [
        (247, "PR = 0,85 (Performance Ratio, DC-Seite)", "Verluste durch Wärme, Schmutz, Leitungen"),
        (362, "110 lx pro W/m²", "Lichtausbeute des Sonnenlichts (grob 100–120)"),
    ]:
        linie([(1240, y + 2), (1240, y + 50)], "#E65100", 1.8, pfeil="pfeil-orange")
        text(1256, y + 17, zeile1, 12.5, True, "#BF360C")
        text(1256, y + 35, zeile2, 11.5, False, "#546E7A")
    text(1200, 500, "Einordnung", 12.5, True, "#263238")
    rechteck(1200, 520, 420, 20, "url(#luxskala)", "#90A4AE", 1, 3)

    def lux_x(lux: float) -> float:
        return 1200 + lux / 100000 * 420

    for lux, beschriftung in [(0, "0"), (20000, "20 000"), (40000, "40 000"), (100000, "100 000 lx")]:
        x = lux_x(lux)
        linie([(x, 540), (x, 547)], "#546E7A", 1.2)
        anker = "start" if lux == 0 else ("end" if lux == 100000 else "middle")
        text(x, 557, beschriftung, 11, False, "#455A64", anker)
    linie([(lux_x(40000), 514), (lux_x(40000), 546)], "#BF360C", 2)
    text(lux_x(10000), 575, "bedeckt", 11.5, False, "#546E7A", "middle")
    text(lux_x(40000), 575, "Schwelle", 11.5, True, "#BF360C", "middle")
    text(lux_x(72000), 575, "direkte Sonne", 11.5, False, "#546E7A", "middle")
    bx = lux_x(55000)
    teile.append(f'<path d="M{f(bx - 6)},511 L{f(bx + 6)},511 L{f(bx)},519 z" fill="#263238"/>')
    text(bx, 502, "Beispiel", 11, True, "#263238", "middle")
    text(1184, 616, "Nur Module derselben Ebene wie das Fenster,", 12)
    text(1184, 634, "DC-Leistung vor dem Wechselrichter, nicht die Einspeisung.", 12)
    text(1184, 652, "Zu niedrig, wenn der Wechselrichter abregelt (Nulleinspeisung oder", 12)
    text(1184, 670, "Einspeisegrenze), bei Schnee oder Teilverschattung der Module.", 12)
    text(1184, 688, "Die Umrechnung ist eine Schätzung (etwa ±15 %).", 12)


TUERKIS, TUERKIS_TEXT = "#00ACC1", "#00838F"


def formel(x, y, s, groesse=12.0, farbe="#263238"):
    """Formel in Monospace."""
    text(x, y, s, groesse, True, farbe, familie=MONO)


def masslinie(a, b, beschriftung, versatz=12.0, farbe="#455A64"):
    """Maßlinie von a nach b mit Endstrichen; Beschriftung um versatz neben der Linienmitte."""
    (x1, y1), (x2, y2) = a, b
    laenge = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
    nx, ny = -(y2 - y1) / laenge, (x2 - x1) / laenge
    linie([a, b], farbe, 1.1)
    for x, y in (a, b):
        linie([(x - 5 * nx, y - 5 * ny), (x + 5 * nx, y + 5 * ny)], farbe, 1.1)
    if beschriftung:
        text((x1 + x2) / 2 + versatz * nx, (y1 + y2) / 2 + versatz * ny, beschriftung, 12, True, "#263238",
             "middle", halo=True)


def flaeche(punkte, fuellung, deckkraft=1.0, rand="none", breite=1.0, strich=None):
    d = "M" + " L".join(f"{f(x)},{f(y)}" for x, y in punkte) + " z"
    attr = f'd="{d}" fill="{fuellung}" fill-opacity="{f(deckkraft)}" stroke="{rand}" stroke-width="{f(breite)}"'
    if strich:
        attr += f' stroke-dasharray="{strich}"'
    teile.append(f"<path {attr}/>")


def masse():
    """Kasten 4: Maße für die Fleck-Regel (Boden- und Tisch-Ziel), Schnitt und Grundriss des Raums."""
    kasten(30, 730, 1620, 430, "#F3FAFB", TUERKIS_TEXT, "Maße für die Fleck-Regel (Boden- und Tisch-Ziel)",
           "Schnitt quer zur Traufe (links) und Grundriss mit Blick zum Fenster (Mitte) · Beispielwerte",
           "#ffffff")
    # Beispiel wie in docs/ENTWURF.md: Tisch 2,0–2,8 m vom Kniestock, Sonne von vorn mit h = 39°
    beta, zk, sf, lf = 40.0, 1.0, 0.3, 1.18
    xs, ts, zs, ys, bs = 2.0, 0.8, 0.75, 0.6, 1.6
    yf, bf, x_max, h = 1.0, 0.94, 3.6, 39.0
    cb, sb, th = cos(radians(beta)), sin(radians(beta)), tan(radians(h))
    s_treffer = (xs - (zk - zs) / th) / (cb + sb / th)
    p_fleck = 100 * (s_treffer - sf) / lf

    def glas(s):
        return s * cb, zk + s * sb

    def auf_hoehe(s, z_ziel):
        x, z = glas(s)
        return x + (z - z_ziel) / th

    # ---------- Schnitt (Meter → Bild: 95 px/m, Kniestock bei x = 300, Boden bei y = 1100) ----------
    k, x0, y0 = 95.0, 300.0, 1100.0

    def p(xm, zm):
        return x0 + k * xm, y0 - k * zm

    def dach(s, abstand=0.0):
        x, z = glas(s)
        return p(x - abstand * sb, z + abstand * cb)

    text(60, 818, "draußen", 12, True, "#90A4AE")
    text(775, 1088, "Raum", 12, True, "#90A4AE", "end")
    linie([p(0, 0), p(5.0, 0)], "#546E7A", 3)
    linie([p(0, 0), p(0, zk)], "#546E7A", 3)
    # Lichtbündel durch den offenen Teil des Glases bis zur Tischkante
    flaeche([p(*glas(sf)), p(*glas(s_treffer)), p(xs, zs), p(xs, 0), p(auf_hoehe(sf, 0), 0)], "#FFF176", 0.45)
    # Dach mit Glas und Rollladen
    linie([dach(-0.6), dach(2.6)], "#B0BEC5", 15)
    linie([dach(-0.6), dach(2.6)], "#78909C", 1)
    linie([dach(sf), dach(sf + lf)], "#90CAF9", 9)
    linie([dach(sf), dach(sf + lf)], "#42A5F5", 1)
    linie([dach(s_treffer, 0.1), dach(sf + lf, 0.1)], "#FB8C00", 7)
    # Schreibtisch
    linie([p(xs, zs), p(xs + ts, zs)], "#8D6E63", 5)
    for xb in (xs + 0.05, xs + ts - 0.05):
        linie([p(xb, zs), p(xb, 0)], "#8D6E63", 2.5)
    text(p(xs + ts / 2, 0.3)[0], p(xs + ts / 2, 0.3)[1], "Schreibtisch", 11.5, True, "#5D4037", "middle", halo=True)
    # parallele Sonnenstrahlen: draußen durchgezogen, im Raum gestrichelt
    lang = 0.42
    for s in (sf, s_treffer, sf + lf):
        x, z = glas(s)
        anfang = p(x - lang * cos(radians(h)), z + lang * sin(radians(h)))
        ende = dach(s, 0.16) if s == sf + lf else p(x, z)
        linie([anfang, ende], "#F9A825", 2)
    linie([p(*glas(sf)), p(auf_hoehe(sf, 0), 0)], "#F9A825", 1.6, "5 4")
    linie([p(*glas(s_treffer)), p(xs, zs)], "#E65100", 1.8, "5 4")
    linie([p(*glas(sf + lf)), p(auf_hoehe(sf + lf, zs), zs)], "#E53935", 1.6, "3 4")
    xm, zm = glas(s_treffer)
    sonne(*p(xm - 1.55 * cos(radians(h)), zm + 1.55 * sin(radians(h))))
    # Winkel h am Boden (Sonne von vorn, Δ = 0°: dort ist h_p = h)
    bx, by = p(auf_hoehe(sf, 0), 0)
    bogen(bx, by, 34, 180, 180 + h, "#5D4037", 1.4)
    text(bx - 50, by - 13, "h", 12, True, "#5D4037", "middle", halo=True)
    # Beschriftungen im Schnitt
    rx, ry = dach((s_treffer + sf + lf) / 2, 0.16)
    linie([p(2.08, 2.47), (rx, ry)], "#E65100", 1)
    text(*p(2.1, 2.5), "Solar-Rollladen deckt von oben ab", 11.5, False, "#E65100", halo=True)
    text(*p(1.18, 1.36), "Grenzstrahl: trifft gerade die Tischkante", 11.5, True, "#E65100", halo=True)
    text(*p(2.25, 1.10), "abgedeckt: träfe den Tisch", 11.5, True, "#E53935", halo=True)
    # Bezugspunkt: Kniestock trifft Schräge
    teile.append(f'<circle cx="{f(p(0, zk)[0])}" cy="{f(p(0, zk)[1])}" r="5" fill="{TUERKIS}" '
                 'stroke="#FFFFFF" stroke-width="1.5"/>')
    text(292, 1060, "Kniestock", 12, True, TUERKIS_TEXT, "end")
    text(292, 1078, "oben = Bezugspunkt", 11.5, False, TUERKIS_TEXT, "end")
    # Maße
    masslinie(p(0.12, 0), p(0.12, zk), "z_K", 16)
    masslinie(dach(0, 0.62), dach(sf, 0.62), "s_F", -14)
    masslinie(dach(sf, 0.62), dach(sf + lf, 0.62), "l_F", -14)
    linie([p(0, zk), p(0.5, zk)], "#546E7A", 1.1, "4 3")
    bogen(*p(0, zk), 34, 0, -beta)
    text(p(0, zk)[0] + 46, p(0, zk)[1] - 11, "β", 13, True, "#5D4037", "middle", halo=True)
    masslinie(p(0, -0.2), p(xs, -0.2), "x_S", 11)
    masslinie(p(xs, -0.2), p(xs + ts, -0.2), "t_S", 11)
    masslinie(p(0, -0.48), p(x_max, -0.48), "", 0)
    linie([p(x_max, 0), p(x_max, -0.48)], "#455A64", 1, "3 3")
    text(p(x_max, -0.48)[0] + 10, p(x_max, -0.48)[1], "x_max (Boden-Ziel)", 11.5,
         True, "#263238")
    masslinie(p(xs + ts + 0.2, 0), p(xs + ts + 0.2, zs), "z_S", 14)

    # ---------- Grundriss mit Blick zum Fenster (55 px/m, Kniestock oben, Seitenwand links) ----------
    k2, wx, wy = 55.0, 860.0, 842.0

    def g(ym, xm):
        return wx + k2 * ym, wy + k2 * xm

    # Raumbreite 5,8 m: Bis dahin reichen die Beschriftungen rechts im Grundriss; rechter
    # Rand bei x = 1179, der Rechenweg beginnt bei 1196.
    rechteck(*g(0, 0), 5.8 * k2, 4.4 * k2, "#FFFFFF", "#CFD8DC", 1)
    x_unten, x_oben = auf_hoehe(sf, zs), xs
    flaeche([g(yf, x_unten), g(yf + bf, x_unten), g(yf + bf, x_oben), g(yf, x_oben)], "#FFF176", 0.6)
    d = radians(30)

    def seitlich(s):
        x, z = glas(s)
        return x + (z - zs) * cos(d) / th, -(z - zs) * sin(d) / th

    (xu, vu), (xo, vo) = seitlich(sf), seitlich(s_treffer)
    flaeche([g(yf + vu, xu), g(yf + bf + vu, xu), g(yf + bf + vo, xo), g(yf + vo, xo)], "#FFFFFF", 0,
            "#FB8C00", 1.4, "5 4")
    flaeche([g(yf, sf * cb), g(yf + bf, sf * cb), g(yf + bf, (sf + lf) * cb), g(yf, (sf + lf) * cb)],
            "#BBDEFB", 0.9, "#42A5F5", 1.2)
    flaeche([g(yf, s_treffer * cb), g(yf + bf, s_treffer * cb), g(yf + bf, (sf + lf) * cb),
             g(yf, (sf + lf) * cb)], "#FB8C00", 0.55)
    rechteck(*g(ys, xs), bs * k2, ts * k2, "#D7CCC8", "#8D6E63", 1.4, 2)
    text(*g(ys + bs / 2, xs + ts / 2), "Schreibtisch", 11.5, True, "#5D4037", "middle")
    linie([g(0, 0), g(5.8, 0)], TUERKIS, 4)
    linie([g(0, 0), g(0, 4.4)], "#546E7A", 3)
    text(*g(2.1, -0.75), "Kniestock = Bezug, y entlang", 11.5, True, TUERKIS_TEXT)
    text(*g(0.12, 4.2), "Seitenwand links", 11.5, False, "#546E7A")
    text(*g(yf + bf + 0.15, 0.62), "sichtbares Glas (abgedeckt orange)", 11.5, False, "#1565C0", halo=True)
    text(*g(yf + bf + 0.15, 1.45), "Fleck auf Tischhöhe", 11.5, False, "#5D4037", halo=True)
    text(*g(yf + bf + 0.15, 1.75), "gestrichelt: Sonne von rechts (Δ = 30°)", 11.5, False, "#E65100", halo=True)
    linie([g(4.7, 1.0), g(4.7, 0.1)], "#3E2723", 2, pfeil="pfeil-braun")
    text(*g(4.55, 1.2), "A_f: nach draußen", 11.5, True, "#3E2723", "middle", halo=True)
    linie([g(4.7, 2.2), g(4.7, 3.1)], "#455A64", 1.6, pfeil="pfeil-grau")
    text(*g(4.55, 3.35), "x: in den Raum", 11.5, True, "#455A64", "middle", halo=True)
    masslinie(g(0, -0.38), g(yf, -0.38), "y_F", -11)
    masslinie(g(yf, -0.38), g(yf + bf, -0.38), "b_F", -11)
    masslinie(g(0, xs + ts + 0.35), g(ys, xs + ts + 0.35), "y_S", 12)
    masslinie(g(ys, xs + ts + 0.35), g(ys + bs, xs + ts + 0.35), "b_S", 12)

    # ---------- Rechenweg ----------
    rechteck(1196, 790, 440, 358, "#FFFFFF", TUERKIS_TEXT, 1.2, 8)
    zeilen = [
        ("t", "So rechnet die Fleck-Regel", 13, True),
        ("t", "Glasstreifen im Abstand s, von s_F bis s_F + l_F:", 11.5, False),
        ("f", "z = z_K + s · sin β,  x = s · cos β", 12, True),
        ("t", "Strahl bis auf die Zielhöhe z_Ziel (Tisch: z_S):", 11.5, False),
        ("f", "x_T = x + (z − z_Ziel) · cos Δ / tan h", 12, True),
        ("f", "y_T = y − (z − z_Ziel) · sin Δ / tan h", 12, True),
        ("t", "Trifft (x_T, y_T) den Tisch, deckt der Rollladen den Streifen ab.", 11.5, False),
        ("t", "Er kommt von oben und deckt bis zum untersten Treffer ab:", 11.5, False),
        ("f", "p_Fleck = 100 · (s_Treffer − s_F) / l_F", 12, True),
        ("t", "Boden-Ziel: genauso, mit z_Ziel = 0, Fläche ab x_max, mind. p_min.", 11.5, False),
        ("t", "Bild ohne Rollladen-Abstand a. Danach Motorposition (Kalibrierung).", 11.5, False),
        ("t", "Bild: β 40°, z_K 1,0 m, s_F 0,3 m, l_F 1,18 m, Tisch 2,0–2,8 m,", 11.5, False),
        ("t", f"z_S 0,75 m, h 39°, Δ 0° → p_Fleck ≈ {p_fleck:.1f} %".replace(".", ","), 11.5, True),
        ("t", "Laibung: Das Glas sitzt 20–30 cm hinter der Innenfläche. Der Fleck", 11.5, False),
        ("t", "fällt tiefer (30 cm: h 18° gut 0,5 m, h 10° rund 1,1 m): als d eintragen.", 11.5, False),
        ("t", "Die Regeln selbst zeigt der Entscheidungsbaum (flow-beschattung.svg).", 11.5, False),
    ]
    for i, (art, inhalt, groesse, fett) in enumerate(zeilen):
        y = 810 + 21.4 * i
        if art == "f":
            formel(1210, y, inhalt, groesse)
        else:
            text(1210, y, inhalt, groesse, fett, "#263238" if fett else "#37474F")


def zusammensetzen() -> str:
    pfeile = "".join(
        f'<marker id="{name}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" markerHeight="9" '
        f'markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path d="M0,0.8 L10,5 L0,9.2 z" '
        f'fill="{farbe}"/></marker>'
        for name, farbe in [("pfeil-braun", "#3E2723"), ("pfeil-grau", "#37474F"),
                            ("pfeil-orange", "#E65100"), ("pfeil-gelb", "#F9A825")]
    )
    verlauf = ('<linearGradient id="luxskala" x1="0" y1="0" x2="1" y2="0">'
               '<stop offset="0" stop-color="#CFD8DC"/><stop offset="0.2" stop-color="#FFF9C4"/>'
               '<stop offset="0.4" stop-color="#FFE082"/><stop offset="1" stop-color="#F9A825"/>'
               '</linearGradient>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {BREITE} {HOEHE}" width="{BREITE}" '
            f'height="{HOEHE}" font-family="{SCHRIFT}">\n<defs>{pfeile}{verlauf}</defs>\n'
            + "\n".join(teile) + "\n</svg>\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--ziel", type=Path, default=ZIEL, help=f"Ausgabedatei (Standard: {ZIEL})")
    args = parser.parse_args(argv)
    args.ziel.parent.mkdir(parents=True, exist_ok=True)
    # newline="\n": Unter Windows schriebe write_text sonst CRLF, eingecheckt ist LF
    # (.gitattributes), und tests/test_bilder.py vergleicht Byte für Byte.
    args.ziel.write_text(zeichnen(), encoding="utf-8", newline="\n")
    print("geschrieben:", args.ziel)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
