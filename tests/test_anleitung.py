"""docs/anleitung.md passt zum Repo.

Wer der Anleitung folgt, importiert über eine GitHub-URL und trägt danach in
configuration.yaml ``use_blueprint: path: astrometeo84/<datei>.yaml`` ein. Das
klappt nur, wenn

* die Import-URL auf eine vorhandene Datei unter blueprints/ zeigt (genau die
  URL, die der Blueprint selbst als source_url führt),
* der Pfad in use_blueprint dort liegt, wo der Import die Datei mit dem
  vorgeschlagenen Pfad ablegt: <Besitzer aus der URL>/<Dateiname>
  (Skill ha-testen, importer.py), und
* scripts/ha_deploy.py (HA_ORDNER) an denselben Ort kopiert.
"""

from __future__ import annotations

import importlib.util
import re

import yaml

from conftest import REPO, blueprint_dateien, load_blueprint

ANLEITUNG = REPO / "docs" / "anleitung.md"

_spec = importlib.util.spec_from_file_location("ha_deploy", REPO / "scripts" / "ha_deploy.py")
ha_deploy = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ha_deploy)

IMPORT_URL = re.compile(r"https://github\.com/([^/\s]+)/[^/\s]+/blob/[^\s`)]+?\.yaml")


def _text() -> str:
    return ANLEITUNG.read_text(encoding="utf-8")


def _source_urls() -> dict[str, object]:
    """source_url → Blueprint-Datei."""
    return {load_blueprint(d)["blueprint"]["source_url"]: d for d in blueprint_dateien()}


def _use_blueprint_pfade() -> list[str]:
    """Alle ``path:`` unter ``use_blueprint:`` aus den YAML-Blöcken der Anleitung."""
    pfade = []
    for block in re.findall(r"```yaml\n(.*?)```", _text(), flags=re.S):
        for eintrag in (yaml.safe_load(block) or {}).get("template") or []:
            if isinstance(eintrag, dict) and "use_blueprint" in eintrag:
                pfade.append(eintrag["use_blueprint"]["path"])
    return pfade


def test_import_urls_zeigen_auf_vorhandene_blueprints():
    urls = [m.group(0) for m in IMPORT_URL.finditer(_text())]
    assert urls, "keine Import-URL in docs/anleitung.md gefunden"
    bekannt = _source_urls()
    for url in urls:
        relativ = url.split("/blob/", 1)[1].split("/", 1)[1]
        assert (REPO / relativ).is_file(), f"{url}: Datei {relativ} gibt es nicht"
        assert url in bekannt, f"{url} ist keine source_url eines Blueprints: {sorted(bekannt)}"


def test_besitzer_der_import_url_ist_ha_ordner():
    """HA schlägt <Besitzer>/<Datei> vor; ha_deploy.py muss in denselben Ordner kopieren."""
    treffer = list(IMPORT_URL.finditer(_text()))
    assert treffer, "keine Import-URL in docs/anleitung.md gefunden"
    for m in treffer:
        assert m.group(1) == ha_deploy.HA_ORDNER, m.group(0)


def test_use_blueprint_pfad_passt_zu_import_und_ha_deploy():
    """Jedes ``path:`` – in den YAML-Beispielen und im Fließtext."""
    pfade = _use_blueprint_pfade()
    assert pfade, "kein use_blueprint mit path in den YAML-Beispielen von docs/anleitung.md"
    im_text = re.findall(r"path:\s*([^\s`)]+\.yaml)", _text())
    assert len(im_text) > len(pfade), "kein path: im Fließtext gefunden"
    templates = {d.name: d for d in blueprint_dateien() if d.parent.parent.name == "template"}
    for pfad in pfade + im_text:
        ordner, _, datei = pfad.partition("/")
        assert ordner == ha_deploy.HA_ORDNER, f"path: {pfad}, HA_ORDNER ist {ha_deploy.HA_ORDNER}"
        assert datei in templates, f"path: {pfad}: kein Template-Blueprint {datei}"
        url = load_blueprint(templates[datei])["blueprint"]["source_url"]
        besitzer = url.removeprefix("https://github.com/").split("/")[0]
        assert ordner == besitzer, f"path: {pfad}, Besitzer in source_url ist {besitzer}"


def test_vorschlag_und_ablage_im_text_passen():
    """Fließtext: „schlägt astrometeo84/<datei> vor“ und „liegt unter blueprints/<art>/astrometeo84/…“."""
    text = _text()
    stems = {d.stem for d in blueprint_dateien()}
    vorschlaege = re.findall(r"(?<![/\w])" + re.escape(ha_deploy.HA_ORDNER) + r"/(\w+)(?!\.yaml)\b", text)
    assert vorschlaege, "kein vorgeschlagener Pfad im Text"
    for stem in vorschlaege:
        assert stem in stems, f"Vorschlag {ha_deploy.HA_ORDNER}/{stem}: kein Blueprint {stem}.yaml"
    # Ablageort in HA: jedes blueprints/<art>/<ordner>/<datei>.yaml, das nicht Teil einer URL ist
    # (dort steht der Ordner im Repo, z. B. dachfenster/).
    ablagen = re.findall(r"(?<![/\w])blueprints/(\w+)/(\w+)/(\w+\.yaml)", text)
    assert ablagen, "kein Ablageort blueprints/<art>/<ordner>/<datei> im Text"
    for art, ordner, datei in ablagen:
        assert ordner == ha_deploy.HA_ORDNER, f"blueprints/{art}/{ordner}/{datei}: Ordner in HA ist {ha_deploy.HA_ORDNER}"
        assert list((REPO / "blueprints" / art).glob(f"*/{datei}")), f"blueprints/{art}/…/{datei} fehlt"
