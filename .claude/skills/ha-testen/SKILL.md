---
name: ha-testen
description: Blueprints von roof-window-blueprints vor dem Merge im echten Home Assistant des Nutzers ausprobieren – Blueprint per „Blueprint importieren“ vom PR-Zweig holen (optional ha_deploy.py), Instanz anlegen, Konfiguration prüfen, Automationen und Template-Entitäten neu laden, Zustände und Traces prüfen.
---

# Blueprints im echten Home Assistant testen

**Der Container erreicht Home Assistant nicht** (absichtlich, kein Weg ins Heimnetz). Claude Code
nennt die Befehle, der Nutzer führt sie auf seinem PC aus. Der PR wird erst nach dem Test
gemergt.

Befehle immer einzeln nennen, jeweils mit der erwarteten Ausgabe.

## 1. Branch auf den PC holen (nur für die Tests und `ha_deploy.py`)

Für den Import (Abschnitt 3) braucht der Nutzer nichts auszuchecken.

```bash
git fetch origin
git switch <feature-branch>
git pull
```

Erwartet: `Switched to branch '<feature-branch>'`, danach `Already up to date.` oder die neuen
Commits.

## 2. Vorher prüfen

```bash
uv sync --locked
uv run pytest
uv run yamllint --strict .
```

Erwartet: alle Tests grün (Live-Tests übersprungen), yamllint ohne Ausgabe. Schlägt etwas fehl,
erst das beheben – einen Blueprint, den die Tests ablehnen, lädt HA oft gar nicht erst.

## 3. Nach Home Assistant bringen (Standard: Import von GitHub)

Claude Code pusht den Arbeitszweig. Der Blueprint kommt über den Import-Dialog von HA, direkt
vom PR-Zweig. Das Repo muss öffentlich sein: HA holt die Datei ohne Anmeldung von
`raw.githubusercontent.com`.

1. Einstellungen → Automationen & Szenen → Blueprints → „Blueprint importieren“, URL der Datei
   auf dem Zweig eintragen:
   `https://github.com/astrometeo84/roof-window-blueprints/blob/<feature-branch>/blueprints/<art>/dachfenster/<datei>.yaml`
   Erwartet: Name und Beschreibung des Blueprints, darunter das Feld für den Pfad mit dem
   Vorschlag `astrometeo84/<datei>`.
2. **Vorschlag übernehmen**, speichern. Erwartet: keine Fehlermeldung. Die Datei liegt unter
   `blueprints/<art>/astrometeo84/<datei>.yaml`. Ein Template-Blueprint erscheint **nicht** in
   der Liste (sie zeigt nur Automation und Skript).
3. Template-Blueprint: Instanz in `configuration.yaml` anlegen (`template:` →
   `- use_blueprint:` mit `path: astrometeo84/<datei>.yaml`, Beispiele in
   `docs/anleitung.md`). Automations-Blueprint: Automation aus dem Blueprint anlegen.
4. Einstellungen → Werkzeuge → YAML → „Konfiguration prüfen“. Erwartet: „Konfiguration ist
   gültig“ ohne Warnung. Bei einer Warnung **nicht** neu laden oder neu starten (siehe
   „Warnungen der Prüfung“ unten).
5. Dort „YAML-Konfiguration neu laden“ → „Template-Entitäten“ (bei Automations-Blueprints
   „Automationen“). Fehlt der Punkt (noch keine Template-Entitäten), HA einmal neu starten.

**Neuer Stand auf dem Zweig:** mit derselben URL erneut importieren, Pfad unverändert lassen.
Der Dialog warnt, dass es den Blueprint schon gibt, und überschreibt die Datei. Danach
Schritt 4 und 5.

**Nach dem Merge:** einmal mit der URL von `main` importieren und überschreiben. Sonst zeigt
`source_url` in der Datei weiter auf den Zweig, den GitHub nach dem Merge löscht.

**Belegt im Quelltext** (HA-Core und Frontend, Branch `dev`, 29.11.2026; Abgleich mit
2026.11 angenommen):

| Frage | Ergebnis | Fundstelle |
|---|---|---|
| Vorschlag für den Pfad | `<Besitzer>/<Dateiname ohne .yaml>`; Repo, Zweig und Ordner fallen weg → `astrometeo84/flaeche_sonneneinfall` | `blueprint/importer.py`: `suggested_filename = f"{parsed_import_url.parts[1]}/{parsed_import_url.parts[-1]}"` und `suggested_filename = suggested_filename.removesuffix(".yaml")` |
| Pfad änderbar | ja, Textfeld vorbelegt mit dem Vorschlag; sein Inhalt geht als `path` an `blueprint/save`, das `.yaml` wieder anhängt. Wir übernehmen den Vorschlag (siehe „Überschreiben“) | Frontend `dialog-import-blueprint.ts` (Feld `id="input"`, Schlüssel `ui.panel.config.blueprint.add.file_name`); `websocket_api.py` (`ws_save_blueprint`) |
| Domain `template` | angenommen, keine Liste erlaubter Domains; geprüft wird nur, ob die Domain Blueprints registriert hat. Die Template-Integration tut das in `async_setup`. Sonst „Unsupported domain“ | `blueprint/websocket_api.py` (`ws_import_blueprint`), `models.py` (`DomainBlueprints.__init__`), `template/__init__.py`, `template/helpers.py` |
| Schrägstrich im Zweignamen | unkritisch: `^https://github.com/(?P<repository>.+)/blob/(?P<path>.+)$`, der Rest wird unverändert an `raw.githubusercontent.com` gehängt. Die Raw-URL mit `feat/flaeche-sonneneinfall` liefert die Datei (geprüft 29.11.2026) | `importer.py` (`GITHUB_FILE_PATTERN`) |
| `source_url` | wird auf die **eingegebene** URL gesetzt (die `blob`-URL, nicht die Raw-URL) und in die Datei geschrieben | `importer.py`: `imported_bp.blueprint.update_metadata(source_url=url)`; `models.py` (`update_metadata`); `ws_save_blueprint` |
| Überschreiben | nur mit `allow_override`; der Dialog setzt es gleich `exists`, und `exists` prüft den **vorgeschlagenen** Pfad. Mit übernommenem Vorschlag überschreibt ein zweiter Import also die Datei; mit geändertem Pfad käme „File already exists“ | `websocket_api.py` (`ws_import_blueprint`, `ws_save_blueprint`), `models.py` (`_create_file`) |
| Kommentare | gehen verloren, auch `# Version: … # x-release-please-version`: HA gibt die Datei mit `yaml_util.dump(self._original_data)` neu aus, statt sie roh zu schreiben | `models.py` (`Blueprint.yaml()`, `_create_file`), `websocket_api.py` (`ws_save_blueprint`) |
| „Erneut importieren“ in der Liste | nur für `automation` und `script`; die Liste lädt Template-Blueprints gar nicht. Bei gelöschtem Zweig meldet es dort „Unable to re-import the blueprint: source not found.“ | Frontend `ha-config-blueprint.ts` (`_getBlueprints`), `ha-blueprint-overview.ts` (`_reImport`) |
| Löschen | verweigert, solange eine **geladene** Instanz den Blueprint nutzt (`BlueprintInUse`); in der Oberfläche ohnehin nicht möglich (nicht in der Liste) → nur über Dateizugriff, nach Entfernen der Instanz | `models.py` (`async_remove_blueprint`), `template/helpers.py` (`_blueprint_in_use`) |
| Neu laden | `template.reload` leert vorher den Blueprint-Zwischenspeicher und liest die Datei neu | `template/services.py` (`async_reset_cache`) |

**Beim ersten Live-Test bestätigen** (Ergebnis hier nachtragen, dazu die deutschen
Menübeschriftungen):

1. Import mit vorgeschlagenem Pfad. Erwartet: Vorschlag `astrometeo84/<datei>`, Speichern ohne
   Fehler.
2. Datei ansehen (File-Editor-Add-on, nur lesen). Erwartet: keine Zeile `# Version:`, keine
   Kommentare; `source_url` zeigt auf die `blob`-URL des PR-Zweigs.
3. Zweiter Import mit derselben URL und demselben Pfad. Erwartet: Hinweis, dass der Blueprint
   schon existiert; Speichern überschreibt ohne Fehler.
4. Kleine sichtbare Änderung auf dem Zweig (z. B. ein Attribut), pushen, erneut importieren,
   Konfiguration prüfen, Template-Entitäten neu laden. Erwartet: Die Änderung ist in den
   Zuständen zu sehen, ohne Neustart.
5. Optional, nur mit einer Test-Instanz ohne `template:` und ohne Template-Helfer: Import
   versuchen. Erwartet nach Quelltext: „Unsupported domain“ (Annahme, in `docs/anleitung.md`
   so gekennzeichnet).

### Warnungen der Prüfung (gilt für beide Wege)

Die Konfigurationsprüfung meldet Fehler in Template-Blueprints nicht als Fehler: falscher Pfad,
fehlende Pflichteingabe oder unbekannter Schlüssel **unter** `use_blueprint:` nur als
**Warnung**. Neu laden ändert dann nichts (der alte Stand bleibt), aber der **nächste
Neustart** legt **alle** Template-Entitäten aus YAML lahm (Skill `sonnengeometrie`
Abschnitt 5). Bei jeder Warnung deshalb erst den Fehler beheben, nicht neu laden und nicht neu
starten.

Ein unbekannter Schlüssel **auf Ebene der Instanz** (neben `use_blueprint`, `name`,
`unique_id`) meldet die Prüfung gar nicht – HA verwirft nur diese Instanz und schreibt ins
Protokoll. Ebenso still: falsch geschriebene Eingabenamen und Werte außerhalb des Selektors
(laut Quelltext). Deshalb nach jedem Einspielen Protokolle und Benachrichtigungen ansehen
(Abschnitt 4) und prüfen, ob die Entität überhaupt da ist.

### Optional: `ha_deploy.py`

Wer das Repo auf dem PC hat und Zugriff auf den Konfigurationsordner, kann statt des Imports
das Skript nehmen. Es kopiert an **denselben Pfad** wie der Import
(`blueprints/<art>/astrometeo84/<datei>`, Konstante `HA_ORDNER`), prüft und lädt in einem
Schritt neu:

```bash
uv run scripts/ha_deploy.py --trocken
uv run scripts/ha_deploy.py
```

`--trocken` zeigt die Zielpfade und ändert nichts. Ohne `--trocken` kopiert das Skript beide
Blueprint-Arten aus dem Arbeitsverzeichnis, lässt HA die Konfiguration prüfen und lädt
Automationen **und** Template-Entitäten neu. Anders als der Import schreibt es die Datei
unverändert, mit Kommentaren; `source_url` zeigt danach wieder auf `main` (Stand im Repo),
nicht auf die beim Import eingegebene URL. Ein Neustart ist nicht nötig: Beide Neulade-Dienste leeren
vorher den Blueprint-Zwischenspeicher (Skill `sonnengeometrie` Abschnitt 5).

`ha_deploy.py` behandelt Warnungen wie Fehler: Es zeigt sie, lädt **nichts** neu und endet mit
Exit-Code 1 („Home Assistant meldet Warnungen, NICHTS neu geladen“). Dann Fehler beheben und
erneut deployen – nicht HA neu starten, sonst werden die schon kopierten Dateien aktiv. Nur wer
bewusst trotz Warnungen neu laden will: `uv run scripts/ha_deploy.py --trotz-warnungen`. Hat
das HA des Nutzers schon vorher Warnungen (etwa eine entfernte Custom-Integration), bricht das
Skript jedes Mal ab – dann erst diese beheben oder bewusst `--trotz-warnungen` nehmen.

Einstellungen stehen in `.ha.env` (Vorlage `.ha.env.example`), **nur auf dem PC des Nutzers**.
Fehlt die Datei: dem Nutzer die Vorlage zeigen und ihn bitten, sie anzulegen. Den Inhalt nie
lesen, ausgeben oder erfragen (Skill `security-secrets`).

## 4. Was der Nutzer prüfen soll

Passend zur Änderung eine kurze Liste geben, zum Beispiel:

- **Template-Blueprints:** Entwicklerwerkzeuge → Zustände, Sensor suchen. Fehlt er ganz, hat HA
  die Instanz verworfen → Protokolle. Zustand und Attribute
  (`cos_einfall`, `sonne_trifft_flaeche`, `azimut`, `neigung` bzw. `einstrahlung_w_m2`,
  `pv_leistung_kw`, `kwp`, `performance_ratio`) plausibel? Einheit und Gerätetyp richtig?
- **Sonneneinfall:** mit dem aktuellen Sonnenstand (`sun.sun`) vergleichen; Plausibilität:
  nachts `sonne_trifft_flaeche` falsch, mittags bei Südfläche kleines θ.
- **Helligkeit:** Wert zur aktuellen PV-Leistung nach der Formel aus 4.2 nachrechnen.
- **Automationen:** Automation öffnen, neue Eingaben ausfüllen und speichern (sonst gelten die
  Standardwerte). Unter ⋮ → **Traces** nachsehen, welcher Zweig lief und warum.
- **Beschattung:** Positionswerte und `cover.set_cover_position` über HomeKit-Controller prüfen,
  sobald der KIG 300 eingebunden ist (0 = zu, 100 = offen).
- **Warnung:** Meldung kommt mit `tag`, Priorität hoch, iOS `time-sensitive`; beim Schließen des
  Fensters verschwindet sie (`clear_notification`).
- Einstellungen → System → Protokolle: Fehler oder Warnungen zu den Blueprints?

Der Nutzer meldet nur Zahlen, Zustände und Schlüsselnamen zurück – keine Adresse, keinen Token,
keine Koordinaten.

## 5. Optionale Live-Prüfung

Lesend gegen die REST-API, nur vom PC des Nutzers: `scripts/run-live-tests.ps1` (Adresse und
Token per `Read-Host`, Token mit `-AsSecureString`). Ablauf in `docs/LIVE_TESTS.md`. Nie in CI,
nie im Container.

## 6. Danach

Passt alles: Der Nutzer merged den PR (oder gibt Bescheid) und importiert danach einmal von
`main` (Abschnitt 3, „Nach dem Merge“). Passt etwas nicht: Rückmeldung aufnehmen, auf
demselben Feature-Branch weiter ändern, pushen; der Nutzer importiert mit derselben URL und
demselben Pfad erneut (überschreibt die Datei), prüft die Konfiguration, lädt neu und
wiederholt Abschnitt 4.
