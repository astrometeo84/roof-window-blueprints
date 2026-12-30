#!/usr/bin/env python3
"""Zeichnet docs/bilder/rollladen-messung.svg: wie man das freie Glas je Position misst.

Schnitt quer durch das Fenster. Alle Längen sind schematisch, keine Messwerte.
Aufruf: uv run python scripts/skizze_messung.py [--ziel DATEI]
"""

from __future__ import annotations

import argparse
from math import cos, radians, sin
from pathlib import Path
from xml.sax.saxutils import escape

ZIEL = Path(__file__).resolve().parent.parent / "docs" / "bilder" / "rollladen-messung.svg"
BREITE, HOEHE = 1160, 640
BETA, H = radians(40), radians(20)      # Neigung, Sonnenhöhe (Sonne von vorn)
X0, Y0 = 230, 455                       # untere Innenkante des Rahmens, Innenseite des Glases
GLAS, FREI, A = 380, 215, 110           # sichtbares Glas, freies Glas, Rollladen-Abstand
V = (sin(BETA) * sin(H) - cos(BETA) * cos(H)) / (sin(H) * cos(BETA) + cos(H) * sin(BETA))
LICHT = FREI - A * V                    # bis hier fällt die schräge Sonne aufs Glas
SCHRIFT = "Arial, 'Helvetica Neue', Helvetica, 'Liberation Sans', sans-serif"
DUNKEL, BLAU, ROT, GRUEN, SONNE = "#263238", "#0277BD", "#C62828", "#2E7D32", "#EF6C00"
teile: list[str] = []


def p(s: float, n: float) -> tuple[float, float]:
    """s entlang der Schräge nach oben, n senkrecht zum Glas nach außen."""
    return X0 + s * cos(BETA) - n * sin(BETA), Y0 - s * sin(BETA) - n * cos(BETA)


def pfad(punkte, farbe, breite=2.0, strich="", fuellung="none", enden="", zu=False):
    d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in punkte) + (" z" if zu else "")
    extra = f' stroke-dasharray="{strich}"' if strich else ""
    if "a" in enden:
        extra += f' marker-start="url(#pfeil-{farbe[1:]})"'
    if "e" in enden:
        extra += f' marker-end="url(#pfeil-{farbe[1:]})"'
    teile.append(f'<path d="{d}" fill="{fuellung}" stroke="{farbe}" stroke-width="{breite}"{extra}/>')


def platte(s1, s2, n1, n2, fuellung, rand):
    pfad([p(s1, n1), p(s2, n1), p(s2, n2), p(s1, n2)], rand, 1.2, fuellung=fuellung, zu=True)


def text(x, y, s, groesse=15, fett=False, farbe=DUNKEL, anker="start"):
    gewicht = ' font-weight="bold"' if fett else ""
    teile.append(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{SCHRIFT}" font-size="{groesse}"{gewicht} '
                 f'fill="{farbe}" text-anchor="{anker}">{escape(s)}</text>')


def nummer(x, y, n, farbe):
    teile.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="13" fill="{farbe}" stroke="#FFFFFF" stroke-width="2"/>')
    text(x, y + 5, str(n), 15, True, "#FFFFFF", "middle")


def zeichne() -> str:
    teile.clear()
    teile.append(f'<rect width="{BREITE}" height="{HOEHE}" fill="#FFFFFF"/>')
    text(30, 40, "Freies Glas je Rollladen-Position messen", 22, True)
    text(30, 64, "Schnitt durch das Fenster von der Seite, schematisch", 14, farbe="#546E7A")

    # Sonne: Band zwischen unterer Glaskante und Rollladenkante, Strahl ins Zimmer
    def strahl(s, n, vor, zurueck):
        x, y = p(s, n)
        return [(x - vor * cos(H), y - vor * sin(H)), (x + zurueck * cos(H), y + zurueck * sin(H))]
    oben, unten = strahl(LICHT, 0, 330, 150), strahl(0, 0, 190, 150)
    pfad([*oben, unten[1], unten[0]], "none", 0, fuellung="#FFF3E0", zu=True)
    pfad(oben, SONNE, 2.5, enden="e")
    pfad(unten, SONNE, 1.5, strich="8 5", enden="e")

    platte(-34, GLAS + 34, 0, 10, "#B3E5FC", "#0288D1")                  # Scheibe, reicht in den Rahmen
    # Rahmen um die Scheibe; außen zurückgesetzt, damit der untere Strahl frei bleibt.
    for s1, s2, n1, n2 in ((-52, -22, 10, 30), (-52, 0, -22, 0),
                           (GLAS + 22, GLAS + 52, 10, 30), (GLAS, GLAS + 52, -22, 0)):
        platte(s1, s2, n1, n2, "#D7CCC8", "#6D4C41")
    platte(FREI, GLAS + 52, A, A + 9, "#78909C", "#37474F")              # Rollladen
    pfad([p(FREI, A), p(FREI, 0)], ROT, 2.5, strich="7 4")               # senkrecht messen
    pfad([p(FREI - 14, 0), p(FREI - 14, 14), p(FREI, 14)], ROT, 1.5)
    pfad([p(GLAS - 45, 0), p(GLAS - 45, A)], BLAU, 2, enden="ae")        # Abstand a
    for bis, n, farbe in ((FREI, -48, ROT), (GLAS, -92, GRUEN)):         # Maßlinien im Raum
        for s in (0, bis):
            pfad([p(s, -26 if s in (0, GLAS) else -4), p(s, n - 8)], farbe, 1)
        pfad([p(0, n), p(bis, n)], farbe, 2, enden="ae")

    nummer(*p(GLAS + 20, A + 28), 1, "#37474F")
    nummer(*p(GLAS - 26, A / 2 + 8), 2, BLAU)
    nummer(*p(GLAS / 2 + 60, -92), 3, GRUEN)
    nummer(*p(FREI / 2, -48), 4, ROT)
    # Strich auf dem Glas, wo der Strahl auftrifft; die 5 sitzt daneben, damit der Strich frei bleibt.
    pfad([p(LICHT, -12), p(LICHT, 14)], SONNE, 4)
    nummer(*p(LICHT + 36, -20), 5, SONNE)
    text(562, 140, "oben", 15, True)
    text(562, 158, "(Rollladenkasten)", 14)
    text(183, 511, "unten", 15, True, anker="end")
    text(40, 170, "außen", 15, True, "#546E7A")
    text(560, 590, "innen", 15, True, "#546E7A")
    text(*(oben[0][0] - 6, oben[0][1] - 10), "Sonne", 15, True, SONNE)

    x, y = 700, 112
    for n, farbe, titel, zeilen in (
        (1, "#37474F", "Rollladen-Ebene", ["die Innenseite der Lamellen, zum Glas hin"]),
        (2, BLAU, "Rollladen-Abstand a", ["senkrecht von 1 bis zur Innenseite des Glases,", "die Glasdicke zählt mit"]),
        (3, GRUEN, "sichtbares Glas", ["zwischen den Innenkanten des Rahmens,", "ohne Rahmen"]),
        (4, ROT, "freies Glas in cm: das misst du", ["von der unteren Innenkante bis zu der Stelle,",
                                                      "die senkrecht unter der Rollladenkante liegt"]),
        (5, SONNE, "bis hier fällt schräge Sonne aufs Glas", ["nicht messen: Das rechnet der Blueprint", "aus a und dem Sonnenstand"]),
    ):
        nummer(x, y - 5, n, farbe)
        text(x + 26, y, titel, 16, True, farbe)
        for i, zeile in enumerate(zeilen, 1):
            text(x + 26, y + 20 * i, zeile, 14)
        y += 38 + 20 * len(zeilen)
    teile.append(f'<rect x="686" y="{y - 14}" width="444" height="104" rx="8" fill="#FFEBEE" stroke="{ROT}"/>')
    text(702, y + 12, "Senkrecht messen", 16, True, ROT)
    text(702, y + 34, "Schau so aufs Glas, dass das Spiegelbild deines Auges", 14)
    text(702, y + 54, "genau auf der Rollladenkante liegt. Dann blickst du", 14)
    text(702, y + 74, "senkrecht aufs Glas.", 14)

    marken = "".join(
        f'<marker id="pfeil-{c[1:]}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="11" markerHeight="11" '
        f'markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path d="M0,1 L10,5 L0,9 z" fill="{c}"/></marker>'
        for c in (BLAU, ROT, GRUEN, SONNE))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {BREITE} {HOEHE}" role="img" '
            'aria-label="Freies Glas senkrecht zur Scheibe messen; Rollladen-Abstand a bis zur Innenseite des Glases">\n'
            f"<defs>{marken}</defs>\n" + "\n".join(teile) + "\n</svg>\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ziel", type=Path, default=ZIEL)
    parser.parse_args().ziel.write_text(zeichne(), encoding="utf-8", newline="\n")
