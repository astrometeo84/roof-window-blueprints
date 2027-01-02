"""Logik der Vorlagen.

Zuerst die Prüfung des Nachbaus aus conftest.py: Verhält er sich nicht wie
Home Assistant, sind alle Vorlagentests wertlos. Beleg für das HA-Verhalten:
Skill ``sonnengeometrie``, Abschnitt 5. Danach je Blueprint eine Klasse.
"""

from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
import yaml

from conftest import (
    BLUEPRINT_ORDNER,
    JETZT,
    REPO,
    FakeHass,
    FakeState,
    all_inputs,
    blueprint_variablen,
    fuehre_aus,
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


    def test_ablauf_schreibt_helfer_und_reicht_variablen_weiter(self):
        bp = {"blueprint": {"input": {"x": {"selector": {}}}},
              "variables": {"x": ("INPUT", "x")},
              "actions": [
                  {"variables": {"a": 1, "b": "{{ a + 1 }}"}},
                  {"if": [{"condition": "template", "value_template": "{{ b == 2 }}"}],
                   "then": [{"variables": {"c": "{{ b * 10 }}"}},
                            {"action": "input_datetime.set_datetime",
                             "target": {"entity_id": ("INPUT", "x")},
                             "data": {"timestamp": "{{ c }}"}}]},
                  {"if": [{"condition": "template", "value_template": "{{ 'ja' }}"}],
                   "then": [{"variables": {"nie": 1}}]}]}
        h = FakeHass().set("input_datetime.t", "alt", has_date=True).seit("input_datetime.t", JETZT - timedelta(1))
        werte, gesendet = fuehre_aus(bp, h, {"x": "input_datetime.t"})
        assert werte["c"] == 20 and "nie" not in werte
        assert gesendet == [("input_datetime.set_datetime", "input_datetime.t", {"timestamp": 20})]
        z = h.zustand("input_datetime.t")
        assert z.attributes == {
            "has_date": True, "timestamp": 20.0, "hour": 0, "minute": 0, "second": 20} and z.last_changed == JETZT

    def test_datum_im_ort(self):
        """as_datetime liest ISO-Text mit Zeitzone, as_local rechnet in die Zeitzone von now() um."""
        h = FakeHass()
        h.jetzt = datetime(2026, 7, 10, 1, 0, tzinfo=timezone(timedelta(hours=5)))
        assert render("{{ ('2026-07-09T20:00:00+00:00' | as_datetime | as_local).date() == now().date() }}", h) is True
        assert render("{{ 'x' | as_datetime(none) is none and none | as_datetime(none) is none }}", h) is True
        assert render("{{ 'x' | as_datetime is none }}", h) is True
        fest = "{{ ('2026-07-09T20:00:00+00:00' | as_datetime | as_local).hour }}"
        assert render(fest, h) == 1 and render(fest, FakeHass()) == 20
        with pytest.raises(ValueError):
            render("{{ none | as_datetime }}", h)

    def test_zwischenspeicher_haelt_keine_zustaende_fest(self):
        """render() übersetzt jede Vorlage nur einmal; Werte müssen trotzdem frisch sein."""
        vorlage = "{{ 'sensor.t' | has_value }} {{ 'sensor.t' is has_value }} {{ states('sensor.t') }} {{ now().hour }}"
        a, b = FakeHass().set("sensor.t", "1"), FakeHass()
        b.jetzt = JETZT + timedelta(hours=1)
        assert render(vorlage, a) == "True True 1 12" and render(vorlage, b) == "False False unknown 13"
        a.set("sensor.t", "unknown")
        assert render(vorlage, a) == "False False unknown 12"

    @staticmethod
    def _ein_dienst(h, dienst, entity, daten):
        return fuehre_aus({"blueprint": {"input": {}}, "actions": [
            {"action": dienst, "target": {"entity_id": entity}, "data": daten}]}, h, {})

    def test_ablauf_nummer_prueft_nur_die_grenzen(self):
        h = FakeHass().set("input_number.t", "0.0", min=0.0, max=101.0, step=1.0)
        self._ein_dienst(h, "input_number.set_value", "input_number.t", {"value": 45.2})
        assert h.states["input_number.t"][0] == "45.2"
        for falsch in (-1, 102):
            with pytest.raises(ValueError):
                self._ein_dienst(h, "input_number.set_value", "input_number.t", {"value": falsch})

    @pytest.mark.parametrize(("ziel", "zustand"), [(20, "closing"), (80, "opening")])
    def test_ablauf_rollladen_meldet_die_position_erst_spaeter(self, ziel, zustand):
        h = FakeHass().set("cover.t", "open", current_position=50)
        self._ein_dienst(h, "cover.set_cover_position", "cover.t", {"position": ziel})
        assert h.states["cover.t"] == (zustand, {"current_position": 50})
        with pytest.raises(AssertionError):   # HA nimmt nur ganze Zahlen
            self._ein_dienst(h, "cover.set_cover_position", "cover.t", {"position": 20.5})

    @pytest.mark.parametrize(("dienst", "alt", "neu"), [
        ("input_boolean.turn_on", "off", "on"), ("input_boolean.turn_off", "on", "off"),
        ("input_boolean.turn_on", "on", "on")])
    def test_ablauf_schalter_last_changed_nur_bei_wechsel(self, dienst, alt, neu):
        frueher = JETZT - timedelta(hours=1)
        h = FakeHass().set("input_boolean.t", alt).seit("input_boolean.t", frueher)
        bp = {"blueprint": {"input": {}},
              "actions": [{"action": dienst, "target": {"entity_id": "input_boolean.t"}}]}
        fuehre_aus(bp, h, {})
        z = h.zustand("input_boolean.t")
        assert z.state == neu and z.last_changed == (frueher if alt == neu else JETZT)

    @pytest.mark.parametrize("schritt", [
        {"delay": "00:01"}, {"wait_template": "{{ true }}"},
        {"action": "cover.open_cover", "target": {"entity_id": "cover.t"}},
        {"if": [{"condition": "state", "entity_id": "x", "state": "on"}], "then": []}])
    def test_ablauf_unbekannter_schritt_ist_ein_fehler(self, schritt):
        with pytest.raises(NotImplementedError):
            fuehre_aus({"blueprint": {"input": {}}, "actions": [schritt]}, FakeHass().set("cover.t", "open"), {})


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


def _vorhersage(*mm, entity=WETTER, ab=0):
    """Antwort von weather.get_forecasts wie in L7: {<entität>: {forecast: [...]}}.

    ``ab``: erste Stunde nach 12:00 (``JETZT``); 1 = die laufende Stunde fehlt."""
    eintraege = []
    for i, wert in enumerate(mm):
        eintrag = {"datetime": f"2026-12-17T{12 + ab + i:02d}:00:00+00:00", "condition": "cloudy"}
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
        ((0, 0, 5), False),          # Beginn genau am Ende des Zeitraums
        ((0.2,), True),              # weniger Einträge als regen_stunden
        ((), False),                 # leere forecast
        ((..., 0.3), True),          # fehlendes precipitation zählt 0
        ((None, 0), False),          # precipitation: null
        ((None, 0.3), True),
        ((0, 0), False),             # ganzzahlige 0 (L7)
    ])
    def test_regen_maximum_im_zeitraum(self, warnung, mm, erwartet):
        assert _regen_ja(warnung, _haus(), _vorhersage(*mm)) is erwartet

    def test_mehr_stunden(self, warnung):
        assert _regen_ja(warnung, _haus(), _vorhersage(0, 0, 5), regen_stunden=3) is True
        assert _regen_ja(warnung, _haus(), _vorhersage(0, 0, 5), regen_stunden=3.0) is True

    def test_schwelle(self, warnung):
        assert _regen_ja(warnung, _haus(), _vorhersage(0.4), regen_schwelle=0.5) is False
        assert _regen_ja(warnung, _haus(), _vorhersage(0.5), regen_schwelle=0.5) is True

    def test_bedingung_ohne_wirkung(self, warnung):
        """Ist die laufende Stunde enthalten, zählen nur mm: weder condition noch der Zustand."""
        v = _vorhersage(0)
        v[WETTER]["forecast"][0]["condition"] = "rainy"
        assert _regen_ja(warnung, _haus().set(WETTER, "rainy"), v) is False

    def _um(self, minuten, wetter="cloudy", sekunden=0):
        """12:00 Uhr plus ``minuten``; die Vorhersage aus ``_vorhersage`` bleibt stehen."""
        h = _haus().set(WETTER, wetter)
        h.jetzt = JETZT + timedelta(minutes=minuten, seconds=sekunden)
        return h

    @pytest.mark.parametrize(("minuten", "sekunden", "stunde", "erwartet"), [
        (5, 0, 0, True), (5, 0, 1, True), (5, 0, 2, True),   # 12:05 mit 2 h: 12, 13 und 14 Uhr
        (5, 0, 3, False),
        (59, 59, 0, True),        # die laufende Stunde bis zuletzt
        (60, 0, 0, False),        # genau vorbei
        (60, 0, 2, True), (60, 0, 3, False),   # 13:00: Beginn genau am Ende zählt nicht
        (60, 1, 3, True),
        (150, 0, 0, False), (150, 0, 1, False),   # 14:30, alte Einträge
    ])
    def test_regen_zeitraum_nach_datetime(self, warnung, minuten, sekunden, stunde, erwartet):
        mm = [0] * 6
        mm[stunde] = 5
        assert _regen_ja(warnung, self._um(minuten, sekunden=sekunden), _vorhersage(*mm)) is erwartet

    def test_reihenfolge_der_eintraege_ist_egal(self, warnung):
        v = _vorhersage(0, 5, 0, 0)
        v[WETTER]["forecast"].reverse()
        assert _regen_ja(warnung, self._um(5), v) is True

    def test_datetime_mit_anderer_zeitzone(self, warnung):
        """14:00+02:00 ist 12:00 UTC, also die laufende Stunde; 12:00+02:00 ist vorbei."""
        def v(text):
            return {WETTER: {"forecast": [{"datetime": text, "precipitation": 5}]}}
        assert _regen_ja(warnung, self._um(5), v("2026-12-17T14:00:00+02:00")) is True
        assert _regen_ja(warnung, self._um(5), v("2026-12-17T12:00:00+02:00")) is False

    @pytest.mark.parametrize("datum", [..., None, "", "morgen"])
    def test_eintrag_ohne_lesbares_datetime_zaehlt_nicht(self, warnung, datum):
        v = _vorhersage(5, 0)
        if datum is ...:
            del v[WETTER]["forecast"][0]["datetime"]
        else:
            v[WETTER]["forecast"][0]["datetime"] = datum
        assert _regen_ja(warnung, self._um(5), v) is False
        # Dann fehlt auch die laufende Stunde.
        assert _regen_ja(warnung, self._um(5, "rainy"), v) is True

    # Die laufende Stunde fehlt: Met.no-Integration, Abruf in derselben Stunde.
    @pytest.mark.parametrize(("zustand", "erwartet"), [
        ("rainy", True), ("pouring", True), ("lightning-rainy", True), ("snowy-rainy", True),
        ("snowy", True), ("hail", True),
        ("lightning", False), ("exceptional", False), ("cloudy", False), ("unavailable", False)])
    def test_laufende_stunde_fehlt_der_zustand_zaehlt(self, warnung, zustand, erwartet):
        assert _regen_ja(warnung, self._um(5, zustand), _vorhersage(0, 0, ab=1)) is erwartet

    def test_laufende_stunde_fehlt_schwelle_gilt_nur_fuer_mm(self, warnung):
        """Der Zustand nennt keine Menge, er meldet bei jeder Schwelle."""
        v = _vorhersage(0.4, 0, ab=1)
        assert _regen_ja(warnung, self._um(5, "rainy"), v, regen_schwelle=50) is True
        assert _regen_ja(warnung, self._um(5), v, regen_schwelle=0.5) is False
        assert _regen_ja(warnung, self._um(5), v, regen_schwelle=0.4) is True

    def test_zustand_nur_bei_fehlender_laufender_stunde(self, warnung):
        """Um 12:59 läuft die Stunde noch, um 13:00 ist die nächste enthalten."""
        v = _vorhersage(0, 0, 0, 0)
        for minuten in (0, 5, 59, 60, 65):
            assert _regen_ja(warnung, self._um(minuten, "rainy"), v) is False
        v = _vorhersage(0, 0, 0, ab=1)
        for minuten in (0, 59):
            assert _regen_ja(warnung, self._um(minuten, "rainy"), v) is True
        assert _regen_ja(warnung, self._um(60, "rainy"), v) is False

    def test_kein_eintrag_im_zeitraum(self, warnung):
        """Nicht leer genügt: Auch mit nur alten oder nur späten Einträgen zählt der Zustand."""
        assert _regen_ja(warnung, self._um(300, "rainy"), _vorhersage(0, 0)) is True
        assert _regen_ja(warnung, self._um(5, "rainy"), _vorhersage(0, 0, ab=5)) is True
        assert _regen_ja(warnung, self._um(300), _vorhersage(5, 5)) is False

    def test_laufende_stunde_ohne_menge_gilt_als_enthalten(self, warnung):
        assert _regen_ja(warnung, self._um(5, "rainy"), _vorhersage(..., 0)) is False

    @pytest.mark.parametrize("antwort", [{}, {"weather.andere": {"forecast": [{"precipitation": 9}]}},
                                         {WETTER: {}}, {WETTER: {"forecast": None}}, None],
                             ids=["leer", "andere_entitaet", "ohne_forecast", "forecast_none", "none"])
    def test_antwort_ohne_eintrag(self, warnung, antwort):
        """Auch bei „rainy“: Ohne Vorhersage gibt es keine Regenmeldung."""
        assert _regen_ja(warnung, _haus(), antwort) is False
        assert _regen_ja(warnung, _haus().set(WETTER, "rainy"), antwort) is False
        assert _regen_ja(warnung, _haus().set(WETTER, "rainy"), _vorhersage()) is False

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


# ==========================================================================
# 4.3 Beschattung (Rechnung und Ziel; Fahren am Tag)
# ==========================================================================
BESCHATTUNG = BLUEPRINT_ORDNER / "automation" / "dachfenster" / "beschattung.yaml"
B = {
    "sonneneinfall": "sensor.t_einfall", "helligkeit": "sensor.t_lx",
    "temperatur_innen": "sensor.t_innen", "temperatur_aussen": "sensor.t_aussen",
    "fleck_regel": "input_boolean.t_fleck", "modus_warm_helfer": "input_boolean.t_warm",
    "sonne_helfer": "input_boolean.t_sonne", "schwelle_helfer": "input_datetime.t_schwelle",
    "rollladen": "cover.t_rollladen", "fensterkontakt": "binary_sensor.t_fenster",
    "pause": "input_boolean.t_pause", "automatik": "input_boolean.t_automatik",
    "oeffnungszeit": "input_datetime.t_oeffnung", "befehl_position_helfer": "input_number.t_befehl",
    "befehl_zeit_helfer": "input_datetime.t_befehl", "ausgangsposition_helfer": "input_number.t_ausgang",
    "handpause_helfer": "input_datetime.t_hand", "nachtmodus": "input_boolean.t_nacht",
    "morgen_erfolgt_helfer": "input_datetime.t_erfolgt", "morgen_verpasst_helfer": "input_datetime.t_verpasst",
    "nacht_erledigt_helfer": "input_datetime.t_erledigt",
}
RAUM, TISCH = "binary_sensor.t_raum", "binary_sensor.t_tisch"
# Beispielmaße aus docs/ENTWURF.md 4.3 (äußere Vorgabe).
FENSTER = {"z_k": 1.0, "s_f": 0.3, "l_f": 1.18, "y_f": 1.0, "b_f": 0.94}
TISCHMASSE = {"x_s": 2.0, "t_s": 0.8, "y_s": 0.6, "b_s": 1.6, "z_s": 0.75}
A_F, BETA = 200, 40   # nicht 180: ein vergessenes A_f fiele sonst bei Δ = 0 nicht auf
LANGE = timedelta(hours=5)
HELL, DUNKEL = "60000", "5000"


@pytest.fixture(scope="module")
def schatten():
    return load_blueprint(BESCHATTUNG)


def _einfall(h, delta) -> dict:
    """Attribute des Sensors aus 4.1, gerendert aus dessen Blueprint."""
    sensor = load_blueprint(SONNENEINFALL)
    kontext = blueprint_variablen(sensor, {"azimut": A_F, "neigung": BETA})
    return {n: render(v, _sonne(h, (A_F + delta) % 360), **kontext)
            for n, v in sensor["sensor"]["attributes"].items()}


def _zimmer(h=39.0, delta=0.0, lx=HELL, innen="20.0", aussen="10.0", raum="off", tisch="off",
            fleck="on", warm="off", warm_seit=LANGE, sonne="on", schwelle=0.0) -> FakeHass:
    """Standard: Sonne an und hell, kalt, Raum und Tisch leer. Automatik aus: hier geht es ums Ziel."""
    hass = _sonne(h, (A_F + delta) % 360)
    hass.set(B["sonneneinfall"], "0", **_einfall(h, delta))
    hass.set(B["helligkeit"], lx).set(B["temperatur_innen"], innen).set(B["temperatur_aussen"], aussen)
    hass.set(RAUM, raum).set(TISCH, tisch).set(B["fleck_regel"], fleck)
    hass.set(B["modus_warm_helfer"], warm).seit(B["modus_warm_helfer"], JETZT - warm_seit)
    hass.set(B["sonne_helfer"], sonne).seit(B["sonne_helfer"], JETZT - LANGE)
    hass.set(B["schwelle_helfer"], "x", has_date=True, has_time=True, timestamp=schwelle)
    hass.seit(B["schwelle_helfer"], datetime.fromtimestamp(schwelle, timezone.utc))
    _ausfuehrung(hass, automatik="off", bezug=-1)
    return hass


def _zeitpunkt(ts: float, tz=timezone.utc) -> dict:
    """Attribute eines input_datetime mit Datum und Uhrzeit."""
    t = datetime.fromtimestamp(ts, tz)
    return {"has_date": True, "has_time": True, "timestamp": ts, "hour": t.hour, "minute": t.minute,
            "second": t.second}


def _ausfuehrung(hass, pos=100, zustand=None, bezug=None, vor=LANGE, ausgang=None, automatik="on",
                 pause="off", fenster="off", oeffnung=(7, 0), untergang=timedelta(hours=4), seit=LANGE,
                 hand=None, pause_seit=timedelta(minutes=1), nacht="off", nacht_seit=LANGE, erfolgt=0,
                 verpasst=None, erledigt=None):
    """Rollladen, Fenster, Schalter und Helfer des letzten Befehls (``vor`` = Alter des Befehls).

    Ohne ``bezug`` steht der Rollladen dort, wohin ihn die Automatik zuletzt gefahren hat.
    ``hand`` = Alter der Handpause, None = keine. ``erfolgt``, ``verpasst`` (Morgen-Öffnen) und ``erledigt``
    (Nachtmodus) = vor wie vielen Minuten, None = nie. Standard: Morgen-Öffnen gerade erfolgt.
    """
    jetzt = hass.jetzt
    for name, minuten in (("morgen_erfolgt_helfer", erfolgt), ("morgen_verpasst_helfer", verpasst),
                          ("nacht_erledigt_helfer", erledigt)):
        hass.set(B[name], "x", **_zeitpunkt(
            0 if minuten is None else (jetzt - timedelta(minutes=minuten)).timestamp(), jetzt.tzinfo))
    hass.set(B["nachtmodus"], nacht).seit(B["nachtmodus"], jetzt - nacht_seit)
    if bezug is None:
        bezug = 100 if pos is None else pos
    hass.set(B["handpause_helfer"], "x", **_zeitpunkt(
        0 if hand is None else (jetzt - hand).timestamp(), jetzt.tzinfo))
    zustand = zustand or ("closed" if pos == 0 else "open")
    hass.set(B["rollladen"], zustand, current_position=pos).seit(B["rollladen"], jetzt - seit)
    hass.set(B["fensterkontakt"], fenster).set(B["pause"], pause).set(B["automatik"], automatik)
    hass.seit(B["pause"], jetzt - pause_seit).seit(B["automatik"], jetzt - pause_seit)
    h, m = oeffnung
    hass.set(B["oeffnungszeit"], f"{h:02}:{m:02}:00", has_date=False, has_time=True, hour=h, minute=m,
             second=0, timestamp=h * 3600 + m * 60)
    hass.set(B["befehl_position_helfer"], str(float(bezug)), min=-1.0, max=100.0, step=1.0)
    ts = vor if isinstance(vor, (int, float)) else (jetzt - vor).timestamp()
    hass.set(B["befehl_zeit_helfer"], "x", **_zeitpunkt(ts, jetzt.tzinfo))
    hass.set(B["ausgangsposition_helfer"], str(float(max(bezug, 0) if ausgang is None else ausgang)),
             min=0.0, max=101.0, step=0.1)
    zustand, attrs = hass.states["sun.sun"]
    hass.set("sun.sun", zustand, **{
        **attrs, "next_setting": (jetzt + untergang).astimezone(timezone.utc).isoformat()})
    return hass


def _lauf(bp, hass, anlass="minute", **eingaben):
    alle = {**B, **FENSTER, **TISCHMASSE, "raum_belegt": [RAUM], "schreibtisch_belegt": [TISCH], **eingaben}
    return fuehre_aus(bp, hass, alle, trigger={"id": anlass})


def _werte(bp, hass, **eingaben):
    return _lauf(bp, hass, **eingaben)[0]


def _schritt_vorlage(bp, name):
    treffer = [s["variables"][name] for s in bp["actions"] if name in s.get("variables", {})]
    assert len(treffer) == 1, name
    return treffer[0]


def _etwa(x):
    """„Ergebnis auf 0,1 genau“ (ENTWURF 4.3), plus Rundung von cos θ auf vier Stellen."""
    return pytest.approx(x, abs=0.06)


# Beispiel aus ENTWURF 4.3: (Motorposition %, freies Glas cm).
PUNKTE = [(10, 0), (50, 40), (100, 120)]


def _punkte(paare):
    return [{"position": p, "glas": g} for p, g in paare]


def _motor(bp, glas, **eingaben):
    """Motorposition zum Glasanteil: der ganze Lauf, das Boden-Ziel steht über p_min genau auf ``glas``."""
    raum = {"x_max": 0.1, "mindestposition": glas} if glas < 100 else {}
    w = _werte(bp, _zimmer(39, 0, raum="on" if glas < 100 else "off"), **raum, **eingaben)
    assert w["ziel"] == glas
    return w["p_motor_genau"]


class TestBeschattungRechnung:
    """Baustein 4.3, Schritte 1–5. Vorlagen direkt aus der Blueprint-Datei."""

    # --- Fleck-Regel: Prüfwerte aus ENTWURF 4.3 ---------------------------
    @pytest.mark.parametrize(("h", "delta", "extra", "erwartet"), [
        (39, 0, {}, 66.5),
        (39, 30, {}, 75.6),
        (20, 0, {}, 18.5),
        (60, 0, {}, 100),
        (20, 40, {}, 33.5),                       # trifft seitlich noch
        (20, -40, {}, 100),                       # seitlich vorbei
        (12, 0, {}, 0),                           # Glas-Unterkante trifft
        (9, 0, {}, 100),                          # Fleck ganz hinter dem Tisch
        (39, 0, {"laibungstiefe": 0.3}, 61.5),
        (39, 30, {"laibungstiefe": 0.3}, 72.5),
        (20, 40, {"laibungstiefe": 0.3}, 100),
        (60, 120, {"x_s": 0.4}, 43.5),            # cos Δ < 0
        (39, 0, {"z_k": 0.4, "x_s": 0.2}, 20.7),  # Glasstreifen mit z ≤ z_Ziel
        (39, 0, {"t_s": 0}, 100),
        (39, 0, {"b_s": 0}, 100),
        (39, 0, {"rollladen_abstand": 10}, 64.8),
        (20, 0, {"rollladen_abstand": 10}, 13.6),
        (39, 30, {"rollladen_abstand": 10}, 74.6),
        (55, 0, {"rollladen_abstand": 10, "x_s": 1.8}, 88.6),   # v positiv
        (12, 0, {"rollladen_abstand": 10}, 0),    # Kante unter dem Glas
        (20, -40, {"rollladen_abstand": 10}, 100),              # ohne Treffer bleibt 100
    ])
    def test_tisch(self, schatten, h, delta, extra, erwartet):
        w = _werte(schatten, _zimmer(h, delta, tisch="on"), **extra)
        assert w["p_fleck"] == _etwa(erwartet)
        assert w["ziel"] == _etwa(erwartet)

    @pytest.mark.parametrize(("h", "delta", "extra", "erwartet"), [
        (39, 0, {"x_max": 3.0}, 70.5),
        (39, 0, {"x_max": 3.6}, 100),
        (20, 0, {"x_max": 3.0}, 20),              # p_min greift
        (39, 0, {"x_max": 3.0, "laibungstiefe": 0.3}, 65.5),
        (39, 0, {"x_max": 3.0, "rollladen_abstand": 10}, 68.8),
        (20, 0, {"x_max": 3.0, "rollladen_abstand": 10}, 20),   # p_min greift auch mit a
        (60, 120, {"x_max": 0.4}, 75.1),          # cos Δ < 0
        (60, 120, {"x_max": 0.4, "rollladen_abstand": 10}, 87.7),   # v = 1,488: + 12,6
        (39, 0, {"x_max": 0}, 100),
        (39, 0, {}, 100),                         # Startwert x_max = 0: aus
    ])
    def test_boden(self, schatten, h, delta, extra, erwartet):
        assert _werte(schatten, _zimmer(h, delta, raum="on"), **extra)["p_fleck"] == _etwa(erwartet)

    @pytest.mark.parametrize(("h", "boden", "tisch", "erwartet"), [
        (39, 70.5, 66.5, 66.5), (30, 31.8, 45.2, 31.8)])
    def test_boden_und_tisch_kleinster_wert(self, schatten, h, boden, tisch, erwartet):
        w = _werte(schatten, _zimmer(h, 0, raum="on", tisch="on"), x_max=3.0)
        assert w["fleck"]["boden"] == _etwa(boden) and w["fleck"]["tisch"] == _etwa(tisch)
        assert w["p_fleck"] == _etwa(erwartet)

    def test_tisch_darf_unter_die_mindestposition(self, schatten):
        w = _werte(schatten, _zimmer(20, 0, raum="on", tisch="on"), x_max=3.0)
        assert w["fleck"]["boden"] == 20 and w["ziel"] == _etwa(18.5)

    @pytest.mark.parametrize(("raum", "tisch"), [("on", "off"), ("off", "on")])
    def test_jedes_ziel_haengt_an_seinem_sensor(self, schatten, raum, tisch):
        w = _werte(schatten, _zimmer(39, 0, raum=raum, tisch=tisch), x_max=3.0)
        assert w["p_fleck"] == _etwa(70.5 if raum == "on" else 66.5)

    @pytest.mark.parametrize("fleck", ["off", "unavailable", "unknown"])
    def test_schalter_fleck_regel_aus_oder_ohne_wert(self, schatten, fleck):
        w = _werte(schatten, _zimmer(39, 0, raum="on", tisch="on", fleck=fleck), x_max=3.0)
        assert w["p_fleck"] == 100

    def test_gegen_unabhaengige_rechnung(self, schatten):
        """Raster gegen Streifen für Streifen (eigene Rechnung, keine Formel aus dem Blueprint)."""
        n, getroffen = 1000, 0
        for h in (8, 25, 41, 58, 75):
            for delta in (-130, -65, -20, 10, 50, 110):
                hr, d, b = (math.radians(x) for x in (h, delta, BETA))
                if math.sin(hr) * math.cos(b) + math.cos(hr) * math.sin(b) * math.cos(d) <= 0:
                    continue
                soll = {"tisch": 100.0, "boden": 100.0}
                for i in range(n, -1, -1):
                    s = 0.3 + 1.18 * i / n
                    x = s * math.cos(b) - 0.2 * math.sin(b)
                    z = 1.0 + s * math.sin(b) + 0.2 * math.cos(b)
                    weit = (z - 0.75) / math.tan(hr)
                    xt, yt = x + weit * math.cos(d), 1.0 - weit * math.sin(d)
                    if 0.9 <= xt <= 1.7 and yt <= 2.2 and yt + 0.94 >= 0.6:
                        soll["tisch"] = 100 * i / n
                    if x + z / math.tan(hr) * math.cos(d) >= 1.5:
                        soll["boden"] = max(20, 100 * i / n)
                w = _werte(schatten, _zimmer(h, delta, raum="on", tisch="on"),
                           x_s=0.9, x_max=1.5, laibungstiefe=0.2)
                assert w["fleck"] == {k: pytest.approx(v, abs=0.11) for k, v in soll.items()}, (h, delta)
                getroffen += sum(0 < v < 100 for v in soll.values())
        assert getroffen >= 10, "Raster prüft zu wenig echte Zwischenwerte"

    def test_rollladen_abstand_gegen_unabhaengige_rechnung(self, schatten):
        """Jeden treffenden Strahl zurück bis zur Rollladen-Ebene verfolgen: Dort muss die Kante stehen."""
        n, a, unten, dazwischen, hoeher = 2000, 0.12, 0, 0, 0
        schraege = (math.cos(math.radians(BETA)), math.sin(math.radians(BETA)))     # (x, z) je m
        aussen = (-schraege[1], schraege[0])
        for h in (12, 20, 33, 47, 62, 80):
            for delta in (-130, -50, -15, 0, 25, 110):
                hr, d = math.radians(h), math.radians(delta)
                sonne = (-math.cos(hr) * math.cos(d), math.sin(hr))                 # zur Sonne hin
                if sonne[0] * aussen[0] + sonne[1] * aussen[1] <= 0.01:
                    continue
                kante = None
                for i in range(n + 1):
                    s = 0.3 + 1.18 * i / n
                    x, z = s * schraege[0], 1.0 + s * schraege[1]
                    weg = z / math.sin(hr)
                    if x - weg * sonne[0] < 1.2:
                        continue
                    weg = a / (sonne[0] * aussen[0] + sonne[1] * aussen[1])
                    kx, kz = x + weg * sonne[0], z + weg * sonne[1]
                    kante = kx * schraege[0] + (kz - 1.0) * schraege[1]
                    break
                soll = 100.0 if kante is None else min(100.0, max(0.0, 100 * (kante - 0.3) / 1.18))
                w = _werte(schatten, _zimmer(h, delta, raum="on"), x_max=1.2, mindestposition=0,
                           rollladen_abstand=100 * a)
                assert w["fleck"]["boden"] == pytest.approx(soll, abs=0.1), (h, delta)
                assert 0 <= w["fleck"]["boden"] <= 100
                if kante is not None:
                    unten += kante < 0.3
                    dazwischen += 0.3 < kante < 1.48
                    hoeher += kante > s
        assert unten and dazwischen >= 5 and hoeher, (unten, dazwischen, hoeher)

    def test_kante_ueber_dem_glas_ist_offen(self, schatten):
        """Hohe Sonne, Treffer knapp unter dem oberen Glasrand: nie über 100 (Rest in Kauf genommen)."""
        ohne = _werte(schatten, _zimmer(60, 0, tisch="on"), **_tisch_bei(99, 60))
        mit = _werte(schatten, _zimmer(60, 0, tisch="on"), **_tisch_bei(99, 60), rollladen_abstand=10)
        assert ohne["fleck"]["tisch"] == _etwa(99) and mit["fleck"]["tisch"] == 100

    def test_kante_ueber_dem_glas_ist_offen_boden(self, schatten):
        """fleck.boden selbst, denn p_fleck begrenzt schon das Minimum mit dem Tisch-Ziel."""
        ohne = _werte(schatten, _zimmer(80, 0, raum="on"), x_max=1.45)
        mit = _werte(schatten, _zimmer(80, 0, raum="on"), x_max=1.45, rollladen_abstand=10)
        assert 95 < ohne["fleck"]["boden"] < 100 and mit["fleck"]["boden"] == 100

    def test_rollladen_abstand_nicht_in_der_hitze_regel(self, schatten):
        zimmer = {"h": 40, "delta": 60, "raum": "on", "warm": "on", "aussen": "30.0"}
        w = _werte(schatten, _zimmer(**zimmer), rollladen_abstand=10)
        assert w["p_hitze"] == _etwa(56.6)

    def test_rollladen_abstand_bei_streifender_sonne(self, schatten):
        """sun.sun ist schon weiter als der Sensor aus 4.1: keine Teilung durch 0.

        Bei h = β und Δ = 180° ist cos θ aus sun.sun genau 0, das Attribut des Sensors noch darüber.
        """
        hass = _zimmer(BETA, 0, tisch="on", raum="on")
        hass.set(B["sonneneinfall"], "90", **{**_einfall(BETA, 0), "cos_einfall": 0.0001})
        hass.set("sun.sun", "above_horizon", elevation=float(BETA), azimuth=(A_F + 180.0) % 360,
                 next_setting=hass.states["sun.sun"][1]["next_setting"])
        w = _werte(schatten, hass, x_max=0.1, x_s=0, t_s=20, rollladen_abstand=10)
        assert w["fleck"] == {"boden": 100, "tisch": 100}

    # --- Präsenz -----------------------------------------------------------
    @pytest.mark.parametrize(("zustaende", "erwartet"), [
        ([], "unbekannt"), (["on"], "belegt"), (["off"], "leer"),
        (["unavailable"], "unbekannt"), (["unknown"], "unbekannt"), ([None], "unbekannt"),
        (["off", "on"], "belegt"), (["unavailable", "on"], "belegt"),
        (["off", "off"], "leer"), (["off", "unavailable"], "unbekannt"),
    ])
    @pytest.mark.parametrize(("eingabe", "variable"), [
        ("raum_belegt", "raum"), ("schreibtisch_belegt", "schreibtisch")])
    def test_praesenz(self, schatten, eingabe, variable, zustaende, erwartet):
        hass, ids = _zimmer(), []
        for i, z in enumerate(zustaende):
            ids.append(f"binary_sensor.p{i}")
            if z is not None:
                hass.set(ids[-1], z)
        assert _werte(schatten, hass, **{eingabe: ids})[variable] == erwartet

    @pytest.mark.parametrize("leer", ["", None])
    def test_praesenz_leeres_feld(self, schatten, leer):
        w = _werte(schatten, _zimmer(), raum_belegt=leer, schreibtisch_belegt=leer)
        assert (w["raum"], w["schreibtisch"]) == ("unbekannt", "unbekannt")

    def test_praesenz_einzelner_text(self, schatten):
        assert _werte(schatten, _zimmer(raum="on"), raum_belegt=RAUM)["raum"] == "belegt"

    def test_praesenz_unbekannt_kein_fleck_ziel(self, schatten):
        w = _werte(schatten, _zimmer(39, 0), raum_belegt=[], schreibtisch_belegt=[], x_max=3.0)
        assert w["p_fleck"] == 100

    # --- Hitze-Regel -------------------------------------------------------
    @pytest.mark.parametrize(("h", "delta", "belegt", "leer"), [
        (18, 0, 36.7, 20.8), (40, 60, 56.6, 45.7), (55, 150, 100, 100), (60, 0, 20, 0)])
    def test_hitze(self, schatten, h, delta, belegt, leer):
        def p(raum):
            return _werte(schatten, _zimmer(h, delta, raum=raum, warm="on", aussen="30.0"))["p_hitze"]
        assert p("on") == _etwa(belegt)
        assert p("off") == _etwa(leer)
        assert p("unavailable") == _etwa(belegt)   # unbekannt wie belegt

    def test_hitze_nur_warm(self, schatten):
        w = _werte(schatten, _zimmer(60, 0))
        assert w["warm"] is False and w["p_hitze"] == 100 and w["ziel"] == 100

    @pytest.mark.parametrize(("h", "delta", "fleck", "hitze", "ziel"), [
        (20, 0, 18.5, 33.4, 18.5), (39, 30, 75.6, 24.5, 24.5)])
    def test_warm_kleinerer_wert(self, schatten, h, delta, fleck, hitze, ziel):
        w = _werte(schatten, _zimmer(h, delta, raum="on", tisch="on", warm="on", aussen="30.0"))
        assert (w["p_fleck"], w["p_hitze"], w["ziel"]) == (_etwa(fleck), _etwa(hitze), _etwa(ziel))

    @pytest.mark.parametrize(("h", "delta", "theta_auf", "theta_zu", "erwartet"), [
        (60, 0, 40, 40, 0), (60, 0, 30, 50, 0), (40, 60, 40, 40, 100)])
    def test_hitze_winkel_gleich_oder_vertauscht(self, schatten, h, delta, theta_auf, theta_zu, erwartet):
        """Kein Übergang, aber auch kein Ausfall des Hitzeschutzes."""
        w = _werte(schatten, _zimmer(h, delta, warm="on", aussen="30.0"),
                   winkel_auf=theta_auf, winkel_zu=theta_zu)
        assert w["p_hitze"] == erwartet

    def test_hitze_schon_im_umschaltlauf(self, schatten):
        w = _werte(schatten, _zimmer(60, 0, raum="on", aussen="30.0"))
        assert w["warm"] is True and w["p_hitze"] == 20
        assert w["grund"] == "warm: Fleck- und Hitze-Regel"

    # --- Kein Strahl auf dem Glas -------------------------------------------
    @pytest.mark.parametrize(("h", "delta"), [(-5, 0), (0, 0), (10, 180)])
    def test_kein_strahl(self, schatten, h, delta):
        """„Sonne“ steht noch auf an (Verzögerung aus 30 min), trotzdem 100 / 100."""
        w = _werte(schatten, _zimmer(h, delta, raum="on", tisch="on", warm="on", aussen="30.0"), x_max=0.1)
        assert (w["p_fleck"], w["p_hitze"], w["ziel"], w["p_motor"]) == (100, 100, 100, 100)

    def test_kein_strahl_bei_cos_genau_null(self, schatten):
        """cos θ auf vier Stellen 0: wie sonne_trifft_flaeche kein Strahl, auch wenn die
        Geometrie sonst Treffer fände."""
        hass = _zimmer(39, 0, tisch="on")
        hass.set(B["sonneneinfall"], "90", cos_einfall=0.0, neigung=BETA, azimut=A_F)
        assert _werte(schatten, hass)["p_fleck"] == 100

    # --- Sonne mit Verzögerung ----------------------------------------------
    @pytest.mark.parametrize(("lx", "hell"), [("39999", False), ("40000", True), ("unavailable", False),
                                              ("unknown", False), ("nan", False)])
    def test_schwelle_inklusiv_und_ausfall(self, schatten, lx, hell):
        assert input_default(schatten, "helligkeit_schwelle") == 40000
        assert _werte(schatten, _zimmer(lx=lx))["hell"] is hell

    @pytest.mark.parametrize(("sonne", "lx", "eingabe"), [
        ("off", HELL, "sonne_ein_minuten"), ("on", DUNKEL, "sonne_aus_minuten"),
        ("on", "unavailable", "sonne_aus_minuten")])
    def test_verzoegerung_ueber_minuten(self, schatten, sonne, lx, eingabe):
        """Minutentakt mit schwankenden Millisekunden: schaltet genau nach der Zeit, nicht eine
        Minute später."""
        minuten = input_default(schatten, eingabe)
        assert minuten == {"sonne_ein_minuten": 10, "sonne_aus_minuten": 30}[eingabe]
        hass = _zimmer(sonne=sonne, lx=lx)
        for i in range(minuten + 1):
            hass.jetzt = JETZT + timedelta(minutes=i, milliseconds=450 if i == 0 else 60)
            w, _ = _lauf(schatten, hass)
            if i < minuten:
                assert hass.states[B["sonne_helfer"]][0] == sonne, i
                assert hass.fn_state_attr(B["schwelle_helfer"], "timestamp") == JETZT.timestamp()
        assert hass.states[B["sonne_helfer"]][0] != sonne
        assert w["sonne"] is (sonne == "off")
        assert hass.fn_state_attr(B["schwelle_helfer"], "timestamp") == 0

    def test_rueckkehr_setzt_die_zeit_zurueck(self, schatten):
        hass = _zimmer(sonne="off", lx=HELL, schwelle=(JETZT - timedelta(minutes=9)).timestamp())
        hass.set(B["helligkeit"], DUNKEL)
        _lauf(schatten, hass)
        assert hass.fn_state_attr(B["schwelle_helfer"], "timestamp") == 0
        hass.set(B["helligkeit"], HELL)
        _lauf(schatten, hass)
        assert hass.states[B["sonne_helfer"]][0] == "off"
        assert hass.fn_state_attr(B["schwelle_helfer"], "timestamp") == JETZT.timestamp()

    def test_verzoegerung_null_schaltet_sofort(self, schatten):
        hass = _zimmer(sonne="off")
        assert _werte(schatten, hass, sonne_ein_minuten=0)["sonne"] is True

    @pytest.mark.parametrize(("sonne", "lx", "vor", "ziel"), [
        ("on", DUNKEL, 5, 66.5), ("on", DUNKEL, 30, 100),
        ("off", HELL, 5, 100), ("off", HELL, 10, 66.5)])
    def test_verzoegerung_wirkt_auf_das_ziel(self, schatten, sonne, lx, vor, ziel):
        """Eine Wolke ändert das Ziel nicht; nach Ablauf gilt der neue Stand im selben Lauf."""
        schwelle = (JETZT - timedelta(minutes=vor)).timestamp()
        w = _werte(schatten, _zimmer(39, 0, tisch="on", sonne=sonne, lx=lx, schwelle=schwelle))
        assert w["ziel"] == _etwa(ziel)

    def test_schwelle_in_der_zukunft_beginnt_jetzt(self, schatten):
        """Etwa nach einer Korrektur der Uhr; sonst schaltete „Sonne“ bis dahin nicht."""
        hass = _zimmer(sonne="off", schwelle=(JETZT + timedelta(hours=1)).timestamp())
        _lauf(schatten, hass)
        assert hass.fn_state_attr(B["schwelle_helfer"], "timestamp") == JETZT.timestamp()

    @pytest.mark.parametrize(("sonne", "lx"), [("off", HELL), ("on", DUNKEL)])
    def test_ha_start_beginnt_die_verzoegerung_neu(self, schatten, sonne, lx):
        """Entschieden 22.12.2026. Neuladen und Minutentakt lassen sie weiterlaufen."""
        for anlass, neu in [("start", True), ("neu_geladen", False), ("minute", False)]:
            hass = _zimmer(sonne=sonne, lx=lx, schwelle=(JETZT - timedelta(minutes=31)).timestamp())
            w = _lauf(schatten, hass, anlass=anlass)[0]
            assert w["sonne"] is ((sonne == "on") if neu else (sonne == "off")), anlass
            assert hass.fn_state_attr(B["schwelle_helfer"], "timestamp") == (JETZT.timestamp() if neu else 0)

    @pytest.mark.parametrize(("nach", "neu"), [(60, True), (59, False)])
    def test_lauf_vor_dem_start_ausloeser(self, schatten, nach, neu):
        """HA hängt Auslöser kurz vor „start“ ein; der Minutentakt kann also früher kommen.
        last_changed des Helfers liegt nach dem Neustart deutlich hinter seinem Wert."""
        gekreuzt = JETZT - timedelta(minutes=31)
        hass = _zimmer(sonne="off", schwelle=gekreuzt.timestamp())
        hass.seit(B["schwelle_helfer"], gekreuzt + timedelta(seconds=nach))
        assert _lauf(schatten, hass)[0]["sonne"] is (not neu)
        if neu:   # danach läuft sie normal weiter und beginnt nicht jede Minute neu
            for minute in range(1, 11):
                hass.jetzt = JETZT + timedelta(minutes=minute)
                assert _lauf(schatten, hass)[0]["sonne"] is (minute == 10)

    def test_ha_start_ohne_laufende_verzoegerung_schreibt_nichts(self, schatten):
        assert _lauf(schatten, _zimmer(), anlass="start")[1] == []

    @pytest.mark.parametrize("trigger", [None, {"platform": None}])
    def test_von_hand_ausgefuehrt(self, schatten, trigger):
        """„Ausführen“ in der Oberfläche: trigger ohne id."""
        kontext = {} if trigger is None else {"trigger": trigger}
        assert fuehre_aus(schatten, _zimmer(), {**B, **FENSTER}, **kontext)[0]["ziel"] == 100

    def test_keine_sonne_ziel_offen(self, schatten):
        w = _werte(schatten, _zimmer(39, 0, tisch="on", sonne="off", lx=DUNKEL))
        assert w["p_fleck"] == _etwa(66.5) and w["ziel"] == 100 and w["p_motor"] == 100

    def test_ruhe_schreibt_nichts(self, schatten):
        """Stimmt alles, wird kein Helfer geschrieben (sonst 1440 Schreibungen am Tag)."""
        assert _lauf(schatten, _zimmer())[1] == []

    # --- Modus: Prüfwerte aus ENTWURF 4.3 -----------------------------------
    @pytest.mark.parametrize(("bisher", "seit", "aussen", "innen", "warm"), [
        ("off", 300, "25.0", "20.0", False),
        ("off", 300, "25.1", "20.0", True),
        ("off", 300, "28.1", "23.1", True),
        ("on", 300, "25.0", "22.0", True),
        ("on", 300, "25.0", "22.1", False),
        ("on", 300, "27.5", "24.6", True),
        ("off", 300, "28.0", "23.1", False),
        ("off", 300, "26.0", "24.0", False),
        ("on", 300, "27.0", "24.1", True),
        ("on", 300, "26.5", "24.0", False),
        ("on", 29, "20.0", "22.0", True),
        ("on", 30, "20.0", "22.0", False),
        ("off", 29, "30.0", "20.0", False),
        ("off", 30, "30.0", "20.0", True),
        # Gleitkomma: 20.1 − 15.1 = 5.000000000000002 ist kein ΔT > 5
        ("off", 300, "20.1", "15.1", False),
    ])
    def test_modus(self, schatten, bisher, seit, aussen, innen, warm):
        hass = _zimmer(warm=bisher, warm_seit=timedelta(minutes=seit), aussen=aussen, innen=innen)
        w, gesendet = _lauf(schatten, hass)
        assert w["warm"] is warm
        assert hass.states[B["modus_warm_helfer"]][0] == ("on" if warm else "off")
        assert len(gesendet) == (warm != (bisher == "on"))

    @pytest.mark.parametrize(("aussen", "innen", "extra", "warm"), [
        ("29.0", "24.5", {}, True),                      # ΔT 4,5: nur über die Grenzen
        ("29.0", "24.5", {"innen_warm": 25}, False),
        ("29.0", "24.5", {"aussen_warm": 30}, False),
        ("29.0", "23.0", {"delta_t_warm": 10}, False),   # genau die Grenze: nicht „über“
        ("29.0", "23.1", {"delta_t_warm": 10}, True)])
    def test_modus_grenzen_ein(self, schatten, aussen, innen, extra, warm):
        assert _werte(schatten, _zimmer(aussen=aussen, innen=innen), **extra)["warm"] is warm

    @pytest.mark.parametrize(("aussen", "innen", "extra", "warm"), [
        ("27.5", "26.0", {}, True),
        ("27.5", "26.0", {"innen_kalt": 26.5}, False),
        ("27.5", "26.0", {"aussen_kalt": 28}, False),
        ("27.5", "22.0", {"delta_t_kalt": 10}, True),    # genau die Grenze: nicht „unter“
        ("27.5", "21.9", {"delta_t_kalt": 10}, False)])
    def test_modus_grenzen_aus(self, schatten, aussen, innen, extra, warm):
        assert _werte(schatten, _zimmer(warm="on", aussen=aussen, innen=innen), **extra)["warm"] is warm

    def test_modus_mindestzeit_mit_bruchteilen_von_sekunden(self, schatten):
        """last_changed hat in HA Mikrosekunden; umgeschaltet wird trotzdem nach 30, nicht 31 min."""
        hass = _zimmer(warm="on", aussen="20.0", innen="22.0")
        hass.seit(B["modus_warm_helfer"], JETZT - timedelta(minutes=30) + timedelta(milliseconds=450))
        hass.jetzt = JETZT + timedelta(milliseconds=60)
        assert _werte(schatten, hass)["warm"] is False

    # --- Eingaben wirken (nicht nur ihre Startwerte) -------------------------
    @pytest.mark.parametrize(("eingabe", "zimmer", "extra", "variable", "erwartet"), [
        ({"mindestposition": 40}, {"h": 20, "raum": "on"}, {"x_max": 3.0}, "p_fleck", 40),
        ({"mindestposition": 40}, {"h": 60, "raum": "on", "warm": "on", "aussen": "30.0"}, {}, "p_hitze", 40),
        ({"delta_t_warm": 8}, {"aussen": "26.0"}, {}, "warm", False),
        ({"delta_t_kalt": 1}, {"warm": "on", "aussen": "25.0", "innen": "22.1"}, {}, "warm", True),
        ({"helligkeit_schwelle": 70000}, {}, {}, "hell", False),
        ({"modus_minuten": 60}, {"warm": "on", "warm_seit": timedelta(minutes=45), "aussen": "20.0",
                                 "innen": "22.0"}, {}, "warm", True),
        ({"sonne_aus_minuten": 5}, {"lx": DUNKEL, "schwelle": (JETZT - timedelta(minutes=6)).timestamp()},
         {}, "sonne", False),
        ({"winkel_auf": 90}, {"h": 40, "delta": 60, "raum": "on", "warm": "on", "aussen": "30.0"},
         {}, "p_hitze", 37.1),
        ({"winkel_zu": 40}, {"h": 40, "delta": 60, "raum": "on", "warm": "on", "aussen": "30.0"},
         {}, "p_hitze", 28.2),
    ])
    def test_eingabe_wirkt(self, schatten, eingabe, zimmer, extra, variable, erwartet):
        w = _werte(schatten, _zimmer(**zimmer), **extra, **eingabe)
        assert w[variable] == (_etwa(erwartet) if not isinstance(erwartet, bool) else erwartet)
        ohne = _werte(schatten, _zimmer(**zimmer), **extra)
        assert ohne[variable] != w[variable], "Testfall unterscheidet den Startwert nicht"

    @pytest.mark.parametrize("bisher", ["on", "off"])
    @pytest.mark.parametrize(("aussen", "innen"), [
        ("unavailable", "20.0"), ("35.0", "unknown"), ("nan", "20.0"), ("unavailable", "unavailable")])
    def test_modus_bleibt_bei_ausfall(self, schatten, bisher, aussen, innen):
        w, gesendet = _lauf(schatten, _zimmer(warm=bisher, aussen=aussen, innen=innen))
        assert w["warm"] is (bisher == "on") and gesendet == []

    # --- Kalibrierung -------------------------------------------------------
    @pytest.mark.parametrize(("glas", "motor"), [(66.5, 63.9), (20, 24.8), (0, 0), (100, 100)])
    def test_kalibrierung(self, schatten, glas, motor):
        """Eingang gerundet wie in der Tabelle, deshalb die Vorlage einzeln."""
        assert _motor(schatten, glas, aufsetzpunkt=8, glas_endpunkt=92) == pytest.approx(motor, abs=0.05)

    def test_kalibrierung_aus_ungerundetem_tischwert(self, schatten):
        w = _werte(schatten, _zimmer(39, 0, tisch="on"), aufsetzpunkt=8, glas_endpunkt=92)
        assert w["p_motor_genau"] == pytest.approx(63.8, abs=0.05)
        assert w["p_motor"] == 64 and isinstance(w["p_motor"], int)

    def test_mindestposition_vor_der_kalibrierung(self, schatten):
        w = _werte(schatten, _zimmer(20, 0, raum="on"), x_max=3.0, aufsetzpunkt=8, glas_endpunkt=92)
        assert w["p_motor_genau"] == pytest.approx(24.8, abs=0.01) and w["p_motor"] == 25

    # --- Stützpunkte ----------------------------------------------------------
    @pytest.mark.parametrize(("punkte", "glas", "motor"), [
        (PUNKTE, 20, 33.6), (PUNKTE, 66.5, 74.0),
        (PUNKTE, 0, 0), (PUNKTE, 100, 100),                                  # Endlagen
        ([(0, 0), *PUNKTE], 20, 33.6),                                       # höchster Punkt mit 0 cm
        ([(0, 0), (5, 0), *PUNKTE], 1, 11.18),
        ([(0, 0), (10, 0), (50, 40), (90, 118), (100, 118)], 99, 89.39),     # niedrigster ganz freier
        ([(10, 0), (50, 40), (80, 118), (90, 118), (100, 118)], 99, 79.55),
        ([(10, 0), (50, 40), (90, 114), (100, 114)], 99, 90),                # f über dem größten Wert
        ([(10, 0), (50, 59), (100, 118)], 50, 50),                           # genau auf einem Punkt
    ])
    def test_stuetzpunkte(self, schatten, punkte, glas, motor):
        assert _motor(schatten, glas, stuetzpunkte=_punkte(punkte)) == pytest.approx(motor, abs=0.05)

    def test_stuetzpunkte_in_beliebiger_reihenfolge(self, schatten):
        assert _motor(schatten, 20, stuetzpunkte=_punkte(PUNKTE[::-1])) == pytest.approx(33.6, abs=0.05)

    def test_stuetzpunkte_als_text(self, schatten):
        """In YAML in Anführungszeichen: zählt als Zahl und wird als Zahl sortiert (5 vor 10)."""
        punkte = [{"position": str(p), "glas": str(g)} for p, g in [(5, 0), *PUNKTE]]
        assert _motor(schatten, 20, stuetzpunkte=punkte) == pytest.approx(33.6, abs=0.05)

    @pytest.mark.parametrize("quelle", ["anleitung", "fixture"])
    def test_beispiellisten_sind_gueltig(self, schatten, quelle):
        """Das Beispiel in der Anleitung und die vollständige Instanz der CI."""
        if quelle == "anleitung":
            text = (REPO / "docs" / "anleitung.md").read_text(encoding="utf-8")
            block, = [b for b in re.findall(r"```yaml\n(.*?)```", text, re.S) if "stuetzpunkte:" in b]
            e = yaml.safe_load(block)
        else:
            text = (REPO / "tests" / "fixtures" / "automations.yaml").read_text(encoding="utf-8")
            e, = [i["use_blueprint"]["input"] for i in yaml.safe_load(text)
                  if "stuetzpunkte" in i["use_blueprint"]["input"]]
        punkte = e["stuetzpunkte"]
        w = _werte(schatten, _zimmer(), stuetzpunkte=punkte, l_f=e.get("l_f", 1.18))
        assert w["punkte"] == [[p["position"], p["glas"]] for p in punkte] and w["ziel"] is not None

    def test_stuetzpunkte_ersetzen_aufsetzpunkt_und_glas_endpunkt(self, schatten):
        assert _motor(schatten, 20, stuetzpunkte=_punkte(PUNKTE), aufsetzpunkt=30, glas_endpunkt=60) == \
            pytest.approx(33.6, abs=0.05)

    def test_stuetzpunkte_mit_glaslaenge_aus_der_eingabe(self, schatten):
        """f = g · l_F: 50 % von 0,80 m sind 40 cm."""
        punkte = _punkte([(10, 0), (50, 40), (100, 80)])
        assert _motor(schatten, 50, stuetzpunkte=punkte, l_f=0.8) == pytest.approx(50, abs=0.01)

    def test_stuetzpunkte_genau_ganz_frei_nimmt_den_niedrigsten(self, schatten):
        """96 % von 1,25 m sind genau 120 cm, den größten Wert der Liste."""
        punkte = _punkte([(10, 0), (80, 120), (100, 120)])
        assert _motor(schatten, 96, stuetzpunkte=punkte, l_f=1.25) == pytest.approx(80, abs=0.01)

    def test_stuetzpunkte_und_rollladen_abstand_im_ganzen_lauf(self, schatten):
        w = _werte(schatten, _zimmer(39, 0, tisch="on"), stuetzpunkte=_punkte(PUNKTE), rollladen_abstand=10)
        assert w["p_motor_genau"] == pytest.approx(72.8, abs=0.06)
        assert w["p_motor"] == 73 and isinstance(w["p_motor"], int)

    @pytest.mark.parametrize("punkte", [None, {}, {"stuetzpunkte": []}, {"stuetzpunkte": None},
                                        {"stuetzpunkte": ""}])
    def test_ohne_stuetzpunkte_wie_bisher(self, schatten, punkte):
        extra = {"aufsetzpunkt": 8, "glas_endpunkt": 92, **(punkte or {})}
        w = _werte(schatten, _zimmer(39, 0, tisch="on"), **extra)
        assert w["p_motor_genau"] == pytest.approx(63.8, abs=0.05) and w["grund"] == "kalt: Fleck-Regel"

    @pytest.mark.parametrize("punkte", [
        [(10, 0)],                                                # weniger als 2 Punkte
        [(10, 0), (50, 40), (50, 60), (100, 118)],                # Position doppelt
        [(0, 0), (0, 0), (100, 118)],
        [(10, 0), (101, 118)], [(-1, 0), (100, 118)],             # Position außerhalb 0–100
        [(10, 1), (100, 118)],                                    # kein Punkt mit 0 cm
        [(5, -2), (10, 0), (100, 118)],                           # weniger als 0 cm
        [(10, 0), (40, 60), (60, 50), (100, 118)],                # Glas fällt
        [(10, 0), (40, 50), (60, 50), (100, 118)],                # gleich mitten im Glas
        [(10, 0), (100, 112.9)], [(10, 0), (100, 123.1)],         # mehr als 5 cm neben l_F
        [(10, 0), (50, 0)],
        [(10, 0), (50, "x"), (100, 118)], [(10, 0), (None, 40), (100, 118)],
        [(10, 0), (50, "nan"), (100, 118)],
    ])
    def test_stuetzpunkte_ungueltig(self, schatten, punkte):
        self._ungueltig(schatten, _punkte(punkte))

    @pytest.mark.parametrize("liste", [
        [{"position": 10, "glas": 0}, {"position": 100}], [{"position": 10, "glas": 0}, {"glas": 118}],
        [[10, 0], [100, 118]], ["10", "100"], {"position": 10, "glas": 0}, "10: 0", 7])
    def test_stuetzpunkte_falsche_form(self, schatten, liste):
        """Per YAML eingetragen; HA prüft den Inhalt der Eingabe nicht."""
        self._ungueltig(schatten, liste)

    @staticmethod
    def _ungueltig(schatten, liste):
        for zimmer in ({"tisch": "on"}, {"sonne": "off", "lx": DUNKEL}):
            w, gesendet = _lauf(schatten, _ausfuehrung(_zimmer(**zimmer), pos=50, bezug=50), stuetzpunkte=liste)
            assert w["ziel"] is None and w["p_motor"] is None and w["p_motor_tisch"] is None
            assert w["grund"] == "Stützpunkte ungültig" and w["fahrt_grund"] == "kein Ziel, siehe grund"
            assert _fahrten(gesendet) == []

    @pytest.mark.parametrize("ende", [113, 118, 123])
    def test_stuetzpunkte_bis_5_cm_neben_der_glaslaenge(self, schatten, ende):
        w = _werte(schatten, _zimmer(tisch="on"), stuetzpunkte=_punkte([(10, 0), (100, ende)]))
        assert w["grund"] == "kalt: Fleck-Regel" and w["ziel"] is not None

    @pytest.mark.parametrize("l_f", [n / 100 for n in range(60, 200, 7)])
    def test_stuetzpunkte_grenze_ohne_gleitkommafehler(self, schatten, l_f):
        for ende in (round(100 * l_f) - 5, round(100 * l_f) + 5):
            w = _werte(schatten, _zimmer(), stuetzpunkte=_punkte([(10, 0), (100, ende)]), l_f=l_f)
            assert w["ziel"] is not None, (l_f, ende)

    def test_ungueltige_masse_vor_ungueltigen_stuetzpunkten(self, schatten):
        w = _werte(schatten, _zimmer(), stuetzpunkte=_punkte([(10, 0)]), l_f=0.04)
        assert w["grund"] == "Stützpunkte ungültig", "ein Punkt reicht auch bei winzigem Glas nicht"
        w = _werte(schatten, _zimmer(), stuetzpunkte=_punkte([(10, 0)]), l_f="x")
        assert w["grund"] == "Maße des Fensters ungültig"

    # --- Ausfall ------------------------------------------------------------
    @pytest.mark.parametrize(("aendern", "grund"), [
        (lambda h: h.set("sun.sun", "unavailable"), "Sonnenstand fehlt"),
        (lambda h: h.states.pop("sun.sun"), "Sonnenstand fehlt"),
        (lambda h: h.set("sun.sun", "above_horizon", elevation=39.0), "Sonnenstand fehlt"),
        (lambda h: h.set(B["sonneneinfall"], "unavailable"), "Einfallswinkel fehlt"),
        (lambda h: h.states.pop(B["sonneneinfall"]), "Einfallswinkel fehlt"),
        (lambda h: h.set("sun.sun", "above_horizon", azimuth=200.0), "Sonnenstand fehlt"),
        (lambda h: h.set(B["sonneneinfall"], "10", cos_einfall=0.9, azimut=A_F), "Einfallswinkel fehlt"),
        (lambda h: h.set(B["sonneneinfall"], "10", cos_einfall=0.9, neigung=BETA), "Einfallswinkel fehlt"),
        (lambda h: h.set(B["sonneneinfall"], "10", neigung=BETA, azimut=A_F), "Einfallswinkel fehlt"),
        (lambda h: h.states.pop(B["modus_warm_helfer"]), "Helfer ohne Wert"),
        (lambda h: h.set(B["schwelle_helfer"], "2026-12-17", has_date=True, has_time=False,
                         timestamp=JETZT.timestamp()), "Helfer ohne Wert"),
        (lambda h: h.set(B["sonne_helfer"], "unavailable"), "Helfer ohne Wert"),
        (lambda h: h.set(B["modus_warm_helfer"], "unknown"), "Helfer ohne Wert"),
        (lambda h: h.set(B["schwelle_helfer"], "unknown"), "Helfer ohne Wert"),
        (lambda h: h.states.pop(B["schwelle_helfer"]), "Helfer ohne Wert"),
        (lambda h: h.set(B["schwelle_helfer"], "07:00:00", has_date=False, has_time=True, timestamp=25200),
         "Helfer ohne Wert"),
    ])
    def test_ausfall_kein_ziel_und_kein_fehler(self, schatten, aendern, grund):
        hass = _zimmer(39, 0, tisch="on", warm="on", aussen="30.0")
        aendern(hass)
        w, gesendet = _lauf(schatten, hass)
        assert w["ziel"] is None and w["p_motor"] is None
        assert w["grund"] == grund and gesendet == []

    def test_ausfall_helfer_schreibt_nichts(self, schatten):
        """Auch wenn sich Sonne und Modus ändern müssten."""
        hass = _zimmer(sonne="off", lx=HELL, aussen="35.0", schwelle=1.0).set(B["sonne_helfer"], "unavailable")
        assert _lauf(schatten, hass)[1] == []

    def test_ohne_winkel_laeuft_die_verzoegerung_weiter(self, schatten):
        hass = _zimmer(sonne="off", schwelle=(JETZT - timedelta(minutes=10)).timestamp())
        hass.set(B["sonneneinfall"], "unavailable")
        _lauf(schatten, hass)
        assert hass.states[B["sonne_helfer"]][0] == "on"

    @pytest.mark.parametrize("extra", [{"l_f": 0}, {"b_f": 0}, {"z_k": "x"}, {"s_f": None}, {"y_f": None}])
    def test_masse_unbrauchbar(self, schatten, extra):
        """HA prüft Selektorgrenzen bei YAML-Instanzen nicht."""
        w = _werte(schatten, _zimmer(tisch="on"), **extra)
        assert w["ziel"] is None and w["grund"] == "Maße des Fensters ungültig"

    @pytest.mark.parametrize("name", ["x_s", "y_s", "z_s", "t_s", "b_s", "x_max", "laibungstiefe",
                                      "rollladen_abstand"])
    @pytest.mark.parametrize("wert", ["x", None])
    def test_optionales_mass_unbrauchbar_zaehlt_als_null(self, schatten, name, wert):
        zimmer = {"raum": "on", "tisch": "on"}
        eingaben = {"x_max": 3.0}
        assert _werte(schatten, _zimmer(**zimmer), **{**eingaben, name: wert})["fleck"] == \
            _werte(schatten, _zimmer(**zimmer), **{**eingaben, name: 0})["fleck"]

    @pytest.mark.parametrize(("zimmer", "grund"), [
        ({"sonne": "off", "lx": DUNKEL}, "keine Sonne"), ({"h": -5}, "keine Sonne"),
        ({"tisch": "on"}, "kalt: Fleck-Regel"),
        ({"warm": "on", "aussen": "30.0"}, "warm: Fleck- und Hitze-Regel")])
    def test_grund(self, schatten, zimmer, grund):
        assert _werte(schatten, _zimmer(**zimmer))["grund"] == grund


# --------------------------------------------------------------------------
# 4.3 Beschattung, Ausführung am Tag
# --------------------------------------------------------------------------
SENDEN = "cover.set_cover_position"


def _tisch_bei(p, h=39.0):
    """Tischkante so, dass das Tisch-Ziel bei Δ = 0, d = 0 genau p % ergibt (Formeln aus ENTWURF 4.3)."""
    s = FENSTER["s_f"] + p / 100 * FENSTER["l_f"]
    z = FENSTER["z_k"] + s * math.sin(math.radians(BETA)) - TISCHMASSE["z_s"]
    return {"x_s": s * math.cos(math.radians(BETA)) + z / math.tan(math.radians(h)), "t_s": 5}


def _bereit(ziel=100, h=39.0, tisch="off", jetzt=None, **aus):
    """Zimmer mit Automatik an und dem Boden-Ziel genau bei ``ziel`` (über die Mindestposition)."""
    hass = _zimmer(h, 0, raum="on" if ziel < 100 else "off", tisch=tisch)
    if jetzt is not None:
        hass.jetzt = jetzt
    return _ausfuehrung(hass, **aus), ({"x_max": 0.1, "mindestposition": ziel} if ziel < 100 else {})


def _fahrten(gesendet):
    return [d["position"] for dienst, _, d in gesendet if dienst == SENDEN]


def _fahre(bp, ziel=100, eingaben=None, anlass="minute", **aus):
    hass, e = _bereit(ziel, **aus)
    w, gesendet = _lauf(bp, hass, anlass=anlass, **{**e, **(eingaben or {})})
    assert len(_fahrten(gesendet)) <= 1 and w["fahren"] is bool(_fahrten(gesendet))
    return hass, w, gesendet


def _zahl(hass, name):
    return float(hass.states[B[name]][0])


def _min(n):
    return timedelta(minutes=n)


class TestBeschattungFahrt:
    """Baustein 4.3, Schritt 6 „Ausführung“: Fahren am Tag."""

    # --- Fahrt-Filter: Prüfwerte aus ENTWURF 4.3 ----------------------------
    @pytest.mark.parametrize(("pos", "ziel", "vor", "fahrt"), [
        (60, 41, 30, False), (60, 40, 30, True), (60, 40, 19, False), (60, 40, 20, True),
        (94, 100, 30, True), (94, 100, 10, False), (100, 100, 30, False),
        (40, 60, 20, True), (40, 59, 30, False),       # Öffnen, beide Seiten der Grenze
        (6, 0, 20, True), (6, 0, 19, False),           # 0 % ohne Mindeständerung
    ])
    def test_filter_beschattung(self, schatten, pos, ziel, vor, fahrt):
        _, w, gesendet = _fahre(schatten, ziel, pos=pos, bezug=pos, vor=_min(vor))
        assert w["p_motor"] == ziel and _fahrten(gesendet) == ([ziel] if fahrt else [])

    @pytest.mark.parametrize(("pos", "ziel", "vor", "fahrt"), [
        (60, 50, 5, True), (60, 51, 5, False), (60, 50, 4, False),
        (6, 0, 5, True), (6, 0, 4, False),             # Tisch-Ziel selbst 0 %
    ])
    def test_filter_tisch(self, schatten, pos, ziel, vor, fahrt):
        _, w, gesendet = _fahre(schatten, tisch="on", eingaben=_tisch_bei(ziel), pos=pos, bezug=pos,
                                vor=_min(vor))
        assert w["p_motor"] == ziel == w["p_motor_tisch"]
        assert _fahrten(gesendet) == ([ziel] if fahrt else [])

    def test_oeffnen_bei_belegtem_tisch(self, schatten):
        for vor, fahrt in [(5, []), (20, [60])]:
            assert _fahrten(_fahre(schatten, tisch="on", eingaben=_tisch_bei(60), pos=40, bezug=40,
                                   vor=_min(vor))[2]) == fahrt

    @pytest.mark.parametrize(("vor", "fahrt"), [(5, []), (19, []), (20, [100])])
    def test_sonne_aus_bei_belegtem_tisch(self, schatten, vor, fahrt):
        """Ohne Sonne gibt es kein Tisch-Ziel: Öffnen erst nach dem normalen Abstand."""
        hass = _ausfuehrung(_zimmer(39, 0, tisch="on", sonne="off", lx=DUNKEL), pos=60, bezug=60, vor=_min(vor))
        w, g = _lauf(schatten, hass, **_tisch_bei(40))
        assert w["fleck"]["tisch"] == 40 and w["p_motor_tisch"] is None and _fahrten(g) == fahrt

    def test_tisch_endlagen_ohne_kalibrierung(self, schatten):
        """0 % bleibt 0 (nicht der Aufsetzpunkt), 100 % bleibt 100 (nicht der Glas-Endpunkt)."""
        zu = _fahre(schatten, tisch="on", eingaben={**_tisch_bei(0), "aufsetzpunkt": 12, "glas_endpunkt": 92},
                    pos=9, bezug=9, vor=_min(5))
        assert _fahrten(zu[2]) == [0]
        kein_treffer = {"x_s": 15, "glas_endpunkt": 85}
        for vor, zahl in [(5, 0), (20, 1)]:
            _, w, g = _fahre(schatten, 40, tisch="on", eingaben=kein_treffer, pos=100, vor=_min(vor))
            assert w["p_motor_tisch"] == 100 and len(_fahrten(g)) == zahl

    @pytest.mark.parametrize(("boden", "tisch", "erwartet"), [
        (30, 50, [30]),    # Tisch-Ziel 10 % darunter: gefahren wird aufs Gesamtziel
        (30, 51, []),      # nur das Gesamtziel liegt darunter: 20 min gelten
        (0, 55, []),       # Gesamtziel 0, aber das Tisch-Ziel nicht
    ])
    def test_tisch_fahrt_haengt_am_tisch_ziel_allein(self, schatten, boden, tisch, erwartet):
        assert _fahrten(_fahre(schatten, boden, tisch="on", eingaben=_tisch_bei(tisch), pos=60, bezug=60,
                               vor=_min(5))[2]) == erwartet

    def test_tisch_vergleich_in_motorposition(self, schatten):
        """8/92: Glas 50 % = Motor 50, Glas 45 % = Motor 45,8 → 46. Position 56: 10 darunter."""
        e = {"aufsetzpunkt": 8, "glas_endpunkt": 92}
        fahrt = _fahre(schatten, tisch="on", eingaben={**_tisch_bei(45), **e}, pos=56, bezug=56, vor=_min(5))
        assert _fahrten(fahrt[2]) == [46]
        ohne = _fahre(schatten, tisch="on", eingaben={**_tisch_bei(45), **e}, pos=55, bezug=55, vor=_min(5))
        assert _fahrten(ohne[2]) == []

    def test_tisch_vergleich_mit_stuetzpunkten(self, schatten):
        """Dieselbe Umrechnung wie beim Gesamtziel: Glas 40,5 % = 47,79 cm = Motor 54,87 → 55."""
        e = {**_tisch_bei(40.5), "stuetzpunkte": _punkte(PUNKTE)}
        _, w, g = _fahre(schatten, tisch="on", eingaben=e, pos=65, bezug=65, vor=_min(5))
        assert w["p_motor"] == w["p_motor_tisch"] == 55 and _fahrten(g) == [55]
        _, w, g = _fahre(schatten, tisch="on", eingaben=e, pos=64, bezug=64, vor=_min(5))
        assert w["p_motor_tisch"] == 55 and _fahrten(g) == []

    def test_belegter_tisch_sperrt_die_uebrige_beschattung_nicht(self, schatten):
        """Ein langer Tisch-Abstand darf die normale Fahrt nach 20 min nicht aufhalten."""
        e = {**_tisch_bei(40), "tisch_abstand": 60}
        assert _fahrten(_fahre(schatten, tisch="on", eingaben=e, pos=60, bezug=60, vor=_min(20))[2]) == [40]

    @pytest.mark.parametrize(("name", "wert", "ziel", "pos", "vor", "tisch"), [
        ("fahrt_aenderung", 30, 40, 60, 30, None), ("fahrt_abstand", 40, 40, 60, 30, None),
        ("tisch_aenderung", 15, None, 60, 6, 50), ("tisch_abstand", 10, None, 60, 6, 50)])
    def test_filter_eingabe_wirkt(self, schatten, name, wert, ziel, pos, vor, tisch):
        """Mit dem Startwert fährt er, mit dem strengeren Wert nicht."""
        basis = _tisch_bei(tisch) if tisch else {}
        for extra, zahl in [({}, 1), ({name: wert}, 0)]:
            _, _, g = _fahre(schatten, ziel or 100, tisch="on" if tisch else "off",
                             eingaben={**basis, **extra}, pos=pos, bezug=pos, vor=_min(vor))
            assert len(_fahrten(g)) == zahl

    @pytest.mark.parametrize(("pos", "bezug", "ziel", "grund"), [
        (99, 100, 100, "am Ziel"),      # letzter Befehl 100 % bestätigt
        (95, 100, 100, "Handpause"),    # 5 % Abweichung: nicht mehr bestätigt
        (96, 100, 100, "am Ziel"),
        (3, 0, 0, "am Ziel"), (3, 3, 0, "Fahrt"),
        (99, 99, 100, "Fahrt"),         # bestätigt, aber anderes Ziel
        (100, 40, 100, "Handpause"), (0, 40, 0, "Handpause"),   # von Hand schon dorthin gestellt
        (100, -1, 100, "am Ziel"), (0, -1, 0, "am Ziel"),       # ohne Bezug, aber schon dort
    ])
    def test_schon_am_ziel(self, schatten, pos, bezug, ziel, grund):
        _, w, g = _fahre(schatten, ziel, pos=pos, bezug=bezug)
        assert w["fahrt_grund"] == grund and _fahrten(g) == ([ziel] if grund == "Fahrt" else [])

    # --- Senden -------------------------------------------------------------
    def test_helfer_stehen_vor_dem_senden(self, schatten):
        """ADR-0004: Position, Zeitpunkt, Ausgangsposition, dann der Befehl."""
        hass, _, gesendet = _fahre(schatten, 40, pos=70, bezug=70, ausgang=90)
        assert gesendet == [
            ("input_number.set_value", B["befehl_position_helfer"], {"value": 40}),
            ("input_datetime.set_datetime", B["befehl_zeit_helfer"], {"timestamp": int(JETZT.timestamp())}),
            ("input_number.set_value", B["ausgangsposition_helfer"], {"value": 70}),
            (SENDEN, B["rollladen"], {"position": 40})]
        assert (_zahl(hass, "befehl_position_helfer"), _zahl(hass, "ausgangsposition_helfer")) == (40, 70)

    def test_ausgangsposition_ist_die_gemeldete_position(self, schatten):
        """Nicht der alte Befehl: 72 befohlen, der Rollladen meldet 70."""
        hass, _, gesendet = _fahre(schatten, 0, pos=70, bezug=72)
        assert _fahrten(gesendet) == [0] and _zahl(hass, "ausgangsposition_helfer") == 70

    def test_ruhe_schreibt_nichts(self, schatten):
        assert _fahre(schatten, 40, pos=40, bezug=40)[2] == []

    # --- Bestätigung und Wartezeit ------------------------------------------
    @pytest.mark.parametrize(("pos", "bestaetigt"), [(40, True), (44, True), (45, False), (36, True), (35, False)])
    def test_bestaetigung_setzt_die_ausgangsposition(self, schatten, pos, bestaetigt):
        hass, w, _ = _fahre(schatten, 40, pos=pos, bezug=40, ausgang=100, vor=_min(1))
        assert w["bestaetigt"] is bestaetigt
        assert _zahl(hass, "ausgangsposition_helfer") == (40 if bestaetigt else 100)

    def test_toleranz_eingabe_wirkt(self, schatten):
        assert _fahre(schatten, 40, pos=47, bezug=40, eingaben={"toleranz": 8})[1]["bestaetigt"] is True

    @pytest.mark.parametrize(("sekunden", "eingaben", "grund"), [
        (119, {}, "wartet"), (120, {}, "Fahrt"), (120, {"wartezeit": 180}, "wartet"), (180, {"wartezeit": 180}, "Fahrt")])
    def test_wartezeit_nach_befehl(self, schatten, sekunden, eingaben, grund):
        """Unbestätigt: Rollladen steht noch auf 100, befohlen war 40, neues Ziel 0."""
        _, w, g = _fahre(schatten, 0, pos=100, bezug=40, ausgang=100, vor=timedelta(seconds=sekunden),
                         eingaben={"versuch_abstand": 1, **eingaben})
        assert w["fahrt_grund"].startswith(grund) and _fahrten(g) == ([0] if grund == "Fahrt" else [])

    def test_wartezeit_endet_mit_der_bestaetigung(self, schatten):
        _, _, g = _fahre(schatten, 0, pos=40, bezug=40, vor=timedelta(seconds=50), eingaben={"fahrt_abstand": 0})
        assert _fahrten(g) == [0]

    @pytest.mark.parametrize(("sekunden", "fahrt"), [(119, []), (120, [0])])
    def test_wartezeit_nach_rueckkehr(self, schatten, sekunden, fahrt):
        """Gemessen ab last_changed des Rollladens, auch wenn der letzte Befehl lange her ist."""
        assert _fahrten(_fahre(schatten, 0, pos=100, bezug=40, ausgang=100, seit=timedelta(seconds=sekunden))[2]) == fahrt

    def test_wartezeit_mit_bruchteilen_von_sekunden(self, schatten):
        """last_changed hat Bruchteile, der Minutentakt nicht: sonst eine Minute zu spät."""
        assert _fahrten(_fahre(schatten, 0, pos=100, bezug=40, ausgang=100, seit=timedelta(seconds=119.5))[2]) == [0]

    @pytest.mark.parametrize("zustand", ["opening", "closing"])
    def test_faehrt_gerade(self, schatten, zustand):
        """Auch wenn die alte Position noch zum letzten Befehl passt und lange nichts war."""
        hass, w, g = _fahre(schatten, 0, pos=100, bezug=100, ausgang=50, zustand=zustand)
        assert g == [] and w["fahrt_grund"] == "Rollladen fährt gerade"

    # --- Bezug ----------------------------------------------------------------
    def test_ohne_bezug_wird_die_position_der_bezug(self, schatten):
        hass, w, g = _fahre(schatten, 70, pos=70, bezug=-1, ausgang=33.2)
        assert _fahrten(g) == []
        assert (_zahl(hass, "befehl_position_helfer"), _zahl(hass, "ausgangsposition_helfer")) == (70, 70)

    def test_bezug_und_fahrt_im_selben_lauf(self, schatten):
        hass, _, g = _fahre(schatten, 40, pos=70, bezug=-1)
        assert _fahrten(g) == [40]
        assert (_zahl(hass, "befehl_position_helfer"), _zahl(hass, "ausgangsposition_helfer")) == (40, 70)

    @pytest.mark.parametrize("aus", [
        {"zustand": "closing"}, {"zustand": "unavailable"}, {"pos": None}, {"seit": timedelta(seconds=60)},
        {"vor": timedelta(seconds=60)},
        {"pos": 0, "seit": timedelta(seconds=60)}])   # 0 liegt nah an −1, ist aber keine Bestätigung
    def test_kein_bezug_solange_die_position_unsicher_ist(self, schatten, aus):
        hass, _, g = _fahre(schatten, 40, **{"pos": 70, "bezug": -1, **aus})
        assert g == [] and _zahl(hass, "befehl_position_helfer") == -1

    def test_bezug_auch_bei_offenem_fenster(self, schatten):
        hass, _, g = _fahre(schatten, 40, pos=70, bezug=-1, fenster="on")
        assert _fahrten(g) == [] and _zahl(hass, "befehl_position_helfer") == 70

    # --- Pause ------------------------------------------------------------------
    @pytest.mark.parametrize("aus", [{"pause": "on"}, {"automatik": "off"}, {"pause": "on", "automatik": "off"}])
    def test_pausiert(self, schatten, aus):
        hass, w, g = _fahre(schatten, 0, pos=100, ausgang=50, **aus)
        assert g == [("input_number.set_value", B["befehl_position_helfer"], {"value": -1})]
        assert w["fahrt_grund"] == "pausiert"
        assert _lauf(schatten, hass)[1] == [], "zweiter Lauf schreibt nichts mehr"

    def test_pause_laesst_sonne_und_modus_laufen(self, schatten):
        hass = _zimmer(sonne="off", schwelle=(JETZT - _min(10)).timestamp(), aussen="35.0")
        _ausfuehrung(hass, pause="on")
        _lauf(schatten, hass)
        assert (hass.states[B["sonne_helfer"]][0], hass.states[B["modus_warm_helfer"]][0]) == ("on", "on")

    # --- Ausfall ------------------------------------------------------------------
    @pytest.mark.parametrize("name", ["pause", "automatik", "oeffnungszeit", "befehl_position_helfer",
                                      "befehl_zeit_helfer", "ausgangsposition_helfer"])
    @pytest.mark.parametrize("wert", ["unavailable", "unknown", None])
    @pytest.mark.parametrize("attribute_bleiben", [True, False])
    def test_ohne_wert_keine_fahrt(self, schatten, name, wert, attribute_bleiben):
        hass, e = _bereit(0, pos=100)
        if wert is None:
            del hass.states[B[name]]
        else:
            hass.set(B[name], wert, **(hass.states[B[name]][1] if attribute_bleiben else {}))
        w, g = _lauf(schatten, hass, **e)
        assert g == [] and w["fahrt_grund"] == "Helfer ohne Wert"

    @pytest.mark.parametrize("wert", ["unavailable", "unknown", None])
    def test_sonne_helfer_ohne_wert_keine_fahrt(self, schatten, wert):
        hass, e = _bereit(0, pos=100)
        hass.set(B["sonne_helfer"], wert) if wert else hass.states.pop(B["sonne_helfer"])
        w, g = _lauf(schatten, hass, **e)
        assert g == [] and w["fahrt_grund"] == "Helfer ohne Wert"

    @pytest.mark.parametrize("attrs", [
        {"has_date": False, "has_time": True}, {"has_date": True, "has_time": False}])
    def test_befehl_zeit_braucht_datum_und_uhrzeit(self, schatten, attrs):
        hass, e = _bereit(0, pos=100)
        hass.set(B["befehl_zeit_helfer"], "x", timestamp=100.0, hour=0, minute=1, second=40, **attrs)
        assert _lauf(schatten, hass, **e)[1] == []

    def test_oeffnungszeit_ohne_uhrzeit(self, schatten):
        hass, e = _bereit(0, pos=100)
        hass.set(B["oeffnungszeit"], "2026-12-17", has_date=True, has_time=False, timestamp=1.0)
        assert _lauf(schatten, hass, **e)[0]["fahrt_grund"] == "Helfer ohne Wert"

    @pytest.mark.parametrize(("name", "attrs"), [
        ("befehl_position_helfer", {"min": 0.0, "max": 100.0, "step": 1.0}),
        ("befehl_position_helfer", {"min": -1.0, "max": 99.0, "step": 1.0}),
        ("befehl_position_helfer", {"min": -1.0, "max": 100.0, "step": 5.0}),
        ("ausgangsposition_helfer", {"min": 1.0, "max": 101.0, "step": 0.1}),
        ("ausgangsposition_helfer", {"min": 0.0, "max": 100.0, "step": 0.1}),
        ("ausgangsposition_helfer", {"min": 0.0, "max": 101.0, "step": 1.0})])
    @pytest.mark.parametrize("automatik", ["on", "off"])
    def test_helfer_falsch_eingestellt(self, schatten, name, attrs, automatik):
        """Entschieden 22.12.2026: nicht fahren, nichts schreiben, Grund nennen."""
        hass, e = _bereit(0, pos=100, automatik=automatik)
        hass.set(B[name], "50.0", **attrs)
        w, g = _lauf(schatten, hass, **e)
        assert g == [] and w["fahrt_grund"] == "Helfer falsch eingestellt"

    @pytest.mark.parametrize("zustand", ["unavailable", "unknown"])
    def test_rollladen_nicht_verfuegbar(self, schatten, zustand):
        hass, w, g = _fahre(schatten, 0, pos=100, zustand=zustand)
        assert g == [] and w["fahrt_grund"] == "Rollladen nicht verfügbar"

    def test_rollladen_ohne_position(self, schatten):
        assert _fahre(schatten, 0, pos=None, zustand="open", bezug=100)[1]["fahrt_grund"] == "Rollladen nicht verfügbar"

    def test_ohne_sonneneinfall_keine_fahrt(self, schatten):
        hass, e = _bereit(100, pos=20, bezug=20)
        hass.set(B["sonneneinfall"], "unavailable")
        w, g = _lauf(schatten, hass, **e)
        assert g == [] and w["fahrt_grund"] == "kein Ziel, siehe grund"

    # --- Fenster --------------------------------------------------------------------
    @pytest.mark.parametrize("fenster", ["on", "unavailable", "unknown"])
    def test_fenster_offen_oder_ohne_wert(self, schatten, fenster):
        hass, w, g = _fahre(schatten, 0, pos=100, fenster=fenster)
        assert g == [] and w["fahrt_grund"] == "Fenster offen"
        hass.set(B["fensterkontakt"], "off")
        assert _fahrten(_lauf(schatten, hass, anlass="fenster", x_max=0.1, mindestposition=0)[1]) == [0]

    # --- Öffnen nur zwischen Öffnungszeit und Sonnenuntergang --------------------
    @pytest.mark.parametrize(("oeffnung", "fahrt"), [((12, 1), []), ((12, 0), [100]), ((7, 0), [100])])
    def test_oeffnen_ab_der_oeffnungszeit(self, schatten, oeffnung, fahrt):
        _, w, g = _fahre(schatten, 100, pos=20, bezug=20, oeffnung=oeffnung)
        assert _fahrten(g) == fahrt and (fahrt or w["fahrt_grund"] == "vor der Öffnungszeit")

    def test_teilweise_oeffnen_vor_der_oeffnungszeit(self, schatten):
        assert _fahrten(_fahre(schatten, 60, pos=20, bezug=20, oeffnung=(12, 1))[2]) == []

    def test_oeffnungszeit_helfer_mit_datum(self, schatten):
        """Nur die Uhrzeit zählt, auch wenn der Helfer ein (altes) Datum hat."""
        hass, e = _bereit(100, pos=20, bezug=20)
        hass.set(B["oeffnungszeit"], "x", **_zeitpunkt(JETZT.replace(year=2025, hour=12, minute=1).timestamp()))
        assert _fahrten(_lauf(schatten, hass, **e)[1]) == []

    def test_nach_sonnenuntergang_bleibt_er_stehen(self, schatten):
        """Nach dem Untergang springt next_setting auf morgen."""
        _, w, g = _fahre(schatten, 100, pos=20, bezug=20, untergang=timedelta(hours=23, minutes=59))
        assert g == [] and w["fahrt_grund"] == "nach Sonnenuntergang"

    def test_vor_sonnenaufgang_im_winter_offen(self, schatten):
        hass = _ausfuehrung(_zimmer(-5, 0, lx=DUNKEL, sonne="off"), pos=0, bezug=0)
        assert _fahrten(_lauf(schatten, hass)[1]) == [100]

    @pytest.mark.parametrize(("stunde", "fahrt"), [(23, []), (1, [100])])
    def test_untergang_zaehlt_im_ortsdatum(self, schatten, stunde, fahrt):
        """UTC+5: Untergang 20:00 Ortszeit = 15:00 UTC. 01:00 Ortszeit ist in UTC noch der Vortag."""
        tz = timezone(timedelta(hours=5))
        jetzt = datetime(2026, 7, 10, stunde, 0, tzinfo=tz)
        ziel = datetime(2026, 7, 11 if stunde == 23 else 10, 20, 0, tzinfo=tz)
        _, _, g = _fahre(schatten, 100, pos=20, bezug=20, jetzt=jetzt, oeffnung=(0, 30), untergang=ziel - jetzt)
        assert _fahrten(g) == fahrt

    def test_untergang_nach_mitternacht_utc(self, schatten):
        """UTC−6: Untergang 20:00 Ortszeit ist in UTC schon 02:00 Uhr am Folgetag."""
        jetzt = datetime(2026, 7, 10, 12, 0, tzinfo=timezone(timedelta(hours=-6)))
        assert _fahrten(_fahre(schatten, 100, pos=20, bezug=20, jetzt=jetzt, untergang=timedelta(hours=8))[2]) == [100]

    def test_ohne_next_setting_nicht_oeffnen(self, schatten):
        hass, e = _bereit(100, pos=20, bezug=20)
        zustand, attrs = hass.states["sun.sun"]
        hass.set("sun.sun", zustand, **{k: v for k, v in attrs.items() if k != "next_setting"})
        assert _lauf(schatten, hass, **e)[1] == []

    @pytest.mark.parametrize("aus", [{"oeffnung": (12, 1)}, {"untergang": timedelta(hours=23)}])
    def test_schliessen_geht_immer(self, schatten, aus):
        assert _fahrten(_fahre(schatten, 40, pos=100, **aus)[2]) == [40]

    # --- Erster Lauf -----------------------------------------------------------------
    def _neu(self, **aus):
        """Frisch angelegte Helfer: Nummern auf dem Minimum, Zeitpunkte auf 00:00 Uhr heute."""
        heute = JETZT.replace(hour=0).timestamp()
        hass, e = _bereit(0, **{"pos": 100, "bezug": -1, "vor": heute, "ausgang": 0, **aus})
        hass.set(B["schwelle_helfer"], "x", **_zeitpunkt(heute)).set(B["modus_warm_helfer"], "on")
        hass.seit(B["modus_warm_helfer"], JETZT - LANGE).set(B["temperatur_aussen"], "35.0")   # bliebe sonst warm
        return hass, e

    @pytest.mark.parametrize("automatik", ["on", "off"])
    def test_erster_lauf_setzt_alles_auf_keine(self, schatten, automatik):
        hass, e = self._neu(automatik=automatik)
        w, g = _lauf(schatten, hass, **e)
        assert w["fahrt_grund"] == "erster Lauf" and _fahrten(g) == []
        assert [hass.states[B[n]][0] for n in ("sonne_helfer", "modus_warm_helfer")] == ["off", "off"]
        assert [hass.fn_state_attr(B[n], "timestamp") for n in ("schwelle_helfer", "befehl_zeit_helfer")] == [0, 0]
        assert _zahl(hass, "befehl_position_helfer") == -1
        # Im nächsten Lauf beginnt die Verzögerung von vorn, der erste Lauf kommt nicht wieder.
        w = _lauf(schatten, hass, **e)[0]
        assert w["fahrt_grund"] != "erster Lauf" and w["sonne"] is False and w["gekreuzt"] == JETZT.timestamp()

    @pytest.mark.parametrize("aus", [
        {"bezug": 100}, {"vor": 0}, {"vor": JETZT.replace(hour=0, minute=1).timestamp()},
        {"vor": JETZT.replace(hour=0, second=1).timestamp()}, {"vor": JETZT.replace(hour=1).timestamp()}])
    def test_kein_erster_lauf(self, schatten, aus):
        hass, e = self._neu(**aus)
        assert _lauf(schatten, hass, **e)[0]["fahrt_grund"] != "erster Lauf"

    def test_kein_erster_lauf_mit_falsch_eingestelltem_helfer(self, schatten):
        hass, e = self._neu()
        hass.set(B["ausgangsposition_helfer"], "0.0", min=0.0, max=100.0, step=1.0)
        assert _lauf(schatten, hass, **e)[0]["fahrt_grund"] == "Helfer falsch eingestellt"
        assert hass.states[B["modus_warm_helfer"]][0] == "on"

    def test_erster_lauf_wartet_auf_alle_helfer(self, schatten):
        hass, e = self._neu()
        hass.set(B["sonne_helfer"], "unavailable")
        assert _lauf(schatten, hass, **e)[1] == []

    def test_befehl_in_der_zukunft_sperrt_nicht(self, schatten):
        """Uhr verstellt: sonst stünde die Automatik bis zu diesem Zeitpunkt."""
        assert _fahrten(_fahre(schatten, 0, pos=100, bezug=100, vor=-timedelta(hours=3))[2]) == [0]

    # --- Ablauf über mehrere Minuten --------------------------------------------------
    def test_tagesablauf(self, schatten):
        """Minute für Minute: eine Fahrt je Wechsel, keine Wiederholung, Abstand eingehalten."""
        hass, e = _bereit(20, pos=100)
        ende, fahrten = None, []
        for minute in range(120):
            hass.jetzt = JETZT + _min(minute)
            if ende is not None:       # Ende der Fahrt: Position kommt mit dem neuen Zustand
                hass.set(B["rollladen"], "open", current_position=ende).seit(B["rollladen"], hass.jetzt)
                ende = None
            if minute == 5:
                hass.set(RAUM, "off")          # Ziel 100, erst nach dem Abstand
            if minute == 60:
                hass.set(B["fensterkontakt"], "on").set(RAUM, "on")
            if minute == 75:
                hass.set(B["fensterkontakt"], "off")
            if minute == 90:
                hass.set(B["automatik"], "off")
            if minute == 91:
                hass.set(B["automatik"], "on").set(RAUM, "off")
            for ziel in _fahrten(_lauf(schatten, hass, **e)[1]):
                fahrten.append((minute, ziel))
                ende = ziel
        assert fahrten == [(0, 20), (20, 100), (75, 20), (95, 100)]
        assert _zahl(hass, "befehl_position_helfer") == _zahl(hass, "ausgangsposition_helfer") == 100


# --------------------------------------------------------------------------
# 4.3 Beschattung, Handbedienung und Fehlversuche
# --------------------------------------------------------------------------
HANDY = "0123456789abcdef0123456789abcdef"


def _hand(hass):
    return hass.fn_state_attr(B["handpause_helfer"], "timestamp")


def _vor(hass, dauer):
    return int((hass.jetzt - dauer).timestamp())


def _stelle(hass, pos):
    """Den Rollladen verstellen wie HA es meldet; gibt den Auslöser mit alter und neuer Position."""
    eid = B["rollladen"]
    vorher = hass.zustand(eid)
    hass.set(eid, "closed" if pos == 0 else "open", current_position=pos)
    if hass.states[eid][0] != vorher.state:
        hass.seit(eid, hass.jetzt)
    return {"id": "rollladen", "from_state": vorher, "to_state": hass.zustand(eid)}


def _lauf_mit(bp, hass, ausloeser=None, **eingaben):
    alle = {**B, **FENSTER, **TISCHMASSE, "raum_belegt": [RAUM], "schreibtisch_belegt": [TISCH], **eingaben}
    return fuehre_aus(bp, hass, alle, trigger=ausloeser or {"id": "minute"})


def _meldungen(gesendet):
    return [(dienst, d) for dienst, _, d in gesendet if dienst.startswith("notify.")]


def _spiele(bp, hass, minuten, ereignis=None, ab=0, **eingaben):
    """Minute für Minute; der Rollladen führt Befehle nicht aus. (Minute, Position) und Meldungen."""
    fahrten, meldungen = [], []
    for minute in range(ab, minuten):
        hass.jetzt = JETZT + _min(minute)
        ausloeser = ereignis(minute) if ereignis else None
        davor, seit = hass.states[B["rollladen"]], hass.geaendert[B["rollladen"]]
        gesendet = _lauf_mit(bp, hass, ausloeser, **eingaben)[1]
        hass.states[B["rollladen"]] = davor       # kein opening/closing: nichts angekommen
        hass.seit(B["rollladen"], seit)
        fahrten += [(minute, p) for p in _fahrten(gesendet)]
        meldungen += [(minute, *m) for m in _meldungen(gesendet)]
    return fahrten, meldungen


class TestBeschattungHand:
    """Baustein 4.3, Schritt 6, Punkt 5: Handbedienung, Handpause, nicht ausgeführte Befehle."""

    # --- Erkennen -----------------------------------------------------------------
    @pytest.mark.parametrize(("pos", "bezug", "hand"), [
        (100, 100, False), (96, 100, False), (95, 100, True), (80, 100, True), (79, 100, True), (0, 100, True),
        (44, 40, False), (45, 40, True), (100, 40, True)])
    def test_erkennt_abweichung_vom_letzten_befehl(self, schatten, pos, bezug, hand):
        hass, w, g = _fahre(schatten, 20, pos=pos, bezug=bezug, ausgang=bezug, eingaben={"fahrt_abstand": 240})
        assert _hand(hass) == (JETZT.timestamp() if hand else 0)
        assert (w["fahrt_grund"] == "Handpause") is hand
        if hand:
            assert _fahrten(g) == [] and _zahl(hass, "befehl_position_helfer") == bezug

    def test_beginn_setzt_die_ausgangsposition_auf_den_befehl(self, schatten):
        """Sonst sähe ein späteres Zurückstellen wie ein nicht ausgeführter Befehl aus."""
        hass, _, _ = _fahre(schatten, 100, pos=60, bezug=40, ausgang=100.2)
        assert _zahl(hass, "ausgangsposition_helfer") == 40
        hass.jetzt += _min(1)
        _lauf_mit(schatten, hass, _stelle(hass, 100))
        assert _hand(hass) == hass.jetzt.timestamp()
        hass.jetzt += _min(10)
        w, g = _lauf_mit(schatten, hass)
        assert w["fahrt_grund"] == "Handpause" and g == []

    def test_toleranz_eingabe_gilt(self, schatten):
        assert _hand(_fahre(schatten, 100, pos=93, bezug=100, eingaben={"toleranz": 8})[0]) == 0
        # Kleine Toleranz: 2 % neben dem bestätigten Befehl ist Hand, kein verlorener Befehl.
        assert _hand(_fahre(schatten, 100, pos=98, bezug=100, eingaben={"toleranz": 1})[0]) > 0

    @pytest.mark.parametrize("aus", [
        {"zustand": "closing"}, {"zustand": "unavailable"}, {"pos": None, "zustand": "open"},
        {"seit": timedelta(seconds=119)}, {"vor": timedelta(seconds=119)}])
    def test_nicht_waehrend_wartezeit_fahrt_oder_ausfall(self, schatten, aus):
        hass, _, g = _fahre(schatten, 100, **{"pos": 50, "bezug": 100, **aus})
        assert g == [] and _hand(hass) == 0

    def test_nach_wartezeit_und_rueckkehr(self, schatten):
        aus = {"seit": timedelta(seconds=120), "vor": timedelta(seconds=120)}
        assert _hand(_fahre(schatten, 100, pos=50, bezug=100, **aus)[0]) > 0

    def test_auch_bei_offenem_fenster(self, schatten):
        hass, w, _ = _fahre(schatten, 100, pos=50, bezug=100, fenster="on")
        assert _hand(hass) > 0 and w["fahrt_grund"] == "Handpause"

    def test_ohne_bezug_keine_handpause(self, schatten):
        hass, w, _ = _fahre(schatten, 50, pos=50, bezug=-1)
        assert w["hand_beginn"] is False and _hand(hass) == 0 and _zahl(hass, "befehl_position_helfer") == 50

    @pytest.mark.parametrize("aus", [{"pause": "on"}, {"automatik": "off"}])
    def test_in_der_pause_beginnt_keine(self, schatten, aus):
        hass, w, _ = _fahre(schatten, 100, pos=50, bezug=100, **aus)
        assert w["hand_beginn"] is False and _hand(hass) == 0

    def test_verstellen_in_der_wartezeit_beginnt_noch_keine(self, schatten):
        """Eine Positionsmeldung kurz nach dem Befehl kann auch die eigene Fahrt sein."""
        hass, e = _bereit(20, pos=100, bezug=20, ausgang=100, vor=_min(1))
        _lauf_mit(schatten, hass, _stelle(hass, 60), **e)
        assert _hand(hass) == 0

    # --- Ende: Höchstdauer der kurzen Pause -----------------------------------------
    @pytest.mark.parametrize(("pos", "minuten", "eingaben", "ende"), [
        (80, 119, {}, False), (80, 120, {}, True), (79, 120, {}, False), (79, 290, {}, False),
        (90, 6, {"handpause_kurz_stunden": 0.1}, True), (90, 5, {"handpause_kurz_stunden": 0.1}, False),
        (70, 120, {"handpause_lang_ab": 30}, True), (69, 120, {"handpause_lang_ab": 30}, False)])
    def test_kurze_pause_endet_nach_hoechstdauer(self, schatten, pos, minuten, eingaben, ende):
        hass = _ausfuehrung(_zimmer(raum="on"), pos=pos, bezug=100, hand=_min(minuten))
        _, g = _lauf_mit(schatten, hass, **eingaben)
        assert (_hand(hass) == 0) is ende and _fahrten(g) == ([100] if ende else [])

    @pytest.mark.parametrize(("pos", "ende"), [(40, True), (41, False), (60, False)])
    def test_kurz_oder_lang_auch_nach_oben(self, schatten, pos, ende):
        """Befohlen 20, von Hand weiter geöffnet."""
        hass = _ausfuehrung(_zimmer(raum="on"), pos=pos, bezug=20, hand=_min(150))
        _lauf_mit(schatten, hass)
        assert (_hand(hass) == 0) is ende

    def test_handpause_haelt_auch_die_tisch_fahrt_auf(self, schatten):
        hass, e = _bereit(100, tisch="on", pos=100, bezug=60, hand=_min(10))
        w, g = _lauf_mit(schatten, hass, **e, **_tisch_bei(45))
        assert w["tisch_fahrt"] is True and w["fahrt_grund"] == "Handpause" and _fahrten(g) == []

    def test_handpause_uebersteht_den_ha_start(self, schatten):
        hass = _ausfuehrung(_zimmer(raum="on"), pos=40, bezug=100, hand=_min(30))
        w, _ = _lauf_mit(schatten, hass, {"id": "start"})
        assert _hand(hass) == _vor(hass, _min(30)) and w["fahrt_grund"] == "Handpause"

    # --- Kein Ende während der Fahrt (Höchstdauer und Raum leer gleich) ---------------
    FAHRT_ENDE = pytest.mark.parametrize(("raum", "pos", "hand"), [
        ("on", 90, 121), ("off", 90, 60), ("off", 60, 60)], ids=["hoechstdauer", "leer_kurz", "leer_lang"])

    @staticmethod
    def _in_fahrt(raum, pos, hand, zustand):
        """Jemand verfährt ihn über HA; die Pause ist gerade abgelaufen."""
        return _ausfuehrung(_zimmer(raum=raum), pos=pos, bezug=100, hand=_min(hand), zustand=zustand,
                            seit=_min(0)).seit(RAUM, JETZT - LANGE)

    @pytest.mark.parametrize("zustand", ["opening", "closing"])
    @FAHRT_ENDE
    def test_endet_nicht_waehrend_der_fahrt(self, schatten, raum, pos, hand, zustand):
        """Sonst überführe die Automatik eine gerade erst gewählte Position."""
        hass = self._in_fahrt(raum, pos, hand, zustand)
        for sekunden in (0, 40):      # auch wenn die Fahrt länger dauert als die Wartezeit
            hass.jetzt = JETZT + timedelta(seconds=sekunden)
            _lauf_mit(schatten, hass, wartezeit=30)
            assert _hand(hass) == _vor(hass, _min(hand) + timedelta(seconds=sekunden))
            assert _zahl(hass, "befehl_position_helfer") == 100
        _lauf_mit(schatten, hass, _stelle(hass, 80), wartezeit=30)
        assert _hand(hass) == hass.jetzt.timestamp() and _zahl(hass, "befehl_position_helfer") == 100

    @FAHRT_ENDE
    def test_position_kommt_erst_nach_dem_ende_der_fahrt(self, schatten, raum, pos, hand):
        """Erst „open“ mit der alten Position, die neue in einer zweiten Meldung."""
        hass = self._in_fahrt(raum, pos, hand, "closing")
        hass.jetzt += _min(1)
        _lauf_mit(schatten, hass, _stelle(hass, pos))
        assert _hand(hass) > 0 and _zahl(hass, "befehl_position_helfer") == 100
        hass.jetzt += _min(1)
        _lauf_mit(schatten, hass, _stelle(hass, 80))
        assert _hand(hass) == hass.jetzt.timestamp() and _zahl(hass, "befehl_position_helfer") == 100

    @pytest.mark.parametrize(("eingaben", "sekunden", "ende"), [
        ({}, 119, False), ({}, 120, True), ({"wartezeit": 30}, 29, False), ({"wartezeit": 30}, 30, True)])
    @FAHRT_ENDE
    def test_endet_nach_fahrt_und_wartezeit(self, schatten, raum, pos, hand, eingaben, sekunden, ende):
        """Blieb die Position gleich, endet sie dann ohne weiteres Verstellen."""
        hass = self._in_fahrt(raum, pos, hand, "closing")
        _stelle(hass, pos)
        hass.jetzt += timedelta(seconds=sekunden)
        _lauf_mit(schatten, hass, **eingaben)
        assert (_hand(hass) == 0) is ende

    @pytest.mark.parametrize("zustand", ["opening", "closing"])
    def test_oeffnungszeit_beendet_auch_waehrend_der_fahrt(self, schatten, zustand):
        hass = _ausfuehrung(_zimmer(raum="on"), pos=60, bezug=100, hand=_min(1), zustand=zustand, oeffnung=(12, 0))
        _lauf_mit(schatten, hass)
        assert (_hand(hass), _zahl(hass, "befehl_position_helfer")) == (0, -1)

    # --- Ende: Raum leer --------------------------------------------------------------
    @pytest.mark.parametrize(("raum_seit", "hand", "eingaben", "ende"), [
        (30, 60, {}, True), (29, 60, {}, False), (60, 29, {}, False), (60, 30, {}, True),
        (3, 60, {"raum_leer_minuten": 3}, True), (2, 60, {"raum_leer_minuten": 3}, False)])
    @pytest.mark.parametrize("pos", [90, 40])
    def test_endet_wenn_der_raum_leer_ist(self, schatten, pos, raum_seit, hand, eingaben, ende):
        """Frühestens ab dem Verstellen, für kurze und lange Pause gleich."""
        hass = _ausfuehrung(_zimmer(), pos=pos, bezug=100, hand=_min(hand)).seit(RAUM, JETZT - _min(raum_seit))
        _lauf_mit(schatten, hass, **eingaben)
        assert (_hand(hass) == 0) is ende

    @pytest.mark.parametrize("raum", ["on", "unavailable", "unknown"])
    def test_raum_belegt_oder_unbekannt_beendet_nicht(self, schatten, raum):
        hass = _ausfuehrung(_zimmer(raum=raum), pos=40, bezug=100, hand=_min(100)).seit(RAUM, JETZT - LANGE)
        _lauf_mit(schatten, hass)
        assert _hand(hass) > 0

    def test_ohne_raumsensor_beendet_leer_nichts(self, schatten):
        hass = _ausfuehrung(_zimmer(), pos=40, bezug=100, hand=_min(100))
        _lauf_mit(schatten, hass, raum_belegt=[])
        assert _hand(hass) > 0

    @pytest.mark.parametrize(("zweiter", "ende"), [(29, False), (30, True)])
    @pytest.mark.parametrize("reihenfolge", [1, -1])
    def test_mehrere_raumsensoren_der_letzte_zaehlt(self, schatten, zweiter, ende, reihenfolge):
        hass = _ausfuehrung(_zimmer(), pos=40, bezug=100, hand=_min(100)).seit(RAUM, JETZT - LANGE)
        hass.set("binary_sensor.t_raum2", "off").seit("binary_sensor.t_raum2", JETZT - _min(zweiter))
        _lauf_mit(schatten, hass, raum_belegt=[RAUM, "binary_sensor.t_raum2"][::reihenfolge])
        assert (_hand(hass) == 0) is ende

    # --- Ende: Öffnungszeit -------------------------------------------------------------
    @pytest.mark.parametrize(("oeffnung", "hand", "ende"), [
        ((12, 0), _min(1), True),                         # genau jetzt
        ((12, 1), timedelta(hours=10), False),            # heute noch nicht, gestern war vor der Handpause
        ((12, 1), timedelta(hours=24), True),             # seit gestern 12:00, um 12:01 war Öffnungszeit
        ((12, 1), timedelta(hours=23, minutes=59), False),
        ((7, 0), timedelta(hours=5), False), ((7, 0), timedelta(hours=5, seconds=1), True)])
    @pytest.mark.parametrize("pos", [40, 90])
    def test_endet_spaetestens_zur_oeffnungszeit(self, schatten, pos, oeffnung, hand, ende):
        hass = _ausfuehrung(_zimmer(raum="on"), pos=pos, bezug=100, hand=hand, oeffnung=oeffnung)
        _lauf_mit(schatten, hass, handpause_kurz_stunden=24)
        if pos == 90 and hand >= timedelta(hours=24):
            ende = True
        assert (_hand(hass) == 0) is ende

    def test_oeffnungszeit_im_ortsdatum(self, schatten):
        """UTC+5, 01:00 Uhr: Die letzte Öffnungszeit war gestern 07:00 Ortszeit, nicht heute."""
        tz = timezone(timedelta(hours=5))
        hass = _zimmer(raum="on")
        hass.jetzt = datetime(2026, 7, 10, 1, 0, tzinfo=tz)
        _ausfuehrung(hass, pos=40, bezug=100, hand=timedelta(hours=17))
        _lauf_mit(schatten, hass)
        assert _hand(hass) > 0
        _ausfuehrung(hass, pos=40, bezug=100, hand=timedelta(hours=18, seconds=1))
        _lauf_mit(schatten, hass)
        assert _hand(hass) == 0
        # In UTC ist es noch der Vortag: Öffnungszeit 00:30 war trotzdem gerade eben.
        _ausfuehrung(hass, pos=40, bezug=100, hand=timedelta(hours=2), oeffnung=(0, 30))
        _lauf_mit(schatten, hass)
        assert _hand(hass) == 0

    @pytest.mark.parametrize(("jetzt", "vorher"), [
        ((2026, 3, 29, 6, 0), 22), ((2026, 10, 25, 6, 0), 24)])     # Tag mit 23 bzw. 25 Stunden
    def test_oeffnungszeit_ueber_die_zeitumstellung(self, schatten, jetzt, vorher):
        """Gestern 07:00 Uhr Ortszeit, nicht 24 h vor heute 07:00."""
        hass = _zimmer(raum="on")
        hass.jetzt = datetime(*jetzt, tzinfo=ZoneInfo("Europe/Oslo"))
        for sekunden, ende in [(0, False), (1, True)]:
            beginn = datetime.fromtimestamp(
                hass.jetzt.timestamp() - vorher * 3600 - sekunden, timezone.utc).timestamp()
            _ausfuehrung(hass, pos=40, bezug=100)
            hass.set(B["handpause_helfer"], "x", **_zeitpunkt(beginn))
            _lauf_mit(schatten, hass)
            assert (_hand(hass) == 0) is ende, sekunden

    # --- Ende: zurückgestellt -------------------------------------------------------------
    @pytest.mark.parametrize(("pos", "ende"), [(96, True), (100, True), (95, False)])
    def test_zurueckstellen_beendet_sofort_und_behaelt_den_bezug(self, schatten, pos, ende):
        hass = _ausfuehrung(_zimmer(raum="on"), pos=60, bezug=100, hand=_min(1), seit=_min(1))
        w, g = _lauf_mit(schatten, hass, _stelle(hass, pos))
        assert (_hand(hass) == 0) is ende and _zahl(hass, "befehl_position_helfer") == 100
        assert _fahrten(g) == [] and (w["fahrt_grund"] == "am Ziel") is ende

    # --- Neuer Bezug am Ende -------------------------------------------------------------
    def test_ende_macht_die_position_zum_bezug(self, schatten):
        hass = _ausfuehrung(_zimmer(raum="on"), pos=90, bezug=100, hand=_min(120), fenster="on")
        _lauf_mit(schatten, hass)
        assert (_zahl(hass, "befehl_position_helfer"), _zahl(hass, "ausgangsposition_helfer")) == (90, 90)
        hass.jetzt += _min(1)
        _lauf_mit(schatten, hass)
        assert _hand(hass) == 0, "keine neue Handpause"

    def test_ende_mit_fahrt_im_selben_lauf(self, schatten):
        hass = _ausfuehrung(_zimmer(raum="on"), pos=90, bezug=100, hand=_min(120))
        _, g = _lauf_mit(schatten, hass)
        assert _fahrten(g) == [100]
        assert (_zahl(hass, "befehl_position_helfer"), _zahl(hass, "ausgangsposition_helfer")) == (100, 90)

    def test_ohne_bezug_endet_die_handpause(self, schatten):
        """Kommt nur vor, wenn jemand die Helfer ändert: ohne Bezug gibt es keine Abweichung."""
        hass = _ausfuehrung(_zimmer(raum="on"), pos=60, bezug=-1, hand=_min(5), fenster="on")
        _lauf_mit(schatten, hass)
        assert (_hand(hass), _zahl(hass, "befehl_position_helfer")) == (0, 60)

    def test_kurze_pause_ohne_position_laeuft_weiter(self, schatten):
        """Ohne Position ist kurz oder lang nicht zu unterscheiden."""
        hass = _ausfuehrung(_zimmer(raum="on"), pos=None, zustand="unavailable", bezug=100, hand=_min(150))
        _lauf_mit(schatten, hass)
        assert _hand(hass) > 0

    @pytest.mark.parametrize(("zustand", "oeffnung"), [
        ("unavailable", (7, 0)), ("unavailable", (11, 30)), ("opening", (11, 30))])
    def test_ende_ohne_sichere_position(self, schatten, zustand, oeffnung):
        """Erst die erste sichere Position danach ist der Bezug (Ende durch Raum leer oder Öffnungszeit)."""
        hass = _ausfuehrung(_zimmer(), pos=60, bezug=100, hand=_min(60), zustand=zustand,
                            oeffnung=oeffnung).seit(RAUM, JETZT - LANGE)
        _lauf_mit(schatten, hass)
        assert (_hand(hass), _zahl(hass, "befehl_position_helfer")) == (0, -1)
        hass.set(B["rollladen"], "open", current_position=60).seit(B["rollladen"], hass.jetzt)
        hass.set(B["fensterkontakt"], "on")
        hass.jetzt += _min(1)
        _lauf_mit(schatten, hass)
        assert _zahl(hass, "befehl_position_helfer") == -1
        hass.jetzt += _min(1)
        _lauf_mit(schatten, hass)
        assert (_hand(hass), _zahl(hass, "befehl_position_helfer")) == (0, 60)

    @pytest.mark.parametrize("aus", [{"pause": "on"}, {"automatik": "off"}])
    @pytest.mark.parametrize("zustand", ["open", "opening", "closing"])
    def test_pause_beendet_die_handpause(self, schatten, zustand, aus):
        """Sofort, auch während der Fahrt."""
        hass = _ausfuehrung(_zimmer(raum="on"), pos=40, bezug=100, hand=_min(5), zustand=zustand, **aus)
        w, _ = _lauf_mit(schatten, hass)
        assert (_hand(hass), _zahl(hass, "befehl_position_helfer"), w["fahrt_grund"]) == (0, -1, "pausiert")

    # --- Erneutes Verstellen ----------------------------------------------------------------
    @pytest.mark.parametrize(("alt", "neu", "neustart"), [
        (60, 63, True), (60, 57, True), (60, 62, False), (60, 58, False), (60, 60, False)])
    def test_erneutes_verstellen_startet_die_zeit_neu(self, schatten, alt, neu, neustart):
        hass = _ausfuehrung(_zimmer(raum="on"), pos=alt, bezug=100, hand=_min(30))
        _lauf_mit(schatten, hass, _stelle(hass, neu))
        assert _hand(hass) == (JETZT.timestamp() if neustart else _vor(hass, _min(30)))

    def test_erneutes_verstellen_auch_in_der_wartezeit(self, schatten):
        """Von ganz zu auf 40: Der Zustand wechselt, last_changed ist frisch."""
        hass = _ausfuehrung(_zimmer(raum="on"), pos=0, bezug=100, hand=_min(30))
        w, _ = _lauf_mit(schatten, hass, _stelle(hass, 40))
        assert w["wartet"] is True and _hand(hass) == JETZT.timestamp()

    def test_erneutes_verstellen_vor_dem_ablauf_verlaengert(self, schatten):
        hass = _ausfuehrung(_zimmer(raum="on"), pos=90, bezug=100, hand=_min(120))
        _lauf_mit(schatten, hass, _stelle(hass, 85))
        assert _hand(hass) == JETZT.timestamp()

    def test_art_nach_der_neuen_abweichung(self, schatten):
        hass = _ausfuehrung(_zimmer(raum="on"), pos=40, bezug=100, hand=_min(30))
        _lauf_mit(schatten, hass, _stelle(hass, 90))
        hass.jetzt += _min(119)
        _lauf_mit(schatten, hass)
        assert _hand(hass) > 0
        hass.jetzt += _min(1)
        _lauf_mit(schatten, hass)
        assert _hand(hass) == 0

    @pytest.mark.parametrize("ausloeser", ["minute", "raum"])
    def test_andere_ausloeser_verlaengern_nicht(self, schatten, ausloeser):
        """Auch wenn ihr Auslöser alte und neue Zustände mitbringt."""
        hass = _ausfuehrung(_zimmer(raum="on"), pos=60, bezug=100, hand=_min(30))
        t = {**_stelle(hass, 40), "id": ausloeser}
        _lauf_mit(schatten, hass, t)
        assert _hand(hass) == _vor(hass, _min(30))

    @pytest.mark.parametrize("weg", ["unavailable", "unknown"])
    def test_ausfall_und_rueckkehr_verlaengern_nicht(self, schatten, weg):
        """Auch wenn in dieser Zeit verstellt wurde: Eine der beiden Positionen fehlt."""
        hass = _ausfuehrung(_zimmer(raum="on"), pos=60, bezug=100, hand=_min(30))
        eid, soll = B["rollladen"], _vor(hass, _min(30))
        vorher = hass.zustand(eid)
        hass.set(eid, weg).seit(eid, hass.jetzt)
        _lauf_mit(schatten, hass, {"id": "rollladen", "from_state": vorher, "to_state": hass.zustand(eid)})
        assert _hand(hass) == soll
        _lauf_mit(schatten, hass, _stelle(hass, 40))
        assert _hand(hass) == soll

    @pytest.mark.parametrize("fehlt", ["from_state", "to_state", "position"])
    def test_ausloeser_ohne_alte_oder_neue_position(self, schatten, fehlt):
        hass = _ausfuehrung(_zimmer(raum="on"), pos=60, bezug=100, hand=_min(30))
        t = _stelle(hass, 40)
        if fehlt == "position":
            del t["from_state"].attributes["current_position"]
        else:
            t[fehlt] = None
        _lauf_mit(schatten, hass, t)
        assert _hand(hass) == _vor(hass, _min(30))

    # --- Helfer -------------------------------------------------------------------------------
    @pytest.mark.parametrize("wert", ["unavailable", "unknown", None])
    def test_handpause_helfer_ohne_wert(self, schatten, wert):
        hass, e = _bereit(0, pos=100)
        if wert is None:
            del hass.states[B["handpause_helfer"]]
        else:
            hass.set(B["handpause_helfer"], wert, **_zeitpunkt(0))
        w, g = _lauf(schatten, hass, **e)
        assert g == [] and w["fahrt_grund"] == "Helfer ohne Wert"

    @pytest.mark.parametrize("feld", ["has_date", "has_time"])
    def test_handpause_helfer_braucht_datum_und_uhrzeit(self, schatten, feld):
        hass, e = _bereit(0, pos=100)
        hass.set(B["handpause_helfer"], "x", **{**_zeitpunkt(0), feld: False})
        assert _lauf(schatten, hass, **e)[0]["fahrt_grund"] == "Helfer ohne Wert"

    def test_erster_lauf_setzt_auch_die_handpause(self, schatten):
        heute = JETZT.replace(hour=0)
        hass, e = _bereit(0, pos=100, bezug=-1, vor=heute.timestamp(), ausgang=0, hand=JETZT - heute)
        assert _lauf(schatten, hass, **e)[0]["fahrt_grund"] == "erster Lauf" and _hand(hass) == 0

    @pytest.mark.parametrize("automatik", ["on", "off"])
    def test_neuer_helfer_in_bestehender_einrichtung(self, schatten, automatik):
        """Neu angelegt steht er auf heute 00:00: keine Handpause daraus machen."""
        hass, e = _bereit(100, pos=100, bezug=100, automatik=automatik, hand=timedelta(hours=12))
        _lauf(schatten, hass, **e)
        assert _hand(hass) == 0

    def test_zeitpunkt_in_der_zukunft_beginnt_neu(self, schatten):
        hass = _ausfuehrung(_zimmer(raum="on"), pos=40, bezug=100, hand=-timedelta(days=3))
        _lauf_mit(schatten, hass)
        assert _hand(hass) == JETZT.timestamp()

    def test_ruhe_in_der_handpause_schreibt_nichts(self, schatten):
        hass = _ausfuehrung(_zimmer(raum="on"), pos=40, bezug=100, hand=_min(30))
        assert _lauf_mit(schatten, hass)[1] == []

    # --- Nicht ausgeführt -------------------------------------------------------------------------
    @pytest.mark.parametrize(("pos", "art"), [
        (100, "verloren"), (98, "verloren"), (97, "hand"), (70, "hand"), (44, "fertig")])
    def test_nicht_ausgefuehrt_oder_hand(self, schatten, pos, art):
        """Befohlen 40 aus 100, Wartezeit um."""
        hass, w, g = _fahre(schatten, 40, pos=pos, bezug=40, ausgang=100, vor=_min(3))
        assert w["nicht_ausgefuehrt"] is (art == "verloren") and (_hand(hass) > 0) is (art == "hand")
        assert _fahrten(g) == [] and (w["fahrt_grund"] == "neuer Versuch wartet") is (art == "verloren")

    @pytest.mark.parametrize("aus", [
        {"pos": 98, "bezug": 100, "ausgang": 98},                        # unter 5 %: gilt als ausgeführt
        {"pos": 100, "bezug": 40, "ausgang": 100, "hand": _min(5)}])     # Handpause geht vor
    def test_nicht_verloren_wenn_bestaetigt_oder_handpause(self, schatten, aus):
        w = _fahre(schatten, 100, vor=_min(6), **aus)[1]
        assert w["nicht_ausgefuehrt"] is False

    def test_nicht_ausgefuehrt_beim_oeffnen(self, schatten):
        w = _fahre(schatten, 100, pos=22, bezug=100, ausgang=20, vor=_min(3))[1]
        assert w["nicht_ausgefuehrt"] is True

    @pytest.mark.parametrize(("sekunden", "eingaben", "fahrt"), [
        (299, {}, []), (300, {}, [40]), (120, {"versuch_abstand": 2}, [40]), (300, {"versuch_abstand": 6}, [])])
    def test_neuer_versuch_nach_versuch_abstand(self, schatten, sekunden, eingaben, fahrt):
        """Der Fahrt-Abstand (20 min) gilt dafür nicht."""
        hass, _, g = _fahre(schatten, 40, pos=100, bezug=40, ausgang=100, vor=timedelta(seconds=sekunden),
                            eingaben=eingaben)
        assert _fahrten(g) == fahrt and _zahl(hass, "ausgangsposition_helfer") == (100.1 if fahrt else 100)

    def test_neuer_versuch_auch_fuer_den_tisch(self, schatten):
        hass, e = _bereit(100, tisch="on", pos=60, bezug=45, ausgang=60, vor=_min(6))
        assert _fahrten(_lauf(schatten, hass, **e, **_tisch_bei(45), tisch_abstand=30)[1]) == [45]

    def test_versuch_abstand_gilt_auch_wenn_der_tisch_abstand_kuerzer_ist(self, schatten):
        hass, e = _bereit(100, tisch="on", pos=60, bezug=45, ausgang=60, vor=_min(6))
        w, g = _lauf(schatten, hass, **e, **_tisch_bei(45), tisch_abstand=5, versuch_abstand=10)
        assert _fahrten(g) == [] and w["fahrt_grund"] == "neuer Versuch wartet"

    @pytest.mark.parametrize(("ziel", "grund"), [(85, "Änderung zu klein"), (100, "am Ziel"), (60, "Fahrt")])
    def test_neuer_versuch_auf_das_aktuelle_ziel(self, schatten, ziel, grund):
        """Die Mindeständerung gilt weiter; ohne Fahrt bleibt der Zähler stehen."""
        hass, w, g = _fahre(schatten, ziel, pos=100, bezug=40, ausgang=100.1, vor=_min(6))
        assert w["fahrt_grund"] == grund and _fahrten(g) == ([ziel] if grund == "Fahrt" else [])
        assert _zahl(hass, "ausgangsposition_helfer") == (100.2 if grund == "Fahrt" else 100.1)

    def test_neuer_versuch_oeffnet_nicht_vor_der_oeffnungszeit(self, schatten):
        w = _fahre(schatten, 100, pos=20, bezug=100, ausgang=20, vor=_min(6), oeffnung=(12, 1))[1]
        assert w["fahrt_grund"] == "vor der Öffnungszeit"

    def test_neuer_versuch_oeffnet_nicht_nach_sonnenuntergang(self, schatten):
        w = _fahre(schatten, 100, pos=20, bezug=100, ausgang=20, vor=_min(6), untergang=timedelta(hours=20))[1]
        assert w["fahrt_grund"] == "nach Sonnenuntergang"

    def test_neuer_versuch_nicht_bei_offenem_fenster(self, schatten):
        hass, w, g = _fahre(schatten, 20, pos=100, bezug=20, ausgang=100, vor=_min(6), fenster="on")
        assert w["fahrt_grund"] == "Fenster offen" and _fahrten(g) == []
        assert _zahl(hass, "ausgangsposition_helfer") == 100

    def test_ausgangsposition_bleibt_die_des_ersten_versuchs(self, schatten):
        """Sonst wanderte sie bei jedem Versuch um bis zu 2 % mit."""
        hass, _, g = _fahre(schatten, 40, pos=98, bezug=40, ausgang=100, vor=_min(6))
        assert _fahrten(g) == [40] and _zahl(hass, "ausgangsposition_helfer") == 100.1

    def test_ausgefuehrter_befehl_setzt_den_zaehler_zurueck(self, schatten):
        hass, _, _ = _fahre(schatten, 40, pos=40, bezug=40, ausgang=100.2, vor=_min(1))
        assert _zahl(hass, "ausgangsposition_helfer") == 40

    # --- Stopp und Meldung ---------------------------------------------------------------------------
    def _klemmt(self, **aus):
        hass, e = _bereit(20, pos=100, **aus)
        hass.geraet(HANDY, name="Pixel 1", name_by_user="Mein Handy")
        return hass, e

    def test_drei_versuche_dann_stopp_und_eine_meldung(self, schatten):
        hass, e = self._klemmt()
        fahrten, meldungen = _spiele(schatten, hass, 200, empfaenger=[HANDY], **e)
        assert fahrten == [(0, 20), (5, 20), (10, 20)]
        assert meldungen == [(12, "notify.mobile_app_pixel_1", {
            "title": "🪟 Rollladen reagiert nicht",
            "message": "Der Rollladen am Dachfenster hat 3 Befehle nicht ausgeführt. Die Automatik versucht es "
                       "ab der nächsten Öffnungszeit wieder oder sobald er sich bewegt.",
            "data": {"tag": "cover_t_rollladen", "priority": "high", "ttl": 0,
                     "push": {"interruption-level": "time-sensitive"}}})]
        assert _zahl(hass, "ausgangsposition_helfer") == 100.3 and _hand(hass) == 0

    @pytest.mark.parametrize("empfaenger", [[], "", None, "ohne"])
    def test_stopp_auch_ohne_empfaenger(self, schatten, empfaenger):
        """Optional (entschieden 30.12.2026): keine Meldung, aber derselbe Stopp und Grund."""
        hass, e = self._klemmt()
        if empfaenger != "ohne":
            e = {**e, "empfaenger": empfaenger}
        fahrten, meldungen = _spiele(schatten, hass, 60, **e)
        assert fahrten == [(0, 20), (5, 20), (10, 20)] and meldungen == []
        assert _zahl(hass, "ausgangsposition_helfer") == 100.3
        assert _lauf_mit(schatten, hass, **e)[0]["fahrt_grund"] == "Stopp nach 3 Versuchen"

    @pytest.mark.parametrize(("pos", "bezug", "ziel"), [(100, 20, 0), (100, 20, 60), (20, 100, 100), (60, 100, 0)])
    @pytest.mark.parametrize("anlass", ["minute", "start"])
    def test_stopp_gilt_fuer_jedes_ziel(self, schatten, pos, bezug, ziel, anlass):
        """Auch bei anderem Ziel, beim Öffnen und nach einem Neustart von HA."""
        hass, w, g = _fahre(schatten, ziel, pos=pos, bezug=bezug, ausgang=pos + 0.3, anlass=anlass)
        assert w["fahrt_grund"] == "Stopp nach 3 Versuchen" and _fahrten(g) == []
        assert _zahl(hass, "ausgangsposition_helfer") == pos + 0.3

    def test_stopp_und_meldung_auch_bei_offenem_fenster(self, schatten):
        """Der dritte Versuch ist gesendet und gescheitert; das Fenster ändert daran nichts."""
        hass, e = self._klemmt(bezug=20, ausgang=100.2, vor=_min(2), fenster="on")
        _, g = _lauf_mit(schatten, hass, empfaenger=[HANDY], **e)
        assert len(_meldungen(g)) == 1 and _zahl(hass, "ausgangsposition_helfer") == 100.3

    def test_mehrere_empfaenger_unbekannte_uebersprungen(self, schatten):
        hass, e = self._klemmt()
        hass.geraet("zwei", name="Tablet")
        _, meldungen = _spiele(schatten, hass, 20, empfaenger=[HANDY, "gibt_es_nicht", "zwei"], **e)
        assert [m[1] for m in meldungen] == ["notify.mobile_app_pixel_1", "notify.mobile_app_tablet"]
        hass, e = self._klemmt()
        assert len(_spiele(schatten, hass, 20, empfaenger=HANDY, **e)[1]) == 1, "einzelner Text"

    def test_zaehler_steht_vor_der_meldung(self, schatten):
        """Scheitert die Meldung, kommt keine zweite."""
        hass, e = self._klemmt(bezug=20, ausgang=100.2, vor=_min(2))
        w, g = _lauf_mit(schatten, hass, empfaenger=[HANDY], **e)
        assert w["fahrt_grund"] == "Stopp nach 3 Versuchen"
        assert [d for d, _, _ in g] == ["input_number.set_value", "notify.mobile_app_pixel_1"]

    @pytest.mark.parametrize("name", ["pause", "handpause_helfer"])
    def test_kein_stopp_und_keine_meldung_ohne_helfer(self, schatten, name):
        hass, e = self._klemmt(bezug=20, ausgang=100.2, vor=_min(2))
        hass.set(B[name], "unavailable")
        assert _lauf_mit(schatten, hass, empfaenger=[HANDY], **e)[1] == []

    @pytest.mark.parametrize(("pos", "ausgang"), [(40, 100), (100, 100.2)])
    @pytest.mark.parametrize("wie", ["ohne Wert", "falsch eingestellt"])
    def test_mit_unbrauchbarem_helfer_weder_handpause_noch_stopp(self, schatten, pos, ausgang, wie):
        """Sonst käme die Meldung jede Minute, weil der Zähler nicht gespeichert wird."""
        hass, e = _bereit(20, pos=pos, bezug=20, ausgang=ausgang, vor=_min(6))
        hass.geraet(HANDY, name="Pixel 1")
        if wie == "ohne Wert":
            hass.set(B["automatik"], "unavailable")
        else:
            hass.set(B["ausgangsposition_helfer"], str(float(ausgang)), min=0.0, max=101.0, step=1.0)
        assert _lauf_mit(schatten, hass, empfaenger=[HANDY], **e)[1] == []

    @pytest.mark.parametrize("aus", [{"pause": "on"}, {"automatik": "off"}, {"zustand": "closing"}])
    def test_keine_meldung_in_pause_oder_fahrt(self, schatten, aus):
        hass, e = self._klemmt(bezug=20, ausgang=100.2, vor=_min(3), seit=_min(3), **aus)
        w, g = _lauf_mit(schatten, hass, empfaenger=[HANDY], **e)
        assert _meldungen(g) == [] and w["nicht_ausgefuehrt"] is False

    def test_nicht_verfuegbar_wird_nicht_gezaehlt(self, schatten):
        hass, e = self._klemmt(bezug=20, ausgang=100.2, vor=_min(1))

        def ereignis(minute):
            if minute == 0:
                hass.set(B["rollladen"], "unavailable")
            if minute == 30:
                hass.set(B["rollladen"], "open", current_position=100).seit(B["rollladen"], hass.jetzt)
        fahrten, meldungen = _spiele(schatten, hass, 60, ereignis, empfaenger=[HANDY], **e)
        assert fahrten == [] and [m[0] for m in meldungen] == [32], "erst nach der Wartezeit ab der Rückkehr"

    def test_rueckkehr_an_derselben_position_gibt_nicht_frei(self, schatten):
        hass, e = self._klemmt(bezug=20, ausgang=100.3, vor=_min(30))

        def ereignis(minute):
            if minute == 5:
                hass.set(B["rollladen"], "unavailable")
            if minute == 10:
                hass.set(B["rollladen"], "open", current_position=100).seit(B["rollladen"], hass.jetzt)
        assert _spiele(schatten, hass, 60, ereignis, empfaenger=[HANDY], **e) == ([], [])

    @pytest.mark.parametrize(("pos", "ausgang", "hand"), [
        (98, 100.3, False), (97, 20, True), (60, 20, True), (22, 20, False)])
    def test_andere_position_gibt_frei(self, schatten, pos, ausgang, hand):
        """Danach wie jede Position bewertet: ausgeführt oder Hand. Zähler wieder 0."""
        hass, e = self._klemmt(bezug=20, ausgang=100.3, vor=_min(30))
        _lauf_mit(schatten, hass, _stelle(hass, pos), **e)
        assert _zahl(hass, "ausgangsposition_helfer") == ausgang and (_hand(hass) > 0) is hand

    @pytest.mark.parametrize("schalter", ["pause", "automatik"])
    def test_ende_einer_pause_gibt_frei(self, schatten, schalter):
        hass, e = self._klemmt(bezug=20, ausgang=100.3, vor=_min(30))
        hass.set(B[schalter], "on" if schalter == "pause" else "off")
        _lauf_mit(schatten, hass, **e)
        hass.set(B[schalter], "off" if schalter == "pause" else "on")
        hass.jetzt += _min(1)
        w, g = _lauf_mit(schatten, hass, **e)
        assert _fahrten(g) == [20] and _zahl(hass, "ausgangsposition_helfer") == 100

    def test_oeffnungszeit_gibt_frei_mit_drei_neuen_versuchen(self, schatten):
        hass, e = self._klemmt(oeffnung=(13, 0))
        fahrten, meldungen = _spiele(schatten, hass, 200, empfaenger=[HANDY], **e)
        assert [m for m, _ in fahrten] == [0, 5, 10, 60, 65, 70]
        assert [m[0] for m in meldungen] == [12, 72]

    def test_oeffnungszeit_gibt_auch_ohne_position_frei(self, schatten):
        """Zur Öffnungszeit nicht verfügbar: Die erste Position danach ist der Bezug."""
        hass, e = self._klemmt(bezug=20, ausgang=100.3, vor=timedelta(hours=6), zustand="unavailable")
        _lauf_mit(schatten, hass, **e)
        assert _zahl(hass, "befehl_position_helfer") == -1
        hass.set(B["rollladen"], "open", current_position=100).seit(B["rollladen"], hass.jetzt)
        hass.jetzt += _min(2)
        assert _fahrten(_lauf_mit(schatten, hass, **e)[1]) == [20]
        assert _zahl(hass, "ausgangsposition_helfer") == 100

    def test_oeffnungszeit_laesst_laufende_versuche_weiterzaehlen(self, schatten):
        """Frei wird nur der Stopp; ein Zähler unter 3 bleibt."""
        hass, e = self._klemmt(oeffnung=(12, 7))
        fahrten, meldungen = _spiele(schatten, hass, 60, empfaenger=[HANDY], **e)
        assert [m for m, _ in fahrten] == [0, 5, 10] and [m[0] for m in meldungen] == [12]

    # --- Ganze Abläufe -------------------------------------------------------------------------------
    def test_ablauf_hand_kurz_dann_uebernimmt_die_automatik(self, schatten):
        hass, e = _bereit(20, pos=20)

        def ereignis(minute):
            if minute == 10:
                return _stelle(hass, 35)
            if minute == 40:
                return _stelle(hass, 30)
            return None
        fahrten, _ = _spiele(schatten, hass, 170, ereignis, fahrt_aenderung=10, **e)
        assert fahrten[0] == (160, 20), "2 h ab dem zweiten Verstellen"

    def test_ablauf_automatik_aus_an_uebernimmt_sofort(self, schatten):
        hass, e = _bereit(20, pos=60, bezug=20, hand=_min(5))
        hass.set(B["automatik"], "off")
        _lauf_mit(schatten, hass, **e)
        hass.set(B["automatik"], "on")
        assert _fahrten(_lauf_mit(schatten, hass, **e)[1]) == [20]


ABEND = JETZT.replace(hour=22)
MORGEN = JETZT.replace(hour=7)
NACH_UNTERGANG = timedelta(hours=18)


def _ts(hass, name):
    return hass.states[B[name]][1]["timestamp"]


def _angekommen(hass, pos=None):
    """Der Rollladen hat den letzten Befehl ausgeführt (oder steht auf ``pos``)."""
    return _stelle(hass, int(_zahl(hass, "befehl_position_helfer")) if pos is None else pos)


class TestBeschattungNacht:
    """Baustein 4.3, Schritt 6, Punkt 4: Nachtmodus."""

    @staticmethod
    def _abend(bp, pos=100, bezug=None, ziel=100, nacht_seit=_min(0), jetzt=ABEND, eingaben=None, **aus):
        return _fahre(bp, ziel, eingaben, **{
            "jetzt": jetzt, "pos": pos, "bezug": pos if bezug is None else bezug, "nacht": "on",
            "nacht_seit": nacht_seit, "untergang": NACH_UNTERGANG, **aus})

    @pytest.mark.parametrize(("pos", "bezug", "vor"), [(100, 100, 300), (100, 0, 300), (3, 3, 3), (40, 40, 3)])
    def test_schliesst_ohne_mindestaenderung_und_abstand(self, schatten, pos, bezug, vor):
        hass, w, g = self._abend(schatten, pos, bezug, vor=_min(vor))
        assert _fahrten(g) == [0] and w["fahrt_grund"] == "Fahrt"
        assert (_zahl(hass, "befehl_position_helfer"), _zahl(hass, "ausgangsposition_helfer")) == (0, pos)
        assert _ts(hass, "nacht_erledigt_helfer") == 0, "erst wenn bestätigt"

    @pytest.mark.parametrize("pos", [0, 3, 4])
    def test_erledigt_wenn_bestaetigt(self, schatten, pos):
        hass, w, g = self._abend(schatten, pos, bezug=0, ausgang=100, vor=_min(1), nacht_seit=_min(2))
        assert _fahrten(g) == [] and _ts(hass, "nacht_erledigt_helfer") == ABEND.timestamp()
        assert w["fahrt_grund"] == "Nachtmodus"

    @pytest.mark.parametrize("aus", [{}, {"pause": "on"}, {"automatik": "off"}, {"fenster": "on"}])
    def test_beim_einschalten_schon_zu(self, schatten, aus):
        """Von Hand oder in der Pause geschlossen; wer danach öffnet, behält seine Position."""
        hass, _, g = self._abend(schatten, 0, bezug=100, **aus)
        assert _fahrten(g) == [] and _ts(hass, "nacht_erledigt_helfer") == ABEND.timestamp()

    @pytest.mark.parametrize(("name", "aus"), [
        ("nacht_erledigt_helfer", {"jetzt": ABEND, "nacht": "on", "nacht_seit": _min(0)}),
        ("morgen_erfolgt_helfer", {"pos": 60, "bezug": 0, "verpasst": 90}),
        ("morgen_verpasst_helfer", {"pause": "on", "pause_seit": _min(600)})])
    def test_falsch_eingestellter_helfer_schreibt_nichts(self, schatten, name, aus):
        for minimum in (-1.0, 0.0):
            hass, _ = _bereit(100, **{"pos": 0, "erfolgt": None, **aus})
            hass.states[B["befehl_position_helfer"]][1]["min"] = minimum
            vorher = _ts(hass, name)
            w, _ = _lauf_mit(schatten, hass)
            assert (_ts(hass, name) != vorher) is (minimum == -1), minimum
        assert w["fahrt_grund"] == "Helfer falsch eingestellt"

    @pytest.mark.parametrize("aus", [{"zustand": "opening"}, {"ausgang": 0, "vor": _min(1)}])
    def test_zu_gemeldet_waehrend_er_oeffnet_zaehlt_nicht(self, schatten, aus):
        """Während der Fahrt und in der Wartezeit ist 0 % noch die alte Position."""
        hass, _, _ = self._abend(schatten, 0, bezug=100, **aus)
        assert _ts(hass, "nacht_erledigt_helfer") == 0

    @pytest.mark.parametrize(("erledigt", "nacht_seit", "fahrt"), [
        (10, _min(10), []), (10, _min(9), [0]), (600, _min(0), [0])])
    def test_einmal_je_einschalten(self, schatten, erledigt, nacht_seit, fahrt):
        hass, _, g = self._abend(schatten, 60, bezug=0, erledigt=erledigt, nacht_seit=nacht_seit)
        assert _fahrten(g) == fahrt
        assert (_hand(hass) > 0) is (not fahrt), "von Hand geöffnet: neue Handpause"

    def test_schliesst_trotz_handpause_und_beendet_sie(self, schatten):
        hass, _, g = self._abend(schatten, 60, bezug=100, hand=_min(10))
        assert _fahrten(g) == [0] and _hand(hass) == 0
        # Nicht ausgeführt: Der nächste Versuch kommt, obwohl es vorher Handbedienung war.
        _angekommen(hass, 60)
        hass.jetzt += _min(5)
        assert _fahrten(_lauf_mit(schatten, hass)[1]) == [0]
        assert _zahl(hass, "ausgangsposition_helfer") == 60.1

    @pytest.mark.parametrize("hindernis", [{"fenster": "on"}, {"pause": "on"}, {"automatik": "off"}])
    def test_wird_nachgeholt(self, schatten, hindernis):
        hass, _, g = self._abend(schatten, 60, bezug=100, hand=_min(10), **hindernis)
        assert _fahrten(g) == []
        hass.set(B["fensterkontakt"], "off").set(B["pause"], "off").set(B["automatik"], "on")
        hass.jetzt += _min(90)
        assert _fahrten(_lauf_mit(schatten, hass)[1]) == [0]

    def test_fenster_offen_laesst_die_handpause_weiterlaufen(self, schatten):
        hass, w, _ = self._abend(schatten, 60, bezug=100, hand=_min(10), fenster="on")
        assert _hand(hass) > 0 and w["fahrt_grund"] == "Fenster offen"

    def test_nicht_verfuegbar_wird_nachgeholt(self, schatten):
        hass, _, g = self._abend(schatten, 100, bezug=60, zustand="unavailable")
        assert _fahrten(g) == []
        hass.set(B["rollladen"], "open", current_position=100).seit(B["rollladen"], hass.jetzt)
        for minute, fahrt in ((1, []), (2, [0])):
            hass.jetzt = ABEND + _min(minute)
            assert _fahrten(_lauf_mit(schatten, hass)[1]) == fahrt

    @pytest.mark.parametrize(("vor", "fahrt"), [(4, []), (5, [0])])
    def test_neuer_versuch_ohne_mindestaenderung(self, schatten, vor, fahrt):
        """Das Ziel der Beschattung (55) liegt nah an der Position, zählt nachts aber nicht."""
        _, _, g = self._abend(schatten, 60, bezug=0, ausgang=60, vor=_min(vor), ziel=55, nacht_seit=_min(9))
        assert _fahrten(g) == fahrt

    def test_wartet_auf_den_letzten_befehl(self, schatten):
        _, w, g = self._abend(schatten, 100, bezug=40, ausgang=100, vor=_min(1))
        assert _fahrten(g) == [] and w["fahrt_grund"] == "wartet auf die Position"

    def test_drei_versuche_dann_stopp(self, schatten):
        hass, _, g = self._abend(schatten, 100)
        hass.geraet(HANDY, name="Pixel 1")
        fahrten, meldungen = [0] if g else [], []
        for minute in range(1, 40):
            _angekommen(hass, 100)
            hass.jetzt = ABEND + _min(minute)
            _, g = _lauf_mit(schatten, hass, empfaenger=[HANDY])
            fahrten += [minute] * len(_fahrten(g))
            meldungen += _meldungen(g)
        assert fahrten == [0, 5, 10] and len(meldungen) == 1
        assert _zahl(hass, "ausgangsposition_helfer") == 100.3 and _ts(hass, "nacht_erledigt_helfer") == 0

    def test_stopp_gilt_auch_fuer_den_nachtmodus(self, schatten):
        _, w, g = self._abend(schatten, 100, bezug=40, ausgang=100.3)
        assert _fahrten(g) == [] and w["fahrt_grund"] == "Stopp nach 3 Versuchen"

    @pytest.mark.parametrize(("pos", "ziel"), [(50, 100), (100, 20), (0, 100)])
    def test_am_tag_faehrt_nur_der_nachtmodus(self, schatten, pos, ziel):
        """Nachtmodus vor Sonnenuntergang an und erledigt: Beschattung und Morgen-Öffnen warten."""
        for morgen in ({}, {"erfolgt": None}):
            _, w, g = _fahre(schatten, ziel, pos=pos, nacht="on", nacht_seit=_min(60), erledigt=50, **morgen)
            assert _fahrten(g) == [] and w["fahrt_grund"] == "Nachtmodus"

    @pytest.mark.parametrize(("aus", "grund"), [
        ({}, "Fahrt"), ({"untergang": NACH_UNTERGANG}, "nach Sonnenuntergang"),
        ({"oeffnung": (12, 1)}, "vor der Öffnungszeit")])
    def test_nach_dem_nachtmodus(self, schatten, aus, grund):
        _, w, g = _fahre(schatten, 100, pos=0, nacht="off", nacht_seit=_min(1), erledigt=60, **aus)
        assert w["fahrt_grund"] == grund and _fahrten(g) == ([100] if grund == "Fahrt" else [])

    @pytest.mark.parametrize(("name", "wert"), [
        ("sonneneinfall", "unavailable"), ("sun.sun", "unavailable"), ("helligkeit", "unavailable"),
        ("temperatur_innen", "unknown"), ("temperatur_aussen", "unknown")])
    def test_laeuft_bei_ausfall_der_sensoren(self, schatten, name, wert):
        hass, _ = _bereit(100, jetzt=ABEND, nacht="on", nacht_seit=_min(0))
        hass.set(B.get(name, name), wert)
        assert _fahrten(_lauf_mit(schatten, hass)[1]) == [0]

    def test_laeuft_bei_ungueltigen_stuetzpunkten(self, schatten):
        assert _fahrten(self._abend(schatten, eingaben={"stuetzpunkte": [{"position": 5, "glas": 0}]})[2]) == [0]

    @pytest.mark.parametrize("wert", ["unavailable", "unknown", None])
    @pytest.mark.parametrize("name", [
        "nachtmodus", "morgen_erfolgt_helfer", "morgen_verpasst_helfer", "nacht_erledigt_helfer"])
    def test_helfer_ohne_wert(self, schatten, name, wert):
        hass, _ = _bereit(100, pos=40, bezug=40)
        if wert is None:
            del hass.states[B[name]]
        else:
            hass.set(B[name], wert)
        w, g = _lauf_mit(schatten, hass)
        assert w["fahrt_grund"] == "Helfer ohne Wert" and not any(a and a != B["sonne_helfer"] for _, a, _ in g)

    @pytest.mark.parametrize("fehlt", ["has_date", "has_time"])
    @pytest.mark.parametrize("name", ["morgen_erfolgt_helfer", "morgen_verpasst_helfer", "nacht_erledigt_helfer"])
    def test_helfer_ohne_datum_oder_uhrzeit(self, schatten, name, fehlt):
        hass, _ = _bereit(100, pos=40, bezug=40)
        hass.states[B[name]][1][fehlt] = False
        assert _lauf_mit(schatten, hass)[0]["fahrt_grund"] == "Helfer ohne Wert"

    # --- Mitternacht ------------------------------------------------------------------------
    @pytest.mark.parametrize(("sekunde", "gespeichert"), [(0, 1), (1, 1), (2, 2)])
    @pytest.mark.parametrize("zone", [timezone.utc, ZoneInfo("Europe/Oslo")])
    def test_befehl_um_mitternacht_nie_als_null_uhr(self, schatten, sekunde, gespeichert, zone):
        """00:00:00 und Position −1 sähen nach einer Pause wie der allererste Start aus."""
        mitternacht = JETZT.replace(hour=0, tzinfo=zone)
        hass, _, g = self._abend(schatten, 100, jetzt=mitternacht + timedelta(seconds=sekunde))
        assert _fahrten(g) == [0]
        assert _ts(hass, "befehl_zeit_helfer") == mitternacht.timestamp() + gespeichert
        # Gleich darauf, noch vor der gespeicherten Sekunde: weiter Wartezeit, keine Handpause.
        _angekommen(hass, 100)
        hass.seit(B["rollladen"], hass.jetzt - LANGE)
        w, g = _lauf_mit(schatten, hass)
        assert w["fahrt_grund"] == "wartet auf die Position" and _hand(hass) == 0
        # Pause in der Nacht: kein erster Lauf.
        hass.set(B["automatik"], "off")
        hass.jetzt += _min(10)
        _lauf_mit(schatten, hass)
        hass.jetzt += _min(1)
        assert _lauf_mit(schatten, hass)[0]["fahrt_grund"] == "pausiert"

    def test_befehl_zur_vollen_stunde_bleibt_genau(self, schatten):
        hass, _, _ = self._abend(schatten, 100)
        assert _ts(hass, "befehl_zeit_helfer") == ABEND.timestamp()


class TestBeschattungMorgen:
    """Baustein 4.3, Schritt 6, Punkte 1 und 4: Morgen-Öffnen, ausstehend, erfolgt, verpasst."""

    @staticmethod
    def _morgen(bp, ziel=100, minute=0, pos=0, **aus):
        """Um 7:00 ist Öffnungszeit, gestern wurde geöffnet, nachts war er zu."""
        return _fahre(bp, ziel, **{
            "jetzt": MORGEN + _min(minute), "pos": pos, "nacht_seit": _min(5), "erfolgt": 1440 + minute - 1,
            "untergang": timedelta(hours=9), **aus})

    @pytest.mark.parametrize(("pos", "ziel"), [(0, 100), (0, 30), (50, 45), (40, 50), (100, 20), (30, 0)])
    def test_faehrt_direkt_aufs_ziel(self, schatten, pos, ziel):
        """Ohne Mindeständerung und ohne Abstand, in beide Richtungen."""
        hass, w, g = self._morgen(schatten, ziel, pos=pos, vor=_min(3))
        assert _fahrten(g) == [ziel] and w["fahrt_grund"] == "Fahrt"
        assert _ts(hass, "morgen_erfolgt_helfer") < MORGEN.timestamp(), "erst wenn bestätigt"

    def test_nicht_vor_der_oeffnungszeit(self, schatten):
        hass, w, g = self._morgen(schatten, minute=-1)
        assert _fahrten(g) == [] and w["fahrt_grund"] == "vor der Öffnungszeit"
        # Auch wenn es gestern ausfiel: nachts wird nichts nachgeholt.
        _, w, g = self._morgen(schatten, minute=-1, erfolgt=None)
        assert _fahrten(g) == [] and w["fahrt_grund"] == "vor der Öffnungszeit"

    def test_nicht_nach_sonnenuntergang(self, schatten):
        _, w, g = self._morgen(schatten, minute=600, untergang=NACH_UNTERGANG)
        assert _fahrten(g) == [] and w["fahrt_grund"] == "nach Sonnenuntergang"

    @pytest.mark.parametrize("erfolgt", [0, 180])
    def test_einmal_am_tag(self, schatten, erfolgt):
        """Danach gilt wieder der Fahrt-Filter."""
        _, w, g = self._morgen(schatten, 90, minute=180, pos=100, erfolgt=erfolgt)
        assert _fahrten(g) == [] and w["fahrt_grund"] == "Änderung zu klein"

    def test_nachtmodus_noch_an_wird_nachgeholt(self, schatten):
        hass, w, g = self._morgen(schatten, nacht="on", nacht_seit=_min(540), erledigt=530)
        assert _fahrten(g) == [] and w["fahrt_grund"] == "Nachtmodus"
        hass.jetzt += _min(45)
        hass.set(B["nachtmodus"], "off").seit(B["nachtmodus"], hass.jetzt)
        assert _fahrten(_lauf_mit(schatten, hass)[1]) == [100]

    def test_fenster_offen_wird_nachgeholt(self, schatten):
        hass, _, g = self._morgen(schatten, fenster="on")
        assert _fahrten(g) == []
        hass.jetzt += _min(200)
        hass.set(B["fensterkontakt"], "off")
        assert _fahrten(_lauf_mit(schatten, hass)[1]) == [100]

    def test_nicht_verfuegbar_wird_nachgeholt(self, schatten):
        hass, _, g = self._morgen(schatten, zustand="unavailable")
        hass.set(B["rollladen"], "closed", current_position=0).seit(B["rollladen"], hass.jetzt)
        hass.jetzt += _min(2)
        assert _fahrten(g) == [] and _fahrten(_lauf_mit(schatten, hass)[1]) == [100]

    def test_home_assistant_lief_nicht(self, schatten):
        assert _fahrten(self._morgen(schatten, minute=90, anlass="start")[2]) == [100]

    @pytest.mark.parametrize(("vor", "fahrt"), [(4, []), (5, [44])])
    def test_neuer_versuch_ohne_mindestaenderung(self, schatten, vor, fahrt):
        _, _, g = self._morgen(schatten, 44, minute=10, pos=50, bezug=44, ausgang=50, vor=_min(vor))
        assert _fahrten(g) == fahrt

    def test_drei_versuche_mit_abstand(self, schatten):
        hass, _, g = self._morgen(schatten)
        fahrten = [0] if _fahrten(g) else []
        for minute in range(1, 30):
            _angekommen(hass, 0)
            hass.jetzt = MORGEN + _min(minute)
            fahrten += [minute] * len(_fahrten(_lauf_mit(schatten, hass)[1]))
        assert fahrten == [0, 5, 10] and _zahl(hass, "ausgangsposition_helfer") == 0.3
        assert _ts(hass, "morgen_erfolgt_helfer") < MORGEN.timestamp()

    # --- Erfolgt ------------------------------------------------------------------------------
    @pytest.mark.parametrize(("bezug", "pos"), [(100, 99), (40, 40)])
    def test_erfolgt_wenn_bestaetigt(self, schatten, bezug, pos):
        """Auch wenn das Ziel inzwischen ein anderes ist: Dann gilt schon wieder der Fahrt-Filter."""
        hass, w, g = self._morgen(schatten, 30, minute=3, pos=pos, bezug=bezug, ausgang=0, vor=_min(3))
        assert _ts(hass, "morgen_erfolgt_helfer") == hass.jetzt.timestamp() and _fahrten(g) == []

    @pytest.mark.parametrize("ziel", [0, 100])
    def test_erfolgt_wenn_schon_am_ziel(self, schatten, ziel):
        """Auch bei Ziel 0 % und auch von Hand dorthin gestellt: keine Handpause."""
        for bezug in (ziel, 50):
            hass, w, g = self._morgen(schatten, ziel, pos=ziel, bezug=bezug)
            assert _ts(hass, "morgen_erfolgt_helfer") == MORGEN.timestamp() and _fahrten(g) == []
            hass.jetzt += _min(1)
            assert _lauf_mit(schatten, hass, **({"x_max": 0.1, "mindestposition": 0} if ziel == 0 else {})
                             )[0]["fahrt_grund"] == "am Ziel"
            assert _hand(hass) == 0

    def test_schliessen_im_nachtmodus_zaehlt_nicht(self, schatten):
        """Nachtmodus schloss erst nach der Öffnungszeit; sein Befehl ist bestätigt."""
        hass, _, g = self._morgen(schatten, minute=40, pos=0, bezug=0, vor=_min(30), nacht_seit=_min(1))
        assert _fahrten(g) == [100] and _ts(hass, "morgen_erfolgt_helfer") < MORGEN.timestamp()

    def test_im_nachtmodus_nicht_erfolgt(self, schatten):
        """Steht er zufällig am Ziel (0 %), wartet das Morgen-Öffnen trotzdem auf das Ende."""
        hass, _, _ = self._morgen(schatten, 0, nacht="on", nacht_seit=_min(540), erledigt=530)
        assert _ts(hass, "morgen_erfolgt_helfer") < MORGEN.timestamp()

    @pytest.mark.parametrize("aus", [
        {"pause": "on"}, {"automatik": "off"}, {"zustand": "opening"}, {"seit": _min(1)}])
    @pytest.mark.parametrize("verpasst", [None, 90])
    def test_ueber_fuenf_prozent_erst_am_ende_der_pause_und_sicher(self, schatten, verpasst, aus):
        """Nicht schon in der Pause, während der Fahrt oder in der Wartezeit danach."""
        for bezug in (-1, 0):
            hass, _, g = self._morgen(schatten, minute=90, pos=60, bezug=bezug, verpasst=verpasst, **aus)
            assert _ts(hass, "morgen_erfolgt_helfer") < MORGEN.timestamp() and _fahrten(g) == []

    def test_ausstehend_erst_ab_der_oeffnungszeit(self, schatten):
        """Gestern ausgefallen: Nachts beginnt trotzdem eine normale Handpause."""
        hass, _, _ = self._morgen(schatten, minute=-60, pos=50, bezug=0, erfolgt=None)
        assert _hand(hass) > 0

    def test_befehl_vor_der_oeffnungszeit_zaehlt_nicht(self, schatten):
        hass, _, g = self._morgen(schatten, minute=1, pos=0, bezug=0, vor=_min(2))
        assert _fahrten(g) == [100]

    # --- Verstellen von Hand verhindert es nicht --------------------------------------------------
    def test_kurz_vorher_verstellt(self, schatten):
        """Um 6:59 verstellt, erst nach der Öffnungszeit erkannt: keine Handpause."""
        hass, _, g = self._morgen(schatten, minute=-1, pos=50, bezug=0, seit=_min(0))
        assert _fahrten(g) == [] and _hand(hass) == 0
        hass.jetzt = MORGEN + _min(1)
        _, g = _lauf_mit(schatten, hass)
        assert _fahrten(g) == [100] and _hand(hass) == 0

    def test_laufende_handpause(self, schatten):
        hass, _, g = self._morgen(schatten, pos=50, bezug=0, hand=_min(60))
        assert _fahrten(g) == [100] and _hand(hass) == 0

    @pytest.mark.parametrize("aus", [
        {"zustand": "opening"}, {"zustand": "closing"}, {"zustand": "unavailable"}, {"seit": _min(0)}])
    @pytest.mark.parametrize("vorher", [{"hand": _min(60)}, {"ausgang": 50.3}])
    @pytest.mark.parametrize("nacht", [False, True])
    def test_ohne_sichere_position_zur_oeffnungszeit(self, schatten, aus, vorher, nacht):
        """Handpause oder Stopp endet, bevor die Position sicher ist: Er fährt trotzdem, auch unter 20 %."""
        if nacht:
            aus = {**aus, "nacht": "on", "nacht_seit": _min(540), "erledigt": 530}
        e = {"x_max": 0.1, "mindestposition": 60}
        hass, _, g = self._morgen(schatten, 60, pos=50, bezug=0, **vorher, **aus)
        assert _fahrten(g) == [] and _hand(hass) == 0
        hass.set(B["rollladen"], "open", current_position=50).seit(B["rollladen"], hass.jetzt)
        for minute in (1, 2, 3):
            hass.jetzt = MORGEN + _min(minute)
            assert _ts(hass, "morgen_erfolgt_helfer") < MORGEN.timestamp()
            if nacht and minute == 3:
                hass.set(B["nachtmodus"], "off").seit(B["nachtmodus"], hass.jetzt)
            _, g = _lauf_mit(schatten, hass, **e)
            assert _fahrten(g) == ([60] if minute == (3 if nacht else 2) else []), minute
            if _fahrten(g):
                break

    def test_erneut_verstellt_genau_zur_oeffnungszeit(self, schatten):
        hass = _ausfuehrung(_zimmer(raum="on"), pos=50, bezug=0, hand=_min(60), oeffnung=(12, 0), erfolgt=1439)
        _, g = _lauf_mit(schatten, hass, _stelle(hass, 30))
        assert _fahrten(g) == [100] and _hand(hass) == 0

    def test_inzwischen_verstellt_bei_offenem_fenster(self, schatten):
        hass, _, _ = self._morgen(schatten, minute=60, pos=50, bezug=0, fenster="on")
        assert (_hand(hass), _zahl(hass, "befehl_position_helfer")) == (0, 50)
        assert _ts(hass, "morgen_erfolgt_helfer") < MORGEN.timestamp()
        hass.jetzt += _min(1)
        hass.set(B["fensterkontakt"], "off")
        assert _fahrten(_lauf_mit(schatten, hass)[1]) == [100]

    def test_danach_gilt_die_handpause_wieder(self, schatten):
        hass, w, g = self._morgen(schatten, minute=60, pos=50, bezug=100, erfolgt=30)
        assert _hand(hass) > 0 and _fahrten(g) == [] and w["fahrt_grund"] == "Handpause"

    # --- Ausfälle -------------------------------------------------------------------------------
    def test_ohne_einfallswinkel_auf_100(self, schatten):
        hass, e = _bereit(40, jetzt=MORGEN, pos=0, erfolgt=1439)
        hass.set(B["sonneneinfall"], "unavailable")
        assert _fahrten(_lauf_mit(schatten, hass, **e)[1]) == [100]
        hass.set(B["morgen_erfolgt_helfer"], "x", **_zeitpunkt(MORGEN.timestamp()))
        _angekommen(hass, 0)
        hass.set(B["befehl_position_helfer"], "0.0", min=-1.0, max=100.0, step=1.0)
        w, g = _lauf_mit(schatten, hass, **e)
        assert _fahrten(g) == [] and w["fahrt_grund"] == "kein Ziel, siehe grund", "nur das Morgen-Öffnen"

    def test_ohne_sonnenstand_wartet_es(self, schatten):
        hass, _ = _bereit(100, jetzt=MORGEN, pos=0, erfolgt=1439)
        sonne = hass.states["sun.sun"]
        einfall = hass.states[B["sonneneinfall"]]
        hass.set("sun.sun", "unavailable").set(B["sonneneinfall"], "unavailable")
        w, g = _lauf_mit(schatten, hass)
        assert _fahrten(g) == [] and w["fahrt_grund"] == "kein Ziel, siehe grund"
        hass.states["sun.sun"], hass.states[B["sonneneinfall"]] = sonne, einfall
        assert _fahrten(_lauf_mit(schatten, hass)[1]) == [100]

    def test_ungueltige_stuetzpunkte_kein_oeffnen(self, schatten):
        assert _fahrten(self._morgen(schatten, eingaben={"stuetzpunkte": [{"position": 5, "glas": 0}]})[2]) == []

    # --- Verpasst ---------------------------------------------------------------------------------
    @pytest.mark.parametrize("aus", [{"pause": "on"}, {"automatik": "off"}])
    @pytest.mark.parametrize(("seit", "verpasst"), [(timedelta(seconds=1), True), (_min(600), True), (_min(0), False)])
    @pytest.mark.parametrize("hindernis", [{}, {"fenster": "on"}, {"zustand": "unavailable"}, {"nacht": "on"}])
    def test_verpasst_nur_wenn_die_pause_schon_vorher_lief(self, schatten, aus, seit, verpasst, hindernis):
        """Auch wenn zugleich das Fenster offen, der Rollladen weg oder der Nachtmodus an ist."""
        hass, _, g = self._morgen(schatten, pause_seit=seit, **aus, **hindernis)
        assert _fahrten(g) == []
        assert _ts(hass, "morgen_verpasst_helfer") == (MORGEN.timestamp() if verpasst else 0)
        hass.set(B["pause"], "off").set(B["automatik"], "on").set(B["fensterkontakt"], "off")
        hass.set(B["nachtmodus"], "off").set(B["rollladen"], "closed", current_position=0)
        hass.jetzt += _min(30)
        w, g = _lauf_mit(schatten, hass)
        assert _fahrten(g) == ([] if verpasst else [100])
        assert w["fahrt_grund"] == ("Morgen-Öffnen verpasst" if verpasst else "Fahrt")

    def test_zweite_pause_spaeter_zaehlt_nicht(self, schatten):
        """Eine der beiden Pausen lief schon vorher, die andere begann danach."""
        for frueh, spaet in (("pause", "automatik"), ("automatik", "pause")):
            hass, _ = _bereit(100, jetzt=MORGEN + _min(5), pos=0, erfolgt=1440, pause="on", automatik="off")
            hass.seit(B[frueh], MORGEN - _min(30)).seit(B[spaet], MORGEN + _min(2))
            _lauf_mit(schatten, hass)
            assert _ts(hass, "morgen_verpasst_helfer") == hass.jetzt.timestamp()

    def test_pause_vor_der_oeffnungszeit_beendet(self, schatten):
        hass, _, g = self._morgen(schatten, pause_seit=_min(1))
        assert _fahrten(g) == [100] and _ts(hass, "morgen_verpasst_helfer") == 0

    def test_schon_erfolgt_wird_nicht_verpasst(self, schatten):
        hass, _, _ = self._morgen(schatten, minute=60, pause="on", pause_seit=_min(600), erfolgt=30)
        assert _ts(hass, "morgen_verpasst_helfer") == 0

    def test_verpasst_nur_einmal_geschrieben(self, schatten):
        hass, _, g = self._morgen(schatten, minute=60, pause="on", pause_seit=_min(600), verpasst=60)
        assert _ts(hass, "morgen_verpasst_helfer") == MORGEN.timestamp()

    @pytest.mark.parametrize(("pos", "offen"), [(4, False), (5, False), (6, True), (60, True)])
    def test_verpasst_dann_von_hand_geoeffnet(self, schatten, pos, offen):
        """Zählt als Morgen-Öffnen, nicht als Handbedienung; die Automatik übernimmt wieder."""
        hass, w, g = self._morgen(schatten, minute=90, pos=pos, bezug=0, verpasst=90)
        if offen:
            assert _ts(hass, "morgen_erfolgt_helfer") == hass.jetzt.timestamp()
            assert _hand(hass) == 0 and _fahrten(g) == [100]
        else:
            assert _ts(hass, "morgen_erfolgt_helfer") < MORGEN.timestamp() and _fahrten(g) == []

    def test_verpasst_erst_fuenf_dann_weiter_geoeffnet(self, schatten):
        """Bei 5 % begann eine Handpause; das Öffnen beendet sie."""
        hass = _ausfuehrung(_zimmer(raum="on"), pos=5, bezug=0, hand=_min(10), erfolgt=1440, verpasst=300)
        _, g = _lauf_mit(schatten, hass, _stelle(hass, 60))
        assert _hand(hass) == 0 and _ts(hass, "morgen_erfolgt_helfer") == JETZT.timestamp()
        assert _fahrten(g) == [100]

    def test_verpasst_und_bei_offenem_fenster_geoeffnet(self, schatten):
        hass, _, g = self._morgen(schatten, minute=90, pos=60, bezug=0, verpasst=90, fenster="on")
        assert _fahrten(g) == [] and (_hand(hass), _zahl(hass, "befehl_position_helfer")) == (0, 60)

    def test_verpasst_waehrend_der_fahrt_noch_nicht(self, schatten):
        hass, _, _ = self._morgen(schatten, minute=90, pos=60, bezug=0, verpasst=90, zustand="opening")
        assert _ts(hass, "morgen_erfolgt_helfer") < MORGEN.timestamp()

    @pytest.mark.parametrize(("pos", "erfolgt"), [(0, False), (5, False), (6, True), (60, True)])
    @pytest.mark.parametrize("verpasst", [None, 90])
    def test_ende_einer_pause_nach_der_oeffnungszeit(self, schatten, pos, erfolgt, verpasst):
        """Über 5 % offen: gilt als erfolgt, dann gilt der Fahrt-Filter (hier: Änderung zu klein)."""
        ziel = pos + 10
        hass, w, g = self._morgen(schatten, ziel, minute=90, pos=pos, bezug=-1, verpasst=verpasst)
        assert (_ts(hass, "morgen_erfolgt_helfer") == hass.jetzt.timestamp()) is erfolgt
        if erfolgt:
            assert _fahrten(g) == [] and w["fahrt_grund"] == "Änderung zu klein"
        else:
            assert _fahrten(g) == ([] if verpasst else [ziel])

    def test_ende_einer_pause_im_nachtmodus(self, schatten):
        """Über 5 % offen gilt auch dann als erfolgt; gefahren wird erst nach dem Nachtmodus wieder."""
        hass, w, g = self._morgen(schatten, minute=90, pos=60, bezug=-1, nacht="on", nacht_seit=_min(600),
                                  erledigt=590)
        assert _ts(hass, "morgen_erfolgt_helfer") == hass.jetzt.timestamp()
        assert _fahrten(g) == [] and w["fahrt_grund"] == "Nachtmodus"

    def test_pause_beginnt_erst_nach_der_oeffnungszeit(self, schatten):
        """Noch ausstehend, dann Pause: Auch dann zählt am Ende die Position (über 5 % = erfolgt)."""
        hass, _, _ = self._morgen(schatten, minute=5, pos=60, bezug=0, pause="on", pause_seit=_min(1))
        assert _zahl(hass, "befehl_position_helfer") == -1
        hass.set(B["pause"], "off")
        hass.jetzt += _min(1)
        _lauf_mit(schatten, hass)
        assert _ts(hass, "morgen_erfolgt_helfer") == hass.jetzt.timestamp()

    def test_naechster_tag_beginnt_neu(self, schatten):
        assert _fahrten(self._morgen(schatten, verpasst=1440)[2]) == [100]

    def test_zeitpunkt_in_der_zukunft_zaehlt_wie_keiner(self, schatten):
        """Uhr verstellt: sonst bliebe er bis dahin zu."""
        for name in ("erfolgt", "verpasst"):
            assert _fahrten(self._morgen(schatten, vor=_min(3), **{"erfolgt": 1440, name: -600})[2]) == [100]
        _, _, g = TestBeschattungNacht._abend(schatten, 100, erledigt=-600)
        assert _fahrten(g) == [0]

    # --- Erster Lauf --------------------------------------------------------------------------------
    @pytest.mark.parametrize(("pos", "erfolgt"), [(5, False), (6, True)])
    def test_erster_lauf(self, schatten, pos, erfolgt):
        hass, e = _bereit(100, pos=pos, bezug=-1, vor=JETZT.replace(hour=0).timestamp(), erfolgt=720, verpasst=720,
                          erledigt=720)
        _, g = _lauf_mit(schatten, hass)
        assert _fahrten(g) == []
        assert [_ts(hass, n) for n in ("morgen_erfolgt_helfer", "morgen_verpasst_helfer",
                                       "nacht_erledigt_helfer")] == [0, 0, 0]
        hass.jetzt += _min(1)
        _, g = _lauf_mit(schatten, hass)
        assert (_ts(hass, "morgen_erfolgt_helfer") > 0) is erfolgt and _fahrten(g) == [100]

    def test_erster_lauf_waehrend_pause_und_nachtmodus(self, schatten):
        """Auch dann nur Anfangswerte; verpasst oder erledigt trägt erst der nächste Lauf ein."""
        hass, _ = _bereit(100, pos=0, bezug=-1, vor=JETZT.replace(hour=0).timestamp(), erfolgt=None, pause="on",
                          pause_seit=_min(600), nacht="on")
        _lauf_mit(schatten, hass)
        assert _ts(hass, "morgen_verpasst_helfer") == _ts(hass, "nacht_erledigt_helfer") == 0
        hass.jetzt += _min(1)
        _lauf_mit(schatten, hass)
        assert _ts(hass, "morgen_verpasst_helfer") == _ts(hass, "nacht_erledigt_helfer") == hass.jetzt.timestamp()

    # --- Ganze Nacht ----------------------------------------------------------------------------------
    def test_ganze_nacht_minute_fuer_minute(self, schatten):
        """21:50 bis 7:20: Nachtmodus 22:00 bis 6:30, der Rollladen führt jeden Befehl in einer Minute aus."""
        start = JETZT.replace(hour=21, minute=50)
        hass, _ = _bereit(100, jetzt=start, untergang=NACH_UNTERGANG, erfolgt=880)
        fahrten = []
        for minute in range(570):
            hass.jetzt = jetzt = start + _min(minute)
            if minute in (10, 520):
                hass.set(B["nachtmodus"], "on" if minute == 10 else "off").seit(B["nachtmodus"], jetzt)
            ausloeser = _angekommen(hass) if hass.states[B["rollladen"]][0] in ("opening", "closing") else None
            zustand, attrs = hass.states["sun.sun"]
            hass.set("sun.sun", zustand, **{**attrs, "next_setting": "2026-12-18T16:00:00+00:00"})
            for p in _fahrten(_lauf_mit(schatten, hass, ausloeser)[1]):
                fahrten.append((jetzt.strftime("%H:%M"), p))
        assert fahrten == [("22:00", 0), ("07:00", 100)] and _hand(hass) == 0
