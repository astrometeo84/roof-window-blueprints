"""Die Bilder in docs/bilder/ passen zu den Skripten, die sie zeichnen.

Die SVG-Dateien sind eingecheckt, damit GitHub sie in der Doku zeigt. Ändert
jemand ein Skript (Formel, Startwert, Text) und vergisst, das Bild neu zu
erzeugen, zeigt die Doku einen alten Stand. Deshalb läuft jedes Skript hier mit
--ziel in eine temporäre Datei, und das Ergebnis muss Byte für Byte der
eingecheckten Datei entsprechen.
"""

from __future__ import annotations

import runpy
import subprocess
import sys

import pytest

from conftest import REPO

BILDER = {
    "skizze_dachfenster.py": "docs/bilder/dachfenster-geometrie.svg",
    "skizze_messung.py": "docs/bilder/rollladen-messung.svg",
    "flow_beschattung.py": "docs/bilder/flow-beschattung.svg",
}


@pytest.mark.parametrize("skript,bild", BILDER.items(), ids=list(BILDER))
def test_bild_entspricht_dem_skript(skript, bild, tmp_path):
    ziel = tmp_path / "neu.svg"
    lauf = subprocess.run(
        [sys.executable, str(REPO / "scripts" / skript), "--ziel", str(ziel)],
        capture_output=True, text=True, cwd=REPO, check=False,
    )
    assert lauf.returncode == 0, lauf.stderr
    neu, alt = ziel.read_bytes(), (REPO / bild).read_bytes()
    assert neu == alt, (
        f"{bild} passt nicht zu scripts/{skript}. Neu erzeugen mit:\n"
        f"    uv run python scripts/{skript}"
    )


def test_jedes_bild_hat_ein_skript():
    """Ein neues SVG ohne Eintrag in BILDER bliebe sonst ungeprüft."""
    vorhanden = {p.relative_to(REPO).as_posix() for p in (REPO / "docs" / "bilder").glob("*.svg")}
    assert vorhanden == set(BILDER.values())


def test_skizze_zeigt_den_pruefwert_aus_dem_entwurf():
    """Der Gleichlauf oben beweist nur „SVG == Skript“, nicht „Skript rechnet richtig“.

    Die Skizze rechnet das Beispiel der Fleck-Regel selbst aus. Erwartet ist der Prüfwert
    aus docs/ENTWURF.md 4.3 (Tisch, h 39°, Δ 0° → 66,5), äußere Vorgabe wie im Skill
    sonnengeometrie, Abschnitt 6.
    """
    svg = (REPO / BILDER["skizze_dachfenster.py"]).read_text(encoding="utf-8")
    assert "p_Fleck ≈ 66,5 %" in svg


def test_messskizze_schraege_sonne_reicht_weiter_als_senkrecht_gesehen():
    """Bei tiefer Sonne fällt Licht unter der Rollladenkante durch (ENTWURF 4.3, v negativ)."""
    skizze = runpy.run_path(str(REPO / "scripts" / "skizze_messung.py"))
    assert skizze["V"] < 0 and skizze["FREI"] < skizze["LICHT"] < skizze["GLAS"]
