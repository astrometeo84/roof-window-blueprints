"""Logik der Vorlagen.

Zuerst die Prüfung des Nachbaus aus conftest.py: Verhält er sich nicht wie
Home Assistant, sind alle Vorlagentests wertlos. Beleg für das HA-Verhalten:
Skill ``sonnengeometrie``, Abschnitt 5. Danach je Blueprint eine Klasse.
"""

from __future__ import annotations

import math
import re
from datetime import timedelta

import pytest

from conftest import (
    BLUEPRINT_ORDNER,
    JETZT,
    FakeHass,
    FakeState,
    all_inputs,
    blueprint_variablen,
    ha_slugify,
    input_default,
    load_blueprint,
    native,
    render,
    trigger_variablen,
)

SONNENEINFALL = BLUEPRINT_ORDNER / "template" / "dachfenster" / "flaeche_sonneneinfall.yaml"


@pytest.fixture
def hass() -> FakeHass:
    return (
        FakeHass()
        .set("sun.sun", "above_horizon", elevation=30.0, azimuth=180.0)
        .set("sensor.weg", "unavailable")
        .set("sensor.unbekannt", "unknown")
    )


class TestNachbau:
    def test_mathe_im_bogenmass(self, hass):
        assert render("{{ sin(pi / 2) }}", hass) == pytest.approx(1.0)
        assert render("{{ (pi / 3) | cos }}", hass) == pytest.approx(0.5)
        assert render("{{ acos(0.5) * 180 / pi }}", hass) == pytest.approx(60.0)

    def test_acos_ausserhalb_wirft(self, hass):
        """Genau das muss ein Test sehen, wenn die Begrenzung vor acos fehlt."""
        with pytest.raises(ValueError):
            render("{{ acos(1.0000000002) }}", hass)

    def test_clamp(self, hass):
        assert render("{{ clamp(1.0000000002, -1, 1) }}", hass) == 1.0
        assert render("{{ clamp(-3, -1, 1) }}", hass) == -1.0
        assert render("{{ clamp(0.25, -1, 1) }}", hass) == 0.25

    def test_float_mit_standard(self, hass):
        assert render("{{ states('sensor.weg') | float(0) }}", hass) == 0
        assert render("{{ float('2.5', 0) }}", hass) == 2.5

    def test_float_ohne_standard_ist_ein_fehler(self, hass):
        """Jinja selbst gäbe still 0.0 zurück – HA nicht."""
        with pytest.raises(ValueError):
            render("{{ 'abc' | float }}", hass)

    def test_has_value(self, hass):
        assert render("{{ has_value('sun.sun') }}", hass) is True
        assert render("{{ has_value('sensor.weg') }}", hass) is False
        assert render("{{ has_value('sensor.unbekannt') }}", hass) is False
        assert render("{{ has_value('sensor.gibt_es_nicht') }}", hass) is False

    def test_state_attr(self, hass):
        assert render("{{ state_attr('sun.sun', 'elevation') }}", hass) == 30.0
        assert render("{{ state_attr('sun.sun', 'fehlt') is none }}", hass) is True

    def test_native(self):
        assert native(" 10.0 ") == 10.0
        assert native("True") is True
        assert native("unavailable") == "unavailable"

    def test_pi(self, hass):
        assert render("{{ pi }}", hass) == pytest.approx(math.pi)

    # --- Nachbau für Automations-Blueprints (Etappe 6) --------------------
    def test_states_als_objekt_und_als_text(self):
        """HA: ``AllStates.__getitem__ = __getattr__``; volle ID ohne Zustand → None
        (helpers/template/states.py)."""
        seit = JETZT - timedelta(minutes=3)
        h = FakeHass().set("binary_sensor.f", "on", friendly_name="Fenster").seit("binary_sensor.f", seit)
        assert render("{{ states('binary_sensor.f') }}", h) == "on"
        assert render("{{ states['binary_sensor.f'].state }}", h) == "on"
        assert render("{{ states['binary_sensor.f'].name }}", h) == "Fenster"
        assert render("{{ states['binary_sensor.f'].last_changed == t }}", h, t=seit) is True
        assert render("{{ states['binary_sensor.fehlt'] is none }}", h) is True
        assert render("{{ states('binary_sensor.fehlt') }}", h) == "unknown"

    def test_name_ohne_friendly_name(self):
        """HA ``State.name``: ohne friendly_name die Objekt-ID mit Leerzeichen."""
        assert FakeState("person.anna_b", "home", {}, JETZT).name == "anna b"

    def test_now_mit_zeitzone(self):
        h = FakeHass().set("binary_sensor.f", "on").seit("binary_sensor.f", JETZT - timedelta(minutes=45))
        assert render("{{ now().tzinfo is not none }}", h) is True
        assert render("{{ (now() - states['binary_sensor.f'].last_changed).total_seconds() }}", h) == 2700.0
        assert render("{{ now().timestamp() }}", h) == JETZT.timestamp()

    def test_as_timestamp(self):
        h = FakeHass()
        assert render("{{ as_timestamp(t) }}", h, t=JETZT) == JETZT.timestamp()
        assert render("{{ as_timestamp('2026-12-17T12:00:00+00:00') }}", h) == JETZT.timestamp()
        assert render("{{ as_timestamp('kein datum', 0) }}", h) == 0
        with pytest.raises(ValueError):
            render("{{ as_timestamp('kein datum') }}", h)

    @pytest.mark.parametrize(("wert", "erwartet"), [
        ("4.4", True), ("-23.5", True), (3, True), ("0", True),
        ("nan", False), ("inf", False), ("-inf", False),
        ("unavailable", False), ("unknown", False), ("", False), (None, False),
    ])
    def test_is_number(self, wert, erwartet):
        """HA: als Zahl lesbar und endlich."""
        h = FakeHass()
        assert render("{{ is_number(w) }}", h, w=wert) is erwartet
        assert render("{{ w | is_number }}", h, w=wert) is erwartet
        assert render("{{ w is is_number }}", h, w=wert) is erwartet

    def test_int_wie_in_ha(self):
        h = FakeHass()
        assert render("{{ '2.0' | int }}", h) == 2
        assert render("{{ 2.7 | int }}", h) == 2
        assert render("{{ none | int(0) }}", h) == 0
        assert render("{{ 'x' | int(-1) }}", h) == -1
        with pytest.raises(ValueError):
            render("{{ 'x' | int }}", h)

    def test_device_attr(self):
        h = FakeHass().geraet("abc", name="Pixel", name_by_user="Mein Handy")
        assert render("{{ device_attr('abc', 'name') }}", h) == "Pixel"
        assert render("{{ device_attr('abc', 'name_by_user') }}", h) == "Mein Handy"
        assert render("{{ device_attr('gibt_es_nicht', 'name') is none }}", h) is True

    @pytest.mark.parametrize(("text", "erwartet"), [
        # Live bestätigt (L5, 17.12.2026):
        ("Jörg\u2019s Handy", "jorgs_handy"),
        ("Jörg's Handy", "jorg_s_handy"),
        ("Straße", "strasse"),
        # Leerzeichen, Bindestrich, Ränder, doppelte Trenner:
        ("Pixel 8-Pro", "pixel_8_pro"),
        ("  Ein  --  Test  ", "ein_test"),
        ("mobile_app_Jörg\u2019s Handy", "mobile_app_jorgs_handy"),
    ])
    def test_slugify(self, text, erwartet):
        """Nur der Umfang, den der Dienstname braucht; Ø, æ, ł und „unknown“
        bei leerem Ergebnis sind bewusst nicht nachgebaut (ha_slugify)."""
        assert ha_slugify(text) == erwartet
        assert render("{{ slugify(t) }}", FakeHass(), t=text) == erwartet

    def test_template_variablen_der_reihe_nach(self):
        bp = {"blueprint": {"input": {"x": {"selector": {}, "default": 2}}},
              "variables": {"a": ("INPUT", "x"), "b": "{{ a * 10 }}", "c": "{{ b + trigger.n }}"}}
        assert blueprint_variablen(bp, {}, FakeHass(), trigger={"n": 1}) == {"a": 2, "b": 20, "c": 21}
        with pytest.raises(NotImplementedError):
            blueprint_variablen(bp, {})

    def test_trigger_variablen_nur_input(self):
        bp = {"blueprint": {"input": {"x": {"selector": {}, "default": 2}}},
              "trigger_variables": {"a": ("INPUT", "x")}}
        assert trigger_variablen(bp, {"x": 5}) == {"a": 5}
        bp["trigger_variables"]["b"] = "{{ now() }}"
        with pytest.raises(NotImplementedError):
            trigger_variablen(bp, {})


def test_eingaben_auch_in_abschnitten():
    """all_inputs/input_default finden Eingaben mit und ohne Abschnitte."""
    bp = {
        "blueprint": {
            "input": {
                "flach": {"selector": {"number": {}}, "default": 1},
                "abschnitt": {"name": "A", "input": {"innen": {"selector": {}, "default": 2}}},
            }
        }
    }
    assert set(all_inputs(bp)) == {"flach", "innen"}
    assert input_default(bp, "innen") == 2


# ==========================================================================
# 4.1 Fläche – Sonneneinfall
# ==========================================================================
def _sonne(elevation, azimuth, zustand=None) -> FakeHass:
    """sun.sun wie in HA: Höhe und Azimut als Attribute (Skill sonnengeometrie, 3)."""
    if zustand is None:
        zustand = "above_horizon" if elevation > -0.833 else "below_horizon"
    return FakeHass().set("sun.sun", zustand, elevation=elevation, azimuth=azimuth)


@pytest.fixture(scope="module")
def bp():
    return load_blueprint(SONNENEINFALL)


class TestFlaecheSonneneinfall:
    """Baustein 4.1. Die Vorlagen kommen direkt aus der Blueprint-Datei."""

    def _rechne(self, bp, hass, azimut, neigung):
        """Zustand, Attribute und Verfügbarkeit, wie HA sie aus dem Blueprint rendert."""
        kontext = blueprint_variablen(bp, {"azimut": azimut, "neigung": neigung})
        sensor = bp["sensor"]
        return {
            "state": render(sensor["state"], hass, **kontext),
            "availability": render(sensor["availability"], hass, **kontext),
            **{name: render(vorlage, hass, **kontext)
               for name, vorlage in sensor["attributes"].items()},
        }

    # --- Testwerte aus docs/ENTWURF.md 4.1 (äußere Vorgabe) --------------
    @pytest.mark.parametrize(
        ("a_f", "beta", "a_s", "h", "theta"),
        [
            (180, 40, 180, 60, 10.0),
            (180, 40, 0, 10, 120.0),   # Sonne hinter der Fläche
            (0, 0, 0, 30, 60.0),       # Neigung 0: Azimute egal …
            (270, 0, 123, 30, 60.0),   # … auch andere
            (90, 90, 90, 10, 10.0),
        ],
    )
    def test_testwerte_aus_dem_entwurf(self, bp, a_f, beta, a_s, h, theta):
        werte = self._rechne(bp, _sonne(h, a_s), a_f, beta)
        assert werte["state"] == pytest.approx(theta, abs=1e-9)
        assert werte["cos_einfall"] == pytest.approx(math.cos(math.radians(theta)), abs=1e-4)
        assert werte["availability"] is True

    def test_eine_nachkommastelle(self, bp):
        # cos θ = sin 30° · cos 40° + cos 30° · sin 40° · cos 37°: θ = 32,4…°
        werte = self._rechne(bp, _sonne(30, 217), 180, 40)
        assert werte["state"] == round(werte["state"], 1)
        erwartet = math.degrees(math.acos(
            math.sin(math.radians(30)) * math.cos(math.radians(40))
            + math.cos(math.radians(30)) * math.sin(math.radians(40)) * math.cos(math.radians(37))))
        assert werte["state"] == round(erwartet, 1)
        assert werte["state"] != pytest.approx(erwartet, abs=1e-6), "nicht gerundet"

    def _roh_cos(self, bp, hass, azimut, neigung):
        """Ungerundetes, unbegrenztes cos θ – aus der Vorlage des Zustands selbst.

        Die Ausgabezeile wird durch ``{{ c }}`` ersetzt. So prüfen die Tests
        unten ihre Voraussetzung (Wert wirklich außerhalb [-1, 1] bzw. 6e-17
        statt 0) mit der Rechenreihenfolge der Vorlage. Ändert jemand die
        Vorlage so, dass die Ausreißer verschwinden, schlägt die Voraussetzung
        an, statt dass die Tests still nichts mehr prüfen.
        """
        vorlage, n = re.subn(r"\{\{\s*\(acos\(clamp\(c, -1, 1\)\) / r\) \| round\(1\)\s*\}\}",
                             "{{ c }}", bp["sensor"]["state"])
        assert n == 1, "Ausgabezeile der Zustandsvorlage nicht gefunden – _roh_cos anpassen"
        kontext = blueprint_variablen(bp, {"azimut": azimut, "neigung": neigung})
        return render(vorlage, hass, **kontext)

    # --- Begrenzung vor acos (Skill sonnengeometrie, 2) ------------------
    # Diese Werte ergeben in Gleitkomma-Rechnung cos θ = 1.0000000000000002
    # bzw. -1.0000000000000002. Ohne Begrenzung wirft acos.
    def test_cos_knapp_ueber_eins(self, bp):
        assert self._roh_cos(bp, _sonne(82, 180), 180, 8) > 1, "Voraussetzung"
        werte = self._rechne(bp, _sonne(82, 180), 180, 8)
        assert werte["state"] == 0.0
        assert werte["cos_einfall"] == 1.0

    def test_cos_knapp_unter_minus_eins(self, bp):
        assert self._roh_cos(bp, _sonne(-82, 0), 180, 8) < -1, "Voraussetzung"
        werte = self._rechne(bp, _sonne(-82, 0), 180, 8)
        assert werte["state"] == 180.0
        assert werte["cos_einfall"] == -1.0
        assert werte["sonne_trifft_flaeche"] is False

    # --- Zählweise --------------------------------------------------------
    @pytest.mark.parametrize("a_s", [0, 45, 135, 200, 359])
    def test_azimut_0_und_360_sind_gleich(self, bp, a_s):
        a = self._rechne(bp, _sonne(25, a_s), 0, 50)
        b = self._rechne(bp, _sonne(25, a_s), 360, 50)
        assert a["state"] == b["state"]
        assert a["cos_einfall"] == b["cos_einfall"]

    @pytest.mark.parametrize(("a_s", "h"), [(0, 5), (90, 30), (180, 60), (300, 45)])
    def test_neigung_0_ist_90_minus_hoehe(self, bp, a_s, h):
        for a_f in (0, 90, 180, 270):
            assert self._rechne(bp, _sonne(h, a_s), a_f, 0)["state"] == pytest.approx(90 - h)

    def test_neigung_90_senkrechte_fassade(self, bp):
        # cos θ = cos h · cos(A_s − A_f) = cos 20° · cos 60°
        werte = self._rechne(bp, _sonne(20, 120), 180, 90)
        erwartet = math.degrees(math.acos(math.cos(math.radians(20)) * math.cos(math.radians(60))))
        assert werte["state"] == round(erwartet, 1)

    def test_kompass_im_uhrzeigersinn(self, bp):
        """Ostfläche: Morgensonne (Osten) trifft, Abendsonne (Westen) nicht."""
        morgen = self._rechne(bp, _sonne(20, 90), 90, 60)
        abend = self._rechne(bp, _sonne(20, 270), 90, 60)
        assert morgen["sonne_trifft_flaeche"] is True
        assert abend["sonne_trifft_flaeche"] is False
        assert morgen["state"] < 90 < abend["state"]

    # --- sonne_trifft_flaeche --------------------------------------------
    def test_sonne_trifft_flaeche_bei_sonne_vor_der_flaeche(self, bp):
        assert self._rechne(bp, _sonne(60, 180), 180, 40)["sonne_trifft_flaeche"] is True

    def test_nachts_trifft_keine_sonne_auch_wenn_cos_positiv(self, bp):
        """Sonne unter dem Horizont, aber „vor“ einer steilen Fläche: cos θ > 0."""
        werte = self._rechne(bp, _sonne(-5, 180), 180, 90)
        assert werte["cos_einfall"] > 0
        assert werte["sonne_trifft_flaeche"] is False

    def test_hoehe_genau_null_trifft_nicht(self, bp):
        werte = self._rechne(bp, _sonne(0, 180), 180, 90)
        assert werte["cos_einfall"] == pytest.approx(1.0)
        assert werte["sonne_trifft_flaeche"] is False

    def test_theta_genau_90_trifft_nicht(self, bp):
        # Sonne 40° hoch, genau gegenüber einer 40°-Fläche: cos θ = 0 exakt.
        werte = self._rechne(bp, _sonne(40, 0), 180, 40)
        assert werte["state"] == 90.0
        assert werte["cos_einfall"] == 0
        assert werte["sonne_trifft_flaeche"] is False

    def test_rundungsrauschen_bei_90_grad_trifft_nicht(self, bp):
        """cos 90° ist in Gleitkomma 6e-17, nicht 0 (Skill sonnengeometrie, 2).

        Senkrechte Südfassade, Sonne genau im Osten: streifend, θ = 90°. Ohne
        Rundung von cos θ vor dem Vergleich wäre „trifft“ wahr.
        """
        assert 0 < self._roh_cos(bp, _sonne(10, 90), 180, 90) < 1e-12, "Voraussetzung"
        werte = self._rechne(bp, _sonne(10, 90), 180, 90)
        assert werte["state"] == 90.0
        assert werte["sonne_trifft_flaeche"] is False

    def test_auf_vier_stellen_gerundet_nicht_weniger(self, bp):
        """Waagerechte Fläche, Sonne 0,01° hoch (sun.sun hat zwei Nachkommastellen).

        cos θ = sin 0,01° ≈ 1,75e-4 → auf vier Stellen 0.0002 > 0: trifft.
        Mit drei Stellen wäre es 0.0 und streifendes Licht bis θ ≈ 89,4° fiele
        weg (Befund test-manager). Der Zustand zeigt trotzdem 90.0.
        """
        werte = self._rechne(bp, _sonne(0.01, 180), 180, 0)
        assert werte["cos_einfall"] == 0.0002
        assert werte["sonne_trifft_flaeche"] is True
        assert werte["state"] == 90.0

    def test_cos_einfall_auf_vier_stellen(self, bp):
        werte = self._rechne(bp, _sonne(30, 217), 180, 40)
        assert werte["cos_einfall"] == round(werte["cos_einfall"], 4)
        assert werte["cos_einfall"] == pytest.approx(math.cos(math.radians(werte["state"])), abs=2e-3)

    # --- Zustand, Attribute und Verfügbarkeit passen zusammen ------------
    @pytest.mark.parametrize("a_s", range(0, 360, 45))
    @pytest.mark.parametrize("h", [-30, -1, 1, 15, 45, 89])
    def test_zustand_und_attribute_stimmen_ueberein(self, bp, a_s, h):
        """Die Formel steht in Zustand und Attributen; alle drei müssen gleich rechnen."""
        werte = self._rechne(bp, _sonne(h, a_s), 200, 35)
        assert math.cos(math.radians(werte["state"])) == pytest.approx(werte["cos_einfall"], abs=2e-3)
        assert werte["sonne_trifft_flaeche"] is (h > 0 and werte["cos_einfall"] > 0)

    def test_attribute_zeigen_die_eingaben(self, bp):
        werte = self._rechne(bp, _sonne(30, 180), 135, 22.5)
        assert werte["azimut"] == 135
        assert werte["neigung"] == 22.5

    # --- fehlender Sonnenstand (Skill sonnengeometrie, 3) ----------------
    @pytest.mark.parametrize(
        "hass",
        [
            FakeHass(),                                                        # sun.sun fehlt
            FakeHass().set("sun.sun", "unavailable"),                          # ohne Attribute
            FakeHass().set("sun.sun", "unknown"),
            FakeHass().set("sun.sun", "above_horizon", azimuth=180.0),         # Höhe fehlt
            FakeHass().set("sun.sun", "above_horizon", elevation=30.0),        # Azimut fehlt
            FakeHass().set("sun.sun", "above_horizon", elevation="x", azimuth=180.0),
        ],
        ids=["fehlt", "unavailable", "unknown", "ohne_hoehe", "ohne_azimut", "kein_zahlwert"],
    )
    def test_ohne_sonnenstand_nicht_verfuegbar_und_kein_fehler(self, bp, hass):
        """Kein Fantasiewert und keine Fehlermeldung, sondern nicht verfügbar."""
        werte = self._rechne(bp, hass, 180, 40)
        assert werte["availability"] is False
        assert werte["state"] in (None, "None", "")
        assert werte["cos_einfall"] in (None, "None", "")
        assert werte["sonne_trifft_flaeche"] is False

    # --- Eingaben ----------------------------------------------------------
    def test_azimut_und_neigung_sind_pflicht(self, bp):
        """Kein Standardwert: Jede Fläche ist anders, ein Standard gäbe still falsche Winkel."""
        assert set(all_inputs(bp)) == {"azimut", "neigung"}
        for name in ("azimut", "neigung"):
            assert "default" not in all_inputs(bp)[name]
            ohne = {k: v for k, v in {"azimut": 180, "neigung": 40}.items() if k != name}
            with pytest.raises(KeyError):
                blueprint_variablen(bp, ohne)


# ==========================================================================
# 4.2 Fläche – Helligkeit aus PV
# ==========================================================================
HELLIGKEIT = BLUEPRINT_ORDNER / "template" / "dachfenster" / "flaeche_helligkeit_pv.yaml"
PV = "sensor.test_pv_dc"
ATTRIBUTE_42 = {"einstrahlung_w_m2", "pv_leistung_kw", "kwp", "performance_ratio", "lux_pro_w_m2"}
# Attribute, die aus P rechnen; die übrigen zeigen nur die Eingaben.
GERECHNET_42 = ("einstrahlung_w_m2", "pv_leistung_kw")


@pytest.fixture(scope="module")
def hell():
    return load_blueprint(HELLIGKEIT)


def _pv(state, einheit=..., **attrs) -> FakeHass:
    """PV-Sensor wie in HA: Zustand immer als Text, Einheit als Attribut.

    ``einheit=...`` heißt: Attribut ganz weglassen (nicht dasselbe wie leer).
    """
    if einheit is not ...:
        attrs["unit_of_measurement"] = einheit
    return FakeHass().set(PV, str(state), **attrs)


class TestFlaecheHelligkeitPv:
    """Baustein 4.2. Die Vorlagen kommen direkt aus der Blueprint-Datei."""

    def _rechne(self, bp, hass, laden=None, **eingaben):
        """Zustand, Attribute und Verfügbarkeit, wie HA sie aus dem Blueprint rendert.

        ``laden``: Zustandstabelle beim Laden. Blueprint-``variables`` wertet HA
        nur beim Laden aus (Skill sonnengeometrie, 2); wer die Einheit dort
        liest, rechnet nach einem Wechsel der Einheit mit der alten weiter.
        """
        kontext = blueprint_variablen(bp, {"pv_leistung": PV, "kwp": 10, **eingaben},
                                      laden if laden is not None else hass)
        sensor = bp["sensor"]
        return {
            "state": render(sensor["state"], hass, **kontext),
            "availability": render(sensor["availability"], hass, **kontext),
            **{name: render(vorlage, hass, **kontext)
               for name, vorlage in sensor["attributes"].items()},
        }

    # --- Testwerte aus docs/ENTWURF.md 4.2 (äußere Vorgabe) --------------
    @pytest.mark.parametrize(
        ("p", "einheit", "w_m2", "lx"),
        [
            ("4", "kW", 500.0, 55000),
            ("4000", "W", 500.0, 55000),
            ("0", "W", 0.0, 0),
            ("-15", "W", 0.0, 0),
            ("4000000", "mW", 500.0, 55000),
            ("0.004", "MW", 500.0, 55000),
        ],
    )
    def test_testwerte_aus_dem_entwurf(self, hell, p, einheit, w_m2, lx):
        werte = self._rechne(hell, _pv(p, einheit), kwp=10, performance_ratio=0.8)
        assert werte["availability"] is True
        assert werte["state"] == lx
        assert werte["einstrahlung_w_m2"] == w_m2

    @pytest.mark.parametrize(
        "hass",
        [
            _pv("unavailable", "W"),
            _pv("4000"),            # ohne Einheit
            _pv("4000", "BTU/h"),
        ],
        ids=["unavailable", "ohne_einheit", "btu_h"],
    )
    def test_testwerte_aus_dem_entwurf_nicht_verfuegbar(self, hell, hass):
        werte = self._rechne(hell, hass, kwp=10, performance_ratio=0.8)
        assert werte["availability"] is False

    # --- Standardwerte (nie abschreiben) -----------------------------------
    def test_standardwerte(self, hell):
        assert input_default(hell, "performance_ratio") == 0.85
        assert input_default(hell, "lux_pro_w_m2") == 110

    def test_rechnet_mit_den_standardwerten(self, hell):
        werte = self._rechne(hell, _pv("4000", "W"))
        g = 4 / (10 * input_default(hell, "performance_ratio")) * 1000
        assert werte["einstrahlung_w_m2"] == round(g, 1)
        assert werte["state"] == round(g * input_default(hell, "lux_pro_w_m2"))

    def test_kwp_ist_pflicht(self, hell):
        assert "default" not in all_inputs(hell)["kwp"]
        with pytest.raises(KeyError):
            blueprint_variablen(hell, {"pv_leistung": PV}, _pv("0", "W"))

    # --- Einheit (ADR-0002) --------------------------------------------------
    @pytest.mark.parametrize(
        "hass",
        [
            _pv("4000", ""),
            _pv("4000", None),
            _pv("4000", "GW"),
            _pv("4000", "TW"),
            _pv("4000", "w"),       # Groß-/Kleinschreibung zählt
            _pv("4000", "KW"),
            _pv("4000", "kWh"),     # Energie, keine Leistung
        ],
        ids=["leer", "none", "gw", "tw", "w_klein", "kw_gross", "kwh"],
    )
    def test_andere_einheit_nicht_verfuegbar(self, hell, hass):
        werte = self._rechne(hell, hass)
        assert werte["availability"] is False
        assert werte["state"] in (None, "None", "")
        for name in GERECHNET_42:
            assert werte[name] in (None, "None", ""), name

    def test_mw_und_mw_nicht_verwechselt(self, hell):
        """mW und MW unterscheiden sich nur in der Schreibweise: Faktor 10⁹."""
        klein = self._rechne(hell, _pv("4000000", "mW"), performance_ratio=0.8)
        gross = self._rechne(hell, _pv("0.004", "MW"), performance_ratio=0.8)
        assert klein["pv_leistung_kw"] == gross["pv_leistung_kw"] == 4.0
        assert klein["state"] == gross["state"] == 55000

    def test_einheit_bei_jeder_berechnung_gelesen(self, hell):
        """Anzeigeeinheit in HA von W auf kW umgestellt: Zustand und Einheit ändern
        sich zusammen (ha-experte, 21.12.2026). Das Ergebnis muss gleich bleiben."""
        vorher = _pv("4000", "W")
        nachher = _pv("4", "kW")
        werte = self._rechne(hell, nachher, laden=vorher, performance_ratio=0.8)
        assert werte["state"] == 55000
        assert werte["pv_leistung_kw"] == 4.0
        assert werte["einstrahlung_w_m2"] == 500.0
        assert werte["availability"] is True

    # --- PV-Sensor fehlt oder liefert keine Zahl -----------------------------
    @pytest.mark.parametrize(
        "hass",
        [
            FakeHass(),                       # Entität fehlt
            _pv("unknown", "W"),
            _pv("unavailable", "W"),
            _pv("nan", "W"),
            _pv("inf", "W"),
            _pv("abc", "W"),
            _pv("", "W"),
        ],
        ids=["fehlt", "unknown", "unavailable", "nan", "inf", "text", "leer"],
    )
    def test_ohne_zahl_nicht_verfuegbar_und_kein_fehler(self, hell, hass):
        werte = self._rechne(hell, hass)
        assert werte["availability"] is False
        assert werte["state"] in (None, "None", "")
        for name in GERECHNET_42:
            assert werte[name] in (None, "None", ""), name

    def test_zustand_als_text(self, hell):
        """states() liefert immer Text; ``is number`` wäre dafür immer falsch."""
        assert self._rechne(hell, _pv("4000", "W"), performance_ratio=0.8)["state"] == 55000

    # --- Eingaben ≤ 0 oder keine Zahl (YAML prüft den Selektor nicht) --------
    @pytest.mark.parametrize("name", ["kwp", "performance_ratio", "lux_pro_w_m2"])
    # "inf" braucht is_number: inf > 0 wäre sonst „gültig“ (Befund test-manager).
    @pytest.mark.parametrize("wert", [0, -1, "abc", "10,5", None, "inf", "nan"])
    def test_zahleneingabe_ungueltig_nicht_verfuegbar(self, hell, name, wert):
        werte = self._rechne(hell, _pv("4000", "W"), **{name: wert})
        assert werte["availability"] is False
        assert werte["state"] in (None, "None", "")
        for attr in GERECHNET_42:
            assert werte[attr] in (None, "None", ""), attr

    def test_zahleneingabe_als_text_geht(self, hell):
        """In YAML kann eine Zahl als Text ankommen ("10")."""
        werte = self._rechne(hell, _pv("4000", "W"), kwp="10", performance_ratio="0.8",
                             lux_pro_w_m2="110")
        assert werte["state"] == 55000

    # --- Runden (ENTWURF 4.2) -------------------------------------------------
    def test_runden(self, hell):
        # 1234,5678 W, 7,3 kWp, PR 0,83 → G = 203,77… W/m², E = 22 415,… lx
        werte = self._rechne(hell, _pv("1234.5678", "W"), kwp=7.3, performance_ratio=0.83,
                             lux_pro_w_m2=110)
        g = 1.2345678 / (7.3 * 0.83) * 1000
        assert werte["state"] == round(g * 110)
        assert isinstance(werte["state"], int)
        assert werte["einstrahlung_w_m2"] == round(g, 1)
        assert werte["pv_leistung_kw"] == 1.235
        assert werte["einstrahlung_w_m2"] != pytest.approx(g, abs=1e-6), "nicht gerundet"

    def test_lx_aus_ungerundeter_einstrahlung(self, hell):
        """E aus G vor dem Runden: sonst bis zu 5,5 lx Fehler je 0,05 W/m²."""
        werte = self._rechne(hell, _pv("1234.5678", "W"), kwp=7.3, performance_ratio=0.83)
        g = 1.2345678 / (7.3 * 0.83) * 1000
        assert werte["state"] == round(g * 110)
        assert werte["state"] != round(round(g, 1) * 110)

    # --- Zustand, Attribute und Verfügbarkeit passen zusammen ---------------
    @pytest.mark.parametrize("einheit", ["mW", "W", "kW", "MW", "GW", "", None, ...])
    @pytest.mark.parametrize("p", ["-3", "0", "250", "4321.5", "nan", "unavailable"])
    def test_zustand_und_attribute_stimmen_ueberein(self, hell, einheit, p):
        """Einheitenprüfung und Formel stehen in availability, state und den
        Attributen; alle müssen dieselben Fälle erkennen und gleich rechnen."""
        werte = self._rechne(hell, _pv(p, einheit), kwp=6.5, performance_ratio=0.85,
                             lux_pro_w_m2=105)
        leer = (None, "None", "")
        if werte["availability"]:
            assert werte["state"] not in leer
            # pv_leistung_kw ist auf 1 W gerundet: ±0,5 W / (6,5 · 0,85) ≈ ±0,09 W/m².
            g = werte["pv_leistung_kw"] / (6.5 * 0.85) * 1000
            assert werte["einstrahlung_w_m2"] == pytest.approx(g, abs=0.15)
            assert werte["state"] == pytest.approx(werte["einstrahlung_w_m2"] * 105, abs=6)
        else:
            assert werte["state"] in leer
            for name in GERECHNET_42:
                assert werte[name] in leer, name

    def test_attribute_zeigen_die_eingaben(self, hell):
        werte = self._rechne(hell, _pv("4000", "W"), kwp=7.25, performance_ratio=0.82,
                             lux_pro_w_m2=105)
        assert set(werte) - {"state", "availability"} == ATTRIBUTE_42
        assert (werte["kwp"], werte["performance_ratio"], werte["lux_pro_w_m2"]) == (7.25, 0.82, 105)
        assert werte["pv_leistung_kw"] == 4.0

    @pytest.mark.parametrize("p", ["-0", "-0.0"])
    def test_minus_null_wird_null(self, hell, p):
        """Kein „-0.0“ in den Attributen (bei max gewinnt bei Gleichstand das erste)."""
        werte = self._rechne(hell, _pv(p, "W"))
        for name in GERECHNET_42:
            assert werte[name] == 0, name
            assert math.copysign(1, werte[name]) == 1, f"{name}: -0.0"

    def test_negativ_wird_null_auch_im_attribut(self, hell):
        """``pv_leistung_kw`` ist der verwendete Wert, also nach dem Begrenzen auf 0."""
        werte = self._rechne(hell, _pv("-15", "W"))
        assert werte["pv_leistung_kw"] == 0.0
        assert werte["einstrahlung_w_m2"] == 0.0
        assert werte["state"] == 0


# ==========================================================================
# 4.4 Dachfenster offen – Warnung
# ==========================================================================
WARNUNG = BLUEPRINT_ORDNER / "automation" / "dachfenster" / "dachfenster_offen_warnung.yaml"
KONTAKT = "binary_sensor.test_fenster"
WINKEL = "sensor.test_winkel"
P1, P2 = "person.anna", "person.ben"
WETTER = "weather.test"
HELFER = "input_datetime.test_regen"
GERAET = "geraet_1"
PFLICHT = {"fensterkontakt": KONTAKT, "personen": [P1, P2], "empfaenger": [GERAET],
           "wetter": WETTER, "regen_helfer": HELFER}
MIT_WINKEL = {"winkelsensor": WINKEL}


@pytest.fixture(scope="module")
def warnung():
    return load_blueprint(WARNUNG)


def _haus(offen_seit=timedelta(0), kontakt="on", winkel=None, anna="home", ben="home",
          winkel_seit=None) -> FakeHass:
    """``winkel_seit``: wie lange der Winkel schon so steht. Standard: seit dem Öffnen,
    wie im Haus. Ein frischer Wert, der keine Zahl ist, wäre ein kurzer Ausfall und
    würde überbrückt (``winkel_ueberbrueckung``)."""
    h = (FakeHass()
         .set(KONTAKT, kontakt).seit(KONTAKT, JETZT - offen_seit)
         .set(P1, anna, friendly_name="Anna").set(P2, ben, friendly_name="Ben")
         .set(WETTER, "cloudy")
         .geraet(GERAET, name="Pixel 8", name_by_user="Annas Telefon"))
    if winkel is not None:
        h.set(WINKEL, winkel).seit(WINKEL, JETZT - (offen_seit if winkel_seit is None else winkel_seit))
    return h


def _zustand(entity, state, **attrs):
    return FakeState(entity, state, attrs, JETZT)


def _vars(bp, hass, trigger, **eingaben):
    return blueprint_variablen(bp, {**PFLICHT, **eingaben}, hass, trigger=trigger)


def _lange(bp, hass, **eingaben):
    """Der Template-Trigger, wie HA ihn mit den trigger_variables auswertet."""
    vorlage = next(t for t in bp["triggers"] if t["id"] == "lange")["value_template"]
    return render(vorlage, hass, **trigger_variablen(bp, {**PFLICHT, **eingaben}))


def _zweig(bp, alias):
    return next(z for z in bp["actions"][0]["choose"] if z["alias"] == alias)


def _regen_ja(bp, hass, vorhersage, **eingaben):
    vorlage = _zweig(bp, "Regenprüfung")["sequence"][1]["if"][0]["value_template"]
    return render(vorlage, hass, vorhersage=vorhersage, **_vars(bp, hass, {"id": "regen"}, **eingaben))


def _vorhersage(*mm, entity=WETTER):
    """Antwort von weather.get_forecasts wie in L7: {<entität>: {forecast: [...]}}."""
    eintraege = []
    for i, wert in enumerate(mm):
        eintrag = {"datetime": f"2026-12-17T{12 + i:02d}:00:00+00:00", "condition": "cloudy"}
        if wert is not ...:
            eintrag["precipitation"] = wert
        eintraege.append(eintrag)
    return {entity: {"forecast": eintraege}}


def _dwd(*warnungen, state=None, **extra):
    """DWD-Sensor wie dwd_weather_warnings: warning_<n>_type/_level/_name."""
    attrs = {"warning_count": len(warnungen), **extra}
    for n, (typ, stufe, name) in enumerate(warnungen, start=1):
        attrs.update({f"warning_{n}_type": typ, f"warning_{n}_level": stufe, f"warning_{n}_name": name})
    if state is None:
        state = str(max([s for _, s, _ in warnungen], default=0))
    return _zustand("sensor.test_dwd", state, **attrs)


class TestDachfensterOffenWarnung:
    """Baustein 4.4. Vorlagen direkt aus der Blueprint-Datei."""

    # --- Stufe ------------------------------------------------------------
    @pytest.mark.parametrize(("winkel", "stufe"), [
        ("0.0", "unbestimmt"),     # „geschlossen“ bei offenem Kontakt
        ("1", "unbestimmt"),
        ("1.5", "unbestimmt"),     # Lücke 1–2
        ("2", "klein"),            # Grenzen gehören zum Bereich
        ("4.4", "klein"),
        ("12", "klein"),
        ("12.1", "unbestimmt"),    # Lücke 12–15
        ("15", "ganz"),
        ("23.5", "ganz"),
        ("79", "ganz"),            # Putzstellung
        ("90", "ganz"),
        ("90.1", "unbestimmt"),
        ("-4.4", "klein"),         # Betrag
        ("-23.5", "ganz"),
        ("unavailable", "unbestimmt"),
        ("unknown", "unbestimmt"),
        ("", "unbestimmt"),
        ("offen", "unbestimmt"),
        ("nan", "unbestimmt"),
    ])
    def test_stufe_mit_startwerten(self, warnung, winkel, stufe):
        v = _vars(warnung, _haus(winkel=winkel), {"id": "abend"}, **MIT_WINKEL)
        assert v["stufe"] == stufe

    def test_startwerte_der_bereiche_aus_dem_blueprint(self, warnung):
        """Die Fälle oben setzen diese Startwerte voraus."""
        assert [input_default(warnung, n) for n in ("geschlossen_bis", "kleine_oeffnung_von",
                "kleine_oeffnung_bis", "ganz_offen_von", "ganz_offen_bis")] == [1, 2, 12, 15, 90]

    def test_winkelsensor_fehlt_als_entitaet(self, warnung):
        v = _vars(warnung, _haus(), {"id": "abend"}, **MIT_WINKEL)
        assert v["stufe"] == "unbestimmt"

    @pytest.mark.parametrize("leer", ["", None])
    def test_ohne_winkelsensor(self, warnung, leer):
        v = _vars(warnung, _haus(winkel="20"), {"id": "abend"}, winkelsensor=leer)
        assert v["stufe"] == "ohne"
        assert input_default(warnung, "winkelsensor") == ""

    def test_ueberlappung_ganz_offen_gewinnt(self, warnung):
        v = _vars(warnung, _haus(winkel="17"), {"id": "abend"}, **MIT_WINKEL,
                  kleine_oeffnung_bis=20)
        assert v["stufe"] == "ganz"

    def test_von_groesser_bis_trifft_nie(self, warnung):
        for w in ("2", "5", "12"):
            v = _vars(warnung, _haus(winkel=w), {"id": "abend"}, **MIT_WINKEL,
                      kleine_oeffnung_von=12, kleine_oeffnung_bis=2)
            assert v["stufe"] == "unbestimmt", w

    # --- Lange Öffnung (Template-Trigger) ---------------------------------
    @pytest.mark.parametrize(("seit", "erwartet"), [
        (timedelta(minutes=44, seconds=59), False),
        (timedelta(minutes=45), True),
        (timedelta(hours=5), True),
    ])
    def test_lange_ohne_winkelsensor_grenze(self, warnung, seit, erwartet):
        assert input_default(warnung, "minuten_offen") == 45
        assert _lange(warnung, _haus(seit)) is erwartet

    @pytest.mark.parametrize("kontakt", ["off", "unavailable", "unknown"])
    def test_lange_nur_bei_offenem_kontakt(self, warnung, kontakt):
        assert _lange(warnung, _haus(timedelta(hours=3), kontakt=kontakt)) is False

    def test_lange_kontakt_als_entitaet_fehlt(self, warnung):
        h = _haus(timedelta(hours=3))
        del h.states[KONTAKT]
        assert _lange(warnung, h) is False

    @pytest.mark.parametrize(("winkel", "minuten", "erwartet"), [
        ("20", 45, True),       # ganz offen: 45
        ("5", 45, False),       # kleine Öffnung: 60 – Gegenprobe „ab der größeren Zeit“
        ("5", 59, False),
        ("5", 60, True),
        ("13", 45, True),       # Lücke → unbestimmt → minuten_offen
        ("unavailable", 45, True),
        ("0.5", 45, True),      # „geschlossen“ bei offenem Kontakt → unbestimmt
    ])
    def test_lange_je_stufe(self, warnung, winkel, minuten, erwartet):
        assert input_default(warnung, "minuten_kleine_oeffnung") == 60
        h = _haus(timedelta(minutes=minuten), winkel=winkel)
        assert _lange(warnung, h, **MIT_WINKEL) is erwartet

    def test_zeit_null_schaltet_ab(self, warnung):
        # Ohne Winkelsensor gilt minuten_offen, egal was minuten_kleine_oeffnung sagt.
        assert _lange(warnung, _haus(timedelta(hours=8)), minuten_offen=0,
                      minuten_kleine_oeffnung=60) is False
        # Je Stufe, auch nach der größeren Zeit:
        assert _lange(warnung, _haus(timedelta(hours=8), winkel="5"), **MIT_WINKEL,
                      minuten_kleine_oeffnung=0) is False
        assert _lange(warnung, _haus(timedelta(hours=8), winkel="20"), **MIT_WINKEL,
                      minuten_offen=0) is False
        assert _lange(warnung, _haus(timedelta(hours=8), winkel="20"), **MIT_WINKEL,
                      minuten_kleine_oeffnung=0) is True

    def test_kleine_oeffnung_kuerzer_meldet_frueher(self, warnung):
        h = lambda w: _haus(timedelta(minutes=30), winkel=w)  # noqa: E731
        assert _lange(warnung, h("5"), **MIT_WINKEL, minuten_kleine_oeffnung=30) is True
        assert _lange(warnung, h("20"), **MIT_WINKEL, minuten_kleine_oeffnung=30) is False

    @pytest.mark.parametrize("winkel", ["0", "1.5", "2", "7", "12", "13", "15", "50", "95",
                                        "-6", "unavailable", "x"])
    @pytest.mark.parametrize("minuten", [10, 29, 30, 44, 45, 59, 60, 61])
    def test_trigger_und_variable_rechnen_gleich(self, warnung, winkel, minuten):
        """Die Stufe steht im Trigger und in der Variable; beide müssen gleich rechnen
        (außerhalb der Überbrückung, siehe test_stufe_ueberbrueckt_nicht)."""
        eingaben = {**MIT_WINKEL, "minuten_kleine_oeffnung": 30, "kleine_oeffnung_bis": 16}
        h = _haus(timedelta(minutes=minuten), winkel=winkel)
        stufe = _vars(warnung, h, {"id": "lange"}, **eingaben)["stufe"]
        zeit = 30 if stufe == "klein" else 45
        assert _lange(warnung, h, **eingaben) is (minuten >= zeit)

    # --- Kurzer Ausfall des Winkelsensors (winkel_ueberbrueckung) ---------
    # Live-Test 20./21.12.2026: Der Winkel fiel bei ruhendem Fenster ~10 s auf
    # unavailable; die lange Öffnung meldete genau dann, mit minuten_offen und
    # ohne Klammer. Startwerte: minuten_offen 45, kleine Öffnung 60, Überbrückung 2.
    def test_ueberbrueckung_startwert(self, warnung):
        assert input_default(warnung, "winkel_ueberbrueckung") == 2
        assert (input_default(warnung, "minuten_offen"),
                input_default(warnung, "minuten_kleine_oeffnung")) == (45, 60)

    # Jeder Zustand, der keine Zahl ist (ENTWURF 4.4), nicht nur unavailable/unknown.
    @pytest.mark.parametrize("ausfall", ["unavailable", "unknown", "offen", "", "nan"])
    def test_kurzer_ausfall_wartet(self, warnung, ausfall):
        h = _haus(timedelta(minutes=50), winkel=ausfall, winkel_seit=timedelta(minutes=1))
        assert _lange(warnung, h, **MIT_WINKEL) is False
        # Gegenprobe: ohne Überbrückung meldete er sofort (unbestimmt → minuten_offen).
        assert _lange(warnung, h, **MIT_WINKEL, winkel_ueberbrueckung=0) is True

    @pytest.mark.parametrize(("seit", "erwartet"), [
        (timedelta(minutes=1, seconds=59), False),
        (timedelta(minutes=2), True),          # Grenze gehört nicht mehr zur Überbrückung
    ])
    def test_ueberbrueckung_grenze(self, warnung, seit, erwartet):
        h = _haus(timedelta(minutes=50), winkel="unavailable", winkel_seit=seit)
        assert _lange(warnung, h, **MIT_WINKEL) is erwartet

    def test_langer_ausfall_gilt_unbestimmt(self, warnung):
        h = _haus(timedelta(minutes=50), winkel="unavailable", winkel_seit=timedelta(minutes=3))
        assert _lange(warnung, h, **MIT_WINKEL) is True
        assert _vars(warnung, h, {"id": "lange"}, **MIT_WINKEL)["text"] == "Seit 50 Minuten offen."

    def test_null_schaltet_ueberbrueckung_ab(self, warnung):
        h = _haus(timedelta(minutes=50), winkel="unavailable", winkel_seit=timedelta(seconds=10))
        assert _lange(warnung, h, **MIT_WINKEL, winkel_ueberbrueckung=0) is True

    def test_rueckkehr_nach_ablauf_ganz_offen(self, warnung):
        """Fall vom 21.12.: „ganz offen“ kommt zurück, die Zeit ist schon abgelaufen → sofort, mit Klammer."""
        ausfall = _haus(timedelta(minutes=50), winkel="unavailable", winkel_seit=timedelta(seconds=10))
        assert _lange(warnung, ausfall, **MIT_WINKEL) is False
        zurueck = _haus(timedelta(minutes=50), winkel="30", winkel_seit=timedelta(0))
        assert _lange(warnung, zurueck, **MIT_WINKEL) is True
        v = _vars(warnung, zurueck, {"id": "lange"}, **MIT_WINKEL)
        assert v["text"] == "Seit 50 Minuten offen (ganz offen)."

    @pytest.mark.parametrize(("minuten", "erwartet"), [(50, False), (60, True)])
    def test_rueckkehr_kleine_oeffnung(self, warnung, minuten, erwartet):
        """Fall vom 20.12. bei 2°: Der Ausfall bei Minute 50 meldet nicht mehr; nach der
        Rückkehr gilt die Zeit der kleinen Öffnung, und die Klammer stimmt."""
        ausfall = _haus(timedelta(minutes=minuten), winkel="unavailable",
                        winkel_seit=timedelta(seconds=10))
        assert _lange(warnung, ausfall, **MIT_WINKEL) is False
        zurueck = _haus(timedelta(minutes=minuten), winkel="2", winkel_seit=timedelta(0))
        assert _lange(warnung, zurueck, **MIT_WINKEL) is erwartet
        if erwartet:
            v = _vars(warnung, zurueck, {"id": "lange"}, **MIT_WINKEL)
            assert v["text"] == "Seit 60 Minuten offen (kleine Öffnung)."

    @pytest.mark.parametrize("leer", ["", None])
    def test_ohne_winkelsensor_keine_ueberbrueckung(self, warnung, leer):
        """Ohne gewählten Winkelsensor wird nichts überbrückt, auch wenn es die Entität gibt."""
        h = _haus(timedelta(minutes=50), winkel="unavailable", winkel_seit=timedelta(seconds=10))
        assert _lange(warnung, h, winkelsensor=leer) is True

    def test_entitaet_fehlt_gilt_sofort_unbestimmt(self, warnung):
        h = _haus(timedelta(minutes=50))   # Winkelsensor gewählt, Entität gibt es nicht
        assert _lange(warnung, h, **MIT_WINKEL) is True

    def test_neustart_unknown_mit_frischem_last_changed(self, warnung):
        """Prüft die Formel „unknown mit frischem last_changed“; nach einem echten Neustart
        ist meist auch last_changed des Kontakts frisch, dann zählt die Zeit ohnehin neu."""
        frisch = _haus(timedelta(minutes=50), winkel="unknown", winkel_seit=timedelta(0))
        assert _lange(warnung, frisch, **MIT_WINKEL) is False
        spaeter = _haus(timedelta(minutes=52), winkel="unknown", winkel_seit=timedelta(minutes=2))
        assert _lange(warnung, spaeter, **MIT_WINKEL) is True

    @pytest.mark.parametrize(("offen", "seit", "erwartet"), [
        (timedelta(minutes=120), timedelta(seconds=30), True),   # jede Stufe hätte gemeldet
        (timedelta(minutes=61), timedelta(minutes=1), True),     # Ausfall genau bei Minute 60
        (timedelta(minutes=61), timedelta(seconds=90), False),   # Ausfall bei 59:30: Zeit steht still
        (timedelta(minutes=60, seconds=30), timedelta(minutes=1), False),  # nie während des Ausfalls
    ])
    def test_waehrend_ueberbrueckung_zaehlt_beginn_des_ausfalls(self, warnung, offen, seit, erwartet):
        """Wahr nur, wenn das Fenster bei Beginn des Ausfalls schon so lange offen war, dass
        jede Stufe gemeldet hätte; dann bleibt der Trigger wahr und meldet nicht doppelt."""
        h = _haus(offen, winkel="unavailable", winkel_seit=seit)
        assert _lange(warnung, h, **MIT_WINKEL) is erwartet

    def test_restfall_zweite_meldung_in_kauf_genommen(self, warnung):
        """Ohne gespeicherten Zustand nicht erkennbar, ob schon gemeldet wurde (ENTWURF 4.4)."""
        zwischen = _haus(timedelta(minutes=50), winkel="unavailable", winkel_seit=timedelta(seconds=30))
        assert _lange(warnung, zwischen, **MIT_WINKEL) is False
        spaet = _haus(timedelta(minutes=120), winkel="unavailable", winkel_seit=timedelta(seconds=30))
        assert _lange(warnung, spaet, **MIT_WINKEL, minuten_kleine_oeffnung=0) is False
        assert _lange(warnung, spaet, **MIT_WINKEL, minuten_offen=0) is False

    def test_ueberbrueckung_ohne_kontakt_entitaet(self, warnung):
        h = _haus(timedelta(minutes=120), winkel="unavailable", winkel_seit=timedelta(seconds=30))
        del h.states[KONTAKT]
        assert _lange(warnung, h, **MIT_WINKEL) is False

    def test_stufe_ueberbrueckt_nicht(self, warnung):
        """Die Variable bleibt während eines kurzen Ausfalls „unbestimmt“ (nur die Klammer
        in den Texten anderer Auslöser). Einziger gewollter Unterschied zum Trigger."""
        h = _haus(timedelta(minutes=50), winkel="unavailable", winkel_seit=timedelta(seconds=10))
        v = _vars(warnung, h, {"id": "abend"}, **MIT_WINKEL)
        assert v["stufe"] == "unbestimmt"
        assert v["text"] == "Es ist spät, und das Dachfenster ist noch offen."

    # --- Meldetexte ---------------------------------------------------------
    def test_minuten_abgerundet(self, warnung):
        v = _vars(warnung, _haus(timedelta(minutes=45, seconds=40)), {"id": "lange"})
        assert v["text"] == "Seit 45 Minuten offen."
        assert round(45 + 40 / 60) == 46, "Voraussetzung: Runden gäbe 46"

    def test_immer_in_minuten(self, warnung):
        v = _vars(warnung, _haus(timedelta(minutes=75), winkel="20"), {"id": "lange"}, **MIT_WINKEL)
        assert v["text"] == "Seit 75 Minuten offen (ganz offen)."
        assert v["titel"] == "🪟 Dachfenster ist offen"

    @pytest.mark.parametrize(("winkel", "klammer"), [
        (None, ""), ("5", " (kleine Öffnung)"), ("20", " (ganz offen)"), ("13", ""),
        ("unavailable", ""),
    ])
    def test_abend_mit_und_ohne_stufe(self, warnung, winkel, klammer):
        eingaben = MIT_WINKEL if winkel is not None else {}
        v = _vars(warnung, _haus(winkel=winkel), {"id": "abend"}, **eingaben)
        assert v["text"] == f"Es ist spät, und das Dachfenster ist noch offen{klammer}."
        assert v["melden"] is True

    def test_regen_text_und_titel(self, warnung):
        v = _vars(warnung, _haus(winkel="5"), {"id": "regen"}, **MIT_WINKEL, regen_stunden=2.0)
        assert v["titel"] == "☔ Dachfenster ist offen"
        assert v["text"] == "Regen in den nächsten 2 h angesagt, das Dachfenster ist offen (kleine Öffnung)."

    def test_regen_text_ohne_winkelsensor(self, warnung):
        v = _vars(warnung, _haus(), {"id": "regen"})
        assert v["text"] == "Regen in den nächsten 2 h angesagt, das Dachfenster ist offen."

    def test_kontakt_fehlt_kein_fehler(self, warnung):
        """Gelöschter Kontakt: kein Vorlagenfehler, sondern 0 Minuten und keine Regenmeldung."""
        h = _haus()
        del h.states[KONTAKT]
        v = _vars(warnung, h, {"id": "regen"})
        assert v["minuten_seit"] == 0
        assert v["regen_noch_nicht_gemeldet"] is False

    def test_tag_ist_kontakt_ohne_punkt(self, warnung):
        assert _vars(warnung, _haus(), {"id": "abend"})["tag"] == "binary_sensor_test_fenster"

    # --- Empfänger ----------------------------------------------------------
    def test_dienst_aus_dem_geraetenamen_nicht_name_by_user(self, warnung):
        assert _vars(warnung, _haus(), {"id": "abend"})["dienste"] == ["notify.mobile_app_pixel_8"]

    def test_mehrere_geraete_und_geloeschtes_wird_uebersprungen(self, warnung):
        h = _haus().geraet("geraet_2", name="Jörg’s Handy")
        v = _vars(warnung, h, {"id": "abend"}, empfaenger=[GERAET, "geloescht", "geraet_2"])
        assert v["dienste"] == ["notify.mobile_app_pixel_8", "notify.mobile_app_jorgs_handy"]

    def test_empfaenger_als_einzelner_text(self, warnung):
        assert _vars(warnung, _haus(), {"id": "abend"}, empfaenger=GERAET)["dienste"] == \
            ["notify.mobile_app_pixel_8"]

    # --- Weggehen ------------------------------------------------------------
    def _weg(self, warnung, hass, to_state):
        # from_state mit anderem Namen: Der Text muss den aus to_state nehmen.
        return _vars(warnung, hass, {"id": "weg", "to_state": to_state,
                                     "from_state": _zustand(P1, "home", friendly_name="Alt")})

    def test_eine_von_zwei_geht_keine_meldung(self, warnung):
        v = self._weg(warnung, _haus(anna="not_home"), _zustand(P1, "not_home", friendly_name="Anna"))
        assert v["melden"] is False

    def test_die_letzte_geht_meldung(self, warnung):
        v = self._weg(warnung, _haus(anna="not_home", ben="Arbeit"),
                      _zustand(P1, "not_home", friendly_name="Anna"))
        assert v["melden"] is True
        assert v["text"] == "Anna ist losgegangen, das Dachfenster ist noch offen."

    @pytest.mark.parametrize(("winkel", "klammer"), [("5", " (kleine Öffnung)"), ("20", " (ganz offen)")])
    def test_weggehen_mit_stufe(self, warnung, winkel, klammer):
        h = _haus(anna="not_home", ben="not_home", winkel=winkel)
        v = _vars(warnung, h, {"id": "weg", "to_state": _zustand(P1, "not_home", friendly_name="Anna"),
                               "from_state": None}, **MIT_WINKEL)
        assert v["text"] == f"Anna ist losgegangen, das Dachfenster ist noch offen{klammer}."

    def test_person_entfernt_keine_meldung(self, warnung):
        v = self._weg(warnung, _haus(anna="not_home", ben="not_home"), None)
        assert v["melden"] is False

    def test_eine_person_als_text(self, warnung):
        h = _haus(anna="not_home")
        v = blueprint_variablen(warnung, {**PFLICHT, "personen": P1}, h, trigger={
            "id": "weg", "to_state": _zustand(P1, "not_home", friendly_name="Anna"), "from_state": None})
        assert v["melden"] is True

    # --- DWD -----------------------------------------------------------------
    def _dwd_vars(self, warnung, alt, neu, **eingaben):
        return _vars(warnung, _haus(), {"id": "dwd", "from_state": alt, "to_state": neu}, **eingaben)

    def test_hoechste_stufe_der_gewaehlten_arten(self, warnung):
        neu = _dwd((33, 2, "STARKES GEWITTER"), (52, 3, "STURMBÖEN"), (63, 1, "DAUERREGEN"),
                   (71, 2, "SCHNEEFALL"), (22, 4, "STRENGER FROST"))
        v = self._dwd_vars(warnung, _dwd(), neu)
        assert v["dwd"] == {"alt": 0, "neu": 3, "name": "STURMBÖEN"}
        assert v["melden"] is True
        assert v["text"] == "DWD: STURMBÖEN, und das Dachfenster ist offen."

    @pytest.mark.parametrize(("winkel", "klammer"), [("5", " (kleine Öffnung)"), ("20", " (ganz offen)"),
                                                   ("13", "")])
    def test_dwd_text_mit_stufe(self, warnung, winkel, klammer):
        v = _vars(warnung, _haus(winkel=winkel),
                  {"id": "dwd", "from_state": _dwd(), "to_state": _dwd((33, 2, "GEWITTER"))}, **MIT_WINKEL)
        assert v["text"] == f"DWD: GEWITTER, und das Dachfenster ist offen{klammer}."

    def test_ziel_unavailable_mit_alten_attributen(self, warnung):
        """Auch wenn ein unavailable-Zustand noch warning_*-Attribute trüge: Stufe 0."""
        neu = _dwd((33, 3, "GEWITTER"), state="unavailable")
        v = self._dwd_vars(warnung, _dwd(), neu)
        assert v["dwd"]["neu"] == 0 and v["melden"] is False

    def test_nicht_gewaehlte_art_meldet_nicht(self, warnung):
        v = self._dwd_vars(warnung, _dwd(), _dwd((22, 4, "STRENGER FROST")))
        assert v["dwd"]["neu"] == 0 and v["melden"] is False
        v = self._dwd_vars(warnung, _dwd(), _dwd((22, 4, "STRENGER FROST")),
                           dwd_warnarten=["frost"])
        assert v["dwd"]["neu"] == 4 and v["melden"] is True

    def test_gleichstand_kleinstes_n(self, warnung):
        v = self._dwd_vars(warnung, _dwd(), _dwd((52, 2, "STURMBÖEN"), (33, 2, "GEWITTER")))
        assert v["dwd"]["name"] == "STURMBÖEN"

    @pytest.mark.parametrize(("alt", "neu", "erwartet"), [(1, 3, True), (2, 2, False), (3, 1, False)])
    def test_nur_anstieg_meldet(self, warnung, alt, neu, erwartet):
        v = self._dwd_vars(warnung, _dwd((33, alt, "A")), _dwd((33, neu, "B")))
        assert v["melden"] is erwartet

    def test_gewitter_dazu_bei_gleichem_zustand(self, warnung):
        """Zustand bleibt 2 (Frost), dazu Gewitter 2: Attributänderung, Anstieg 0 → 2."""
        alt = _dwd((22, 2, "FROST"))
        neu = _dwd((22, 2, "FROST"), (33, 2, "GEWITTER"))
        assert alt.state == neu.state
        assert self._dwd_vars(warnung, alt, neu)["melden"] is True

    @pytest.mark.parametrize("alt", [_zustand("sensor.test_dwd", "unknown"),
                                     _zustand("sensor.test_dwd", "unavailable"), None],
                             ids=["unknown", "unavailable", "None"])
    def test_aus_unbekannt_zaehlt_als_null(self, warnung, alt):
        assert self._dwd_vars(warnung, alt, _dwd((33, 2, "GEWITTER")))["melden"] is True

    @pytest.mark.parametrize("neu", [None, _zustand("sensor.test_dwd", "unavailable")],
                             ids=["None", "unavailable"])
    def test_ziel_fehlt_oder_unavailable(self, warnung, neu):
        v = self._dwd_vars(warnung, _dwd((33, 2, "GEWITTER")), neu)
        assert v["dwd"]["neu"] == 0 and v["melden"] is False

    def test_nur_last_update_geaendert(self, warnung):
        alt = _dwd((33, 2, "GEWITTER"), last_update="2026-12-17T11:00:00+00:00")
        neu = _dwd((33, 2, "GEWITTER"), last_update="2026-12-17T11:15:00+00:00")
        assert self._dwd_vars(warnung, alt, neu)["melden"] is False

    def test_keine_warnart_gewaehlt_meldet_nie(self, warnung):
        v = self._dwd_vars(warnung, _dwd(), _dwd((33, 4, "X")), dwd_warnarten=[])
        assert v["melden"] is False

    def test_werte_als_text(self, warnung):
        neu = _dwd(("33", "3", "GEWITTER"))
        assert self._dwd_vars(warnung, _dwd(), neu)["dwd"]["neu"] == 3

    # --- Regen -----------------------------------------------------------------
    def test_regen_startwerte(self, warnung):
        assert input_default(warnung, "regen_stunden") == 2
        assert input_default(warnung, "regen_schwelle") == 0.1

    @pytest.mark.parametrize(("mm", "erwartet"), [
        ((0.05, 0.05), False),       # Summe 0,1 – Maximum zählt
        ((0, 0.1), True),            # genau die Schwelle
        ((0.09, 0), False),
        ((0, 0, 5), False),          # nur die ersten regen_stunden Einträge
        ((0.2,), True),              # weniger Einträge als regen_stunden
        ((), False),                 # leere forecast
        ((..., 0.3), True),          # fehlendes precipitation zählt 0
        ((None, 0), False),          # precipitation: null
        ((None, 0.3), True),
        ((0, 0), False),             # ganzzahlige 0 (L7)
    ])
    def test_regen_maximum_der_ersten_stunden(self, warnung, mm, erwartet):
        assert _regen_ja(warnung, _haus(), _vorhersage(*mm)) is erwartet

    def test_mehr_stunden(self, warnung):
        assert _regen_ja(warnung, _haus(), _vorhersage(0, 0, 5), regen_stunden=3) is True
        assert _regen_ja(warnung, _haus(), _vorhersage(0, 0, 5), regen_stunden=3.0) is True

    def test_schwelle(self, warnung):
        assert _regen_ja(warnung, _haus(), _vorhersage(0.4), regen_schwelle=0.5) is False
        assert _regen_ja(warnung, _haus(), _vorhersage(0.5), regen_schwelle=0.5) is True

    def test_bedingung_ohne_wirkung(self, warnung):
        """Nur mm zählt; condition 'rainy' allein ist kein Regen."""
        v = _vorhersage(0)
        v[WETTER]["forecast"][0]["condition"] = "rainy"
        assert _regen_ja(warnung, _haus(), v) is False

    @pytest.mark.parametrize("antwort", [{}, {"weather.andere": {"forecast": [{"precipitation": 9}]}},
                                         {WETTER: {}}, {WETTER: {"forecast": None}}, None],
                             ids=["leer", "andere_entitaet", "ohne_forecast", "forecast_none", "none"])
    def test_antwort_ohne_eintrag(self, warnung, antwort):
        assert _regen_ja(warnung, _haus(), antwort) is False

    def _vor_der_vorhersage(self, warnung, hass):
        vorlage = _zweig(warnung, "Regenprüfung")["conditions"][2]["value_template"]
        return render(vorlage, hass, **_vars(warnung, hass, {"id": "regen"}))

    @pytest.mark.parametrize(("helfer_vor_oeffnung", "erwartet"), [
        (timedelta(seconds=1), True),     # Helfer älter als die Öffnung
        (timedelta(0), False),            # gleich: fest auf „<“
        (-timedelta(seconds=1), False),   # jünger: in dieser Öffnung schon gemeldet
    ])
    def test_regen_helfer_gegen_oeffnung(self, warnung, helfer_vor_oeffnung, erwartet):
        geoeffnet = JETZT - timedelta(minutes=20)
        h = _haus(timedelta(minutes=20)).set(
            HELFER, "x", has_date=True, has_time=True,
            timestamp=(geoeffnet - helfer_vor_oeffnung).timestamp())
        assert _vars(warnung, h, {"id": "regen"})["regen_noch_nicht_gemeldet"] is erwartet
        assert self._vor_der_vorhersage(warnung, h) is erwartet

    @pytest.mark.parametrize("helfer", ["unknown", "unavailable", "fehlt"])
    def test_regen_helfer_ohne_timestamp_meldet(self, warnung, helfer):
        h = _haus(timedelta(minutes=20))
        if helfer != "fehlt":
            h.set(HELFER, helfer)
        assert _vars(warnung, h, {"id": "regen"})["regen_noch_nicht_gemeldet"] is True

    def test_helfer_nur_uhrzeit_meldet_jedes_mal(self, warnung):
        """Eigenheit laut ENTWURF 4.4: timestamp = Sekunden seit Mitternacht, gilt immer als älter."""
        h = _haus(timedelta(minutes=20)).set(HELFER, "12:00:00", has_date=False, has_time=True,
                                             timestamp=43200)
        assert _vars(warnung, h, {"id": "regen"})["regen_noch_nicht_gemeldet"] is True

    @pytest.mark.parametrize("wetter", ["unavailable", "unknown", "fehlt"])
    def test_wetter_nicht_verfuegbar_kein_regen(self, warnung, wetter):
        h = _haus(timedelta(minutes=20))
        if wetter == "fehlt":
            del h.states[WETTER]
        else:
            h.set(WETTER, wetter)
        assert self._vor_der_vorhersage(warnung, h) is False

    # --- Andere Auslöser -----------------------------------------------------
    def test_lange_und_abend_melden_regen_und_zu_nicht_ueber_melden(self, warnung):
        h = _haus(timedelta(hours=1))
        assert _vars(warnung, h, {"id": "lange"})["melden"] is True
        assert _vars(warnung, h, {"id": "regen"})["melden"] is False
        v = _vars(warnung, h, {"id": "zu"})
        assert v["melden"] is False and v["text"] == ""
