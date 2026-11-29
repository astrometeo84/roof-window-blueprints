"""scripts/ha_deploy.py – spielt die Blueprints zum Ausprobieren in Home Assistant.

Kein Netz: Kopiert wird in ein Temp-Verzeichnis, Home Assistant ist ein
aufgezeichneter Ersatz für ``ha_aufruf``.
"""

from __future__ import annotations

import importlib.util
import urllib.error

import pytest

from conftest import REPO

_spec = importlib.util.spec_from_file_location("ha_deploy", REPO / "scripts" / "ha_deploy.py")
ha_deploy = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ha_deploy)


@pytest.fixture
def quelle(tmp_path):
    """Ein Repo-Ordner blueprints/ mit je einem Blueprint beider Arten."""
    wurzel = tmp_path / "blueprints"
    for relativ in ("automation/dachfenster/warnung.yaml", "template/dachfenster/einfall.yaml"):
        datei = wurzel / relativ
        datei.parent.mkdir(parents=True)
        datei.write_text(f"# {relativ}\n", encoding="utf-8")
    return wurzel


@pytest.mark.parametrize(
    "ziel,scp",
    [
        ("root@homeassistant.local:/config/blueprints/", True),
        ("root@192.0.2.10:/homeassistant/blueprints/", True),
        (r"\\homeassistant.local\config\blueprints", False),
        (r"C:\Users\ich\ha-config\blueprints", False),
        ("/Volumes/config/blueprints", False),
    ],
)
def test_scp_ziel_wird_erkannt(ziel, scp):
    """Ein Windows-Laufwerk wie C:\\ darf nicht für ein scp-Ziel gehalten werden."""
    assert ha_deploy.ist_scp_ziel(ziel) is scp


def test_env_datei(tmp_path):
    datei = tmp_path / ".ha.env"
    datei.write_text(
        '# Kommentar\n\nHA_URL="http://ha:8123"\nHA_TOKEN = abc\nkaputt\n', encoding="utf-8"
    )
    assert ha_deploy.lies_env_datei(datei) == {"HA_URL": "http://ha:8123", "HA_TOKEN": "abc"}


def test_umgebung_hat_vorrang(tmp_path, monkeypatch):
    datei = tmp_path / ".ha.env"
    datei.write_text("HA_URL=http://alt\nHA_TOKEN=aus-datei\n", encoding="utf-8")
    monkeypatch.setattr(ha_deploy, "ENV_DATEI", datei)
    cfg = ha_deploy.einstellungen({"HA_URL": "http://neu"})
    assert cfg == {"HA_URL": "http://neu", "HA_TOKEN": "aus-datei"}


# Wohin "Blueprint importieren" eine Datei legt, wenn man den vorgeschlagenen Pfad
# übernimmt (<art>/<Besitzer>/<datei>, Skill ha-testen); ha_deploy.py muss dieselbe
# Datei treffen, sonst gibt es sie in HA zweimal.
IMPORT_PFADE = {
    "automation/dachfenster/warnung.yaml": "automation/astrometeo84/warnung.yaml",
    "template/dachfenster/einfall.yaml": "template/astrometeo84/einfall.yaml",
}


def test_kopiert_beide_arten_an_den_pfad_des_imports(quelle, tmp_path):
    ziel = tmp_path / "ha_blueprints"
    ziel.mkdir()
    assert ha_deploy.kopieren(str(ziel), trocken=False, quelle=quelle) == 2
    for relativ, in_ha in IMPORT_PFADE.items():
        assert (ziel / in_ha).read_bytes() == (quelle / relativ).read_bytes()
    assert not (ziel / "automation" / "dachfenster").exists()
    assert not (ziel / "template" / "dachfenster").exists()


def test_ordner_in_ha_ist_der_besitzer_aus_source_url():
    """Der Import schlägt <Besitzer>/<datei> vor, den Besitzer nimmt HA aus der URL.

    importer.py: suggested_filename = f"{parsed_import_url.parts[1]}/{parsed_import_url.parts[-1]}"
    """
    from conftest import blueprint_dateien, load_blueprint

    dateien = blueprint_dateien()
    if not dateien:
        pytest.skip("noch keine Blueprints")
    for datei in dateien:
        url = load_blueprint(datei)["blueprint"]["source_url"]
        besitzer = url.removeprefix("https://github.com/").split("/")[0]
        assert ha_deploy.HA_ORDNER == besitzer, datei


def test_trocken_kopiert_nichts(quelle, tmp_path, capsys):
    ziel = tmp_path / "ha_blueprints"
    ziel.mkdir()
    ha_deploy.kopieren(str(ziel), trocken=True, quelle=quelle)
    assert not list(ziel.iterdir())
    ausgabe = capsys.readouterr().out
    assert "template/astrometeo84/einfall.yaml" in ausgabe.replace("\\", "/")


def test_fehlender_zielordner(quelle, tmp_path):
    with pytest.raises(SystemExit):
        ha_deploy.kopieren(str(tmp_path / "gibt_es_nicht"), trocken=False, quelle=quelle)


def test_scp_ruft_je_datei_scp_mit_schraegstrich(quelle, monkeypatch):
    aufrufe = []
    monkeypatch.setattr(ha_deploy.subprocess, "run", lambda befehl, check: aufrufe.append(befehl))
    ha_deploy.kopieren("root@ha:/config/blueprints/", trocken=False, quelle=quelle)
    assert [b[-1] for b in aufrufe] == [
        "root@ha:/config/blueprints/automation/astrometeo84/warnung.yaml",
        "root@ha:/config/blueprints/template/astrometeo84/einfall.yaml",
    ]


def test_scp_fehler_ohne_adresse_und_mit_hinweis(quelle, monkeypatch, capsys):
    """scp legt fehlende Ordner nicht an; die Meldung darf die Adresse nicht zeigen."""
    def scheitert(befehl, check):
        raise ha_deploy.subprocess.CalledProcessError(1, befehl)

    monkeypatch.setattr(ha_deploy.subprocess, "run", scheitert)
    with pytest.raises(SystemExit) as fehler:
        ha_deploy.kopieren("root@ha-geheim.example:/config/blueprints/", trocken=False, quelle=quelle)
    meldung = str(fehler.value) + capsys.readouterr().out
    assert "automation/astrometeo84/" in meldung and "mkdir -p" in meldung
    assert "ha-geheim.example" not in meldung


def test_ohne_blueprints_wird_nichts_kopiert(tmp_path):
    leer = tmp_path / "blueprints"
    leer.mkdir()
    assert ha_deploy.kopieren(str(tmp_path), trocken=False, quelle=leer) == 0


class _Ha:
    """Aufgezeichneter Ersatz für Home Assistant."""

    def __init__(self, pruefung="valid", fehler=None):
        self.pfade: list[str] = []
        self.pruefung = pruefung
        self.fehler = fehler
        self.warnungen = None

    def __call__(self, url, token, pfad):
        if self.fehler:
            raise self.fehler
        self.pfade.append(pfad)
        if pfad.endswith("check_config"):
            if self.pruefung is None:  # unerwartete Antwort statt dict
                return None
            return {"result": self.pruefung, "errors": None if self.pruefung == "valid" else "kaputt",
                    "warnings": self.warnungen}
        return []


def test_laedt_automationen_und_templates_nach_der_pruefung():
    ha = _Ha()
    assert ha_deploy.pruefen_und_neu_laden("http://ha", "geheim", False, aufruf=ha) == 0
    assert ha.pfade == [
        "/api/config/core/check_config",
        "/api/services/automation/reload",
        "/api/services/template/reload",
    ]


def test_laedt_nichts_bei_fehlerhafter_konfiguration():
    ha = _Ha(pruefung="invalid")
    assert ha_deploy.pruefen_und_neu_laden("http://ha", "geheim", False, aufruf=ha) == 1
    assert ha.pfade == ["/api/config/core/check_config"]


def test_unerwartete_antwort_der_pruefung_laedt_nichts():
    ha = _Ha(pruefung=None)
    assert ha_deploy.pruefen_und_neu_laden("http://ha", "geheim", False, aufruf=ha) == 1
    assert ha.pfade == ["/api/config/core/check_config"]


def test_trocken_ruft_ha_nicht_auf():
    ha = _Ha()
    assert ha_deploy.pruefen_und_neu_laden("http://ha", "geheim", True, aufruf=ha) == 0
    assert ha.pfade == []


def test_401_nennt_token_und_adminrechte(capsys):
    """Ohne Adminrechte antwortet HA mit 401, nicht 403 (require_admin)."""
    fehler = urllib.error.HTTPError("http://ha", 401, "nein", {}, None)
    assert ha_deploy.pruefen_und_neu_laden("http://ha", "geheim", False, aufruf=_Ha(fehler=fehler)) == 1
    ausgabe = capsys.readouterr().out
    assert "Token" in ausgabe and "Adminrechte" in ausgabe


def test_warnungen_brechen_ab_und_laden_nichts(capsys):
    """Ein falscher use_blueprint-Pfad kommt bei Template-Blueprints nur als Warnung.

    Neu geladen würde dann gar nichts übernommen, und beim nächsten Neustart
    fehlten ALLE Template-Entitäten aus YAML (Skill sonnengeometrie, 5).
    Deshalb wie bei Fehlern: nichts neu laden, Exit-Code 1.
    """
    ha = _Ha()
    ha.warnungen = "Template: Failed to load blueprint"
    assert ha_deploy.pruefen_und_neu_laden("http://ha", "geheim", False, aufruf=ha) == 1
    assert ha.pfade == ["/api/config/core/check_config"]
    ausgabe = capsys.readouterr().out
    assert "Failed to load blueprint" in ausgabe
    assert "NICHTS neu geladen" in ausgabe
    assert "--trotz-warnungen" in ausgabe


def test_trotz_warnungen_laedt_bewusst_neu(capsys):
    ha = _Ha()
    ha.warnungen = "Template: Failed to load blueprint"
    assert ha_deploy.pruefen_und_neu_laden("http://ha", "geheim", False, aufruf=ha,
                                           trotz_warnungen=True) == 0
    assert ha.pfade[1:] == ["/api/services/automation/reload", "/api/services/template/reload"]
    assert "Failed to load blueprint" in capsys.readouterr().out


def test_trotz_warnungen_uebergeht_keine_fehler():
    ha = _Ha(pruefung="invalid")
    ha.warnungen = "auch noch eine Warnung"
    assert ha_deploy.pruefen_und_neu_laden("http://ha", "geheim", False, aufruf=ha,
                                           trotz_warnungen=True) == 1
    assert ha.pfade == ["/api/config/core/check_config"]


@pytest.mark.parametrize("argv,erwartet", [([], 1), (["--trotz-warnungen"], 0)])
def test_main_endet_bei_warnungen_mit_1(monkeypatch, argv, erwartet):
    """Durchlauf mit dem echten pruefen_und_neu_laden: Exit-Code kommt bei main an."""
    ha = _Ha()
    ha.warnungen = "Template: Failed to load blueprint"
    monkeypatch.setattr(ha_deploy, "einstellungen",
                        lambda: {"HA_BLUEPRINT_ZIEL": "/x", "HA_URL": "http://ha", "HA_TOKEN": "t"})
    monkeypatch.setattr(ha_deploy, "kopieren", lambda ziel, trocken: 1)
    monkeypatch.setattr(ha_deploy, "ha_aufruf", ha)
    echt = ha_deploy.pruefen_und_neu_laden
    monkeypatch.setattr(ha_deploy, "pruefen_und_neu_laden",
                        lambda url, token, trocken, trotz_warnungen=False:
                        echt(url, token, trocken, aufruf=ha, trotz_warnungen=trotz_warnungen))
    assert ha_deploy.main(argv) == erwartet


@pytest.mark.parametrize("leer", [None, "", []])
def test_leere_warnungen_sind_keine(leer):
    ha = _Ha()
    ha.warnungen = leer
    assert ha_deploy.pruefen_und_neu_laden("http://ha", "geheim", False, aufruf=ha) == 0
    assert len(ha.pfade) == 3


@pytest.mark.parametrize("argv,erwartet", [([], False), (["--trotz-warnungen"], True)])
def test_main_reicht_trotz_warnungen_durch(monkeypatch, argv, erwartet):
    gesehen = []
    monkeypatch.setattr(ha_deploy, "einstellungen",
                        lambda: {"HA_BLUEPRINT_ZIEL": "/x", "HA_URL": "http://ha", "HA_TOKEN": "t"})
    monkeypatch.setattr(ha_deploy, "kopieren", lambda ziel, trocken: 1)
    monkeypatch.setattr(ha_deploy, "pruefen_und_neu_laden",
                        lambda url, token, trocken, trotz_warnungen=False:
                        gesehen.append(trotz_warnungen) or 0)
    assert ha_deploy.main(argv) == 0
    assert gesehen == [erwartet]


def test_gibt_weder_token_noch_adresse_aus(capsys):
    """Skill security-secrets: Die Ausgabe darf man gefahrlos weitergeben."""
    url, token = "http://192.0.2.7:8123", "SEHR-GEHEIMER-TOKEN"
    ha_deploy.pruefen_und_neu_laden(url, token, False, aufruf=_Ha())
    ha_deploy.pruefen_und_neu_laden(url, token, False, aufruf=_Ha(pruefung="invalid"))
    # Echte Fehlertexte (etwa bei SSL) nennen oft den Host – genau das darf nicht durch.
    fehler = urllib.error.URLError("hostname '192.0.2.7' doesn't match certificate")
    ha_deploy.pruefen_und_neu_laden(url, token, False, aufruf=_Ha(fehler=fehler))
    # Die beiden Pfade mit Warnungen: Abbruch und bewusstes Neuladen.
    for trotz in (False, True):
        mit_warnung = _Ha()
        mit_warnung.warnungen = "Template: Failed to load blueprint"
        ha_deploy.pruefen_und_neu_laden(url, token, False, aufruf=mit_warnung, trotz_warnungen=trotz)
    ausgabe = capsys.readouterr()
    for geheim in (token, "192.0.2.7"):
        assert geheim not in ausgabe.out + ausgabe.err


@pytest.mark.parametrize(
    "cfg,anzahl,erwartet_aufrufe",
    [
        ({"HA_URL": "http://ha", "HA_TOKEN": "t"}, 2, 1),
        ({"HA_URL": "http://ha"}, 2, 0),
        ({"HA_TOKEN": "t"}, 2, 0),
        ({"HA_URL": "http://ha", "HA_TOKEN": "t"}, 0, 0),  # nichts kopiert → HA nicht stören
    ],
)
def test_main_spricht_ha_nur_mit_url_token_und_dateien_an(monkeypatch, cfg, anzahl, erwartet_aufrufe):
    aufrufe = []
    monkeypatch.setattr(ha_deploy, "einstellungen", lambda: {"HA_BLUEPRINT_ZIEL": "/x", **cfg})
    monkeypatch.setattr(ha_deploy, "kopieren", lambda ziel, trocken: anzahl)
    monkeypatch.setattr(ha_deploy, "pruefen_und_neu_laden",
                        lambda url, token, trocken, trotz_warnungen=False: aufrufe.append(url) or 0)
    assert ha_deploy.main([]) == 0
    assert len(aufrufe) == erwartet_aufrufe


def test_ohne_ziel_abbruch(monkeypatch, tmp_path):
    monkeypatch.setattr(ha_deploy, "ENV_DATEI", tmp_path / "fehlt.env")
    monkeypatch.delenv("HA_BLUEPRINT_ZIEL", raising=False)
    assert ha_deploy.main([]) == 2
