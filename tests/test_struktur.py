"""Aufbau des Repos: Blueprints, Release-Kette, CI-Fixtures, Zugangsdaten.

Diese Tests fangen Fehler ab, die sonst erst beim Release oder in der CI auf
GitHub auffallen – oder gar nicht, weil sie lautlos passieren (etwa ein
Blueprint, dessen Versionsnummer release-please nicht anhebt).

Die Tests je Blueprint laufen über alle Dateien unter blueprints/. Solange es
noch keine gibt, werden sie als übersprungen gemeldet.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import re
import tomllib
from collections import Counter

import pytest
import yaml

from conftest import REPO, BLUEPRINT_ORDNER, all_inputs, blueprint_dateien, input_names, load_blueprint

CONFIG = json.loads((REPO / ".release-please-config.json").read_text(encoding="utf-8"))
PAKET = CONFIG["packages"]["."]
MANIFEST = json.loads((REPO / ".release-please-manifest.json").read_text(encoding="utf-8"))
VERSION_ZEILE = re.compile(r"^#\s*Version:\s*(\S+)\s*#\s*x-release-please-version\s*$", re.MULTILINE)
RELEASE_WORKFLOW = REPO / ".github" / "workflows" / "release-please.yml"
VALIDATE_WORKFLOW = REPO / ".github" / "workflows" / "validate.yml"

# Präfixe, die im CHANGELOG erscheinen und damit einen Release-PR auslösen.
# Äußere Vorgabe aus docs/ENTWURF.md 6.3 und CLAUDE.md, daher hier einmal
# ausgeschrieben.
SICHTBAR = {"feat", "fix", "perf"}
VERSTECKT = {"refactor", "docs", "test", "ci", "chore"}

_spec = importlib.util.spec_from_file_location("check_version", REPO / "scripts" / "check_version.py")
check_version = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_version)


def _relativ(pfad) -> str:
    return pfad.relative_to(REPO).as_posix()


def _extra_files() -> list[str]:
    return [e if isinstance(e, str) else e["path"] for e in PAKET["extra-files"]]


# ==========================================================================
# Blueprints und Versionskopf
# ==========================================================================
@pytest.mark.parametrize("datei", blueprint_dateien(), ids=_relativ)
def test_versionskopf_vorhanden(datei):
    """Ohne die Markierung hebt release-please die Version nicht an.

    Sie fehlt lautlos: Der Release entsteht trotzdem, nur trägt die
    ausgelieferte Datei dann die alte Versionsnummer.
    """
    kopf = datei.read_text(encoding="utf-8").split("blueprint:")[0]
    assert VERSION_ZEILE.search(kopf), (
        "Kopfzeile '# Version: X.Y.Z # x-release-please-version' fehlt vor 'blueprint:'"
    )


@pytest.mark.parametrize("datei", blueprint_dateien(), ids=_relativ)
def test_versionskopf_passt_zum_manifest(datei):
    """Ein neuer Blueprint muss mit der aktuellen Version starten (Skill neuer-blueprint)."""
    treffer = VERSION_ZEILE.search(datei.read_text(encoding="utf-8"))
    assert treffer and treffer.group(1) == MANIFEST["."]


@pytest.mark.parametrize("datei", blueprint_dateien(), ids=_relativ)
def test_blueprint_liegt_in_bekanntem_ordner(datei):
    """Die CI kopiert nur diese beiden Ordner nach ha/blueprints/."""
    assert datei.parent.relative_to(BLUEPRINT_ORDNER).as_posix() in (
        "automation/dachfenster",
        "template/dachfenster",
    )


def test_blueprint_dateinamen_sind_eindeutig():
    """Der Release-Workflow hängt alle Blueprints per Muster ans Release.

    Release-Anhänge haben keine Ordner. Hießen zwei Dateien gleich (etwa
    automation/…/x.yaml und template/…/x.yaml), überschriebe die eine die
    andere wegen ``--clobber`` – ohne Fehlermeldung.
    """
    doppelt = [n for n, k in Counter(p.name for p in blueprint_dateien()).items() if k > 1]
    assert not doppelt, f"Dateiname mehrfach unter blueprints/: {doppelt}"


TEMPLATE_BLUEPRINTS = [p for p in blueprint_dateien() if p.parent.parent.name == "template"]
# Plattformen, die ein Template-Blueprint beschreiben kann (eine je Blueprint).
TEMPLATE_PLATTFORMEN = {"sensor", "binary_sensor", "number", "select", "button", "image",
                        "weather", "switch", "light", "cover", "fan", "lock", "vacuum",
                        "alarm_control_panel", "event", "update"}
SONNENEINFALL = BLUEPRINT_ORDNER / "template" / "dachfenster" / "flaeche_sonneneinfall.yaml"
HELLIGKEIT = BLUEPRINT_ORDNER / "template" / "dachfenster" / "flaeche_helligkeit_pv.yaml"


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(t) for t in text.split("."))


@pytest.mark.parametrize("datei", blueprint_dateien(), ids=_relativ)
def test_eingaben_deklariert_und_benutzt(datei):
    """Jedes ``!input x`` braucht eine Eingabe x – und jede Eingabe wird benutzt.

    Ein Tippfehler im Namen fiele sonst erst in HA auf, bei Template-Blueprints
    nur als Warnung beim Laden.
    """
    deklariert = set(all_inputs(load_blueprint(datei)))
    assert input_names(datei) == deklariert


@pytest.mark.parametrize("datei", blueprint_dateien(), ids=_relativ)
def test_kopfdaten(datei):
    bp = load_blueprint(datei)["blueprint"]
    assert bp["name"] and bp["description"] and bp["author"]
    assert bp["domain"] == datei.parent.parent.name
    assert bp["source_url"] == (
        "https://github.com/astrometeo84/roof-window-blueprints/blob/main/" + _relativ(datei))
    # Format laut HA: major.minor.patch, alle drei Teile Pflicht.
    assert re.fullmatch(r"\d{4}\.\d{1,2}\.\d+", bp["homeassistant"]["min_version"])


@pytest.mark.parametrize("datei", blueprint_dateien(), ids=_relativ)
def test_min_version_reicht_fuer_clamp(datei):
    """``clamp`` gibt es erst seit HA 2025.4 (Skill sonnengeometrie, 2)."""
    if "clamp(" not in datei.read_text(encoding="utf-8"):
        pytest.skip("nutzt clamp nicht")
    min_version = load_blueprint(datei)["blueprint"]["homeassistant"]["min_version"]
    assert _version(min_version) >= (2025, 4, 0)


@pytest.mark.parametrize("datei", TEMPLATE_BLUEPRINTS, ids=_relativ)
def test_template_blueprint_beschreibt_genau_eine_entitaet(datei):
    """HA lehnt mehr als eine Entität je Template-Blueprint ab (template/config.py)."""
    bp = load_blueprint(datei)
    plattformen = set(bp) - {"blueprint", "variables"}
    assert len(plattformen) == 1 and plattformen <= TEMPLATE_PLATTFORMEN, plattformen
    # Eingaben kommen über variables in die Vorlagen, nicht direkt als !input
    # in einer Vorlage (dort wäre es ein Text, keine Variable).
    for name in all_inputs(bp):
        assert bp["variables"][name] == ("INPUT", name)


def test_sonneneinfall_eingaben():
    """Azimut als Kompass 0–360, Neigung 0–90, beide in Grad (docs/ENTWURF.md 4.1)."""
    bp = load_blueprint(SONNENEINFALL)
    eingaben = all_inputs(bp)
    for name, (lo, hi) in {"azimut": (0, 360), "neigung": (0, 90)}.items():
        zahl = eingaben[name]["selector"]["number"]
        assert (zahl["min"], zahl["max"]) == (lo, hi), name
        assert zahl["unit_of_measurement"] == "°", name
        assert "default" not in eingaben[name], f"{name}: Pflicht, ohne Standardwert"


def test_sonneneinfall_sensor():
    sensor = load_blueprint(SONNENEINFALL)["sensor"]
    assert sensor["unit_of_measurement"] == "°"
    assert sensor["state_class"] == "measurement"
    assert "device_class" not in sensor, "für Winkel gibt es keine device_class"
    assert set(sensor["attributes"]) == {"cos_einfall", "sonne_trifft_flaeche", "azimut", "neigung"}
    assert "availability" in sensor
    # Die Schlüssel, die wir nutzen wollen – eine Teilmenge des Sensor-Schemas
    # (template/sensor.py, schemas.py; Skill sonnengeometrie, 5). Ein Tippfehler
    # wie "unit_of_measurment" verwürfe HA still.
    assert set(sensor) <= {"state", "availability", "attributes", "unit_of_measurement",
                           "state_class", "device_class", "icon", "picture", "name"}


def test_helligkeit_eingaben():
    """docs/ENTWURF.md 4.2: ein DC-Leistungssensor, kwp Pflicht, PR und lx-Faktor mit Standard."""
    bp = load_blueprint(HELLIGKEIT)
    eingaben = all_inputs(bp)
    assert set(eingaben) == {"pv_leistung", "kwp", "performance_ratio", "lux_pro_w_m2"}
    # Filter laut Selektoren-Doku; das Backend prüft ihn nicht (ha-experte, 21.12.2026).
    assert eingaben["pv_leistung"]["selector"]["entity"]["filter"] == {
        "domain": "sensor", "device_class": "power"}
    assert "default" not in eingaben["pv_leistung"]
    assert "default" not in eingaben["kwp"], "kwp: Pflicht, ohne Standardwert"
    for name in ("kwp", "performance_ratio", "lux_pro_w_m2"):
        zahl = eingaben[name]["selector"]["number"]
        assert zahl["min"] > 0, f"{name}: 0 wäre eine Division durch null bzw. 0 lx"


def test_helligkeit_sensor():
    sensor = load_blueprint(HELLIGKEIT)["sensor"]
    # illuminance erlaubt nur "lx", nur measurement (sensor/const.py; Skill sonnengeometrie, 4).
    assert sensor["device_class"] == "illuminance"
    assert sensor["unit_of_measurement"] == "lx"
    assert sensor["state_class"] == "measurement"
    assert set(sensor["attributes"]) == {"einstrahlung_w_m2", "pv_leistung_kw", "kwp",
                                         "performance_ratio", "lux_pro_w_m2"}
    assert "availability" in sensor
    assert set(sensor) <= {"state", "availability", "attributes", "unit_of_measurement",
                           "state_class", "device_class", "icon", "picture", "name"}


def test_helligkeit_einheit_ohne_lower_oder_upper():
    """mW und MW unterscheiden sich nur in der Schreibweise (ADR-0002)."""
    text = HELLIGKEIT.read_text(encoding="utf-8")
    vorlagen = text.split("\nsensor:", 1)[1]
    assert "lower" not in vorlagen and "upper" not in vorlagen


def test_unter_blueprints_nur_yaml_dateien():
    """Tests, check_version.py, Release-Upload und CI suchen alle nur ``*.yaml``.

    Ein Blueprint ``x.yml`` fiele überall lautlos durch: nicht getestet, nicht
    versioniert, nicht hochgeladen, von der CI nicht geladen.
    """
    if not BLUEPRINT_ORDNER.is_dir():
        return
    fremd = [p.relative_to(REPO).as_posix() for p in BLUEPRINT_ORDNER.rglob("*")
             if p.is_file() and p.suffix != ".yaml"]
    assert not fremd, f"unter blueprints/ nur .yaml erlaubt: {fremd}"


# ==========================================================================
# release-please
# ==========================================================================
def test_extra_files_nennt_genau_die_blueprints():
    """Fehlt ein Blueprint in extra-files, hebt release-please seine Version nicht an.

    extra-files startet leer und wächst mit jedem Blueprint (Skill
    neuer-blueprint). Umgekehrt darf dort nichts stehen, was kein Blueprint
    ist – insbesondere nicht die pyproject.toml (Test unten).
    """
    erwartet = sorted(_relativ(p) for p in blueprint_dateien())
    assert sorted(_extra_files()) == erwartet


def test_release_please_fasst_die_pyproject_nicht_an():
    """Landet die pyproject.toml in extra-files, hebt der Bot die Version dort an
    und die uv.lock läuft weg – die CI des Release-PR scheitert an --locked."""
    assert not [p for p in _extra_files() if "pyproject.toml" in p]


def test_pyproject_version_bleibt_eingefroren():
    """Die echte Version steht allein im Kopf der Blueprints (docs/ENTWURF.md 6.4)."""
    projekt = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    assert projekt["project"]["version"] == "0", (
        f'pyproject.toml steht auf {projekt["project"]["version"]!r} statt "0" – '
        "vermutlich hat jemand sie „aktualisiert“. Die echte Version gehört "
        "allein in den Kopf der Blueprints."
    )


def test_uv_lock_fuehrt_projektversion_null():
    """Die uv.lock führt die Version des eigenen Projekts mit.

    Weichen pyproject.toml und uv.lock ab, bricht jeder Lauf mit ``--locked``
    ab – mit einer Meldung, die nach fehlenden Abhängigkeiten klingt statt
    nach der Versionsnummer. Dieser Test zeigt direkt auf die Ursache. Ob die
    Sperrdatei sonst aktuell ist, prüft die CI mit ``--locked``.
    """
    sperre = tomllib.loads((REPO / "uv.lock").read_text(encoding="utf-8"))
    eigene = [p for p in sperre.get("package", []) if p.get("source", {}).get("virtual") == "."]
    assert eigene, "uv.lock führt das eigene Projekt nicht – 'uv lock' erzeugt den Eintrag"
    assert eigene[0]["name"] == "roof-window-blueprints"
    assert eigene[0]["version"] == "0", (
        f'uv.lock sagt {eigene[0]["version"]}, erwartet "0". Ein "uv lock" bringt beide '
        "wieder zusammen."
    )


def test_manifest_kennt_das_wurzelpaket():
    assert re.fullmatch(r"\d+\.\d+\.\d+", MANIFEST["."])


def test_bump_minor_pre_major():
    """In der 0.x-Phase soll ein ``feat!:`` 0.x → 0.(x+1) machen, nicht sofort 1.0.0."""
    assert PAKET["bump-minor-pre-major"] is True


def test_erste_version_ist_0_1_0():
    """Ohne Release nimmt release-please ``initial-version``, sonst 1.0.0.

    Ein Manifest-Eintrag "0.0.0" zählt nicht als letztes Release (manifest.ts:
    ``.toString() !== '0.0.0'``); dann gilt ``initialReleaseVersion()`` (base.ts), und
    ``bump-minor-pre-major`` greift erst ab dem zweiten Release.
    """
    assert PAKET["initial-version"] == "0.1.0"


def test_sichtbare_changelog_abschnitte():
    """Jeder sichtbare Abschnitt löst einen Release-PR aus.

    ``refactor`` ist hier bewusst versteckt (bei wled sichtbar, obwohl dort
    CONTRIBUTING.md „keine Version“ sagt), ``perf`` bewusst sichtbar.
    """
    abschnitte = {s["type"]: s for s in PAKET["changelog-sections"]}
    assert set(abschnitte) == SICHTBAR | VERSTECKT
    sichtbar = {t for t, s in abschnitte.items() if not s.get("hidden", False)}
    assert sichtbar == SICHTBAR


def test_contributing_tabelle_passt_zur_konfiguration():
    """Die Präfix-Tabelle in CONTRIBUTING.md darf der Konfiguration nicht widersprechen."""
    text = (REPO / "CONTRIBUTING.md").read_text(encoding="utf-8")
    zeilen = re.findall(r"^\|\s*`(\w+)!?:?`\s*\|.*\|\s*(ja|nein)\s*\|\s*$", text, re.MULTILINE)
    tabelle = dict(zeilen)
    assert set(tabelle) == SICHTBAR | VERSTECKT, f"Präfixe in CONTRIBUTING.md: {sorted(tabelle)}"
    for praefix, release in tabelle.items():
        erwartet = "ja" if praefix in SICHTBAR else "nein"
        assert release == erwartet, f"CONTRIBUTING.md: `{praefix}` löst Release aus? steht {release}"


def test_claude_md_nennt_alle_release_praefixe():
    text = (REPO / "CLAUDE.md").read_text(encoding="utf-8")
    zeile = next(z for z in text.splitlines() if "erscheinen im CHANGELOG" in z)
    for praefix in SICHTBAR:
        assert f"`{praefix}`" in zeile


@pytest.mark.skipif(not RELEASE_WORKFLOW.is_file(), reason="Workflow legt der Nutzer an")
def test_release_workflow_haengt_alle_blueprints_per_muster_an():
    """Keine feste Liste im Workflow: neue Blueprints kommen ohne Workflow-Änderung mit."""
    text = RELEASE_WORKFLOW.read_text(encoding="utf-8")
    assert "blueprints/**/*.yaml" in text
    assert "globstar" in text, "ohne 'shopt -s globstar' passt ** nur auf eine Ordnerebene"
    assert not re.search(r"blueprints/(automation|template)/\S+\.yaml", text), "feste Liste gefunden"


def _ohne_kommentare(text):
    """Nur Befehle zählen: Die Kommentare im Workflow nennen dieselben Begriffe.

    Entfernt ganze Kommentarzeilen und Kommentare am Zeilenende (" #…"; unsere
    Workflows haben kein "#" in Anführungszeichen) und fügt mit "\\"
    fortgesetzte Shell-Zeilen zusammen, damit ein Befehl eine Zeile ist.
    """
    zeilen = [re.sub(r"\s+#.*$", "", z) for z in text.splitlines() if not z.lstrip().startswith("#")]
    return re.sub(r"\\\n\s*", " ", "\n".join(zeilen))


@pytest.mark.skipif(not VALIDATE_WORKFLOW.is_file(), reason="Workflow legt der Nutzer an")
def test_ha_job_prueft_mit_fail_on_warnings():
    """Ohne den Schalter bleibt der HA-Job bei Ladefehlern grün (docs/ENTWURF.md 6.1)."""
    text = _ohne_kommentare(VALIDATE_WORKFLOW.read_text(encoding="utf-8"))
    pruefung = re.findall(r"[^\n]*--script\s+check_config\s+--fail-on-warnings[^\n]*", text)
    assert len(pruefung) == 1, pruefung
    # Der Schalter nützt nichts, wenn der Exit-Code verschluckt wird.
    assert "||" not in pruefung[0], pruefung[0]
    assert "continue-on-error" not in text
    aufrufe = re.findall(r"docker run[^\n]*", text)
    assert aufrufe
    for aufruf in aufrufe:
        assert re.search(r"--entrypoint[ =](\"\"|'')", aufruf), \
            f"ohne leeren Entrypoint startet das Image HA selbst: {aufruf}"
    assert re.search(r"cp\s+tests/fixtures/secrets\.yaml\s+ha/secrets\.yaml", text), \
        "secrets.yaml hat früher die Action kopiert"
    assert not re.search(r"uses:\s*frenck/action-home-assistant", text), \
        "die Action reicht --fail-on-warnings nicht durch"


# Per Muster statt fester Namen: Auch ein dritter Workflow oder eine Datei
# mit Endung .yaml wird erfasst statt still übersprungen.
WORKFLOWS = sorted((REPO / ".github" / "workflows").glob("*.y*ml"))


@pytest.mark.skipif(not WORKFLOWS, reason="Workflows legt der Nutzer an")
@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda w: w.name)
def test_setup_uv_mit_vollstaendiger_version(workflow):
    """setup-uv hat seit v8 keine Major-Tags mehr; @v10 gäbe es nicht (docs/ENTWURF.md 6.5)."""
    text = workflow.read_text(encoding="utf-8")
    aufrufe = re.findall(r"astral-sh/setup-uv@(\S+)", text)
    assert aufrufe
    for ref in aufrufe:
        assert re.fullmatch(r"v\d+\.\d+\.\d+", ref), ref


# ==========================================================================
# scripts/check_version.py
# ==========================================================================
def _blueprint(ordner, name, version):
    datei = ordner / "blueprints" / "template" / "dachfenster" / name
    datei.parent.mkdir(parents=True, exist_ok=True)
    datei.write_text(f"# Version: {version} # x-release-please-version\nblueprint: {{}}\n",
                     encoding="utf-8")
    return datei


def test_check_version_passt(tmp_path, capsys):
    _blueprint(tmp_path, "a.yaml", "0.2.0")
    _blueprint(tmp_path, "b.yaml", "0.2.0")
    assert check_version.main(["x", "0.2.0"], wurzel=tmp_path) == 0
    assert "2 Blueprints" in capsys.readouterr().out


def test_check_version_findet_den_abweichenden(tmp_path, capsys):
    _blueprint(tmp_path, "a.yaml", "0.2.0")
    _blueprint(tmp_path, "b.yaml", "0.1.0")
    assert check_version.main(["x", "0.2.0"], wurzel=tmp_path) == 1
    fehler = capsys.readouterr().err
    assert "b.yaml" in fehler and "a.yaml" not in fehler


def test_check_version_ohne_kopfzeile(tmp_path):
    datei = _blueprint(tmp_path, "a.yaml", "0.2.0")
    datei.write_text("blueprint: {}\n", encoding="utf-8")
    assert check_version.main(["x", "0.2.0"], wurzel=tmp_path) == 1


def test_check_version_ohne_blueprints_schlaegt_fehl(tmp_path):
    """Ein Release ohne eine einzige Datei wäre ein Konfigurationsfehler."""
    assert check_version.main(["x", "0.2.0"], wurzel=tmp_path) == 1


def test_check_version_falscher_aufruf():
    assert check_version.main(["x"]) == 2


# ==========================================================================
# Die Testkonfiguration für den Home-Assistant-Job in der CI
# ==========================================================================
class _HaLoader(yaml.SafeLoader):
    """Kennt die HA-Tags der Fixtures, ohne sie aufzulösen."""


for _tag in ("!include", "!secret", "!input"):
    _HaLoader.add_constructor(_tag, lambda loader, node: (node.tag, loader.construct_scalar(node)))


def _fixture(name):
    return yaml.load((REPO / "tests" / "fixtures" / name).read_text(encoding="utf-8"), Loader=_HaLoader)


def test_fixture_configuration_bindet_automationen_ein():
    cfg = _fixture("configuration.yaml")
    assert cfg["automation"] == ("!include", "automations.yaml")
    assert isinstance(cfg.get("template", []), list)


def test_fixture_automations_ist_eine_liste():
    assert isinstance(_fixture("automations.yaml"), list)


INSTANZ_SCHLUESSEL = {"use_blueprint", "name", "unique_id"}


def _template_instanzen():
    return [e for e in _fixture("configuration.yaml").get("template", []) if "use_blueprint" in e]


def test_fixture_template_instanzen_passen_zum_blueprint():
    """Ladefehler wie ein falscher path kommen in HA nur als Warnung, Schemafehler
    gar nicht (Skill sonnengeometrie, 5). Deshalb prüfen wir die Instanzen hier."""
    for instanz in _template_instanzen():
        assert set(instanz) <= INSTANZ_SCHLUESSEL, f"unbekannte Schlüssel: {set(instanz) - INSTANZ_SCHLUESSEL}"
        ub = instanz["use_blueprint"]
        assert set(ub) == {"path", "input"}
        datei = BLUEPRINT_ORDNER / "template" / ub["path"]
        assert datei.is_file(), f"path zeigt ins Leere: {ub['path']}"
        eingaben = all_inputs(load_blueprint(datei))
        assert set(ub["input"]) <= set(eingaben), f"keine echte Eingabe: {set(ub['input']) - set(eingaben)}"
        pflicht = {n for n, e in eingaben.items() if "default" not in e}
        assert pflicht <= set(ub["input"]), f"Pflichteingabe fehlt: {pflicht - set(ub['input'])}"


@pytest.mark.parametrize("datei", TEMPLATE_BLUEPRINTS, ids=_relativ)
def test_fixture_je_template_blueprint_minimal_und_vollstaendig(datei):
    """Skill neuer-blueprint, 5: eine minimale und eine vollständig belegte Instanz."""
    pfad = datei.relative_to(BLUEPRINT_ORDNER / "template").as_posix()
    eingaben = all_inputs(load_blueprint(datei))
    pflicht = {n for n, e in eingaben.items() if "default" not in e}
    instanzen = [i for i in _template_instanzen() if i["use_blueprint"]["path"] == pfad]
    minimal = [i for i in instanzen
               if set(i) == {"use_blueprint"} and set(i["use_blueprint"]["input"]) == pflicht]
    vollstaendig = [i for i in instanzen
                    if set(i) == INSTANZ_SCHLUESSEL and set(i["use_blueprint"]["input"]) == set(eingaben)]
    assert minimal, f"keine minimale Instanz für {pfad}"
    assert vollstaendig, f"keine vollständige Instanz für {pfad}"


def test_fixture_unique_ids_eindeutig():
    ids = [i["unique_id"] for i in _template_instanzen() if "unique_id" in i]
    assert len(ids) == len(set(ids))


def test_fixture_secrets_ist_nur_platzhalter():
    werte = _fixture("secrets.yaml")
    assert werte == {"platzhalter": "unbenutzt"}


# ==========================================================================
# Zugangsdaten und Dateien
# ==========================================================================
def test_ha_env_ist_ignoriert():
    """Die Datei enthält den Zugriffstoken und darf nie eingecheckt werden."""
    zeilen = (REPO / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".ha.env" in zeilen
    assert "ha/" in zeilen
    assert "uv.lock" not in zeilen, "uv.lock gehört ins Repo"


def test_ha_env_vorlage_ohne_token():
    werte = {}
    for zeile in (REPO / ".ha.env.example").read_text(encoding="utf-8").splitlines():
        if "=" in zeile and not zeile.lstrip().startswith("#"):
            schluessel, wert = zeile.split("=", 1)
            werte[schluessel.strip()] = wert.strip()
    assert werte.get("HA_TOKEN") == "", "In der Vorlage darf kein Token stehen"
    assert set(werte) == {"HA_BLUEPRINT_ZIEL", "HA_URL", "HA_TOKEN"}


def test_gitattributes_zeilenenden():
    text = (REPO / ".gitattributes").read_text(encoding="utf-8")
    assert "* text=auto eol=lf" in text
    assert "*.ps1 text eol=crlf" in text


# ==========================================================================
# Automations-Blueprints in der CI-Fixture
# ==========================================================================
AUTOMATION_BLUEPRINTS = [p for p in blueprint_dateien() if p.parent.parent.name == "automation"]
AUTOMATION_INSTANZ_SCHLUESSEL = {"id", "alias", "description", "use_blueprint"}


def _automation_instanzen():
    return [e for e in _fixture("automations.yaml") if "use_blueprint" in e]


def test_fixture_automation_instanzen_passen_zum_blueprint():
    """Laut Quelltext protokolliert HA Fehler einer Automations-Instanz nur
    (Skill sonnengeometrie, 5); deshalb prüfen wir die Instanzen hier."""
    instanzen = _automation_instanzen()
    assert instanzen or not AUTOMATION_BLUEPRINTS
    for instanz in instanzen:
        assert set(instanz) <= AUTOMATION_INSTANZ_SCHLUESSEL, set(instanz) - AUTOMATION_INSTANZ_SCHLUESSEL
        ub = instanz["use_blueprint"]
        assert set(ub) == {"path", "input"}
        datei = BLUEPRINT_ORDNER / "automation" / ub["path"]
        assert datei.is_file(), f"path zeigt ins Leere: {ub['path']}"
        eingaben = all_inputs(load_blueprint(datei))
        assert set(ub["input"]) <= set(eingaben), f"keine echte Eingabe: {set(ub['input']) - set(eingaben)}"
        pflicht = {n for n, e in eingaben.items() if "default" not in e}
        assert pflicht <= set(ub["input"]), f"Pflichteingabe fehlt: {pflicht - set(ub['input'])}"


@pytest.mark.parametrize("datei", AUTOMATION_BLUEPRINTS, ids=_relativ)
def test_fixture_je_automation_blueprint_minimal_und_vollstaendig(datei):
    pfad = datei.relative_to(BLUEPRINT_ORDNER / "automation").as_posix()
    eingaben = all_inputs(load_blueprint(datei))
    pflicht = {n for n, e in eingaben.items() if "default" not in e}
    instanzen = [i for i in _automation_instanzen() if i["use_blueprint"]["path"] == pfad]
    assert [i for i in instanzen if set(i["use_blueprint"]["input"]) == pflicht], \
        f"keine minimale Instanz für {pfad}"
    assert [i for i in instanzen if set(i["use_blueprint"]["input"]) == set(eingaben)], \
        f"keine vollständige Instanz für {pfad}"


def test_fixture_automation_ids_eindeutig():
    ids = [i["id"] for i in _automation_instanzen()]
    assert len(ids) == len(set(ids)) and all(ids)


# ==========================================================================
# Dachfenster offen – Warnung (docs/ENTWURF.md 4.4)
# ==========================================================================
WARNUNG = BLUEPRINT_ORDNER / "automation" / "dachfenster" / "dachfenster_offen_warnung.yaml"
KONTAKT_INPUT = ("INPUT", "fensterkontakt")

# Äußere Vorgabe aus docs/ENTWURF.md 4.4, hier einmal ausgeschrieben.
WARNUNG_PFLICHT = {"fensterkontakt", "personen", "empfaenger", "wetter", "regen_helfer"}
WARNUNG_STARTWERTE = {
    "abendkontrolle": "22:30:00", "minuten_offen": 45, "minuten_kleine_oeffnung": 60,
    "regen_stunden": 2, "regen_schwelle": 0.1, "regen_pruefintervall": "/15",
    "dwd_warnstufe": [], "dwd_warnarten": ["gewitter", "sturm", "regen", "schnee"],
    "winkelsensor": "", "geschlossen_bis": 1, "kleine_oeffnung_von": 2,
    "kleine_oeffnung_bis": 12, "ganz_offen_von": 15, "ganz_offen_bis": 90,
    "winkel_ueberbrueckung": 2,
}
WARNUNG_ABSCHNITTE = {
    "fenster": ({"fensterkontakt", "personen", "empfaenger"}, False),
    "zeiten": ({"abendkontrolle", "minuten_offen", "minuten_kleine_oeffnung"}, False),
    "regen": ({"wetter", "regen_helfer", "regen_stunden", "regen_schwelle",
               "regen_pruefintervall"}, False),
    "dwd": ({"dwd_warnstufe", "dwd_warnarten"}, True),
    "winkel": ({"winkelsensor", "geschlossen_bis", "kleine_oeffnung_von",
                "kleine_oeffnung_bis", "ganz_offen_von", "ganz_offen_bis",
                "winkel_ueberbrueckung"}, True),
}
DWD_TABELLE = {
    "gewitter": [31, 33, 34, 36, 38, 40, 41, 42, 44, 45, 46, 48, 49, 90, 91, 92, 93, 95, 96],
    "sturm": [51, 52, 53, 54, 55, 56],
    "regen": [61, 62, 63, 64, 65, 66],
    "schnee": [70, 71, 72, 73, 74, 75, 76],
    "glaette": [84, 85, 86, 87],
    "tauwetter": [88, 89],
    "frost": [22, 82],
    "nebel": [59],
    "hitze": [247, 248],
    "uv": [246],
}


@pytest.fixture(scope="module")
def warnung():
    return load_blueprint(WARNUNG)


def _trigger(bp, trigger_id):
    treffer = [t for t in bp["triggers"] if t.get("id") == trigger_id]
    assert len(treffer) == 1, trigger_id
    return treffer[0]


def _zweige(bp):
    return {z["alias"]: z for z in bp["actions"][0]["choose"]}


def _alle_schritte(knoten):
    """Alle dicts im Ablauf, rekursiv."""
    if isinstance(knoten, dict):
        yield knoten
        for wert in knoten.values():
            yield from _alle_schritte(wert)
    elif isinstance(knoten, list):
        for wert in knoten:
            yield from _alle_schritte(wert)


def _sende_bloecke(bp):
    return [s for s in _alle_schritte(bp["actions"])
            if "repeat" in s and any("title" in (a.get("data") or {}) for a in s["repeat"]["sequence"])]


def _kontakt_offen(bedingung):
    return (bedingung.get("condition") == "state" and bedingung.get("entity_id") == KONTAKT_INPUT
            and bedingung.get("state") == "on")


def test_warnung_eingaben_und_pflicht(warnung):
    eingaben = all_inputs(warnung)
    assert set(eingaben) == WARNUNG_PFLICHT | set(WARNUNG_STARTWERTE)
    pflicht = {n for n, e in eingaben.items() if "default" not in e}
    assert pflicht == WARNUNG_PFLICHT
    for name, wert in WARNUNG_STARTWERTE.items():
        assert eingaben[name]["default"] == wert, name


def test_warnung_abschnitte(warnung):
    abschnitte = warnung["blueprint"]["input"]
    assert set(abschnitte) == set(WARNUNG_ABSCHNITTE)
    for name, (inhalt, zugeklappt) in WARNUNG_ABSCHNITTE.items():
        assert set(abschnitte[name]["input"]) == inhalt, name
        assert abschnitte[name].get("collapsed", False) is zugeklappt, name
        if zugeklappt:
            # Blueprint-Schema: jede Eingabe in einem zugeklappten Abschnitt braucht einen Startwert.
            for eingabe, feld in abschnitte[name]["input"].items():
                assert "default" in feld, f"{name}/{eingabe}"


def _filter(feld, art="entity"):
    return feld["selector"][art]["filter"]


def test_warnung_selektoren(warnung):
    e = all_inputs(warnung)
    assert _filter(e["fensterkontakt"]) == [{"domain": "binary_sensor"}]
    assert _filter(e["personen"]) == [{"domain": "person"}]
    assert e["personen"]["selector"]["entity"]["multiple"] is True
    assert _filter(e["empfaenger"], "device") == [{"integration": "mobile_app"}]
    assert e["empfaenger"]["selector"]["device"]["multiple"] is True
    assert _filter(e["wetter"]) == [{"domain": "weather"}]
    assert _filter(e["regen_helfer"]) == [{"domain": "input_datetime"}]
    assert _filter(e["dwd_warnstufe"]) == [{"integration": "dwd_weather_warnings", "domain": "sensor"}]
    assert e["dwd_warnstufe"]["selector"]["entity"]["multiple"] is True
    assert _filter(e["winkelsensor"]) == [{"domain": "sensor"}]
    assert "time" in e["abendkontrolle"]["selector"]
    zahlen = {
        "regen_stunden": (1, 6, 1, "h"), "regen_schwelle": (0.1, 50, 0.1, "mm"),
        "minuten_offen": (0, 480, 5, "min"), "minuten_kleine_oeffnung": (0, 480, 5, "min"),
        "winkel_ueberbrueckung": (0, 10, 1, "min"),
        **{n: (0, 180, 0.1, "°") for n in ("geschlossen_bis", "kleine_oeffnung_von",
                                           "kleine_oeffnung_bis", "ganz_offen_von", "ganz_offen_bis")},
    }
    for name, (lo, hi, schritt, einheit) in zahlen.items():
        z = e[name]["selector"]["number"]
        assert (z["min"], z["max"], z["step"], z["unit_of_measurement"]) == (lo, hi, schritt, einheit), name


def test_warnung_regenschwelle_nicht_null(warnung):
    """Bei 0 gälte „Maximum ≥ 0“ immer: jede Öffnung bekäme eine Regenmeldung."""
    assert all_inputs(warnung)["regen_schwelle"]["selector"]["number"]["min"] > 0


def test_warnung_pruefintervall_ist_auswahl(warnung):
    optionen = all_inputs(warnung)["regen_pruefintervall"]["selector"]["select"]["options"]
    assert [o["value"] for o in optionen] == ["/5", "/10", "/15", "/30"]
    assert [o["label"] for o in optionen] == ["alle 5 min", "alle 10 min", "alle 15 min", "alle 30 min"]


def test_warnung_dwd_warnarten_und_tabelle(warnung):
    auswahl = all_inputs(warnung)["dwd_warnarten"]["selector"]["select"]
    assert auswahl["multiple"] is True
    assert [o["value"] for o in auswahl["options"]] == list(DWD_TABELLE)
    vorlage = warnung["variables"]["dwd"]
    tabelle = re.search(r"set tabelle = (\{.*?\}) %", vorlage, re.S)
    assert tabelle, "Tabelle der EC_II-Codes nicht gefunden"
    assert ast.literal_eval(tabelle.group(1)) == DWD_TABELLE


def test_warnung_kopf(warnung):
    assert warnung["blueprint"]["homeassistant"]["min_version"] == "2024.10.0"
    assert warnung["mode"] == "parallel"
    for schluessel in ("triggers", "actions"):
        assert schluessel in warnung, "Schreibweise seit 2024.10"
    assert "trigger" not in warnung and "action" not in warnung


def test_warnung_trigger_variables_nur_input(warnung):
    """Dort gibt es nur „limited templates“: kein states, kein now."""
    tv = warnung["trigger_variables"]
    assert tv
    for name, wert in tv.items():
        assert isinstance(wert, tuple) and wert[0] == "INPUT", name


def test_warnung_ueberbrueckung_in_trigger_und_ablauf(warnung):
    """Der Template-Trigger braucht sie (trigger_variables); im Ablauf steht sie wie alle
    Eingaben ein zweites Mal (variables), weil trigger_variables dort fehlen."""
    eintrag = ("INPUT", "winkel_ueberbrueckung")
    assert warnung["trigger_variables"]["winkel_ueberbrueckung"] == eintrag
    assert warnung["variables"]["winkel_ueberbrueckung"] == eintrag


def test_warnung_ausloeser(warnung):
    assert [t["id"] for t in warnung["triggers"]] == ["weg", "abend", "dwd", "regen", "lange", "zu"]
    weg = _trigger(warnung, "weg")
    assert weg == {"trigger": "state", "id": "weg", "entity_id": ("INPUT", "personen"),
                   "from": "home", "not_to": ["unknown", "unavailable"]}
    assert _trigger(warnung, "abend") == {"trigger": "time", "id": "abend",
                                          "at": ("INPUT", "abendkontrolle")}
    # Ohne to/from: auch reine Attributänderungen lösen aus.
    assert _trigger(warnung, "dwd") == {"trigger": "state", "id": "dwd",
                                        "entity_id": ("INPUT", "dwd_warnstufe")}
    assert _trigger(warnung, "regen") == {"trigger": "time_pattern", "id": "regen",
                                          "minutes": ("INPUT", "regen_pruefintervall")}
    lange = _trigger(warnung, "lange")
    assert set(lange) == {"trigger", "id", "value_template"} and lange["trigger"] == "template"
    assert "is_state(kontakt, 'on')" in lange["value_template"]
    assert "last_changed" in lange["value_template"] and "now()" in lange["value_template"]
    # to: "off" ohne from und ohne for: auch unknown/unavailable → off.
    assert _trigger(warnung, "zu") == {"trigger": "state", "id": "zu",
                                       "entity_id": KONTAKT_INPUT, "to": "off"}


def test_warnung_vor_jedem_senden_kontakt_neu_geprueft(warnung):
    zweige = _zweige(warnung)
    assert len(zweige) == 3
    regen = zweige["Regenprüfung"]
    # Ganze Liste genau vergleichen (Befund test-manager): Eine fehlende oder
    # falsche Bedingung fiele sonst nur in HA auf.
    assert regen["conditions"] == [
        {"condition": "trigger", "id": "regen"},
        {"condition": "state", "entity_id": KONTAKT_INPUT, "state": "on"},
        {"condition": "template",
         "value_template": "{{ has_value(wetter) and regen_noch_nicht_gemeldet }}"},
    ]
    pruefung = regen["sequence"][1]
    assert regen["sequence"][0]["action"] == "weather.get_forecasts"
    # Genau zwei Bedingungen (Hinweis test-manager): Eine zusätzliche dazwischen fiele
    # sonst nicht auf. Die Regen-Vorlage selbst rendert test_vorlagen.py (_regen_ja);
    # hier nur ihr Rahmen, damit der Test keine Kopie der Vorlage enthält.
    assert set(pruefung) == {"if", "then"}, "kein else"
    regen_angesagt, kontakt = pruefung["if"]
    assert set(regen_angesagt) == {"alias", "condition", "value_template"}
    assert (regen_angesagt["alias"], regen_angesagt["condition"]) == ("Regen angesagt", "template")
    assert kontakt == {"alias": "Fenster noch offen", "condition": "state",
                       "entity_id": KONTAKT_INPUT, "state": "on"}, \
        "nach der Vorhersage, direkt vor dem Senden"
    assert pruefung["then"][0] in _sende_bloecke(warnung)
    andere = zweige["Weggehen, Abend, DWD, lange Öffnung"]
    assert andere["conditions"] == [
        {"condition": "trigger", "id": ["weg", "abend", "dwd", "lange"]},
        {"condition": "template", "value_template": "{{ melden }}"},
        {"alias": "Fenster noch offen", "condition": "state", "entity_id": KONTAKT_INPUT, "state": "on"},
    ]
    assert andere["sequence"][0] in _sende_bloecke(warnung)
    assert len(_sende_bloecke(warnung)) == 2


def test_warnung_sende_bloecke_gleich(warnung):
    """Der Block steht zweimal (kein YAML-Anker); beide müssen gleich sein."""
    a, b = _sende_bloecke(warnung)
    assert a == b
    aufruf = a["repeat"]["sequence"]
    assert a["repeat"]["for_each"] == "{{ dienste }}"
    assert aufruf == [{"action": "{{ repeat.item }}", "data": {
        "title": "{{ titel }}", "message": "{{ text }}",
        "data": {"tag": "{{ tag }}", "priority": "high", "ttl": 0,
                 "push": {"interruption-level": "time-sensitive"}}}}]


def test_warnung_loeschen_und_regen_helfer(warnung):
    zweige = _zweige(warnung)
    loeschen = zweige["Fenster geschlossen – Meldung löschen"]
    assert loeschen["conditions"] == [{"condition": "trigger", "id": "zu"}]
    assert loeschen["sequence"] == [{"repeat": {"for_each": "{{ dienste }}", "sequence": [
        {"action": "{{ repeat.item }}",
         "data": {"message": "clear_notification", "data": {"tag": "{{ tag }}"}}}]}}]
    regen = zweige["Regenprüfung"]
    vorhersage = regen["sequence"][0]
    assert vorhersage["target"] == {"entity_id": ("INPUT", "wetter")}
    assert vorhersage["data"] == {"type": "hourly"}
    assert vorhersage["response_variable"] == "vorhersage"
    setzen = regen["sequence"][1]["then"][-1]
    assert setzen == {"action": "input_datetime.set_datetime",
                      "target": {"entity_id": ("INPUT", "regen_helfer")},
                      "data": {"timestamp": "{{ now().timestamp() }}"}}
    assert regen["sequence"][1]["then"].index(setzen) == 1, "erst senden, dann setzen"


def test_warnung_ohne_yaml_anker():
    """Anker nur mit Beleg, dass HA sie beim Laden und Import auflöst (Freigabe 17.12.2026)."""
    text = WARNUNG.read_text(encoding="utf-8")
    assert not re.search(r"(?m)(:\s|-\s)[&*]\w", text)


# ==========================================================================
# Beschattung (docs/ENTWURF.md 4.3, Stand PR 7d)
# ==========================================================================
BESCHATTUNG = BLUEPRINT_ORDNER / "automation" / "dachfenster" / "beschattung.yaml"

# Äußere Vorgabe aus docs/ENTWURF.md 4.3, hier einmal ausgeschrieben.
BESCHATTUNG_PFLICHT = {
    "sonneneinfall", "helligkeit", "temperatur_innen", "temperatur_aussen", "fleck_regel",
    "modus_warm_helfer", "sonne_helfer", "schwelle_helfer", "z_k", "s_f", "l_f", "y_f", "b_f",
    "rollladen", "fensterkontakt", "pause", "automatik", "oeffnungszeit",
    "befehl_position_helfer", "befehl_zeit_helfer", "ausgangsposition_helfer", "handpause_helfer",
    "nachtmodus", "morgen_erfolgt_helfer", "morgen_verpasst_helfer", "nacht_erledigt_helfer"}
BESCHATTUNG_STARTWERTE = {
    "raum_belegt": [], "schreibtisch_belegt": [],
    "helligkeit_schwelle": 40000, "sonne_ein_minuten": 10, "sonne_aus_minuten": 30,
    "delta_t_warm": 5, "delta_t_kalt": 3, "aussen_warm": 28, "aussen_kalt": 27,
    "innen_warm": 23, "innen_kalt": 22, "modus_minuten": 30,
    "winkel_auf": 60, "winkel_zu": 20, "mindestposition": 20,
    "x_max": 0, "x_s": 0, "y_s": 0, "t_s": 0, "b_s": 0, "z_s": 0,
    "laibungstiefe": 0, "aufsetzpunkt": 0, "glas_endpunkt": 100,
    "rollladen_abstand": 0, "stuetzpunkte": [],
    "fahrt_aenderung": 20, "fahrt_abstand": 20, "tisch_aenderung": 10, "tisch_abstand": 5,
    "wartezeit": 120, "toleranz": 5,
    "versuch_abstand": 5, "handpause_lang_ab": 20, "handpause_kurz_stunden": 2, "raum_leer_minuten": 30,
    "empfaenger": [],       # optional: der Stopp gilt auch ohne Meldung
}


@pytest.fixture(scope="module")
def beschattung():
    return load_blueprint(BESCHATTUNG)


def test_beschattung_eingaben_und_pflicht(beschattung):
    eingaben = all_inputs(beschattung)
    assert set(eingaben) == BESCHATTUNG_PFLICHT | set(BESCHATTUNG_STARTWERTE)
    assert {n for n, e in eingaben.items() if "default" not in e} == BESCHATTUNG_PFLICHT
    for name, wert in BESCHATTUNG_STARTWERTE.items():
        assert eingaben[name]["default"] == wert, name
        zahl = eingaben[name]["selector"].get("number")
        assert zahl is None or zahl["min"] <= wert <= zahl["max"], name


def test_beschattung_zugeklappte_abschnitte_mit_startwert(beschattung):
    """Blueprint-Schema: jede Eingabe in einem zugeklappten Abschnitt braucht einen Startwert."""
    for name, abschnitt in beschattung["blueprint"]["input"].items():
        if abschnitt.get("collapsed"):
            assert all("default" in e for e in abschnitt["input"].values()), name


def test_beschattung_mindestposition_hat_einen_eigenen_abschnitt(beschattung):
    """Sie gilt für das Boden-Ziel und die Hitze-Regel (entschieden 02.01.2027)."""
    abschnitte = beschattung["blueprint"]["input"]
    namen = list(abschnitte)
    assert set(abschnitte["mindest"]["input"]) == {"mindestposition"}
    assert abschnitte["mindest"]["name"] == "Mindestposition"
    assert namen.index("mindest") == namen.index("hitze") + 1


def test_beschattung_selektoren(beschattung):
    e = all_inputs(beschattung)
    assert _filter(e["sonneneinfall"]) == [{"domain": "sensor"}]
    assert _filter(e["helligkeit"]) == [{"domain": "sensor", "device_class": "illuminance"}]
    for name in ("temperatur_innen", "temperatur_aussen"):
        assert _filter(e[name]) == [{"domain": "sensor", "device_class": "temperature"}], name
    for name in ("raum_belegt", "schreibtisch_belegt"):
        # multiple und Startwert []: "" ließe HA die Automation verwerfen (State-Trigger).
        assert _filter(e[name]) == [{"domain": "binary_sensor"}], name
        assert e[name]["selector"]["entity"]["multiple"] is True, name
    for name in ("fleck_regel", "modus_warm_helfer", "sonne_helfer", "pause", "automatik", "nachtmodus"):
        assert _filter(e[name]) == [{"domain": "input_boolean"}], name
    for name in ("schwelle_helfer", "befehl_zeit_helfer", "oeffnungszeit", "handpause_helfer",
                 "morgen_erfolgt_helfer", "morgen_verpasst_helfer", "nacht_erledigt_helfer"):
        assert _filter(e[name]) == [{"domain": "input_datetime"}], name
    for name in ("befehl_position_helfer", "ausgangsposition_helfer"):
        assert _filter(e[name]) == [{"domain": "input_number"}], name
    # Nur Rollläden, die eine Position anfahren können.
    assert _filter(e["rollladen"]) == [
        {"domain": "cover", "supported_features": ["cover.CoverEntityFeature.SET_POSITION"]}]
    assert _filter(e["fensterkontakt"]) == [{"domain": "binary_sensor", "device_class": ["window", "door"]}]
    einheiten = {
        "lx": {"helligkeit_schwelle"},
        "min": {"sonne_ein_minuten", "sonne_aus_minuten", "modus_minuten", "fahrt_abstand", "tisch_abstand",
                "versuch_abstand", "raum_leer_minuten"},
        "h": {"handpause_kurz_stunden"},
        "s": {"wartezeit"},
        "K": {"delta_t_warm", "delta_t_kalt"},
        "°C": {"aussen_warm", "aussen_kalt", "innen_warm", "innen_kalt"},
        "°": {"winkel_auf", "winkel_zu"},
        "%": {"mindestposition", "aufsetzpunkt", "glas_endpunkt", "fahrt_aenderung", "tisch_aenderung", "toleranz",
              "handpause_lang_ab"},
        "cm": {"rollladen_abstand"},
        "m": {"z_k", "s_f", "l_f", "y_f", "b_f", "laibungstiefe", "x_max", "x_s", "y_s", "t_s", "b_s", "z_s"},
    }
    zahlen = {n: f["selector"]["number"] for n, f in e.items() if "number" in f["selector"]}
    assert set(zahlen) == set().union(*einheiten.values())
    for einheit, namen in einheiten.items():
        for name in namen:
            assert zahlen[name]["unit_of_measurement"] == einheit, name
    # Klein genug, um die Höchstdauer am Test-Rollladen abzuwarten.
    assert zahlen["handpause_kurz_stunden"]["min"] == zahlen["handpause_kurz_stunden"]["step"] == 0.1
    assert e["empfaenger"]["selector"] == {"device": {"multiple": True, "filter": [{"integration": "mobile_app"}]}}
    objekt = e["stuetzpunkte"]["selector"]["object"]
    assert objekt["multiple"] is True and set(objekt["fields"]) == {"position", "glas"}
    assert (objekt["label_field"], objekt["description_field"]) == ("position", "glas")
    felder = {n: f["selector"]["number"] for n, f in objekt["fields"].items()}
    assert (felder["position"]["min"], felder["position"]["max"]) == (0, 100)
    assert felder["glas"]["min"] == 0 and felder["glas"]["max"] >= 500, "l_f reicht bis 5 m"
    assert {n: f["unit_of_measurement"] for n, f in felder.items()} == {"position": "%", "glas": "cm"}
    assert all(f["required"] is True for f in objekt["fields"].values())
    # l_f und b_f stehen im Nenner bzw. machen das Fenster aus: nie 0.
    assert zahlen["l_f"]["min"] > 0 and zahlen["b_f"]["min"] > 0


def test_beschattung_kopf(beschattung):
    assert beschattung["blueprint"]["homeassistant"]["min_version"] == "2025.7.0"
    assert (beschattung["mode"], beschattung["max"], beschattung["max_exceeded"]) == ("queued", 10, "silent")
    assert beschattung["trace"] == {"stored_traces": 60}
    # Oberste conditions: wertet HA vor dem Warten in der Schlange aus.
    assert "conditions" not in beschattung


def test_beschattung_liest_zustaende_erst_im_ablauf(beschattung):
    """Oberste variables: rendert HA vor dem Warten in der Schlange; dort nur Eingaben."""
    for name, wert in beschattung["variables"].items():
        assert wert == ("INPUT", name)


def test_beschattung_ausloeser(beschattung):
    """Helligkeit, Winkel, Sonnenstand und Temperaturen lösen nicht aus (Minutentakt genügt)."""
    assert beschattung["triggers"] == [
        {"trigger": "time_pattern", "id": "minute", "minutes": "/1"},
        {"trigger": "homeassistant", "id": "start", "event": "start"},
        {"trigger": "event", "id": "neu_geladen", "event_type": "automation_reloaded"},
        # to: null = jede Zustandsänderung, aber keine reinen Attributänderungen.
        {"trigger": "state", "id": "raum", "entity_id": ("INPUT", "raum_belegt"), "to": None},
        {"trigger": "state", "id": "schreibtisch", "entity_id": ("INPUT", "schreibtisch_belegt"), "to": None},
        {"trigger": "state", "id": "fleck_regel", "entity_id": ("INPUT", "fleck_regel"), "to": None},
        {"trigger": "state", "id": "fenster", "entity_id": ("INPUT", "fensterkontakt"), "to": None},
        {"trigger": "state", "id": "pause", "entity_id": ("INPUT", "pause"), "to": None},
        {"trigger": "state", "id": "automatik", "entity_id": ("INPUT", "automatik"), "to": None},
        {"trigger": "state", "id": "nachtmodus", "entity_id": ("INPUT", "nachtmodus"), "to": None},
        # Ohne to: Beim Rollladen zählt die Position, und die ist ein Attribut.
        {"trigger": "state", "id": "rollladen", "entity_id": ("INPUT", "rollladen")},
    ]


def test_beschattung_ablauf_ohne_warten(beschattung):
    for schritt in _alle_schritte(beschattung["actions"]):
        assert not {"delay", "wait_template", "wait_for_trigger"} & set(schritt)
        # Ein gescheiterter Helfer muss den Lauf vor dem Senden beenden.
        assert "continue_on_error" not in schritt
        if "action" in schritt and schritt["action"] != "{{ repeat.item }}":     # Meldung: Dienst je Gerät
            assert schritt["target"]["entity_id"][0] == "INPUT"


def test_beschattung_sendet_genau_einmal_und_zuletzt(beschattung):
    """ADR-0004: erst die Helfer schreiben, dann senden."""
    def sendet(knoten):
        return [s for s in _alle_schritte(knoten) if str(s.get("action", "")).startswith("cover.")]

    assert [s["action"] for s in sendet(beschattung["actions"])] == ["cover.set_cover_position"]
    assert sendet(beschattung["actions"][-1]) and set(beschattung["actions"][-1]) == {"alias", "if", "then"}
