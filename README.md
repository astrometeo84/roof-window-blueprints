# roof-window-blueprints

Home-Assistant-Blueprints rund um ein Dachfenster (roof window, skylight) mit Solar-Rollladen:

- **Fläche – Sonneneinfall** (Template-Blueprint): Einfallswinkel der Sonne auf eine beliebig
  ausgerichtete und geneigte Fläche.
- **Fläche – Helligkeit aus PV** (Template-Blueprint): Einstrahlung und Helligkeit auf der Dachfläche,
  geschätzt aus der Leistung einer PV-Anlage in derselben Ebene.
- **Beschattung** (Automations-Blueprint): Der Rollladen folgt der Sonne. Bei Anwesenheit hält er
  direkte Sonne vom Schreibtisch fern und begrenzt den Sonnenfleck am Boden, bei Wärme schützt er
  vor Hitze.
- **Dachfenster offen – Warnung** (Automations-Blueprint): Meldung bei Regen, beim Weggehen, am Abend
  und bei Wetterwarnungen, solange das Fenster offen ist.

> **Stand:** im Aufbau. Fertig ist „Fläche – Sonneneinfall“; die übrigen Punkte der Liste
> beschreiben das Ziel (`docs/ENTWURF.md`). Noch ist kein Release veröffentlicht.

![Skizze: Ausrichtung, Neigung, Einfallswinkel, Helligkeit aus der PV und Maße des Raums](docs/bilder/dachfenster-geometrie.svg)

## Installation

Template-Blueprints (Fläche – Sonneneinfall) kommen über „Blueprint importieren“ mit der
GitHub-URL der Datei auf `main` nach Home Assistant; den vorgeschlagenen Pfad
`astrometeo84/<datei>` übernehmen. Eingebunden werden sie in `configuration.yaml` unter
`template:` mit `use_blueprint:`. Ablauf, Aktualisieren (erneut importieren) und Beispiele in
[`docs/anleitung.md`](docs/anleitung.md). Normaler Weg ist der Import von `main`; am
[GitHub-Release](../../releases) hängen die Blueprint-Dateien zusätzlich, unverändert mit
Kommentaren und Versionszeile, für einen festen Stand. Automations-Blueprints folgen.

## Voraussetzungen

- Home Assistant (Mindestversion steht in jedem Blueprint unter `homeassistant: min_version`)
- Sun-Integration (Sonnenstand)
- für die Helligkeit: ein Leistungssensor der PV-Module **dieser** Dachfläche (DC-Seite)

## Mitmachen

Siehe [CONTRIBUTING.md](CONTRIBUTING.md). Kurz:

```bash
uv sync --locked
uv run pytest
uv run yamllint --strict .
```

## Lizenz

MIT, siehe [LICENSE](LICENSE).
