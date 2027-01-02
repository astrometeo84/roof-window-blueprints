#!/usr/bin/env python3
"""Zeichnet docs/bilder/flow-beschattung.svg: den Entscheidungsbaum der Beschattung (ENTWURF 4.3).

Stil wie die Flow-Bilder der anderen Projekte: Reiter, Raster, Gruppen, Knoten mit Anschlüssen,
Leitungen, Statuszeilen und Infokästen.

Aufruf (nur Standardbibliothek):
    uv run python scripts/flow_beschattung.py
    uv run python scripts/flow_beschattung.py --ziel /tmp/test.svg

Ändert sich die Logik in docs/ENTWURF.md (4.3), hier nachziehen, STAND anpassen und neu erzeugen.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape

STAND = "30.12.2026"
WURZEL = Path(__file__).resolve().parent.parent
ZIEL = WURZEL / "docs" / "bilder" / "flow-beschattung.svg"

SCHRIFT = "Arial, 'Helvetica Neue', Helvetica, 'Liberation Sans', sans-serif"
MONO = "Consolas, Menlo, 'DejaVu Sans Mono', 'Liberation Mono', monospace"

# Zeichenbreiten in 1/1000 em (Helvetica = Arial = Liberation Sans). Fehlende Zeichen: 0,6 em.
_ZIFFERN = {str(z): 556 for z in range(10)}
_NORMAL = {
    **_ZIFFERN,
    " ": 278, "!": 278, '"': 355, "%": 889, "&": 667, "'": 191, "(": 333, ")": 333, "*": 389,
    "+": 584, ",": 278, "-": 333, ".": 278, "/": 278, ":": 278, ";": 278, "<": 584, "=": 584,
    ">": 584, "?": 556, "A": 667, "B": 667, "C": 722, "D": 722, "E": 667, "F": 611, "G": 778,
    "H": 722, "I": 278, "J": 500, "K": 667, "L": 556, "M": 833, "N": 722, "O": 778, "P": 667,
    "Q": 778, "R": 722, "S": 667, "T": 611, "U": 722, "V": 667, "W": 944, "X": 667, "Y": 667,
    "Z": 611, "_": 556, "a": 556, "b": 556, "c": 500, "d": 556, "e": 556, "f": 278, "g": 556,
    "h": 556, "i": 222, "j": 222, "k": 500, "l": 222, "m": 833, "n": 556, "o": 556, "p": 556,
    "q": 556, "r": 333, "s": 500, "t": 278, "u": 556, "v": 500, "w": 722, "x": 500, "y": 500,
    "z": 500, "ä": 556, "ö": 556, "ü": 556, "Ä": 667, "Ö": 778, "Ü": 722, "ß": 611, "°": 400,
    "·": 333, "–": 556, "−": 584, "≥": 549, "≤": 549, "≠": 549, "→": 1000, "…": 1000, "„": 333,
    "“": 333, "θ": 556, "β": 575, "Δ": 668, "×": 584,
}
_FETT = {
    **_ZIFFERN,
    " ": 278, "!": 333, "%": 889, "(": 333, ")": 333, "+": 584, ",": 278, "-": 333, ".": 278,
    "/": 278, ":": 333, "<": 584, "=": 584, ">": 584, "?": 611, "A": 722, "B": 722, "C": 722,
    "D": 722, "E": 667, "F": 611, "G": 778, "H": 722, "I": 278, "K": 722, "L": 611, "M": 833,
    "N": 722, "O": 778, "P": 667, "R": 722, "S": 667, "T": 611, "U": 722, "V": 667, "W": 944,
    "Z": 611, "_": 556, "a": 556, "b": 611, "c": 556, "d": 611, "e": 556, "f": 333, "g": 611,
    "h": 611, "i": 278, "j": 278, "k": 556, "l": 278, "m": 889, "n": 611, "o": 611, "p": 611,
    "q": 611, "r": 389, "s": 556, "t": 333, "u": 611, "v": 556, "w": 778, "x": 556, "y": 556,
    "z": 500, "ä": 556, "ö": 611, "ü": 611, "ß": 611, "°": 400, "·": 333, "–": 556, "−": 584,
    "≥": 549, "≤": 549, "→": 1000, "θ": 611, "Δ": 668,
}


def textbreite(text: str, groesse: float, fett: bool = False) -> float:
    tabelle = _FETT if fett else _NORMAL
    return sum(tabelle.get(z, 600) for z in text) * groesse / 1000


def monobreite(text: str, groesse: float) -> float:
    """Breite in Monospace mit 0,6 em je Zeichen (DejaVu Sans Mono; Consolas ist schmaler)."""
    return len(text) * groesse * 0.602


teile: list[str] = []


def f(z: float) -> str:
    return f"{z:.1f}".rstrip("0").rstrip(".")


def text(x, y, s, groesse=13.0, fett=False, farbe="#222222", anker="start", familie=None, halo=False):
    attr = [f'x="{f(x)}"', f'y="{f(y)}"', f'font-family="{familie or SCHRIFT}"', f'font-size="{f(groesse)}"']
    if fett:
        attr.append('font-weight="bold"')
    attr += [f'fill="{farbe}"', f'text-anchor="{anker}"', 'dominant-baseline="central"']
    if halo:
        attr.append('stroke="#FFFFFF" stroke-width="4" stroke-linejoin="round" paint-order="stroke"')
    teile.append(f"<text {' '.join(attr)}>{escape(s)}</text>")


def rechteck(x, y, b, h, fuellung, rand="none", breite=1.0, rund=0.0, extra=""):
    teile.append(f'<rect x="{f(x)}" y="{f(y)}" width="{f(b)}" height="{f(h)}" rx="{f(rund)}" '
                 f'fill="{fuellung}" stroke="{rand}" stroke-width="{f(breite)}"{extra}/>')


# Farben wie in den Flow-Bildern der anderen Projekte
GRUPPE = {
    "blau": ("#E6F2FC", "#64B5F6"),
    "gelb": ("#FFFBE3", "#FBC02D"),
    "gruen": ("#E9F6E8", "#66BB6A"),
    "grau": ("#F5F5F5", "#BDBDBD"),
}
MARKE = {"befund": "#E53935", "frage": "#F59E0B", "vorschlag": "#3B82F6"}
PUNKT = {"gruen": "#5CB85C", "orange": "#F59E0B", "blau": "#3B82F6"}


@dataclass
class Knoten:
    x: float
    y: float
    titel: str
    zeilen: list[str] = field(default_factory=list)
    ein: list[str] = field(default_factory=list)
    aus: list[str] = field(default_factory=list)
    symbol: str = "ƒ"
    farbe: str = "#95D48F"
    rechts: bool = False
    status: list[tuple] = field(default_factory=list)
    symbolgroesse: float = 11.0
    mindesthoehe: float = 0.0

    def __post_init__(self) -> None:
        beschriftet_ein = [t for t in self.ein if t]
        beschriftet_aus = [t for t in self.aus if t]
        self.breite_ein = max((textbreite(t, 11.5, True) for t in beschriftet_ein), default=0.0)
        self.breite_aus = max((textbreite(t, 11.5, True) for t in beschriftet_aus), default=0.0)
        if self.zeilen:
            text_b = max([textbreite(self.titel, 14, True)] + [monobreite(z, 12) for z in self.zeilen])
            hoehe_text = (1 + len(self.zeilen)) * 18 + 16
        else:
            text_b = textbreite(self.titel, 14)
            hoehe_text = 30
        anschluesse = max(len(self.ein), len(self.aus))
        self.h = max(hoehe_text, anschluesse * 22 + 10 if anschluesse > 1 else 30, self.mindesthoehe)
        if self.breite_ein:
            self.text_x = 9 + self.breite_ein + 12
        else:
            self.text_x = 12 if self.rechts else 38
        rechts_frei = (self.breite_aus + 9) if self.breite_aus else 0
        self.b = self.text_x + text_b + 12 + rechts_frei + (30 if self.rechts else 0)

    def ein_punkt(self, i: int = 0) -> tuple[float, float]:
        return self.x, self.y + self.h * (i + 1) / (len(self.ein) + 1)

    def aus_punkt(self, i: int = 0) -> tuple[float, float]:
        return self.x + self.b, self.y + self.h * (i + 1) / (len(self.aus) + 1)

    @property
    def rechte_kante(self) -> float:
        return self.x + self.b

    @property
    def unten(self) -> float:
        return self.y + self.h + 11 + 18 * max(len(self.status) - 1, 0) + 8

    def zeichnen(self) -> None:
        x, y, b, h = self.x, self.y, self.b, self.h
        rechteck(x, y, b, h, self.farbe, "#999999", 1, 5)
        if self.rechts:
            sx = x + b - 30
            teile.append(f'<path d="M{f(sx)},{f(y)} H{f(x + b - 5)} a5,5 0 0 1 5,5 V{f(y + h - 5)} '
                         f'a5,5 0 0 1 -5,5 H{f(sx)} z" fill="#000000" fill-opacity="0.13"/>')
            mitte = x + b - 15
        else:
            sx = x + 30
            teile.append(f'<path d="M{f(sx)},{f(y)} H{f(x + 5)} a5,5 0 0 0 -5,5 V{f(y + h - 5)} '
                         f'a5,5 0 0 0 5,5 H{f(sx)} z" fill="#000000" fill-opacity="0.13"/>')
            mitte = x + 15
        teile.append(f'<path d="M{f(sx)},{f(y)} V{f(y + h)}" stroke="#000000" stroke-opacity="0.12"/>')
        text(mitte, y + h / 2, self.symbol, self.symbolgroesse, True, "#FFFFFF", "middle")
        if self.zeilen:
            oben = y + (h - (1 + len(self.zeilen)) * 18) / 2 + 9
            text(x + self.text_x, oben, self.titel, 14, True)
            for i, zeile in enumerate(self.zeilen, start=1):
                # SVG verschluckt führende Leerzeichen: Einrückung als Versatz zeichnen
                einzug = (len(zeile) - len(zeile.lstrip(" "))) * 12 * 0.58
                text(x + self.text_x + einzug, oben + 18 * i, zeile.lstrip(" "), 12, False, "#3A2A12",
                     familie=MONO)
        else:
            text(x + self.text_x, y + h / 2, self.titel, 14)
        for i, name in enumerate(self.ein):
            px, py = self.ein_punkt(i)
            rechteck(px - 5, py - 5, 10, 10, "#D9D9D9", "#999999", 1, 3)
            if name:
                text(px + 9, py, name, 11.5, True, "#5A3A00")
        for i, name in enumerate(self.aus):
            px, py = self.aus_punkt(i)
            rechteck(px - 5, py - 5, 10, 10, "#D9D9D9", "#999999", 1, 3)
            if name:
                text(px - 9 - (30 if self.rechts else 0), py, name, 11.5, True, "#5A3A00", "end")

    def zeichnen_status(self) -> None:
        for k, (art, inhalt) in enumerate(self.status):
            yy = self.y + self.h + 11 + 18 * k
            einruecken = statuszeichen(self.x, yy, art)
            text(self.x + einruecken, yy, inhalt, 11.5, False, "#555555", halo=True)


def statuszeichen(x: float, y: float, art) -> float:
    """Zeichnet Punkt, Ring oder nummerierte Marke; gibt den Abstand für den Text zurück."""
    if art == "ring":
        teile.append(f'<circle cx="{f(x + 5)}" cy="{f(y)}" r="4" fill="#FFFFFF" stroke="#9E9E9E" stroke-width="2"/>')
        return 14
    if art in PUNKT:
        rechteck(x + 1, y - 4, 8, 8, PUNKT[art], "none", 0, 4)
        return 14
    sorte, nummer = art
    teile.append(f'<circle cx="{f(x + 7)}" cy="{f(y - 1.5)}" r="7.5" fill="{MARKE[sorte]}"/>')
    text(x + 7, y - 0.3, str(nummer), 10, True, "#FFFFFF", "middle")
    return 19


def gruppe(x, y, b, h, titel, farbe):
    fuellung, rand = GRUPPE[farbe]
    rechteck(x, y, b, h, fuellung, rand, 1.5, 6, ' fill-opacity="0.85"')
    text(x + 10, y + 14, titel, 13, True, "#333333")


def draht(von: tuple[float, float], nach: tuple[float, float]) -> None:
    x1, y1 = von[0] + 5, von[1]
    x2, y2 = nach[0] - 5, nach[1]
    c = max(45.0, (x2 - x1) / 2)
    d = f"M{f(x1)},{f(y1)} C{f(x1 + c)},{f(y1)} {f(x2 - c)},{f(y2)} {f(x2)},{f(y2)}"
    teile.append(f'<path d="{d}" fill="none" stroke="#FFFFFF" stroke-width="6" stroke-opacity="0.9"/>')
    teile.append(f'<path d="{d}" fill="none" stroke="#999999" stroke-width="3"/>')


def reiter(namen: list[str], aktiv: int, breite: float) -> None:
    rechteck(0, 0, breite, 40, "#F3F3F3")
    teile.append(f'<path d="M0,40 H{f(breite)}" stroke="#BBBBBB" stroke-width="1"/>')
    x = 12.0
    for i, name in enumerate(namen):
        b = textbreite(name, 13, i == aktiv) + 32
        if i == aktiv:
            teile.append(f'<path d="M{f(x)},40 V9 a3,3 0 0 1 3,-3 H{f(x + b - 3)} a3,3 0 0 1 3,3 V40" '
                         'fill="#FFFFFF" stroke="#BBBBBB" stroke-width="1"/>')
            teile.append(f'<path d="M{f(x + 1)},40 H{f(x + b - 1)}" stroke="#FFFFFF" stroke-width="2"/>')
            text(x + 16, 24, name, 13, True, "#333333")
        else:
            teile.append(f'<path d="M{f(x)},39 V11 a3,3 0 0 1 3,-3 H{f(x + b - 3)} a3,3 0 0 1 3,3 V39" '
                         'fill="#E9E9E9" stroke="#CCCCCC" stroke-width="1"/>')
            text(x + 16, 25, name, 13, False, "#888888")
        x += b + 6


def raster(breite: int, hoehe: int) -> None:
    d = " ".join(f"M{x},40 V{hoehe}" for x in range(0, breite + 1, 20))
    d += " " + " ".join(f"M0,{y} H{breite}" for y in range(40, hoehe + 1, 20))
    teile.append(f'<path d="{d}" stroke="#F0F0F0" stroke-width="1" fill="none"/>')


def infokasten(x, y, b, zeilen, groesse=12.5) -> float:
    """zeilen: Liste aus (art, text, fett); art None oder wie bei statuszeichen. Gibt die Höhe zurück."""
    h = len(zeilen) * 18.6 + 14
    rechteck(x, y, b, h, "#FFFFFF", "#999999", 1, 5)
    for i, (art, inhalt, fett) in enumerate(zeilen):
        yy = y + 16.2 + 18.6 * i
        einruecken = statuszeichen(x + 12, yy, art) if art else 0
        text(x + 12 + einruecken, yy, inhalt, groesse, fett, "#444444")
    return h


def legende(rechts: float, y: float) -> None:
    eintraege = [("gruen", "festgelegt"), ("blau", "hausweit wie Cover Automation v2"),
                 ("orange", "offen, eigenes Arbeitspaket"), ("ring", "Hinweis")]
    breiten = [14 + textbreite(t, 12.5) for _, t in eintraege]
    b = sum(breiten) + 22 * (len(eintraege) - 1) + 24
    x = rechts - b
    rechteck(x, y, b, 52, "#FFFFFF", "#999999", 1, 5)
    text(x + 12, y + 16.5, "Legende", 13, True, "#444444")
    xx = x + 12
    for (art, inhalt), breite in zip(eintraege, breiten):
        einruecken = statuszeichen(xx, y + 35.5, art)
        text(xx + einruecken, y + 35.5, inhalt, 12.5, False, "#444444")
        xx += breite + 22


def zeichnen() -> str:
    teile.clear()
    abstand = 16

    # ---------------- Spalte 1: Sonne und Temperaturen ----------------
    sonne = Knoten(34, 150, "sun.sun: h, A_s", symbol="sun", symbolgroesse=9.5, farbe="#A9D4F5",
                   aus=[""], status=[("ring", "Attribute elevation, azimuth")])
    einfall = Knoten(34, 204, "Sonneneinfall: θ", symbol="4.1", symbolgroesse=9.5, farbe="#86C1EE",
                     aus=[""], status=[("gruen", "Blueprint 4.1")])
    hell = Knoten(34, 258, "Helligkeit: E", symbol="4.2", symbolgroesse=9.5, farbe="#86C1EE",
                  aus=[""], status=[("gruen", "Blueprint 4.2, E ≈ G · 110")])
    innen = Knoten(34, 370, "Raum: T_innen", symbol="°C", farbe="#A9D4F5",
                   aus=[""], status=[("ring", "Sensor im Raum")])
    aussen = Knoten(34, 424, "Außen: T_außen", symbol="°C", farbe="#A9D4F5",
                    aus=[""], status=[("gruen", "eigener Sensor im Schatten")])
    breite1 = 230

    # ---------------- Spalte 2: Prüfung ----------------
    g2x = 20 + breite1 + abstand
    pruefung = Knoten(g2x + 15, 152, "Sonne auf dem Glas?",
                      ["h > 0 und cos θ > 0", "und E ≥ 40 000 lx", "ein 10 / aus 30 min"],
                      ein=["h", "θ", "E"], aus=["nein", "ja"], symbol="if", rechts=True,
                      status=[("ring", "nein: Ziel 100 % (offen)"),
                              ("ring", "h ≤ 0 oder cos θ ≤ 0: p_Fleck = p_Hitze = 100,"),
                              ("ring", "auch während der Verzögerung"),
                              ("gruen", "Schwelle und Zeiten einstellbar")])
    breite2 = pruefung.b + 15 + 24

    # ---------------- Spalte 3: Modus, Präsenz, Dashboard ----------------
    g3x = g2x + breite2 + abstand
    modus = Knoten(g3x + 15, 205, "Modus kalt / warm",
                   ["ΔT = T_außen − T_innen", "warm: ΔT > 5 K oder", "  (T_außen > 28 °C und", "   T_innen > 23 °C)",
                    "kalt: ΔT < 3 K und", "  (T_außen < 27 °C oder", "   T_innen < 22 °C)", "mind. 30 min je Modus"],
                   ein=["Sonne", "T_innen", "T_außen"], aus=["warm", "kalt"], symbol="if", rechts=True,
                   status=[("gruen", "Werte einstellbar")])
    raum = Knoten(g3x + 15, modus.unten + 48, "Raum belegt", symbol="P", farbe="#FFE38A",
                  aus=[""], status=[("orange", "Präsenzsensor, optional")])
    tisch = Knoten(g3x + 15, raum.y + 56, "Schreibtisch belegt", symbol="P", farbe="#FFE38A",
                   aus=[""], status=[("orange", "Leistungssensor, optional")])
    schalter_fleck = Knoten(g3x + 15, tisch.unten + 48, "Fleck-Regel", symbol="S", farbe="#A9D4F5",
                            aus=[""], status=[("gruen", "Schalter am Dashboard")])
    breite3 = max(modus.b, tisch.b) + 15 + 24

    # ---------------- Spalte 4: Regeln ----------------
    g4x = g3x + breite3 + abstand
    hitze = Knoten(g4x + 15, 205, "Hitze-Regel",
                   ["k = (cos θ − cos θ_auf)", "  / (cos θ_zu − cos θ_auf)", "k auf 0 … 1 begrenzt",
                    "p_Hitze = 100 −", "  (100 − p_unten) · k", "p_unten: p_min, leer 0 %"],
                   ein=["warm"], aus=["p_Hitze"], symbol="ƒ", rechts=True, farbe="#6FC26B",
                   status=[("gruen", "θ_auf 60°, θ_zu 20° einstellbar"),
                           ("gruen", "p_unten: 0 % nur, wenn der Raum leer ist")])
    fleck = Knoten(g4x + 15, 420, "Fleck-Regel",
                   ["nur bei Präsenz und", "Schalter an:", "Boden: Fleck bis x_max,", "  Grenze p_min",
                    "Tisch: kein Strahl, bis 0 %", "p_Fleck = Minimum"],
                   ein=["Modus", "Raum", "Tisch", "Schalter"], aus=["p_Fleck"], symbol="ƒ", rechts=True,
                   farbe="#6FC26B", status=[("gruen", "Maße einstellbar, mit Laibungstiefe d und Abstand a")])
    breite4 = max(hitze.b, fleck.b) + 15 + 24

    # ---------------- Spalte 5: Ziel ----------------
    g5x = g4x + breite4 + abstand
    ziel = Knoten(g5x + 15, 150, "Ziel-Position",
                  ["nein: 100 % (offen)", "kalt: p_Fleck", "warm: min(p_Fleck, p_Hitze)", "Motor: Glas-Kalibrierung"],
                  ein=["nein", "p_Hitze", "p_Fleck"], aus=["p_Ziel"], symbol="if", rechts=True,
                  mindesthoehe=124, status=[("gruen", "Kalibrierung: Stützpunkte, sonst wie CA v2"),
                                            ("ring", "100 % und 0 % bleiben Endlagen"),
                                            ("ring", "anders als CA v2: p_min begrenzt den Glasanteil")])
    _, ziel_y = ziel.aus_punkt(0)
    weiter = Knoten(ziel.rechte_kante + 30, ziel_y - 15, "→ Ausführung", symbol="→", farbe="#BFE6B9", ein=[""])
    breite5 = weiter.rechte_kante + 16 - g5x
    breite = int(max(1900, g5x + breite5 + 20))
    unten_oben = max(schalter_fleck.unten, fleck.unten, ziel.unten) + 12

    # ---------------- Ausführung, Zeile 1: Pause, Fenster, Tag oder Nacht ----------------
    oben_a = unten_oben + 26
    zeile_e = oben_a + 30
    ya1 = oben_a + 112
    pause = Knoten(34, zeile_e, "Pause (hausweit)", symbol="II", farbe="#A9D4F5", aus=[""],
                   status=[("blau", "an = pausiert, wie CA v2")])
    automatik = Knoten(34, zeile_e + 54, "Automatik Dachfenster", symbol="S", farbe="#A9D4F5", aus=[""],
                       status=[("gruen", "Schalter am Dashboard")])
    rein1 = Knoten(34, 0, "→ Ausführung", symbol="→", farbe="#BFE6B9", aus=[""])
    pausiert = Knoten(34 + max(pause.b, automatik.b, rein1.b) + 60, ya1, "Pausiert?",
                      ["Pause an oder", "Automatik aus"], ein=["Pause", "Schalter", "p_Ziel"], aus=["nein", "ja"],
                      symbol="if", rechts=True)
    rein1.y = pausiert.ein_punkt(2)[1] - 15
    rollladen_e = Knoten(pausiert.x + 40, zeile_e, "Rollladen: Zustand", symbol="io", farbe="#A9D4F5", aus=[""],
                         status=[("ring", "unavailable, unknown")])
    verfuegbar = Knoten(pausiert.rechte_kante + 70, ya1, "Verfügbar?", ["sonst nicht fahren"],
                        ein=["Zustand", "p_Ziel"], aus=["ja", "nein"], symbol="if", rechts=True)
    kontakt = Knoten(verfuegbar.x + 60, zeile_e, "Fensterkontakt", symbol="FK", symbolgroesse=9.5, farbe="#A9D4F5",
                     aus=[""], status=[("ring", "derselbe Kontakt wie in 4.4")])
    fenster = Knoten(verfuegbar.rechte_kante + 70, ya1, "Fenster offen?", ["offen, unbekannt:", "nicht fahren"],
                     ein=["Fenster", "p_Ziel"], aus=["zu", "offen"], symbol="if", rechts=True)
    nacht_e = Knoten(fenster.rechte_kante + 30, zeile_e, "Nachtmodus", symbol="N", farbe="#A9D4F5", aus=[""])
    zeit_e = Knoten(fenster.rechte_kante + 30, zeile_e + 54, "Öffnungszeit", symbol="t", farbe="#A9D4F5", aus=[""])
    tagnacht = Knoten(max(nacht_e.rechte_kante, zeit_e.rechte_kante) + 55, ya1, "Tag oder Nacht?",
                      ["Nachtmodus an: einmal zu", "öffnen nur nach dem", "Morgen-Öffnen und vor",
                       "Sonnenuntergang"],
                      ein=["Nacht", "Zeit", "p_Ziel"], aus=["Tag", "Nacht", "bleibt"], symbol="if", rechts=True,
                      status=[("blau", "Morgen-Öffnen zur Öffnungszeit, wie CA v2")])
    x_links = tagnacht.rechte_kante + 50
    nach_tag = Knoten(x_links, tagnacht.aus_punkt(0)[1] - 38, "→ Tag", symbol="→", farbe="#BFE6B9", ein=[""])
    nach_zu = Knoten(x_links, tagnacht.aus_punkt(1)[1] - 6, "→ zu (0 %)", symbol="→", farbe="#BFE6B9", ein=[""])
    stopp_pause = Knoten(pausiert.rechte_kante + 20, ya1 + 110, "keine Fahrt", symbol="×", farbe="#DDDDDD", ein=[""],
                         status=[("blau", "Ende wie CA v2: Nachtmodus nachholen,"),
                                 ("blau", "Beschattung neu bewerten, Öffnen nicht nachholen"),
                                 ("gruen", "Öffnen verpasst: zu, bis jemand von Hand öffnet"),
                                 ("gruen", "nach Öffnungszeit über 5 % offen: gilt als erfolgt"),
                                 ("gruen", "aktuelle Position ist der neue Bezug")])
    stopp_aus = Knoten(verfuegbar.rechte_kante + 60, ya1 + 110, "keine Fahrt", symbol="×", farbe="#DDDDDD", ein=[""],
                       status=[("gruen", "nach der Rückkehr 120 s warten,"),
                               ("gruen", "dann Hand prüfen und nachholen")])
    stopp_fenster = Knoten(fenster.rechte_kante + 60, ya1 + 142, "keine Fahrt", symbol="×", farbe="#DDDDDD",
                           ein=[""], status=[("gruen", "nach dem Schließen nachholen")])
    stopp_tag = Knoten(x_links, ya1 + 124, "bleibt, wie er ist", symbol="×", farbe="#DDDDDD", ein=[""],
                       status=[("ring", "z. B. vor dem Morgen-Öffnen")])

    # Die obere Zeile der Ausführung ist breiter als die Regeln: Bild bis hinter ihre Statuszeilen
    breite = max(breite, int(max(k.x + 14 + max([k.b] + [textbreite(s, 11.5) for _, s in k.status])
                                 for k in (nach_tag, nach_zu, stopp_tag)) + 36))

    # ---------------- Ausführung, Zeile 2: Handbedienung, Filter, Fahrt ----------------
    ya2 = ya1 + 272
    ist = Knoten(34, ya1 + 202, "Position p_ist", symbol="io", farbe="#A9D4F5", aus=[""],
                 status=[("ring", "HomeKit-Controller")])
    rein2 = Knoten(34, 0, "→ Tag", symbol="→", farbe="#BFE6B9", aus=[""])
    befehl = Knoten(34, 0, "Letzter Befehl", symbol="p", farbe="#A9D4F5", aus=[""])
    hand = Knoten(34 + max(ist.b, befehl.b, rein2.b) + 70, ya2, "Handbedienung?", ["Abweichung vom letzten", "Befehl ≥ 5 %, geprüft ab", "Bestätigung, spätestens", "120 s nach dem Befehl"],
                  ein=["p_ist", "Befehl", "p_Ziel"], aus=["nein", "ja"], symbol="if", rechts=True,
                  status=[("gruen", "unter 5 %: Toleranz"), ("ring", "anders als CA v2: kein Nachführen"),
                          ("gruen", "noch an der Ausgangsposition:"), ("gruen", "nicht ausgeführt, neu nach 5 min,"), ("gruen", "nach 3 Versuchen Stopp, Meldung optional")])
    befehl.y = hand.ein_punkt(1)[1] - 15
    rein2.y = hand.ein_punkt(2)[1] + 18
    filter_ = Knoten(hand.rechte_kante + 70, ya2, "Fahrt-Filter",
                     ["Änderung ≥ 20 %", "Abstand ≥ 20 min", "Tisch zu: 10 %, 5 min", "0 / 100 %: nur Abstand"],
                     ein=["p_Ziel"], aus=["fahren"], symbol="ƒ", rechts=True, farbe="#6FC26B",
                     status=[("gruen", "Werte einstellbar")])
    _, filter_y = filter_.aus_punkt(0)
    fahren = Knoten(filter_.rechte_kante + 80, filter_y - 15, "cover.set_cover_position", symbol="▶",
                    farbe="#63A9E3", ein=[""], status=[("ring", "Solar-Rollladen SSL SK08"),
                                                    ("gruen", "schon am Ziel: nichts senden")])
    rein_zu = Knoten(fahren.x - 200, ya2 + 140, "→ zu (0 %)", symbol="→", farbe="#BFE6B9", aus=[""])
    stopp_hand = Knoten(hand.rechte_kante + 20, ya2 + 140, "Automatik pausiert", symbol="×", farbe="#DDDDDD",
                        ein=[""], status=[("gruen", "5–20 %: bis Raum 30 min leer, höchstens 2 h"),
                                 ("gruen", "über 20 %: bis Raum 30 min leer, spätestens Öffnungszeit"),
                                 ("ring", "in der Pause schließt nur der Nachtmodus"),
                                 ("gruen", "danach ist die aktuelle Position der neue Bezug")])

    einstellbar = [
        (None, "Im Blueprint einstellbar (Startwerte)", True),
        (None, "Sonne: ab 40 000 lx · ein 10 min · aus 30 min", False),
        (None, "Modus: ΔT 5 / 3 K · T_außen 28 / 27 °C · T_innen 23 / 22 °C · mind. 30 min", False),
        (None, "Hitze: θ_auf 60° · θ_zu 20° · p_min 20 % · Raum leer: bis 0 %", False),
        (None, "Fleck: x_max · Schreibtisch x_S, y_S, t_S, b_S, z_S (0 = aus)", False),
        (None, "Fenster: z_K, s_F, y_F, l_F, b_F, d, a · Stützpunkte oder Aufsetz-/Glas-Endpunkt", False),
        (None, "Fahrten: Änderung 20 % · Abstand 20 min · Tisch schließen 10 % und 5 min", False),
        (None, "Hand: Wartezeit nach Befehl höchstens 120 s · Toleranz 5 %", False),
        (None, "Handpause, bis Raum 30 min leer: 5–20 % höchstens 2 h, über 20 % bis Öffnungszeit", False),
        (None, "Hausweit wie Cover Automation v2", True),
        ("blau", "Pause: Helfer (input_boolean), an = pausiert, auch der Hitzeschutz", False),
        ("blau", "Ende der Pause: Nachtmodus nachholen, Beschattung neu bewerten,", False),
        ("blau", "verpasstes Morgen-Öffnen wird nicht nachgeholt", False),
        ("blau", "Nachtmodus: Helfer (input_boolean), an = einmal zu (0 %)", False),
        ("gruen", "Solange er an ist, fährt sonst nichts", False),
        ("blau", "Öffnungszeit: Helfer (input_datetime, nur Uhrzeit), Morgen-Öffnen", False),
        ("gruen", "Bis das Morgen-Öffnen erledigt ist, beginnt keine Handpause", False),
    ]
    x_info = fahren.rechte_kante + 40
    y_info = ya1 + 196
    h_info = len(einstellbar) * 18.6 + 14

    ausfuehrung = [pause, automatik, rein1, pausiert, rollladen_e, verfuegbar, stopp_aus, kontakt, fenster, nacht_e, zeit_e, tagnacht, nach_tag, nach_zu,
                   stopp_pause, stopp_fenster, stopp_tag, ist, befehl, rein2, hand, filter_, fahren, rein_zu, stopp_hand]
    unten_a = max(max(k.unten for k in ausfuehrung), y_info + h_info + 8)
    hoehe = int(unten_a + 10 + 20)

    # ---------------- Hintergrund und Gruppen ----------------
    rechteck(0, 0, breite, hoehe, "#ffffff")
    raster(breite, hoehe)
    reiter(["4.1 Sonneneinfall", "4.2 Helligkeit aus PV", "4.3 Beschattung", "4.4 Warnung Fenster offen"], 2,
           breite)
    gruppe(20, 120, breite1, 196, "Sonne (aus 4.1 und 4.2)", "blau")
    gruppe(20, 340, breite1, 146, "Temperaturen", "blau")
    gruppe(g2x, 120, breite2, pruefung.unten - 120 + 12, "Prüfung", "gruen")
    gruppe(g3x, 120, breite3, modus.unten - 120 + 12, "Modus: Ist Wärme willkommen?", "gruen")
    gruppe(g3x, raum.y - 30, breite3, tisch.unten - raum.y + 42, "Präsenz (eigenes Arbeitspaket)", "gelb")
    gruppe(g3x, schalter_fleck.y - 30, breite3, schalter_fleck.unten - schalter_fleck.y + 42, "Dashboard", "grau")
    gruppe(g4x, 120, breite4, unten_oben - 120, "Regeln: Position folgt der Sonne", "gruen")
    gruppe(g5x, 120, breite5, ziel.unten - 120 + 12, "Ziel", "gruen")
    gruppe(20, oben_a, breite - 40, unten_a - oben_a + 10,
           "Ausführung: Pause, Verfügbarkeit, Fenster, Tag und Nacht, Handbedienung, Fahrt", "gruen")

    # ---------------- Leitungen ----------------
    verbindungen = [
        (sonne.aus_punkt(), pruefung.ein_punkt(0)), (einfall.aus_punkt(), pruefung.ein_punkt(1)),
        (hell.aus_punkt(), pruefung.ein_punkt(2)),
        (pruefung.aus_punkt(0), ziel.ein_punkt(0)), (pruefung.aus_punkt(1), modus.ein_punkt(0)),
        (innen.aus_punkt(), modus.ein_punkt(1)), (aussen.aus_punkt(), modus.ein_punkt(2)),
        (modus.aus_punkt(0), hitze.ein_punkt(0)), (modus.aus_punkt(0), fleck.ein_punkt(0)),
        (modus.aus_punkt(1), fleck.ein_punkt(0)),
        (raum.aus_punkt(), fleck.ein_punkt(1)),
        (tisch.aus_punkt(), fleck.ein_punkt(2)), (schalter_fleck.aus_punkt(), fleck.ein_punkt(3)),
        (hitze.aus_punkt(), ziel.ein_punkt(1)), (fleck.aus_punkt(), ziel.ein_punkt(2)),
        (ziel.aus_punkt(), weiter.ein_punkt()),
        (pause.aus_punkt(), pausiert.ein_punkt(0)), (automatik.aus_punkt(), pausiert.ein_punkt(1)),
        (rein1.aus_punkt(), pausiert.ein_punkt(2)),
        (rollladen_e.aus_punkt(), verfuegbar.ein_punkt(0)), (pausiert.aus_punkt(0), verfuegbar.ein_punkt(1)),
        (verfuegbar.aus_punkt(1), stopp_aus.ein_punkt()),
        (kontakt.aus_punkt(), fenster.ein_punkt(0)), (verfuegbar.aus_punkt(0), fenster.ein_punkt(1)),
        (pausiert.aus_punkt(1), stopp_pause.ein_punkt()),
        (nacht_e.aus_punkt(), tagnacht.ein_punkt(0)), (zeit_e.aus_punkt(), tagnacht.ein_punkt(1)),
        (fenster.aus_punkt(0), tagnacht.ein_punkt(2)), (fenster.aus_punkt(1), stopp_fenster.ein_punkt()),
        (tagnacht.aus_punkt(0), nach_tag.ein_punkt()), (tagnacht.aus_punkt(1), nach_zu.ein_punkt()),
        (tagnacht.aus_punkt(2), stopp_tag.ein_punkt()),
        (ist.aus_punkt(), hand.ein_punkt(0)), (befehl.aus_punkt(), hand.ein_punkt(1)),
        (rein2.aus_punkt(), hand.ein_punkt(2)),
        (hand.aus_punkt(0), filter_.ein_punkt(0)), (hand.aus_punkt(1), stopp_hand.ein_punkt()),
        (filter_.aus_punkt(), fahren.ein_punkt()), (rein_zu.aus_punkt(), fahren.ein_punkt()),
    ]
    for von, nach in verbindungen:
        draht(von, nach)

    alle = [sonne, einfall, hell, innen, aussen, pruefung, modus, raum, tisch, schalter_fleck, hitze, fleck, ziel,
            weiter, *ausfuehrung]
    for k in alle:
        k.zeichnen()
    for k in alle:
        k.zeichnen_status()

    # ---------------- Infokästen ----------------
    titel = f"Beschattung Dachfenster – Entscheidungsbaum (ENTWURF 4.3) · Stand {STAND}"
    unter = "oben: Prüfung, Modus, Regeln und Ziel · unten: Pause, Verfügbarkeit, Fenster, Tag und Nacht, Handbedienung, Fahrt"
    b_titel = max(textbreite(titel, 13, True), textbreite(unter, 13)) + 24
    rechteck(24, 54, b_titel, 52, "#FFFFFF", "#999999", 1, 5)
    text(36, 70.5, titel, 13, True, "#444444")
    text(36, 89.5, unter, 13, False, "#444444")
    legende(breite - 24, 54)
    infokasten(x_info, y_info, breite - 44 - x_info, einstellbar, 12)
    return zusammensetzen(breite, hoehe)


def zusammensetzen(breite: int, hoehe: int) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {breite} {hoehe}" width="{breite}" '
            f'height="{hoehe}" font-family="{SCHRIFT}">\n' + "\n".join(teile) + "\n</svg>\n")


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
