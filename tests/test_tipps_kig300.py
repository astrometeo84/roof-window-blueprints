"""docs/tipps-velux-kig300.md und das Skript zum Messen der Fahrzeit.

Das Skript docs/rollladen-fahrzeit-messen.yaml kopieren Nutzer in ihr Home
Assistant. Geprüft wird nur, was ohne Home Assistant prüfbar ist:

* Jeder Link der Tipps-Doku auf eine YAML-Datei zeigt auf eine vorhandene Datei,
  und das Skript ist verlinkt.
* Das Skript ist lesbares YAML mit ``fields`` und ``sequence``; jedes Feld wird
  in der Sequenz benutzt, und die Fahrt geht an das Feld mit dem cover-Selektor (`filter: domain: cover`).
* Im Skript steht keine konkrete Entitäts-ID und keine Geräte-/Bereichs-ID
  (CLAUDE.md, Sicherheitsregel 3). Den Rollladen wählt der Nutzer über das Feld;
  ``domain: cover`` im Selektor und Aktionen wie ``cover.set_cover_position``
  sind keine Entitäts-IDs, ``action: script.<name>`` dagegen schon.

Grenzen: Die Domänen stehen in einer festen Liste (DOMAENEN); Links mit Anker,
Titel oder ``.yml`` erfasst YAML_LINK nicht.

Ob Home Assistant das Skript ausführt, zeigt nur der Test am Gerät
(Messwerte in docs/ENTWURF.md Abschnitt 2).
"""

from __future__ import annotations

import re

import yaml

from conftest import REPO

TIPPS = REPO / "docs" / "tipps-velux-kig300.md"
SKRIPT = REPO / "docs" / "rollladen-fahrzeit-messen.yaml"

YAML_LINK = re.compile(r"\]\(([^)\s]+\.yaml)\)")

# Domänen von Entitäten, die in diesem Repo vorkommen können. Ein Treffer
# "<domäne>.<name>" ist eine Entitäts-ID, außer er steht hinter "action:".
DOMAENEN = (
    "automation", "binary_sensor", "button", "climate", "cover", "device_tracker",
    "fan", "input_boolean", "input_datetime", "input_number", "input_select",
    "input_text", "light", "lock", "number", "person", "scene", "script", "select",
    "sensor", "sun", "switch", "weather", "zone",
)
ENTITAETS_ID = re.compile(r"\b(?:" + "|".join(DOMAENEN) + r")\.[a-z0-9_]+\b")
AKTION = re.compile(r"^\s*-?\s*action:\s*([a-z0-9_]+\.[a-z0-9_]+)\s*$", re.M)
# "action: script.<name>" ruft ein Skript über seine Entitäts-ID auf. Nur die
# allgemeinen Aktionen der Domäne script sind keine Entitäts-ID.
SCRIPT_AKTIONEN = {"script.turn_on", "script.turn_off", "script.toggle", "script.reload"}
# In der Oberfläche gebaute Aktionen tragen Geräte- und Bereichs-IDs aus dem Haus.
HAUS_IDS = re.compile(r"\b(?:device_id|area_id|floor_id|label_id)\s*:")


def entitaets_ids(text: str) -> list[str]:
    """Alle Entitäts-IDs im Text, ohne die Namen aufgerufener Aktionen."""
    aktionen = {a for a in AKTION.findall(text)
                if not a.startswith("script.") or a in SCRIPT_AKTIONEN}
    return [t for t in ENTITAETS_ID.findall(text) if t not in aktionen]


def _jinja_namen(knoten) -> set[str]:
    """Alle Bezeichner in den Jinja-Ausdrücken unter ``knoten``."""
    if isinstance(knoten, dict):
        return set().union(*(_jinja_namen(w) for w in knoten.values()))
    if isinstance(knoten, list):
        return set().union(*(_jinja_namen(w) for w in knoten))
    if isinstance(knoten, str):
        ausdruecke = re.findall(r"\{[{%](.*?)[%}]\}", knoten, flags=re.S)
        return {n for a in ausdruecke for n in re.findall(r"[A-Za-z_]\w*", a)}
    return set()


def _skript() -> dict:
    return yaml.safe_load(SKRIPT.read_text(encoding="utf-8"))


def _schritte(knoten):
    """Alle Schritte (dicts) in der Sequenz, auch in if/then/else."""
    if isinstance(knoten, list):
        for k in knoten:
            yield from _schritte(k)
    elif isinstance(knoten, dict):
        yield knoten
        for w in knoten.values():
            yield from _schritte(w)


def test_yaml_links_der_tipps_zeigen_auf_vorhandene_dateien():
    links = YAML_LINK.findall(TIPPS.read_text(encoding="utf-8"))
    assert SKRIPT.name in links, f"{SKRIPT.name} ist in {TIPPS.name} nicht verlinkt: {links}"
    for link in links:
        assert (TIPPS.parent / link).is_file(), f"Link {link} in {TIPPS.name}: Datei fehlt"


def test_skript_ist_yaml_mit_fields_und_sequence():
    skript = yaml.safe_load(SKRIPT.read_text(encoding="utf-8"))
    assert isinstance(skript, dict), "Skript ist kein YAML-Mapping"
    assert isinstance(skript.get("fields"), dict) and skript["fields"], "fields fehlt oder leer"
    assert isinstance(skript.get("sequence"), list) and skript["sequence"], "sequence fehlt oder leer"


def test_jedes_feld_wird_in_der_sequenz_benutzt():
    """Ein umbenanntes Feld bliebe sonst unbemerkt: Aus ``ziel`` würde über
    ``default(100)`` still „ganz auf“."""
    skript = _skript()
    benutzt = _jinja_namen(skript["sequence"])
    fehlend = sorted(set(skript["fields"]) - benutzt)
    assert not fehlend, f"Felder ohne Verwendung in sequence: {fehlend}"


def _filtert_auf_cover(feld: dict) -> bool:
    """Entitäts-Selektor in der dokumentierten Form ``filter: domain: cover``
    (``filter`` als Mapping oder Liste von Mappings)."""
    filt = ((feld.get("selector") or {}).get("entity") or {}).get("filter") or []
    filter_liste = filt if isinstance(filt, list) else [filt]
    return any(f.get("domain") in ("cover", ["cover"]) for f in filter_liste if isinstance(f, dict))


def test_rollladen_feld_ist_ziel_der_fahrt():
    skript = _skript()
    covers = [n for n, f in skript["fields"].items() if _filtert_auf_cover(f)]
    assert len(covers) == 1, f"genau ein Feld mit Entitäts-Selektor für cover erwartet: {covers}"
    fahrten = [s for s in _schritte(skript["sequence"]) if s.get("action") == "cover.set_cover_position"]
    assert len(fahrten) == 1, "genau ein cover.set_cover_position erwartet"
    ziel = fahrten[0].get("target", {}).get("entity_id")
    assert ziel == "{{ " + covers[0] + " }}", f"Fahrt geht nicht an das Feld {covers[0]}: {ziel!r}"


def test_skript_ohne_konkrete_entitaets_id():
    text = SKRIPT.read_text(encoding="utf-8")
    gefunden = entitaets_ids(text)
    assert not gefunden, f"konkrete Entitäts-ID im Skript: {gefunden}"
    assert not HAUS_IDS.findall(text), "Geräte-, Bereichs- oder Label-ID im Skript"


class TestErkennung:
    """Prüft die Erkennung selbst, sonst bewiese der Test oben nichts."""

    def test_selektor_und_aktion_sind_keine_entitaets_id(self):
        text = (
            "selector:\n  entity:\n    domain: cover\n"
            "  - action: cover.set_cover_position\n"
            "  - action: persistent_notification.create\n"
            "      fertig: \"{{ wait.completed }}\"\n"
        )
        assert entitaets_ids(text) == []

    def test_entitaets_id_wird_gefunden(self):
        assert entitaets_ids("entity_id: cover.dachfenster\n") == ["cover.dachfenster"]
        assert entitaets_ids("{{ state_attr('cover.dachfenster', 'x') }}") == ["cover.dachfenster"]

    def test_skript_als_aktion_bleibt_entitaets_id(self):
        """``action: script.x`` ruft die Entität script.x auf; sie darf nicht durchrutschen."""
        text = "  - action: script.dachfenster_zu\n  - action: script.turn_on\n"
        assert entitaets_ids(text) == ["script.dachfenster_zu"]
