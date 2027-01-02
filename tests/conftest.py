"""Gemeinsame Test-Hilfen.

Kernidee (wie bei wled-matrix-display): Die Tests rendern die Jinja-Vorlagen
**direkt aus den Blueprint-Dateien** statt aus Kopien. Ändert jemand einen
Blueprint, ändern sich die Tests mit.

Dafür wird die Template-Umgebung von Home Assistant so weit nachgebaut, wie die
Blueprints sie nutzen:

* ``!input`` wird beim YAML-Laden als Platzhalter ``("INPUT", name)`` eingelesen
* ``states``, ``state_attr``, ``is_state``, ``has_value`` aus einer Zustandstabelle
* Mathematik: ``sin``, ``cos``, ``acos``, ``pi``, ``clamp``
* ``float`` als Funktion und Filter **wie in HA**: Mit Standardwert liefert es
  bei unbrauchbarer Eingabe den Standardwert, ohne Standardwert ist das ein
  Fehler. (Jinja selbst liefert stattdessen still 0.0 – das würde Fehler in
  den Vorlagen verdecken.)
* HA gibt Vorlagen als native Python-Typen zurück, nicht als Zeichenkette –
  das macht ``native()`` nach.
* Für Automations-Blueprints (Etappe 6): Zustandsobjekte (``states[...]`` mit
  ``last_changed`` und ``name``), festes ``now()``, ``as_timestamp``,
  ``is_number``, ``int`` wie in HA, ``device_attr`` aus einer Gerätetabelle,
  ``slugify`` (Nachbau ohne python-slugify, Umfang in ``ha_slugify``),
  Template-Variablen und ``trigger_variables``.
* Für die Beschattung (Etappe 7): ``fuehre_aus`` spielt ``actions:`` durch und
  schreibt die Helfer in die Zustandstabelle; so sind Abläufe über mehrere
  Minuten testbar. Nur die benutzten Schrittarten, alles andere ist ein Fehler.

Beleg für die nachgebauten Funktionen: Skill ``sonnengeometrie``, Abschnitt 5.
Weicht der Nachbau von HA ab, ist ein Test wertlos. Die CI fängt das NICHT ab:
``check_config`` prüft Aufbau und Schema, wertet aber keine Vorlage aus. Ob der
Nachbau stimmt, zeigen nur der Beleg in der HA-Doku und die Live-Prüfung
(docs/ENTWURF.md 7.5) bzw. der Test im echten HA (Skill ha-testen).
"""

from __future__ import annotations

import ast
import math
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment, StrictUndefined, pass_context
from jinja2.filters import do_int

REPO = Path(__file__).resolve().parent.parent
BLUEPRINT_ORDNER = REPO / "blueprints"


def blueprint_dateien() -> list[Path]:
    """Alle Blueprints per Muster – dieselbe Regel wie im Release-Workflow."""
    return sorted(BLUEPRINT_ORDNER.glob("**/*.yaml"))


# --------------------------------------------------------------------------
# YAML mit !input laden
# --------------------------------------------------------------------------
class BlueprintLoader(yaml.SafeLoader):
    """SafeLoader, der ``!input xyz`` als ``('INPUT', 'xyz')`` einliest."""


BlueprintLoader.add_constructor(
    "!input", lambda loader, node: ("INPUT", loader.construct_scalar(node))
)


def load_blueprint(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        return yaml.load(fh, Loader=BlueprintLoader)


def input_names(path: Path) -> set[str]:
    """Alle per ``!input`` referenzierten Namen aus dem Dateitext."""
    return set(re.findall(r"!input\s+(\w+)", path.read_text(encoding="utf-8")))


def all_inputs(blueprint: dict) -> dict:
    """Alle Eingaben flach – auch die in Abschnitten (``input: {abschnitt: {input: …}}``).

    Abschnitte sind nur zum Aufräumen der Oberfläche da. Tests sollen nicht
    umgeschrieben werden müssen, wenn ein Feld in einen anderen Abschnitt wandert.
    """
    flach: dict = {}
    for name, feld in (blueprint["blueprint"].get("input") or {}).items():
        if isinstance(feld, dict) and "input" in feld and "selector" not in feld:
            flach.update(feld["input"])
        else:
            flach[name] = feld
    return flach


def find_input(blueprint: dict, name: str) -> dict:
    try:
        return all_inputs(blueprint)[name]
    except KeyError:
        raise KeyError(f"Eingabe nicht gefunden: {name}") from None


def input_default(blueprint: dict, name: str) -> Any:
    """Standardwert einer Eingabe – damit Tests keine zweite Kopie pflegen."""
    return find_input(blueprint, name)["default"]


def _eingabe(blueprint: dict, eingaben: dict[str, Any], name: str) -> Any:
    """Wert einer Eingabe wie HA: gesetzt, sonst Standardwert, sonst ``MissingInput``."""
    if name in eingaben:
        return eingaben[name]
    return input_default(blueprint, name)


def _pruefe_eingabenamen(blueprint: dict, eingaben: dict[str, Any]) -> None:
    # Ein Tippfehler im Test ({"kWp": 5}) rechnete sonst still mit dem Standardwert.
    unbekannt = set(eingaben) - set(all_inputs(blueprint))
    if unbekannt:
        raise KeyError(f"keine Eingabe des Blueprints: {sorted(unbekannt)}")


def blueprint_variablen(blueprint: dict, eingaben: dict[str, Any],
                        hass: "FakeHass | None" = None, **kontext: Any) -> dict[str, Any]:
    """Den Abschnitt ``variables:`` eines Blueprints auflösen wie HA.

    ``!input x`` wird durch den Wert der Eingabe ersetzt; fehlt er, gilt der
    Standardwert aus dem Blueprint, fehlt auch der, ist das ein Fehler (in HA:
    ``MissingInput``). Template-Variablen werden der Reihe nach gerendert;
    jede sieht ``kontext`` (z. B. ``trigger``) und die früheren Variablen
    (HA: ``helpers/script_variables.py``, ``render_complex(value,
    rendered_variables)``). Dafür braucht es ``hass``; ohne schlägt der Test
    laut fehl statt still falsch zu rechnen. Schlüssel, die schon im Kontext
    stehen, rendert HA nicht neu („if key in rendered_variables: continue“).
    """
    _pruefe_eingabenamen(blueprint, eingaben)
    werte: dict[str, Any] = dict(kontext)
    for name, wert in (blueprint.get("variables") or {}).items():
        if name in werte:
            continue
        if isinstance(wert, tuple) and wert[0] == "INPUT":
            werte[name] = _eingabe(blueprint, eingaben, wert[1])
        elif isinstance(wert, str) and "{" in wert:
            if hass is None:
                raise NotImplementedError(f"Variable {name}: Vorlage braucht hass")
            werte[name] = render(wert, hass, **werte)
        else:
            werte[name] = wert
    return {k: v for k, v in werte.items() if k not in kontext}


def trigger_variablen(blueprint: dict, eingaben: dict[str, Any]) -> dict[str, Any]:
    """``trigger_variables:`` auflösen. Dort steht bei uns nur ``!input``.

    HA erlaubt dort nur „limited templates“ (kein ``states``, kein ``now``);
    eine Vorlage lässt dieser Nachbau deshalb gar nicht erst zu.
    """
    _pruefe_eingabenamen(blueprint, eingaben)
    werte: dict[str, Any] = {}
    for name, wert in (blueprint.get("trigger_variables") or {}).items():
        if not (isinstance(wert, tuple) and wert[0] == "INPUT"):
            raise NotImplementedError(f"trigger_variables {name}: nur !input")
        werte[name] = _eingabe(blueprint, eingaben, wert[1])
    return werte


# --------------------------------------------------------------------------
# Zustandstabelle (das "Home Assistant" der Tests)
# --------------------------------------------------------------------------
# Fester Zeitpunkt der Tests, mit Zeitzone wie dt_util.now() in HA.
JETZT = datetime(2026, 12, 17, 12, 0, 0, tzinfo=timezone.utc)


class FakeState:
    """Zustandsobjekt wie ``State``/``TemplateState`` in HA.

    ``name`` wie ``State.name``: Attribut ``friendly_name``, sonst die
    Objekt-ID mit Leerzeichen statt ``_`` (``core.py``).
    """

    def __init__(self, entity_id: str, state: str, attributes: dict, last_changed: datetime):
        self.entity_id = entity_id
        self.state = state
        self.attributes = dict(attributes)
        self.last_changed = last_changed

    @property
    def name(self) -> str:
        return self.attributes.get("friendly_name") or self.entity_id.split(".", 1)[1].replace("_", " ")


class _States:
    """``states('x')`` gibt den Zustand als Text, ``states['x']`` das Objekt.

    HA (``helpers/template/states.py``): ``AllStates.__getitem__ = __getattr__``;
    eine volle Entitäts-ID ohne Zustand gibt ``None``.
    """

    def __init__(self, hass: "FakeHass"):
        self._hass = hass

    def __call__(self, entity: str) -> str:
        return self._hass.fn_states(entity)

    def __getitem__(self, entity: str) -> FakeState | None:
        return self._hass.zustand(entity)


class FakeHass:
    """Minimale Zustandstabelle: Entity -> (state, attribute), dazu Zeit und Geräte."""

    def __init__(self, states: dict[str, tuple[str, dict]] | None = None):
        self.states: dict[str, tuple[str, dict]] = states or {}
        self.geaendert: dict[str, datetime] = {}
        self.jetzt: datetime = JETZT
        self.geraete: dict[str, dict[str, Any]] = {}

    def set(self, entity: str, state: str, **attrs: Any) -> "FakeHass":
        self.states[entity] = (state, attrs)
        return self

    def seit(self, entity: str, last_changed: datetime) -> "FakeHass":
        """``last_changed`` einer Entität setzen (Standard: ``jetzt``)."""
        self.geaendert[entity] = last_changed
        return self

    def geraet(self, device_id: str, **attrs: Any) -> "FakeHass":
        """Eintrag im Geräteregister, z. B. ``name`` und ``name_by_user``."""
        self.geraete[device_id] = attrs
        return self

    def zustand(self, entity: str) -> FakeState | None:
        if entity not in self.states:
            return None
        state, attrs = self.states[entity]
        return FakeState(entity, state, attrs, self.geaendert.get(entity, self.jetzt))

    # --- HA-Funktionen -------------------------------------------------
    def fn_states(self, entity: str) -> str:
        return self.states.get(entity, ("unknown", {}))[0]

    def fn_state_attr(self, entity: str, attr: str) -> Any:
        return self.states.get(entity, ("unknown", {}))[1].get(attr)

    def fn_is_state(self, entity: str, value: str) -> bool:
        return self.fn_states(entity) == value

    def fn_has_value(self, entity: str) -> bool:
        """HA: Entität existiert und ist weder ``unavailable`` noch ``unknown``."""
        return entity in self.states and self.states[entity][0] not in ("unavailable", "unknown")

    def fn_device_attr(self, device_id: str, attr: str) -> Any:
        """HA: ``None`` für eine unbekannte Geräte-ID oder ein unbekanntes Attribut."""
        return self.geraete.get(device_id, {}).get(attr)


# --------------------------------------------------------------------------
# Jinja-Umgebung wie in Home Assistant
# --------------------------------------------------------------------------
_KEIN_STANDARD = object()


def ha_float(value: Any, default: Any = _KEIN_STANDARD) -> Any:
    """``float`` wie in HA: Standardwert bei Fehlschlag, sonst Fehler."""
    try:
        return float(value)
    except (ValueError, TypeError):
        if default is _KEIN_STANDARD:
            raise ValueError(f"float got invalid input '{value}' and no default was specified")
        return default


def ha_clamp(value: Any, min_value: Any, max_value: Any) -> float:
    """``clamp(wert, min, max)`` wie in HA."""
    return max(float(min_value), min(float(max_value), float(value)))


def ha_int(value: Any, default: Any = _KEIN_STANDARD, base: int = 10) -> Any:
    """``int`` wie in HA (``forgiving_int_filter``): Jinjas ``do_int`` mit
    Standardwert; ohne Standardwert ist eine unbrauchbare Eingabe ein Fehler.
    Jinja selbst gäbe still 0 zurück."""
    ergebnis = do_int(value, default=default, base=base)
    if ergebnis is _KEIN_STANDARD:
        raise ValueError(f"int got invalid input '{value}' and no default was specified")
    return ergebnis


def ha_is_number(value: Any) -> bool:
    """``is_number`` wie in HA: als Zahl lesbar und endlich (nan, inf: falsch)."""
    try:
        zahl = float(value)
    except (ValueError, TypeError):
        return False
    return math.isfinite(zahl)


def ha_as_timestamp(value: Any, default: Any = _KEIN_STANDARD) -> Any:
    """``as_timestamp`` wie in HA: ``datetime`` oder ISO-Text → Sekunden."""
    try:
        if isinstance(value, datetime):
            return value.timestamp()
        return datetime.fromisoformat(str(value)).timestamp()
    except (ValueError, TypeError):
        if default is _KEIN_STANDARD:
            raise ValueError(f"as_timestamp got invalid input '{value}' and no default was specified")
        return default


def ha_as_datetime(value: Any, default: Any = _KEIN_STANDARD) -> Any:
    """``as_datetime`` wie in HA, soweit benutzt: ISO-Text mit Zeitzone → ``datetime``.

    Ohne Standardwert gibt unlesbarer Text ``None``, nur andere Typen sind ein
    Fehler (``helpers/template/extensions/datetime.py``).
    """
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(value)
    except (ValueError, TypeError):
        if default is not _KEIN_STANDARD:
            return default
        if isinstance(value, str):
            return None
        raise ValueError(f"as_datetime got invalid input '{value}' and no default was specified")


# Typografische Anführungszeichen, die unidecode zu "'" umschreibt; python-slugify
# entfernt "'" nach der Umschrift („remove generated quotes“).
_UMSCHRIFT = {"\u2019": "'", "\u2018": "'", "ß": "ss", "ẞ": "SS"}


def ha_slugify(text: Any, separator: str = "_") -> str:
    """``slugify`` wie in HA (``util/__init__.py`` → python-slugify), nachgebaut.

    Schritte wie python-slugify: ASCII-"'" → Trenner; Umschrift (hier nur NFKD
    ohne Akzente, ß → ss, typografische Apostrophe); klein schreiben; die
    erzeugten "'" entfernen; alles außer a-z0-9 → Trenner; doppelte Trenner
    zusammenfassen, Ränder weg.

    Bewusst NICHT nachgebaut (docs/ENTWURF.md 4.4): die übrige Umschrift von
    unidecode (z. B. Ø, æ, ł), HAs ``unknown`` bei leerem Ergebnis und das
    Entfernen des Kommas zwischen Ziffern (NUMBERS_PATTERN: „Pixel 1,5“ wird in
    HA ``pixel_15``, hier ``pixel_1_5``). Für
    solche Namen sagt dieser Nachbau nichts; maßgeblich ist der Live-Test (L5).
    """
    s = re.sub(r"'+", "-", str(text))
    s = "".join(_UMSCHRIFT.get(z, z) for z in s)
    s = "".join(z for z in unicodedata.normalize("NFKD", s) if not unicodedata.combining(z))
    s = s.lower()
    s = re.sub(r"'+", "", s)
    s = re.sub(r"[^-a-z0-9]+", "-", s)
    s = re.sub(r"-{2,}", "-", s).strip("-")
    return s.replace("-", separator)


def make_env(hass: FakeHass) -> Environment:
    env = Environment(undefined=StrictUndefined)

    # Filter und Tests, die vom Zustand abhängen, brauchen den Kontext: Sonst
    # rechnet Jinja sie auf festen Werten schon beim Übersetzen aus, und das
    # Ergebnis steckte im Zwischenspeicher von render().
    def frisch(funktion: Any) -> Any:
        return pass_context(lambda _kontext, *args: funktion(*args))

    # sin/cos/acos absichtlich OHNE Standardwert (HA kennt einen): acos(x, 0)
    # lieferte außerhalb [-1, 1] still 0 = volle Sonne und verdeckte eine
    # fehlende Begrenzung. Skill sonnengeometrie, Abschnitt 2.
    mathe = {
        "sin": lambda x: math.sin(float(x)),
        "cos": lambda x: math.cos(float(x)),
        # acos wirft außerhalb [-1, 1] einen Fehler – genau das soll ein Test
        # sehen, wenn die Begrenzung in der Vorlage fehlt.
        "acos": lambda x: math.acos(float(x)),
        "clamp": ha_clamp,
        "float": ha_float,
        "int": ha_int,
        "is_number": ha_is_number,
        "as_timestamp": ha_as_timestamp,
        "as_datetime": ha_as_datetime,
        "slugify": ha_slugify,
    }
    env.filters.update(mathe)
    env.globals.update(mathe)
    env.globals.update(
        pi=math.pi,
        states=_States(hass),
        state_attr=hass.fn_state_attr,
        is_state=hass.fn_is_state,
        has_value=hass.fn_has_value,
        device_attr=hass.fn_device_attr,
        now=lambda: hass.jetzt,
        timedelta=timedelta,
    )
    env.filters["has_value"] = frisch(hass.fn_has_value)
    # timestamp_custom wie in HA mit dem Standard local=True: Zeitstempel → Text in Ortszeit.
    env.filters["timestamp_custom"] = frisch(
        lambda ts, form: datetime.fromtimestamp(float(ts), hass.jetzt.tzinfo).strftime(form))
    env.filters["as_local"] = frisch(lambda x: x.astimezone(hass.jetzt.tzinfo))
    env.tests["is_state"] = frisch(hass.fn_is_state)
    env.tests["has_value"] = frisch(hass.fn_has_value)
    env.tests["is_number"] = ha_is_number
    return env


def native(text: str) -> Any:
    """Wie HA: Ergebnis in einen Python-Typ umwandeln, sonst getrimmter Text."""
    stripped = text.strip()
    try:
        return ast.literal_eval(stripped)
    except (ValueError, SyntaxError):
        return stripped


@lru_cache(maxsize=None)
def _uebersetzt(template: str) -> Any:
    """Vorlage nur einmal übersetzen. Der Code hängt nur am Text, nicht am Zustand."""
    return make_env(FakeHass()).compile(template)


def render(template: str, hass: FakeHass, **context: Any) -> Any:
    env = hass.__dict__.setdefault("_env", None) or make_env(hass)
    hass._env = env
    vorlage = env.template_class.from_code(env, _uebersetzt(template), env.make_globals(None))
    return native(vorlage.render(**context))


# --------------------------------------------------------------------------
# Ablauf (actions:) durchspielen
# --------------------------------------------------------------------------
def _dienst(hass: FakeHass, dienst: str, entity: str | None, daten: dict[str, Any]) -> None:
    """Wirkung der benutzten Dienste auf die Zustandstabelle.

    ``last_changed`` ändert sich wie in HA nur, wenn sich der Zustand ändert.
    ``input_datetime`` mit ``timestamp``: Das Attribut ``timestamp`` hat danach
    genau diesen Wert, auch 0 (``components/input_datetime``).
    ``input_number.set_value`` prüft Minimum und Maximum, nicht die Schrittweite;
    außerhalb bricht der Lauf ab. ``cover.set_cover_position``: Der Zustand
    wechselt sofort auf opening/closing, die Position meldet HA erst am Ende der
    Fahrt (ENTWURF Abschnitt 2); das Ende spielt der Test selbst.
    """
    if dienst.startswith("notify."):       # Dienst der Companion-App: kein Ziel, ändert keinen Zustand
        assert entity is None and {"title", "message"} <= set(daten), daten
        return
    alt = hass.states[entity][0]
    if dienst in ("input_boolean.turn_on", "input_boolean.turn_off"):
        assert not daten, daten
        hass.set(entity, "on" if dienst.endswith("_on") else "off", **hass.states[entity][1])
    elif dienst == "input_datetime.set_datetime":
        assert set(daten) == {"timestamp"}, daten
        ts = float(daten["timestamp"])
        lokal = datetime.fromtimestamp(ts, hass.jetzt.tzinfo)
        hass.set(entity, lokal.strftime("%Y-%m-%d %H:%M:%S"), **{
            **hass.states[entity][1], "timestamp": ts,
            "hour": lokal.hour, "minute": lokal.minute, "second": lokal.second})
    elif dienst == "input_number.set_value":
        assert set(daten) == {"value"}, daten
        attrs = hass.states[entity][1]
        zahl = float(daten["value"])
        if not attrs["min"] <= zahl <= attrs["max"]:
            raise ValueError(f"Invalid value for {entity}: {zahl} (range {attrs['min']} - {attrs['max']})")
        hass.set(entity, str(zahl), **attrs)
    elif dienst == "cover.set_cover_position":
        assert set(daten) == {"position"} and type(daten["position"]) is int, daten
        assert 0 <= daten["position"] <= 100, daten
        attrs = hass.states[entity][1]
        hass.set(entity, "opening" if daten["position"] > attrs["current_position"] else "closing", **attrs)
    else:
        raise NotImplementedError(f"Dienst {dienst}")
    if hass.states[entity][0] != alt:
        hass.seit(entity, hass.jetzt)


def fuehre_aus(blueprint: dict, hass: FakeHass, eingaben: dict[str, Any],
               **kontext: Any) -> tuple[dict[str, Any], list[tuple[str, str | None, dict]]]:
    """Einen Lauf durchspielen: (Variablen am Ende, gesendete Aktionen der Reihe nach).

    Wie HA: ``variables:`` eines Schritts der Reihe nach, spätere Schritte sehen
    sie (``helpers/script_variables.py``). Anders als bei den obersten
    ``variables:`` überschreibt ein Schritt gleichnamige Werte.
    """
    werte = {**kontext, **blueprint_variablen(blueprint, eingaben, hass, **kontext)}
    gesendet: list[tuple[str, str | None, dict]] = []

    def wert(knoten: Any) -> Any:
        if isinstance(knoten, tuple) and knoten[0] == "INPUT":
            return _eingabe(blueprint, eingaben, knoten[1])
        if isinstance(knoten, dict):
            return {k: wert(v) for k, v in knoten.items()}
        if isinstance(knoten, str) and "{" in knoten:
            return render(knoten, hass, **werte)
        return knoten

    def schritte(liste: list[dict]) -> None:
        for schritt in liste:
            arten = set(schritt) - {"alias"}
            if arten == {"variables"}:
                for name, vorlage in schritt["variables"].items():
                    werte[name] = wert(vorlage)
            elif arten == {"if", "then"}:
                if all(bedingung(b) for b in schritt["if"]):
                    schritte(schritt["then"])
            elif arten == {"repeat"} and set(schritt["repeat"]) == {"for_each", "sequence"}:
                for eintrag in wert(schritt["repeat"]["for_each"]):
                    werte["repeat"] = {"item": eintrag}
                    schritte(schritt["repeat"]["sequence"])
                werte.pop("repeat", None)
            elif arten <= {"action", "target", "data"} and "action" in arten:
                dienst = wert(schritt["action"])
                entity = wert(schritt["target"]["entity_id"]) if "target" in schritt else None
                daten = wert(schritt.get("data") or {})
                _dienst(hass, dienst, entity, daten)
                gesendet.append((dienst, entity, daten))
            else:
                raise NotImplementedError(f"Schritt {sorted(arten)}")

    def bedingung(b: dict) -> bool:
        if set(b) - {"alias"} != {"condition", "value_template"} or b["condition"] != "template":
            raise NotImplementedError(f"Bedingung {b}")
        # HA: wahr nur bei „true“ (helpers/condition.py, async_template).
        return str(wert(b["value_template"])).lower() == "true"

    schritte(blueprint["actions"])
    return werte, gesendet
