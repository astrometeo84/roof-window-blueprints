# Entwicklung

Gerüst aus Etappe 2; ausgebaut wird diese Datei in Etappe 8 (`docs/ENTWURF.md` Abschnitt 9).
Verbindlich ist `docs/ENTWURF.md`, die Fachgrundlagen stehen im Skill
`.claude/skills/sonnengeometrie/SKILL.md`.

## Physik

### Fläche – Sonneneinfall (4.1)

```
cos θ = sin(h) · cos(β) + cos(h) · sin(β) · cos(A_s − A_f)
θ     = acos(cos θ)
```

h und A_s aus den Attributen `elevation`/`azimuth` von `sun.sun`, β und A_f aus den Eingaben;
alles in Grad, in der Vorlage mit `pi / 180` ins Bogenmaß. cos θ wird vor `acos` mit `clamp`
auf [−1, 1] begrenzt. Eigenheiten (Rundungsrauschen bei 90°, h > 0, Formel dreimal im
Blueprint, Verhalten ohne Sonnenstand) und Belege: Skill `sonnengeometrie`, Abschnitte 2 und 3.

Belege für die Azimut-Zählweisen in der Anleitung (nachgelesen am 22.12.2026):

- **Solar Forecast ML:** Der Einrichtungsdialog nennt „Azimuth: 0°=North, 90°=East, 180°=South,
  270°=West“ und „Tilt: 0°=horizontal, 90°=vertical“, zitiert in
  [Issue #151](https://github.com/Zara-Toorox/Solar-Forecast-ML/issues/151) (Kommentar vom
  08.07.2026). Der Kommentar nennt den Dialogtext veraltet; dabei geht es um den kWh-Sensor, nicht um
  die Winkel.
- **Forecast.Solar in Home Assistant:** `components/forecast_solar/strings.json` („0 = North, 90 =
  East, 180 = South, 270 = West“, Neigung „0 = Horizontal, 90 = Vertical“); `coordinator.py` rechnet
  für die API um (`azimuth % 360 - 180`).
- **Forecast.Solar-API:** <https://doc.forecast.solar/api:estimate> (−90 = Ost, 0 = Süd, 90 = West).
- **Solcast:** <https://docs.solcast.com.au/docs/section/rooftop-pv-power> (0 = Nord, gegen den
  Uhrzeigersinn positiv, Ost = −90).

### Fläche – Helligkeit aus PV (4.2)

```
G = P[kW] / (kWp · PR) · 1000      # Einstrahlung auf die Fläche in W/m²
E = G · lux_pro_w_m2               # Helligkeit in lx
```

P ist die DC-Leistung der Module dieser Fläche, PR gilt DC-seitig (Standard 0,85, ADR-0001).
Die Einheit von P liest jede Vorlage selbst aus `unit_of_measurement` und vergleicht sie exakt
(`W`, `kW`, `mW`, `MW`; sonst nicht verfügbar, ADR-0002); nicht in `variables`, die HA nur
beim Laden auswertet. Prüfung und Formel stehen viermal im Blueprint (`availability`, Zustand,
`einstrahlung_w_m2`, `pv_leistung_kw`); `test_zustand_und_attribute_stimmen_ueberein` hält sie
gleich. `states()` liefert Text, deshalb `is_number(p)` statt `is number`. E wird aus dem
ungerundeten G gerechnet. Grenzen und Belege: Skill `sonnengeometrie`, Abschnitt 4.

## Logik: Dachfenster offen – Warnung (4.4)

Verbindlich ist `docs/ENTWURF.md` 4.4; hier nur, wie der Blueprint es umsetzt.

- **Auslöser** mit `id`: `weg` (Person verlässt `home`, nicht nach `unknown`/`unavailable`),
  `abend` (Uhrzeit), `dwd` (State-Trigger ohne `to`/`from`, sieht auch Attributänderungen),
  `regen` (`time_pattern`, Auswahl `/5` … `/30`), `lange` (Template-Trigger mit `now()` und
  `last_changed`), `zu` (Kontakt `to: "off"`).
- **Variablen** werden beim Start jedes Laufs der Reihe nach berechnet; spätere sehen frühere
  (`helpers/script_variables.py`): `stufe`, `minuten_seit`, `tag`, `dienste`, `dwd` (Stufe der
  gewählten Arten vor und nach der Änderung, Name der höchsten Warnung), `melden`,
  `regen_noch_nicht_gemeldet`, `titel`, `text`.
- **Stufe zweimal:** im Template-Trigger (dort gibt es nur die `trigger_variables`, also nur
  `!input`) und in der Variable `stufe`. `test_trigger_und_variable_rechnen_gleich` prüft, dass
  beide auf einem Raster aus Winkeln und Zeiten gleich entscheiden.
- **Ablauf:** ein `choose` mit drei Zweigen (Löschen, Regenprüfung, übrige Anlässe).
  Abgebrochen wird nur über die Bedingungen von `choose` und `if`, nicht über `condition`-Schritte
  in verschachtelten Abläufen. Jeder Warnzweig prüft den Kontakt direkt vor dem Senden noch
  einmal. Der Block zum Senden steht zweimal und ohne YAML-Anker (ein Anker nur mit Beleg, dass
  HA ihn beim Laden und beim Import auflöst); `test_warnung_sende_bloecke_gleich` hält beide
  gleich.
- **Dienstname:** `notify.` + `slugify('mobile_app_' ~ device_attr(id, 'name'))`; Geräte ohne
  Eintrag im Register werden übersprungen.

## Logik: Beschattung (4.3)

Verbindlich ist `docs/ENTWURF.md` 4.3; hier nur, wie der Blueprint es umsetzt (Stand PR 7c: Rechnung,
Ziel, Fahren am Tag, Handbedienung und nicht ausgeführte Befehle).

- **Ein Schritt „Rechnen“** mit allen Variablen der Reihe nach, danach je Helfer ein `if`, das nur bei
  einer Änderung schreibt. Oben unter `variables:` stehen nur Eingaben; Zustände liest erst `actions:`,
  weil HA oberste `variables:` vor dem Warten in der Schlange rendert.
- **Fleck-Regel geschlossen gerechnet**, nicht Streifen für Streifen: Jede Bedingung hat die Form
  a · s + c > 0 und schneidet das Glas unten oder oben ab. Das untere Ende des Rests ist s_Treffer.
  `test_gegen_unabhaengige_rechnung` vergleicht mit einer Rechnung Streifen für Streifen.
- **Rollladen-Abstand a:** Die Fleck-Regel rechnet mit der Rollladenkante, nicht mit dem Treffer
  (`versatz` = a · v). Geteilt wird durch `cos_einfall`, weil `strahl` dafür > 0 garantiert; selbst
  gerechnet könnte cos θ 0 sein, wenn `sun.sun` schon weiter ist als der Sensor.
  `test_rollladen_abstand_gegen_unabhaengige_rechnung` verfolgt die Strahlen zurück zur Rollladen-Ebene.
- **Stützpunkte:** `punkte` ist die geprüfte, sortierte Liste, `[]` ohne Eintrag, `none` bei Fehlern (dann
  kein Ziel, ADR-0005). `motor` rechnet Gesamtziel und Tisch-Ziel in einer Vorlage um, damit beide immer
  dieselbe Umrechnung nutzen.
- **cos θ** kommt aus dem Attribut `cos_einfall` (vier Stellen) des Sensors aus 4.1, nicht aus dem auf
  0,1° gerundeten Zustand. h und A_s kommen aus `sun.sun`.
- **Zeit in ganzen Sekunden**, abgeschnitten: Der Minutentakt kommt um Millisekunden versetzt; sonst
  würde manchmal erst nach 11 statt 10 min geschaltet.
- **ΔT auf zwei Stellen gerundet:** 20,1 − 15,1 ergibt in Gleitkomma mehr als 5.
- **`ziel` ist `none`**, wenn nicht gerechnet werden kann; `grund` nennt die Ursache. Ein
  `input_datetime` ohne Datum zählt wie ein Helfer ohne Wert.
- **Erster Lauf:** erkannt an Position −1 und Uhrzeit 00:00:00 des letzten Befehls. Der Zeitstempel muss
  dabei größer als 0 sein, denn in der Zeitzone UTC ist auch 0 (keine) 00:00 Uhr.
- **Schritt „Fahrt entscheiden“:** `fahrt_grund` geht die Hindernisse in der Reihenfolge aus ENTWURF durch
  und nennt das erste; nur bei „Fahrt“ wird gesendet. Danach schreibt je ein `if` Position, Zeitpunkt und
  Ausgangsposition, der letzte Schritt sendet. Scheitert ein Helfer, endet der Lauf vor dem Senden.
- **Wartezeit:** gilt ab dem Befehl und ab `last_changed` des Rollladens und endet, sobald die Position zum
  letzten Befehl passt. `last_changed` deckt die Rückkehr aus `unavailable` und den HA-Start ab.
- **Neustart während einer Verzögerung:** Neuere HA-Versionen hängen die Auslöser kurz vor „start“ ein, der
  Minutentakt kann also zuerst kommen. Deshalb zählt auch `last_changed` von „Schwelle gekreuzt um“: Liegt
  es 60 s oder mehr hinter dem gespeicherten Zeitpunkt, war dazwischen ein Neustart.
- **Bezug:** In der Pause steht der letzte Befehl auf −1. Danach wird die erste sichere Position der Bezug
  und im selben Lauf darf gefahren werden.
- **Verloren oder von Hand?** `nicht_ausgefuehrt` und `hand_beginn` schließen sich aus: Steht der Rollladen
  noch an der Ausgangsposition (bis 2 %), ist der Befehl verloren, sonst war es Hand. Ist die Ausgangsposition
  gleich dem letzten Befehl, war dieser bestätigt; dann ist jede Abweichung Handbedienung.
- **Erneutes Verstellen** sieht nur der Auslöser „rollladen“ (`from_state`, `to_state`). Er kommt nicht
  wieder, deshalb zählt er auch in der Wartezeit.
- **Letzte Öffnungszeit** (`letzte_oeffnung`) ist ein Zeitstempel. Handpause und Stopp enden, wenn ihr
  Beginn davor liegt; so geht kein Ende verloren, auch wenn HA zur Öffnungszeit nicht lief.
- **Kurz oder lang** wird nicht gespeichert, sondern in jedem Lauf aus Position und letztem Befehl bestimmt.
  Der Bezug bleibt deshalb während der Handpause stehen.
- **Zähler:** steigt erst beim Senden des nächsten Versuchs, der dritte erfolglose zusammen mit dem Stopp.
  Die Meldung kommt nur in dem Lauf, der die 3 schreibt (`stopp_neu`).
- **Tisch-Fahrt:** `p_motor_tisch` ist das Tisch-Ziel allein als Motorposition. Es entscheidet nur, ob die
  kürzeren Abstände gelten; gefahren wird auf `p_motor`.
- **Nackte Wörter in Vorlagen:** `false` als Text ist in HA keine falsche Aussage, sondern der Text „false“,
  und der ist wahr. Deshalb `{{ false }}`.
- **Regel-Eingaben ohne Ersatzwert:** Steht in YAML z. B. bei `fahrt_abstand` keine Zahl, bricht der Lauf ab,
  bevor er sendet. Das ist so gewollt.

## Testaufbau

- Die Tests lesen die Jinja-Vorlagen direkt aus den Blueprint-Dateien (`tests/conftest.py`), keine
  Kopien. Standardwerte über `input_default()`.
- `conftest.py` baut nach, was die Vorlagen von Home Assistant nutzen: `states`, `state_attr`,
  `is_state`, `has_value`, `sin`, `cos`, `acos`, `pi`, `clamp`, `float` (mit HA-Verhalten: ohne
  Standardwert ist eine unbrauchbare Eingabe ein Fehler). `tests/test_vorlagen.py::TestNachbau`
  prüft den Nachbau selbst.
- `conftest.py::blueprint_variablen` löst den Abschnitt `variables:` eines Blueprints auf wie
  HA (`!input` → Wert der Eingabe, sonst Standardwert, sonst Fehler wie `MissingInput`).
  Template-Variablen rendert es der Reihe nach mit dem Kontext (z. B. `trigger`) und den
  früheren Variablen; `trigger_variablen` löst `trigger_variables:` auf (nur `!input`).
- Für Automations-Blueprints (Etappe 6) zusätzlich nachgebaut, je mit Test in `TestNachbau`:
  Zustandsobjekte `states['x']` mit `state`, `attributes`, `last_changed`, `name` (fehlende
  Entität → `None`), festes `now()` mit Zeitzone (`conftest.JETZT`), `as_timestamp`,
  `is_number` (lehnt `nan`/`inf` ab), `int` wie in HA (ohne Standardwert ein Fehler),
  `device_attr` aus einer Gerätetabelle (unbekannt → `None`) und `slugify`. Der
  `slugify`-Nachbau folgt den Schritten von python-slugify ohne neue Abhängigkeit und deckt nur
  ab, was der Dienstname braucht; die übrige Umschrift von unidecode (Ø, æ, ł), `unknown` bei
  leerem Ergebnis und das Entfernen des Kommas zwischen Ziffern („Pixel 1,5“ → in HA
  `pixel_15`) sind bewusst nicht nachgebaut. Die Testfälle „Jörg’s Handy“, „Jörg's Handy“
  und „Straße“ sind live bestätigt (ENTWURF 8, L5). Die Antwort von `weather.get_forecasts`
  ist ein Wörterbuch in der Form aus L7.
- `tests/test_struktur.py`: Versionskopf, Release-Kette, eindeutige Dateinamen, nur `.yaml`
  unter `blueprints/`, Kopfdaten und `min_version`, jede Eingabe deklariert und benutzt, eine
  Entität je Template-Blueprint, Eingaben und Sensor-Optionen je Blueprint; CI-Fixtures: nur
  erlaubte Schlüssel, `use_blueprint`-Pfad vorhanden, nur echte Eingaben, Pflichteingaben
  belegt, je Template-Blueprint eine minimale und eine vollständige Instanz; Zugangsdaten.
- `tests/test_vorlagen.py`: je Blueprint eine Klasse, die Zustand, Attribute und
  `availability` aus der Blueprint-Datei rendert; bei der Warnung die Variablen, den
  Template-Trigger und die Bedingungen der Regenprüfung.
- `tests/test_struktur.py`, Warnung: Schlüssel, Pflicht und Startwerte der Eingaben, Abschnitte
  (zugeklappt nur DWD und Winkel, dort jede Eingabe mit Startwert), Selektoren, DWD-Tabelle gegen
  ENTWURF 4.4, `mode`, `min_version`, `trigger_variables` nur `!input`, jeder Auslöser genau,
  erneute Kontaktprüfung vor jedem Senden, beide Sendeblöcke gleich, kein YAML-Anker; je
  Automations-Blueprint eine minimale und eine vollständige Instanz in
  `tests/fixtures/automations.yaml`.
- `tests/test_struktur.py`, Beschattung: Schlüssel, Pflicht, Startwerte und Selektoren der Eingaben,
  `mode`, `stored_traces`, `min_version`, oben nur Eingaben, jeder Auslöser genau, kein Warten im
  Ablauf, genau ein Sendeschritt und der zuletzt.
- `tests/test_deploy.py`: `scripts/ha_deploy.py` ohne Netz.
- `tests/test_bilder.py`: Jedes Zeichenskript läuft mit `--ziel` in eine temporäre Datei; das
  Ergebnis muss Byte für Byte der eingecheckten SVG unter `docs/bilder/` entsprechen. Die
  Meldung nennt den Befehl zum Neuerzeugen. Die Skripte schreiben ausdrücklich LF, sonst bräche
  der Vergleich unter Windows (nur dort prüfbar, nicht im Container: `uv run pytest
  tests/test_bilder.py` mit und ohne `newline="\n"`). Dazu: Jedes SVG unter `docs/bilder/` hat
  ein Skript, und die Skizze zeigt den Prüfwert 66,5 aus ENTWURF 4.3 (der Gleichlauf allein
  beweist nicht, dass das Skript richtig rechnet).
- `tests/test_anleitung.py`: `docs/anleitung.md` gegen das Repo – Import-URL zeigt auf einen
  vorhandenen Blueprint und ist dessen `source_url`; `use_blueprint: path:` (in den Beispielen
  und im Fließtext), vorgeschlagener Pfad und Ablageort passen zu `HA_ORDNER` in
  `scripts/ha_deploy.py` und zum Besitzer in `source_url`.
- `tests/test_tipps_kig300.py`: `docs/tipps-velux-kig300.md` verlinkt das Skript
  `docs/rollladen-fahrzeit-messen.yaml`, jeder YAML-Link (ohne Anker/Titel) zeigt auf eine
  vorhandene Datei; das Skript ist YAML mit `fields` und `sequence`, jedes Feld wird in der
  Sequenz benutzt (sonst führe ein umbenanntes `ziel` über `default(100)` still ganz auf), die
  Fahrt geht an das Feld mit dem cover-Selektor; keine konkrete Entitäts-ID (`domain: cover` im
  Selektor und Namen hinter `action:` zählen nicht, `action: script.<name>` schon) und keine
  `device_id`/`area_id`. Die Domänen stehen in einer festen Liste. `TestErkennung` prüft die
  Erkennung selbst. Ob HA das Skript ausführt, zeigt nur der Test am Gerät.
- **Beschattung:** `conftest.py::fuehre_aus` spielt `actions:` durch: `variables`, `repeat` mit `for_each`,
  `if`/`then` mit Vorlagen-Bedingung und die benutzten Dienste, die in die Zustandstabelle schreiben
  (`last_changed` nur bei einem Wechsel). Jeder andere Schritt ist ein Fehler, kein stilles
  Überspringen. So laufen Tests über mehrere Minuten. `TestBeschattungRechnung` deckt die Eigenheiten
  im Skill `sonnengeometrie` Abschnitt 6 und die Prüfwerte zu Regeln, Modus und Kalibrierung ab;
  `TestBeschattungFahrt` prüft die Ausführung am Tag: Fahrt-Filter, Wartezeit, Bezug, Pause, Ausfall,
  Fenster, Öffnen am Tag und den ersten Lauf, dazu einen Ablauf Minute für Minute. Der Nachbau lässt die
  Position nach dem Befehl stehen, bis der Test das Ende der Fahrt meldet (wie das Gateway, ENTWURF 2).
  `TestBeschattungHand` prüft Beginn, Arten und Ende der Handpause, erneutes Verstellen, nicht ausgeführte
  Befehle, Stopp, Freigabe und Meldung (mit und ohne Empfänger). Der Auslöser trägt dabei alte und neue
  Position wie in HA. `TestBeschattungNacht` prüft den Nachtmodus (einmal je Einschalten, Vorrang,
  Nachholen, Mitternacht), `TestBeschattungMorgen` das Morgen-Öffnen (ausstehend, erfolgt, verpasst) und eine
  ganze Nacht Minute für Minute.
- **Zwischenspeicher:** `render()` übersetzt jede Vorlage nur einmal, das spart fast die ganze Laufzeit.
  `test_zwischenspeicher_haelt_keine_zustaende_fest` sichert, dass die Werte trotzdem frisch sind.
- Die CI lässt zusätzlich echtes Home Assistant die Konfiguration prüfen, mit
  `--fail-on-warnings`. Grenze: Schemafehler einer Template-Instanz (z. B. unbekannter
  Schlüssel) verwirft HA, die CI bleibt grün, nur eine Meldung im Log – belegt (Gegenprobe
  PR #3). Ladefehler werden erst durch `--fail-on-warnings` rot – für einen falschen `path`
  belegt (Gegenprobe PR #3), für eine fehlende Pflichteingabe nur laut Quelltext (Skill
  `sonnengeometrie`, Abschnitt 5). Bei Automations-Blueprints wird der HA-Job **nie** rot, auch nicht bei
  fehlender Pflichteingabe oder falschem `path`; HA schreibt nur `ERROR:` ins Log – belegt
  (Gegenprobe PR #12, Läufe 50115195730, 50115648023, 50115649983; Skill `sonnengeometrie`,
  Abschnitt 5). Vorlagen wertet `check_config` gar nicht aus; ob der Nachbau
  in `conftest.py` zu HA passt, zeigt nur das echte HA. Die Tests sind die eigentliche Sicherung.

## Taugen die Tests etwas?

Gegenproben: Code absichtlich kaputt gemacht (per `git stash` bzw. `git worktree`, nie
`git checkout --`/`git restore`; Gegenproben der CI per Commit und Revert auf dem PR) und
geprüft, ob die Tests anschlagen.

| Etappe | Absichtlich eingebauter Fehler | Test, der anschlägt |
|---|---|---|
| 2 | Release-Workflow mit fester Dateiliste statt Muster | `test_release_workflow_haengt_alle_blueprints_per_muster_an` |
| 2 | `refactor` im CHANGELOG sichtbar | `test_sichtbare_changelog_abschnitte` |
| 2 | Blueprint fehlt in `extra-files` | `test_extra_files_nennt_genau_die_blueprints` |
| 2 | zwei Blueprints mit gleichem Dateinamen (automation/template) | `test_blueprint_dateinamen_sind_eindeutig` |
| 2 | Markierung `x-release-please-version` entfernt | `test_versionskopf_vorhanden`, `test_versionskopf_passt_zum_manifest` |
| 2 | `pyproject.toml` auf `version = "0.1.0"` | `test_pyproject_version_bleibt_eingefroren` |
| 2 | Projektversion in `uv.lock` auf `0.1.0` | `test_uv_lock_fuehrt_projektversion_null` |
| 2 | CONTRIBUTING: `perf` löst kein Release aus | `test_contributing_tabelle_passt_zur_konfiguration` |
| 2 | `ha_deploy.py` ohne `template/reload` | `test_laedt_automationen_und_templates_nach_der_pruefung` |
| 2 | Nachbau `float` ohne Standardwert liefert still 0.0 (wie Jinja) | `TestNachbau::test_float_ohne_standard_ist_ein_fehler` |
| 2 | `ha_deploy.py`: gescheitertes scp nicht abgefangen (Traceback mit Adresse) | `test_scp_fehler_ohne_adresse_und_mit_hinweis` |
| 2 | `ha_deploy.py`: Antwort der Prüfung ohne dict gilt als gültig | `test_unerwartete_antwort_der_pruefung_laedt_nichts` |
| 2 | `ha_deploy.py`: Neuladen schon mit `HA_URL` ohne `HA_TOKEN` | `test_main_spricht_ha_nur_mit_url_token_und_dateien_an` |
| 2 | `ha_deploy.py`: Warnungen der Prüfung verschluckt | `test_warnungen_der_pruefung_werden_gezeigt` (in Etappe 3 abgelöst durch `test_warnungen_brechen_ab_und_laden_nichts`, prüft weiter die Ausgabe) |
| 2 | `ha_deploy.py`: 401 ohne Hinweis auf Adminrechte | `test_401_nennt_token_und_adminrechte` |
| 2 | Blueprint mit Endung `.yml` | `test_unter_blueprints_nur_yaml_dateien` |
| 2 | Netzfehler-Text mit Hostnamen ausgegeben – **erst nicht erkannt** (Test nutzte Fehler ohne Host), Test nachgeschärft | `test_gibt_weder_token_noch_adresse_aus` |
| 2 | HA-Job ohne `--fail-on-warnings` / ohne Kopie der `secrets.yaml` / wieder mit `frenck/action-home-assistant` (Probe mit dem Workflow-Entwurf) | `test_ha_job_prueft_mit_fail_on_warnings` |
| 2 | `--entrypoint ""` entfernt – **erst nicht erkannt** (Test fand den Begriff im Kommentar, dann nur in einem der zwei `docker run`), Test nachgeschärft: nur Befehlszeilen, jeder Aufruf einzeln | `test_ha_job_prueft_mit_fail_on_warnings` |
| 2 | `setup-uv@v10` bzw. `@v7` statt vollständiger Version | `test_setup_uv_mit_vollstaendiger_version` |
| 2 | Exit-Code verschluckt (`--fail-on-warnings \|\| true`, `continue-on-error: true`), `--entrypoint` nur im Kommentar am Zeilenende – **erst nicht erkannt** (Befund `test-manager`), Test nachgeschärft | `test_ha_job_prueft_mit_fail_on_warnings` |
| 2 | `secrets.yaml` in falsches Ziel kopiert | `test_ha_job_prueft_mit_fail_on_warnings` |
| 2 | Release-Workflow als `.yaml` mit `setup-uv@v10` – **erst nicht erkannt** (feste Dateinamen, still übersprungen), jetzt per Muster | `test_setup_uv_mit_vollstaendiger_version` |
| 3 | Sonneneinfall: Begrenzung vor `acos` im Zustand entfernt | `test_cos_knapp_ueber_eins`, `test_cos_knapp_unter_minus_eins` |
| 3 | Sonneneinfall: Begrenzung in `cos_einfall` entfernt – **nicht erkennbar**: `round(4)` macht aus 1.0000000000000002 ohnehin 1.0; die Begrenzung bleibt, damit die drei Vorlagen gleich rechnen (Kommentar im Blueprint) | – |
| 3 | Sonneneinfall: Grad statt Bogenmaß | `test_testwerte_aus_dem_entwurf` und 14 weitere |
| 3 | Sonneneinfall: Prüfung h > 0 entfernt | `test_nachts_trifft_keine_sonne_auch_wenn_cos_positiv`, `test_hoehe_genau_null_trifft_nicht`, `test_zustand_und_attribute_stimmen_ueberein` |
| 3 | Sonneneinfall: h ≥ 0 statt h > 0 | `test_hoehe_genau_null_trifft_nicht` |
| 3 | Sonneneinfall: cos θ vor dem Vergleich nicht gerundet | `test_rundungsrauschen_bei_90_grad_trifft_nicht` |
| 3 | Sonneneinfall: vor dem Vergleich auf drei statt vier Stellen gerundet – **erst nicht erkannt** (Befund `test-manager`), Test ergänzt | `test_auf_vier_stellen_gerundet_nicht_weniger` |
| 3 | Sonneneinfall: Rechenreihenfolge im Zustand geändert (`h * pi / 180` statt `h * r`), Ausreißer über 1 verschwinden – **erst nicht erkannt** (Tests prüften ihre Voraussetzung nicht, Befund `test-manager`), Voraussetzung jetzt mit der Vorlage selbst geprüft | `test_cos_knapp_ueber_eins`, `test_cos_knapp_unter_minus_eins` |
| 3 | Sonneneinfall: `availability` immer wahr | `test_ohne_sonnenstand_nicht_verfuegbar_und_kein_fehler` |
| 3 | Sonneneinfall: Prüfung auf Zahl im Zustand entfernt (Vorlagenfehler ohne Sonnenstand) | `test_ohne_sonnenstand_nicht_verfuegbar_und_kein_fehler` |
| 3 | Sonneneinfall: im Zustand A_s + A_f statt A_s − A_f | `test_testwerte_aus_dem_entwurf`, `test_kompass_im_uhrzeigersinn`, `test_zustand_und_attribute_stimmen_ueberein` |
| 3 | Sonneneinfall: Zustand nicht auf eine Stelle gerundet | `test_eine_nachkommastelle`, `test_neigung_90_senkrechte_fassade`, `test_azimut_0_und_360_sind_gleich` |
| 3 | Sonneneinfall: Neigung und Azimut vertauscht | `test_testwerte_aus_dem_entwurf` und 9 weitere |
| 3 | Sonneneinfall: Standardwert für `azimut` | `test_azimut_und_neigung_sind_pflicht`, `test_sonneneinfall_eingaben`, `test_fixture_je_template_blueprint_minimal_und_vollstaendig` |
| 3 | `min_version` 2025.3.0 trotz `clamp` | `test_min_version_reicht_fuer_clamp` |
| 3 | Attribut `azimut` zeigt die Neigung | `test_attribute_zeigen_die_eingaben` |
| 3 | Fixture: falscher `path`, unbekannter Schlüssel, unbekannte Eingabe, fehlende Pflichteingabe | `test_fixture_template_instanzen_passen_zum_blueprint`, `test_fixture_je_template_blueprint_minimal_und_vollstaendig` |
| 3 | `ha_deploy.py` lädt trotz Warnungen der Prüfung neu (alter Stand, per `git stash`) | `test_warnungen_brechen_ab_und_laden_nichts`, `test_trotz_warnungen_laedt_bewusst_neu`, `test_main_reicht_trotz_warnungen_durch` |
| 3 | `ha_deploy.py`: `main` gibt 0 statt des Ergebnisses zurück – **erst nicht erkannt** (Befund `test-manager`), Test ergänzt | `test_main_endet_bei_warnungen_mit_1` |
| 3 | `ha_deploy.py`: `--trotz-warnungen` übergeht auch Fehler – **erst nicht erkannt** (Befund `test-manager`), Test ergänzt | `test_trotz_warnungen_uebergeht_keine_fehler` |
| 3 | `ha_deploy.py`: Adresse in der Ausgabe bei Warnungen – **erst nicht erkannt** (Befund `test-manager`), Test erweitert | `test_gibt_weder_token_noch_adresse_aus` |
| 3 | `ha_deploy.py`: Abbruch bei Warnungen mit Exit-Code 0 | `test_warnungen_brechen_ab_und_laden_nichts`, `test_main_endet_bei_warnungen_mit_1` |
| 3 | CI, PR #3: falscher `path` in der Fixture (Commit + Revert) – HA-Job rot (Exit-Code 1) | `test_fixture_template_instanzen_passen_zum_blueprint` und HA-Job |
| 3 | CI, PR #3: unbekannter Schlüssel in einer Instanz (Commit + Revert) – **vom HA-Job nicht erkannt** (wie erwartet; nur Log-Meldung) | nur `test_fixture_template_instanzen_passen_zum_blueprint` |
| 3 | `ha_deploy.py`: Ziel wieder wie der Repo-Ordner (`HA_ORDNER = "dachfenster"` statt des Pfads, den der Import vorschlägt; in einer Wegwerf-Kopie) | `test_kopiert_beide_arten_an_den_pfad_des_imports`, `test_ordner_in_ha_ist_der_besitzer_aus_source_url`, `test_trocken_kopiert_nichts`, `test_scp_ruft_je_datei_scp_mit_schraegstrich`, `test_scp_fehler_ohne_adresse_und_mit_hinweis` |
| 3 | `dachfenster-geometrie.svg` um ein Zeichen geändert (`</svg >`; in einer Wegwerf-Kopie) | `test_bild_entspricht_dem_skript[skizze_dachfenster.py]`, Meldung nennt `uv run python scripts/skizze_dachfenster.py` |
| 3 | `flow-beschattung.svg` um ein Zeichen geändert (`Entscheidungsbaun`; in einer Wegwerf-Kopie) | `test_bild_entspricht_dem_skript[flow_beschattung.py]`, Meldung nennt `uv run python scripts/flow_beschattung.py` |
| 3 | Anleitung: Import-URL auf eine Datei, die es nicht gibt (in einer Wegwerf-Kopie, ebenso die folgenden) | `test_import_urls_zeigen_auf_vorhandene_blueprints` |
| 3 | Anleitung: `use_blueprint: path: dachfenster/…` (Repo-Ordner statt Besitzer) | `test_use_blueprint_pfad_passt_zu_import_und_ha_deploy` |
| 3 | Anleitung: `use_blueprint: path:` mit falschem Dateinamen | `test_use_blueprint_pfad_passt_zu_import_und_ha_deploy` |
| 3 | Anleitung: vorgeschlagener Pfad im Fließtext falsch (`astrometeo84/sonneneinfall`) | `test_vorschlag_und_ablage_im_text_passen` |
| 3 | `HA_ORDNER = "dachfenster"` (Anleitung unverändert) | `test_besitzer_der_import_url_ist_ha_ordner`, `test_use_blueprint_pfad_passt_zu_import_und_ha_deploy`, `test_vorschlag_und_ablage_im_text_passen` |
| 3 | Besitzer in `source_url` des Blueprints geändert (Anleitung unverändert) | `test_import_urls_zeigen_auf_vorhandene_blueprints`, `test_use_blueprint_pfad_passt_zu_import_und_ha_deploy`, `test_ordner_in_ha_ist_der_besitzer_aus_source_url`, `test_kopfdaten` |
| 3 | Anleitung: `path:` im Fließtext falsch (`astrometeo84/falsch.yaml`) – **erst nicht erkannt** (nur YAML-Blöcke geprüft, Befund `test-manager`), Test nachgeschärft | `test_use_blueprint_pfad_passt_zu_import_und_ha_deploy` |
| 3 | Anleitung: Ablageort in HA mit Repo-Ordner (`blueprints/template/dachfenster/…`) – **erst nicht erkannt** (Muster enthielt `HA_ORDNER` fest, Befund `test-manager`), Test nachgeschärft | `test_vorschlag_und_ablage_im_text_passen` |
| 3 | Skizze rechnet mit anderem Tisch (x_S 2,1 m), SVG neu erzeugt – vom Gleichlauf **nicht erkennbar** (Befund `test-manager`), Test ergänzt | `test_skizze_zeigt_den_pruefwert_aus_dem_entwurf` |
| 3 | zusätzliches SVG unter `docs/bilder/` ohne Skript | `test_jedes_bild_hat_ein_skript` |
| 3 | `initial-version` fehlt in `.release-please-config.json` (per `git stash`; release-please schlug dann 1.0.0 vor) | `test_erste_version_ist_0_1_0` |
| Doku | Tipps KIG 300: Link auf das Skript zeigt auf eine fehlende Datei bzw. ist entfernt (in einer Wegwerf-Kopie, ebenso die folgenden) | `test_yaml_links_der_tipps_zeigen_auf_vorhandene_dateien` |
| Doku | Fahrzeit-Skript: `sequence` bzw. `fields` umbenannt, Datei kein gültiges YAML | `test_skript_ist_yaml_mit_fields_und_sequence` (und die beiden folgenden) |
| Doku | Fahrzeit-Skript: Feld `ziel` umbenannt, Vorlage nutzt weiter `ziel` – **erst nicht erkannt** (Befund `test-manager`), Test ergänzt; ebenso zusätzliches Feld ohne Verwendung | `test_jedes_feld_wird_in_der_sequenz_benutzt` |
| Doku | Fahrzeit-Skript: Fahrt an `{{ [rollladen] }}` statt an das Feld bzw. an `cover.dachfenster` | `test_rollladen_feld_ist_ziel_der_fahrt` |
| Doku | Fahrzeit-Skript: Entitäts-Selektor wieder in der Kurzform `entity: domain: cover` statt `filter: domain: cover` | `test_rollladen_feld_ist_ziel_der_fahrt` |
| Doku | Fahrzeit-Skript: `device_id` im `target` | `test_skript_ohne_konkrete_entitaets_id` |
| Doku | Erkennung nimmt `action: script.<name>` aus – **erst nicht erkannt** (Befund `test-manager`), Test ergänzt | `TestErkennung::test_skript_als_aktion_bleibt_entitaets_id` |
| Doku | Fahrzeit-Skript: `entity_id: cover.dachfenster` im `target` bzw. `state_attr('cover.dachfenster', …)` in einer Vorlage | `test_skript_ohne_konkrete_entitaets_id` |
| Doku | Erkennung nimmt Aktionen nicht aus (`cover.set_cover_position` gilt als Entität) | `test_skript_ohne_konkrete_entitaets_id`, `TestErkennung::test_selektor_und_aktion_sind_keine_entitaets_id` |
| Doku | Erkennung zählt jedes bloße `cover` (`domain: cover` schlägt an) | `test_skript_ohne_konkrete_entitaets_id`, `TestErkennung::test_selektor_und_aktion_sind_keine_entitaets_id`, `TestErkennung::test_entitaets_id_wird_gefunden` |
| Doku | Erkennung findet gar nichts | `TestErkennung::test_entitaets_id_wird_gefunden` |
| 6 | Warnung: Summe statt Maximum der Regenmengen | `test_regen_maximum_im_zeitraum` |
| 6 | Warnung: Regen `>` statt `>=` Schwelle | `test_regen_maximum_im_zeitraum`, `test_schwelle` |
| 6 | Warnung: `regen_stunden` nicht beachtet | `test_regen_maximum_im_zeitraum` |
| 6 | Warnung: in der Variable `stufe` „kleine Öffnung“ vor „ganz offen“ | `test_ueberlappung_ganz_offen_gewinnt`, `test_trigger_und_variable_rechnen_gleich` |
| 6 | Warnung: Template-Trigger ohne `m > 0` (Zeit 0 schaltet nicht ab) | `test_zeit_null_schaltet_ab` |
| 6 | Warnung: Template-Trigger ohne `is_state(kontakt, 'on')` | `test_lange_nur_bei_offenem_kontakt`, `test_lange_kontakt_als_entitaet_fehlt`, `test_warnung_ausloeser` |
| 6 | Warnung: Template-Trigger nimmt für „kleine Öffnung“ `minuten_offen` | `test_lange_je_stufe`, `test_kleine_oeffnung_kuerzer_meldet_frueher`, `test_zeit_null_schaltet_ab`, `test_trigger_und_variable_rechnen_gleich` |
| 6 | Warnung: Template-Trigger meldet erst ab der größeren Zeit | `test_lange_je_stufe`, `test_lange_ohne_winkelsensor_grenze`, `test_kleine_oeffnung_kuerzer_meldet_frueher`, `test_zeit_null_schaltet_ab`, `test_trigger_und_variable_rechnen_gleich` |
| 6 | Warnung: Betrag des Winkels fehlt in der Variable | `test_stufe_mit_startwerten`, `test_trigger_und_variable_rechnen_gleich` |
| 6 | Warnung: Regen-Helfer `<=` statt `<` | `test_regen_helfer_gegen_oeffnung` |
| 6 | Warnung: Helfer ohne `timestamp` meldet nicht | `test_regen_helfer_ohne_timestamp_meldet` |
| 6 | Warnung: DWD aus `unknown`/`unavailable`/`None` zählt nicht als Anstieg | `test_aus_unbekannt_zaehlt_als_null` |
| 6 | Warnung: DWD filtert die Warnart nicht | `test_hoechste_stufe_der_gewaehlten_arten`, `test_nicht_gewaehlte_art_meldet_nicht`, `test_gewitter_dazu_bei_gleichem_zustand`, `test_keine_warnart_gewaehlt_meldet_nie` |
| 6 | Warnung: DWD nimmt bei Gleichstand den letzten Namen | `test_gleichstand_kleinstes_n` |
| 6 | Warnung: DWD vergleicht den Zustand des Sensors statt der gewählten Arten | `test_aus_unbekannt_zaehlt_als_null`, `test_gewitter_dazu_bei_gleichem_zustand`, `test_nicht_gewaehlte_art_meldet_nicht`, `test_keine_warnart_gewaehlt_meldet_nie`, `test_ziel_fehlt_oder_unavailable` |
| 6 | Warnung: Minuten gerundet statt abgerundet | `test_minuten_abgerundet` |
| 6 | Warnung: `tag` mit Präfix | `test_tag_ist_kontakt_ohne_punkt` |
| 6 | Warnung: Dienstname aus `name_by_user` | `test_dienst_aus_dem_geraetenamen_nicht_name_by_user` und 2 weitere |
| 6 | Warnung: gelöschtes Gerät nicht übersprungen | `test_mehrere_geraete_und_geloeschtes_wird_uebersprungen` |
| 6 | Warnung: Weggehen ohne „keine Person mehr home“ | `test_eine_von_zwei_geht_keine_meldung` |
| 6 | Warnung: Weggehen ohne `not_to`; DWD-Trigger mit `to`; Schließen-Trigger mit `from` (je einzeln) | `test_warnung_ausloeser` |
| 6 | Warnung: Kontakt vor dem Senden nicht neu geprüft | `test_warnung_vor_jedem_senden_kontakt_neu_geprueft` |
| 6 | Warnung: Sendeblöcke ungleich (`priority: normal` in einem) | `test_warnung_sende_bloecke_gleich` |
| 6 | Warnung: Helfer vor dem Senden gesetzt | `test_warnung_loeschen_und_regen_helfer`, `test_warnung_vor_jedem_senden_kontakt_neu_geprueft` |
| 6 | Warnung: Abschnitt `winkel` nicht zugeklappt | `test_warnung_abschnitte` |
| 6 | Warnung: `regen_schwelle` ab 0 | `test_warnung_regenschwelle_nicht_null`, `test_warnung_selektoren` |
| 6 | Warnung: Klammer „(kleine Öffnung)“ fehlt | `test_abend_mit_und_ohne_stufe`, `test_regen_text_und_titel` |
| 6 | Warnung: Bedingung `{{ melden }}` im Warnzweig entfernt – **erst nicht erkannt** (Befund `test-manager`), Bedingungslisten jetzt genau verglichen | `test_warnung_vor_jedem_senden_kontakt_neu_geprueft` |
| 6 | Warnung: Regenzweig prüft den Kontakt auf `off` – **erst nicht erkannt** (Befund `test-manager`), Test nachgeschärft | `test_warnung_vor_jedem_senden_kontakt_neu_geprueft` |
| 6 | Warnung: Klammer fehlt beim Weggehen bzw. bei DWD – **erst nicht erkannt** (Befund `test-manager`), Tests ergänzt | `test_weggehen_mit_stufe`, `test_dwd_text_mit_stufe` |
| 6 | Warnung: Name aus `from_state` statt `to_state` – **erst nicht erkannt** (Befund `test-manager`), Test nachgeschärft | `test_die_letzte_geht_meldung` und 2 weitere |
| 6 | Warnung: DWD ohne Prüfung auf `unknown`/`unavailable` – **erst nicht erkannt** (Befund `test-manager`), Test ergänzt | `test_ziel_unavailable_mit_alten_attributen` |
| 6 | Warnung: `minuten_seit` bzw. `regen_noch_nicht_gemeldet` ohne Schutz vor fehlendem Kontakt – **erst nicht erkannt** (Befund `test-manager`), Test ergänzt | `test_kontakt_fehlt_kein_fehler` |
| 6 | CI, PR #12: Pflichteingabe `wetter` in der minimalen Automations-Instanz entfernt (Commit + Revert) – **vom HA-Job nicht erkannt** (grün, nur `ERROR` im Log) | nur `test_fixture_automation_instanzen_passen_zum_blueprint`, `test_fixture_je_automation_blueprint_minimal_und_vollstaendig` |
| 6 | CI, PR #12: falscher `path` in der Automations-Fixture (Commit + Revert) – **vom HA-Job nicht erkannt** (grün, nur `ERROR` im Log) | nur `test_fixture_automation_instanzen_passen_zum_blueprint`, `test_fixture_je_automation_blueprint_minimal_und_vollstaendig` |
| 6 | Warnung: zusätzliche Bedingung `{{ false }}` in der `if`-Liste der Regenprüfung – **erst nicht erkannt** (Hinweis `test-manager`, zweite Prüfung), Test nachgeschärft | `test_warnung_vor_jedem_senden_kontakt_neu_geprueft` |
| 6 | Warnung, Überbrückung: Trigger wartet nie (`warten` immer falsch) | `test_kurzer_ausfall_wartet`, `test_rueckkehr_nach_ablauf_ganz_offen`, `test_rueckkehr_kleine_oeffnung`, `test_neustart_unknown_mit_frischem_last_changed` und 4 weitere |
| 6 | Warnung, Überbrückung: Grenze `<=` statt `<` | `test_ueberbrueckung_grenze`, `test_neustart_unknown_mit_frischem_last_changed` |
| 6 | Warnung, Überbrückung: ohne Prüfung `s is not none` (fehlende Entität) | `test_entitaet_fehlt_gilt_sofort_unbestimmt` und 8 weitere (Fehler beim Rendern) |
| 6 | Warnung, Überbrückung: immer falsch statt „wahr, wenn jede Stufe gemeldet hätte“ (Doppelmeldung) | `test_waehrend_ueberbrueckung_zaehlt_beginn_des_ausfalls` |
| 6 | Warnung, Überbrückung: `now()` statt Beginn des Ausfalls (feuert während des Ausfalls) | `test_waehrend_ueberbrueckung_zaehlt_beginn_des_ausfalls`, `test_rueckkehr_kleine_oeffnung` |
| 6 | Warnung, Überbrückung: kleinere statt größerer der beiden Zeiten | `test_kurzer_ausfall_wartet`, `test_waehrend_ueberbrueckung_zaehlt_beginn_des_ausfalls` und 6 weitere |
| 6 | Warnung, Überbrückung: Zeit 0 nicht beachtet | `test_restfall_zweite_meldung_in_kauf_genommen` |
| 6 | Warnung, Überbrückung: nur `unavailable`/`unknown` statt jeder Nicht-Zahl – **erst nicht erkannt** (Befund `test-manager`), Test ergänzt | `test_kurzer_ausfall_wartet` |
| 6 | Warnung, Überbrückung: ohne `a is none` (auch Zahlen mit frischem `last_changed` überbrückt) | `test_rueckkehr_nach_ablauf_ganz_offen` |
| 6 | Warnung, Überbrückung: Abfrage der Winkelentität auch ohne gewählten Winkelsensor | `test_ohne_winkelsensor_keine_ueberbrueckung` |
| 6 | Nachbau `slugify` ohne typografischen Apostroph | `TestNachbau::test_slugify`, `test_mehrere_geraete_und_geloeschtes_wird_uebersprungen` |
| 6 | Nachbau `is_number` ohne Prüfung auf endlich | `TestNachbau::test_is_number` |
| 6 | Nachbau `int` liefert still 0 (wie Jinja) | `TestNachbau::test_int_wie_in_ha` |
| 6 | Nachbau `states[...]` wirft für eine fehlende Entität | `TestNachbau::test_states_als_objekt_und_als_text` |
| 4 | Helligkeit: Einheit mit `\| lower` verglichen (mW und MW verwechselt) | `test_mw_und_mw_nicht_verwechselt`, `test_testwerte_aus_dem_entwurf`, `test_andere_einheit_nicht_verfuegbar`, `test_helligkeit_einheit_ohne_lower_oder_upper` |
| 4 | Helligkeit: Einheit in `variables` gelesen (nur beim Laden) | `test_einheit_bei_jeder_berechnung_gelesen` |
| 4 | Helligkeit: negative Leistung nicht auf 0 begrenzt | `test_testwerte_aus_dem_entwurf`, `test_negativ_wird_null_auch_im_attribut` |
| 4 | Helligkeit: nur im Attribut `pv_leistung_kw` nicht begrenzt | `test_negativ_wird_null_auch_im_attribut`, `test_zustand_und_attribute_stimmen_ueberein` |
| 4 | Helligkeit: Grenze `kwp`/PR > 0 entfernt | `test_zahleneingabe_ungueltig_nicht_verfuegbar` |
| 4 | Helligkeit: Grenze `lux_pro_w_m2` > 0 entfernt | `test_zahleneingabe_ungueltig_nicht_verfuegbar` |
| 4 | Helligkeit: `p is number` statt `is_number(p)` (Zustand ist Text) | `test_zustand_als_text`, `test_testwerte_aus_dem_entwurf` und 8 weitere |
| 4 | Helligkeit: `availability` ohne Einheitenprüfung | `test_andere_einheit_nicht_verfuegbar`, `test_testwerte_aus_dem_entwurf_nicht_verfuegbar`, `test_zustand_und_attribute_stimmen_ueberein` |
| 4 | Helligkeit: lx aus gerundeter Einstrahlung | `test_lx_aus_ungerundeter_einstrahlung`, `test_runden`, `test_rechnet_mit_den_standardwerten` |
| 4 | Helligkeit: lx nicht gerundet | `test_runden`, `test_lx_aus_ungerundeter_einstrahlung`, `test_rechnet_mit_den_standardwerten` |
| 4 | Helligkeit: MW-Faktor nur im Zustand falsch | `test_zustand_und_attribute_stimmen_ueberein`, `test_mw_und_mw_nicht_verwechselt`, `test_testwerte_aus_dem_entwurf` |
| 4 | Helligkeit: Standard PR 0,8 | `test_standardwerte` |
| 4 | Helligkeit: Attribut `lux_pro_w_m2` zeigt `kwp` | `test_attribute_zeigen_die_eingaben` |
| 4 | Helligkeit: `kwp` mit Standardwert | `test_kwp_ist_pflicht`, `test_helligkeit_eingaben`, `test_fixture_je_template_blueprint_minimal_und_vollstaendig` |
| 4 | Helligkeit: Selektor ohne `device_class: power` | `test_helligkeit_eingaben` |
| 4 | Helligkeit: `is_number` für `kwp`, PR und `lux_pro_w_m2` entfernt – **erst nicht erkannt** (Text und `None` fängt schon `float(0) > 0`, nur `"inf"` nicht; Befund `test-manager`), `"inf"`/`"nan"` ergänzt | `test_zahleneingabe_ungueltig_nicht_verfuegbar` |
| 4 | Helligkeit: Einheit nur in `einstrahlung_w_m2` beim Laden gelesen – **erst nicht erkannt** (Befund `test-manager`), Test ergänzt | `test_einheit_bei_jeder_berechnung_gelesen` |
| 4 | Helligkeit: `[x, 0] \| max` statt `[0, x] \| max` (Attribute zeigen `-0.0`; Befund `ha-experte`) | `test_minus_null_wird_null` |
| 7a | Beschattung: Vorzeichen von y_T; Prüfung z > z_Ziel entfernt (je einzeln) | `test_tisch` |
| 7a | Beschattung: \|cos Δ\| statt cos Δ; Laibung in x bzw. in z vergessen (je einzeln) | `test_tisch`, `test_boden`, `test_gegen_unabhaengige_rechnung` |
| 7a | Beschattung: Bedingung für die hintere Tischkante entfernt | `test_tisch`, `test_gegen_unabhaengige_rechnung` |
| 7a | Beschattung: oberster statt unterster Treffer; A_f nicht abgezogen | `test_tisch`, `test_boden` und 10 weitere |
| 7a | Beschattung: p_min gilt auch für den Tisch bzw. nicht für den Boden | `test_tisch_darf_unter_die_mindestposition` bzw. `test_boden` |
| 7a | Beschattung: unbekannte Präsenz zählt wie belegt (Raum, Tisch) bzw. bei p_unten wie leer | `test_praesenz_unbekannt_kein_fleck_ziel` bzw. `test_hitze` |
| 7a | Beschattung: Schalter „Fleck-Regel“ nicht beachtet | `test_schalter_fleck_regel_aus_oder_ohne_wert` |
| 7a | Beschattung: h ≥ 0 statt h > 0; cos θ ≥ 0 statt > 0 | `test_kein_strahl`; `test_kein_strahl_bei_cos_genau_null` |
| 7a | Beschattung: Schwelle exklusiv; ausgefallene Helligkeit zählt als hell | `test_schwelle_inklusiv_und_ausfall` |
| 7a | Beschattung: Zeit mit Sekundenbruchteilen (Minutentakt schaltet eine Minute zu spät) | `test_verzoegerung_ueber_minuten` |
| 7a | Beschattung: Bruchteile von `last_changed` nicht abgeschnitten – **erst nicht erkannt** (Befund `test-manager`), Test ergänzt | `test_modus_mindestzeit_mit_bruchteilen_von_sekunden` |
| 7a | Beschattung: Ziel nimmt `hell` oder `sonne_bisher` statt `sonne` (Verzögerung wirkungslos) – **erst nicht erkannt** (Befund `test-manager`), Test ergänzt | `test_verzoegerung_wirkt_auf_das_ziel` |
| 7a | Beschattung: Startwert fest in der Vorlage statt der Eingabe (acht Eingaben, je einzeln) – **erst nicht erkannt** (Befund `test-manager`), Test ergänzt | `test_eingabe_wirkt` |
| 7a | Beschattung: Hitzeschutz fällt bei vertauschten Winkeln aus – **erst nicht erkannt** (Befund `test-manager`), Test nachgeschärft | `test_hitze_winkel_gleich_oder_vertauscht` |
| 7a | Beschattung: Hitze-Regel erst einen Lauf nach dem Umschalten – **erst nicht erkannt** (Befund `test-manager`), Test ergänzt | `test_hitze_schon_im_umschaltlauf` |
| 7a | Beschattung: Zeitpunkt in der Zukunft nicht abgefangen – **erst nicht erkannt** (Befund `test-manager`), Test ergänzt | `test_schwelle_in_der_zukunft_beginnt_jetzt` |
| 7a | Beschattung: ΔT nicht gerundet; Grenzen ΔT und T_außen einschließlich (je einzeln) | `test_modus` |
| 7a | Beschattung: Grenzen `innen_warm` und `innen_kalt` einschließlich – **erst nicht erkannt** (eigener Lauf), Test ergänzt | `test_modus_grenzen_ein`, `test_modus_grenzen_aus` |
| 7a | Beschattung: Modus schaltet bei fehlender Temperatur | `test_modus_bleibt_bei_ausfall` |
| 7a | Beschattung: Kalibrierung auch an den Endlagen; `p_motor` abgeschnitten statt gerundet | `test_kalibrierung`; `test_kalibrierung_aus_ungerundetem_tischwert` |
| 7a | Beschattung: Einzelprüfung auf `elevation`, `neigung`, `azimut`, `has_time`, fehlenden Modus-Helfer entfernt – **erst nicht erkannt** (Befund `test-manager`), Test ergänzt | `test_ausfall_kein_ziel_und_kein_fehler` |
| 7a | Beschattung: Prüfung auf `y_f` entfernt – **erst nicht erkannt** (Befund `test-manager`), Test ergänzt | `test_masse_unbrauchbar` |
| 7a | Beschattung: Helfer trotz Ausfall geschrieben; Helfer jede Minute geschrieben | `test_ausfall_helfer_schreibt_nichts`; `test_ruhe_schreibt_nichts` |
| 7a | Beschattung: `stored_traces` entfernt; Zustand in den obersten `variables:` gelesen | `test_beschattung_kopf`; `test_beschattung_liest_zustaende_erst_im_ablauf` |
| 7b | Beschattung: Grenzen des Fahrt-Filters exklusiv (20 %, 10 %, 20 min, 5 min) oder fest statt aus der Eingabe (je einzeln) | `test_filter_beschattung`, `test_filter_tisch`, `test_filter_eingabe_wirkt` |
| 7b | Beschattung: Tisch-Fahrt nach dem Gesamtziel bzw. nach dem Glasanteil; fährt aufs Tisch-Ziel statt aufs Gesamtziel | `test_tisch_fahrt_haengt_am_tisch_ziel_allein`; `test_tisch_vergleich_in_motorposition` |
| 7b | Beschattung: Mindeständerung auch bei 0 % und 100 %; langer Tisch-Abstand sperrt die übrige Beschattung | `test_filter_beschattung`, `test_filter_tisch`; `test_belegter_tisch_sperrt_die_uebrige_beschattung_nicht` |
| 7b | Beschattung: Wartezeit fehlt nach dem Befehl bzw. nach der Rückkehr, endet nie früher, Grenze einschließlich (je einzeln) | `test_wartezeit_nach_befehl`, `test_wartezeit_nach_rueckkehr`, `test_wartezeit_endet_mit_der_bestaetigung` |
| 7b | Beschattung: `opening`/`closing` nicht beachtet; Bestätigung während der Fahrt oder ohne Betrag; Toleranz einschließlich | `test_faehrt_gerade`; `test_bestaetigung_setzt_die_ausgangsposition` |
| 7b | Beschattung: Pause-Helfer, Schalter „Automatik“ oder Fenster nicht beachtet; Fenster ohne Wert zählt als zu | `test_pausiert`; `test_fenster_offen_oder_ohne_wert` |
| 7b | Beschattung: einzelner Eingang ohne Wert erlaubt – bei Öffnungszeit und Zeitpunkt **erst nicht erkannt** (eigener Lauf), Test ergänzt | `test_ohne_wert_keine_fahrt` |
| 7b | Beschattung: Minimum, Maximum oder Schrittweite der Nummer-Helfer nicht geprüft (je einzeln); Helfer trotzdem geschrieben | `test_helfer_falsch_eingestellt` |
| 7b | Beschattung: Öffnungszeit oder Untergang nicht beachtet, exklusiv, nur die Stunde; Schließen ebenfalls gesperrt; `above_horizon` statt `next_setting` | `test_oeffnen_ab_der_oeffnungszeit`, `test_nach_sonnenuntergang_bleibt_er_stehen`, `test_schliessen_geht_immer`, `test_vor_sonnenaufgang_im_winter_offen` |
| 7b | Beschattung: Untergang im UTC-Datum statt im Ortsdatum – **erst nicht erkannt** (eigener Lauf), Test ergänzt | `test_untergang_nach_mitternacht_utc` |
| 7b | Beschattung: 99 % sendet erneut; bestätigt zählt immer als am Ziel | `test_schon_am_ziel` |
| 7b | Beschattung: Rollladen steht schon am Ziel, passt aber nicht zum letzten Befehl: sendet trotzdem – **erst nicht erkannt** (eigener Lauf), Test ergänzt | `test_schon_am_ziel` |
| 7b | Beschattung: Senden vor den Helfern; Ausgangsposition = alter Befehl; Zeitpunkt nicht geschrieben | `test_helfer_stehen_vor_dem_senden`, `test_beschattung_sendet_genau_einmal_und_zuletzt`; `test_ausgangsposition_ist_die_gemeldete_position` |
| 7b | Beschattung: Bezug bleibt in der Pause; kein neuer Bezug danach; Bezug vor Ablauf der Wartezeit | `test_pausiert`; `test_ohne_bezug_wird_die_position_der_bezug`; `test_kein_bezug_solange_die_position_unsicher_ist` |
| 7b | Beschattung: erster Lauf nicht oder zu oft erkannt, fährt, lässt Sonne, Schwelle oder Zeitpunkt stehen (je einzeln) | `test_erster_lauf_setzt_alles_auf_keine`, `test_kein_erster_lauf` |
| 7b | Beschattung: erster Lauf lässt „Modus warm“ an – **erst nicht erkannt** (eigener Lauf), Test nachgeschärft; `false` als Text statt `{{ false }}` | `test_erster_lauf_setzt_alles_auf_keine` |
| 7b | Beschattung: HA-Start setzt die Verzögerung nicht neu bzw. nur über den Auslöser (Befund `ha-experte`); Neuladen setzt sie neu | `test_ha_start_beginnt_die_verzoegerung_neu`; `test_lauf_vor_dem_start_ausloeser` |
| 7b | Beschattung: Tisch-Ziel gilt auch ohne Sonne; Tisch-Ziel 0 % oder 100 % wird kalibriert; Bezug −1 zählt bei Position 0 % als bestätigt – **erst nicht geprüft** (Befund `test-manager`), Tests ergänzt | `test_sonne_aus_bei_belegtem_tisch`; `test_tisch_endlagen_ohne_kalibrierung`; `test_kein_bezug_solange_die_position_unsicher_ist` |
| 7b | Beschattung: Ausgangsposition in der Pause geändert; erster Lauf trotz falsch eingestelltem Helfer; Bruchteile von `last_changed` des Rollladens – **erst nicht geprüft** (Befund `test-manager`), Tests ergänzt | `test_pausiert`; `test_kein_erster_lauf_mit_falsch_eingestelltem_helfer`; `test_wartezeit_mit_bruchteilen_von_sekunden` |
| 7b | Beschattung: `trigger.id` ohne Schutz („Ausführen“ von Hand); Helfer jede Minute geschrieben | `test_von_hand_ausgefuehrt`; `test_ruhe_schreibt_nichts` |
| Regen | Warnung: Vorhersage nach der Stelle in der Liste statt nach `datetime` (alter Stand) | `test_regen_zeitraum_nach_datetime`, `test_reihenfolge_der_eintraege_ist_egal` |
| Regen | Warnung: vergangene Stunde zählt; laufende Stunde zählt nicht; Grenzen einschließlich (je einzeln) | `test_regen_zeitraum_nach_datetime` |
| Regen | Warnung: Eintrag ohne lesbares `datetime` zählt oder bricht ab | `test_eintrag_ohne_lesbares_datetime_zaehlt_nicht` |
| Regen | Warnung: Zustand nie, immer oder auch bei leerer Vorhersage beachtet | `test_laufende_stunde_fehlt_der_zustand_zaehlt`; `test_bedingung_ohne_wirkung`; `test_antwort_ohne_eintrag` |
| Regen | Warnung: einer der sechs Zustände fehlt, `lightning` oder `exceptional` dazu (je einzeln) | `test_laufende_stunde_fehlt_der_zustand_zaehlt` |
| Regen | Warnung: Zustand nur bei der Startschwelle beachtet | `test_laufende_stunde_fehlt_schwelle_gilt_nur_fuer_mm` |
| Regen | Warnung: laufende Stunde ohne Menge gilt als fehlend | `test_laufende_stunde_ohne_menge_gilt_als_enthalten` |
| Regen | Warnung: Zustand zählt nur, wenn ein Eintrag im Zeitraum liegt; Zustand nicht zur vollen Stunde – **erst nicht erkannt** (Befund `test-manager`), Tests ergänzt | `test_kein_eintrag_im_zeitraum`; `test_zustand_nur_bei_fehlender_laufender_stunde` |
| Stützpunkte | Beschattung: a · v mit falschem Vorzeichen, ohne cos Δ, nicht durch cos θ geteilt, a in m statt cm (je einzeln) | `test_tisch`, `test_boden`, `test_rollladen_abstand_gegen_unabhaengige_rechnung` |
| Stützpunkte | Beschattung: \|cos Δ\| in v; cos θ selbst gerechnet (Teilung durch 0) – **erst nicht erkannt** (eigener Lauf), Tests ergänzt | `test_boden`; `test_rollladen_abstand_bei_streifender_sonne` |
| Stützpunkte | Beschattung: Tisch-Ziel mit a nicht auf 0 … 100 begrenzt; a auch in der Hitze-Regel | `test_tisch`, `test_kante_ueber_dem_glas_ist_offen`; `test_rollladen_abstand_nicht_in_der_hitze_regel` |
| Stützpunkte | Beschattung: eine der Regeln für eine gültige Liste entfernt oder verschoben (je einzeln); ungültige Liste zählt wie leer | `test_stuetzpunkte_ungueltig`, `test_stuetzpunkte_falsche_form`, `test_stuetzpunkte_bis_5_cm_neben_der_glaslaenge`, `test_stuetzpunkte_grenze_ohne_gleitkommafehler` |
| Stützpunkte | Beschattung: ein einziger Punkt reicht; genau ganz freies Glas nimmt nicht den niedrigsten Punkt – **erst nicht erkannt** (eigener Lauf), Tests ergänzt | `test_ungueltige_masse_vor_ungueltigen_stuetzpunkten`; `test_stuetzpunkte_genau_ganz_frei_nimmt_den_niedrigsten` |
| Stützpunkte | Beschattung: Liste nicht sortiert; höchster statt niedrigster ganz freier Punkt; l_F fest; Aufsetzpunkt zählt trotz Stützpunkten | `test_stuetzpunkte_in_beliebiger_reihenfolge`; `test_stuetzpunkte`; `test_stuetzpunkte_mit_glaslaenge_aus_der_eingabe`; `test_stuetzpunkte_ersetzen_aufsetzpunkt_und_glas_endpunkt` |
| Stützpunkte | Beschattung: Boden-Ziel mit a nicht auf 100 begrenzt; Zahlen als Text nicht umgewandelt – **erst nicht erkannt** (Befund `test-manager`), Tests ergänzt | `test_kante_ueber_dem_glas_ist_offen_boden`; `test_stuetzpunkte_als_text` |
| Stützpunkte | Beschattung: Tisch-Ziel nicht umgerechnet | `test_tisch_vergleich_mit_stuetzpunkten` |
| 7c | Beschattung: Handpause beginnt in der Wartezeit, während der Fahrt, ohne Position, trotz verlorenem Befehl oder jede Minute neu (je einzeln) | `TestBeschattungHand`, `test_faehrt_gerade` |
| 7c | Beschattung: Handpause beginnt in der Pause oder ohne Bezug; Verstellen in der Wartezeit zählt sofort – **erst nicht erkannt** (eigener Lauf), Tests ergänzt | `test_in_der_pause_beginnt_keine`, `test_ohne_bezug_keine_handpause`, `test_verstellen_in_der_wartezeit_beginnt_noch_keine` |
| 7c | Beschattung: erneutes Verstellen durch andere Auslöser, ohne alte oder neue Position, nur beim Öffnen, nicht in der Wartezeit; Grenze 2 % verschoben (je einzeln) | `test_andere_ausloeser_verlaengern_nicht`, `test_ausloeser_ohne_alte_oder_neue_position`, `test_erneutes_verstellen_startet_die_zeit_neu`, `test_erneutes_verstellen_auch_in_der_wartezeit` |
| 7c | Beschattung: erneutes Verstellen ohne Prüfung der neuen Position, jeder Ausfall des Rollladens startet die Handpause neu – **erst nicht erkannt** (Befund `test-manager`), Test ergänzt | `test_ausfall_und_rueckkehr_verlaengern_nicht` |
| 7c | Beschattung: Handpause endet während einer Fahrt (Höchstdauer, „Raum leer“) oder gleich danach mit der alten Position, die Automatik überfährt die neue – **erst nicht erkannt** (Befunde `ha-experte`, `test-manager`), Blueprint korrigiert und Tests ergänzt | `test_endet_nicht_waehrend_der_fahrt`, `test_position_kommt_erst_nach_dem_ende_der_fahrt`, `test_endet_nach_fahrt_und_wartezeit` |
| 7c | Beschattung: Öffnungszeit beendet die Handpause während einer Fahrt nicht | `test_oeffnungszeit_beendet_auch_waehrend_der_fahrt`, `test_ende_ohne_sichere_position` |
| 7c | Beschattung: Ende nach der Fahrt mit fester statt eingestellter Wartezeit; Pause beendet die Handpause während einer Fahrt nicht – **erst nicht erkannt** (Befund `test-manager`), Tests ergänzt | `test_endet_nach_fahrt_und_wartezeit`; `test_pause_beendet_die_handpause` |
| 7c | Beschattung: Handpause endet nicht durch Raum leer, Höchstdauer, Öffnungszeit, Zurückstellen oder Pause; Grenzen verschoben; Eingabe durch festen Wert ersetzt (je einzeln) | `test_kurze_pause_endet_nach_hoechstdauer`, `test_endet_wenn_der_raum_leer_ist`, `test_endet_spaetestens_zur_oeffnungszeit`, `test_zurueckstellen_beendet_sofort_und_behaelt_den_bezug`, `test_pause_beendet_die_handpause` |
| 7c | Beschattung: „Raum leer“ zählt nur ab dem Verstellen, nur ab dem Sensor oder ab dem ersten von mehreren Sensoren; unbekannt zählt wie leer | `test_endet_wenn_der_raum_leer_ist`, `test_mehrere_raumsensoren_der_letzte_zaehlt`, `test_raum_belegt_oder_unbekannt_beendet_nicht` |
| 7c | Beschattung: Öffnungszeit nie gestern, ohne Minuten; im UTC-Datum – **letzteres erst nicht erkannt** (eigener Lauf), Test ergänzt | `test_endet_spaetestens_zur_oeffnungszeit`; `test_oeffnungszeit_im_ortsdatum` |
| 7c | Beschattung: Handpause ohne Bezug oder ohne Position falsch bewertet – **erst nicht erkannt** (eigener Lauf), Tests ergänzt | `test_ohne_bezug_endet_die_handpause`, `test_kurze_pause_ohne_position_laeuft_weiter` |
| 7c | Beschattung: Bezug am Ende nicht neu, bei unsicherer Position der alte, beim Zurückstellen neu | `test_ende_macht_die_position_zum_bezug`, `test_ende_ohne_sichere_position`, `test_zurueckstellen_beendet_sofort_und_behaelt_den_bezug` |
| 7c | Beschattung: Befehl gilt trotz Pause, Fahrt, Bestätigung oder Handpause als verloren – **erst nicht erkannt** (eigener Lauf), Tests ergänzt | `test_keine_meldung_in_pause_oder_fahrt`, `test_nicht_verloren_wenn_bestaetigt_oder_handpause` |
| 7c | Beschattung: neuer Versuch ohne Abstand, mit festem Abstand, ohne Mindeständerung, nicht für den Tisch; Ausgangsposition wandert mit | `test_neuer_versuch_nach_versuch_abstand`, `test_neuer_versuch_auf_das_aktuelle_ziel`, `test_neuer_versuch_auch_fuer_den_tisch`; `test_ausgangsposition_bleibt_die_des_ersten_versuchs` |
| 7c | Beschattung: Stopp nach 2 oder 4 Versuchen, nicht gespeichert, fährt weiter; Meldung jede Minute; Öffnungszeit gibt nie, immer oder ohne neuen Bezug frei | `test_drei_versuche_dann_stopp_und_eine_meldung`, `test_oeffnungszeit_gibt_frei_mit_drei_neuen_versuchen`, `test_rueckkehr_an_derselben_position_gibt_nicht_frei` |
| 7c | Beschattung: Öffnungszeit setzt auch einen Zähler unter 3 zurück – **erst nicht erkannt** (eigener Lauf), Test nachgeschärft | `test_oeffnungszeit_laesst_laufende_versuche_weiterzaehlen` |
| 7c | Beschattung: Handpause oder Meldung trotz unbrauchbarem Helfer – **erst nicht erkannt** (eigener Lauf), Test ergänzt | `test_mit_unbrauchbarem_helfer_weder_handpause_noch_stopp` |
| 7c | Beschattung: Stopp gilt nur für dasselbe Ziel, nicht beim Öffnen oder nicht nach dem HA-Start – **erst nicht erkannt** (Befund `test-manager`), Test ergänzt | `test_stopp_gilt_fuer_jedes_ziel` |
| 7c | Beschattung: lange Handpause nur beim Schließen; Tisch-Fahrt trotz Handpause; Handpause geht beim HA-Start verloren – **erst nicht erkannt** (Befund `test-manager`), Tests ergänzt | `test_kurz_oder_lang_auch_nach_oben`; `test_handpause_haelt_auch_die_tisch_fahrt_auf`; `test_handpause_uebersteht_den_ha_start` |
| 7c | Beschattung: neuer Versuch bei offenem Fenster oder nach Sonnenuntergang; kürzerer Tisch-Abstand geht vor; kein Stopp bei offenem Fenster – **erst nicht erkannt** (Befund `test-manager`), Tests ergänzt | `test_neuer_versuch_nicht_bei_offenem_fenster`, `test_neuer_versuch_oeffnet_nicht_nach_sonnenuntergang`, `test_versuch_abstand_gilt_auch_wenn_der_tisch_abstand_kuerzer_ist`, `test_stopp_und_meldung_auch_bei_offenem_fenster` |
| 7c | Beschattung: Empfänger als Pflicht, Anzeigename statt Gerätename, unbekanntes Gerät nicht übersprungen, `tag` des Fensters | `test_beschattung_eingaben_und_pflicht`; `test_mehrere_empfaenger_unbekannte_uebersprungen`, `test_drei_versuche_dann_stopp_und_eine_meldung` |
| 7d | Beschattung: Nachtmodus schließt nur mit Fahrt-Filter, nicht trotz Handpause oder jede Minute; sendet das Ziel statt 0 %; Beschattung fährt währenddessen (je einzeln) | `TestBeschattungNacht` |
| 7d | Beschattung: „erledigt“ nur bei 0 %, nur bei Bestätigung, bei jedem bestätigten Befehl, während der Fahrt | `test_erledigt_wenn_bestaetigt`, `test_beim_einschalten_schon_zu`, `test_schliesst_ohne_mindestaenderung_und_abstand`, `test_zu_gemeldet_waehrend_er_oeffnet_zaehlt_nicht` |
| 7d | Beschattung: „erledigt“ schon in der Wartezeit; neuer Versuch nachts und morgens nur mit Mindeständerung – **erst nicht erkannt** (eigener Lauf), Tests ergänzt | `test_zu_gemeldet_waehrend_er_oeffnet_zaehlt_nicht`; `test_neuer_versuch_ohne_mindestaenderung` |
| 7d | Beschattung: verpasst auch bei Pause ab oder nach der Öffnungszeit, nur durch einen der beiden Schalter, trotz erfolgtem Öffnen, jede Minute neu, auch von gestern | `test_verpasst_nur_wenn_die_pause_schon_vorher_lief`, `test_schon_erfolgt_wird_nicht_verpasst`, `test_verpasst_nur_einmal_geschrieben`, `test_naechster_tag_beginnt_neu` |
| 7d | Beschattung: Morgen-Öffnen erfolgt durch einen Befehl des Nachtmodus oder von vor der Öffnungszeit, nur oder nie am Ziel; Grenze 5 % verschoben (je einzeln) | `test_schliessen_im_nachtmodus_zaehlt_nicht`, `test_faehrt_direkt_aufs_ziel`, `test_erfolgt_wenn_bestaetigt`, `test_erfolgt_wenn_schon_am_ziel`, `test_ende_einer_pause_nach_der_oeffnungszeit`, `test_verpasst_dann_von_hand_geoeffnet` |
| 7d | Beschattung: erfolgt schon in der Pause, während der Fahrt, in der Wartezeit oder im Nachtmodus; ausstehend auch nachts – **erst nicht erkannt** (eigener Lauf), Tests ergänzt | `test_ueber_fuenf_prozent_erst_am_ende_der_pause_und_sicher`, `test_im_nachtmodus_nicht_erfolgt`, `test_ausstehend_erst_ab_der_oeffnungszeit` |
| 7d | Beschattung: Handpause trotz ausstehendem Morgen-Öffnen oder nach dem Öffnen von Hand | `test_erneut_verstellt_genau_zur_oeffnungszeit`, `test_verpasst_erst_fuenf_dann_weiter_geoeffnet` |
| 7d | Beschattung: ohne Einfallswinkel nicht auf 100 % oder auch bei ungültigen Maßen; außerhalb des Morgen-Öffnens oder ohne Sonnenstand – **letztere erst nicht erkannt** (eigener Lauf), Tests ergänzt | `test_ohne_einfallswinkel_auf_100`, `test_ungueltige_stuetzpunkte_kein_oeffnen`; `test_ohne_sonnenstand_wartet_es` |
| 7d | Beschattung: Befehl um 00:00:00 gespeichert, gespeicherte Sekunde in der Zukunft beendet die Wartezeit, erster Lauf lässt die neuen Helfer stehen | `test_befehl_um_mitternacht_nie_als_null_uhr`, `test_erster_lauf` |
| 7d | Beschattung: Zeitpunkt in der Zukunft zählt als erledigt, verpasst oder erfolgt – **letzteres erst nicht erkannt** (eigener Lauf), Test verschärft | `test_zeitpunkt_in_der_zukunft_zaehlt_wie_keiner` |
| 7d | Beschattung: Endet zur Öffnungszeit eine Handpause oder der Stopp, bevor die Position sicher ist, gilt das Morgen-Öffnen ohne Fahrt als erfolgt – **erst nicht erkannt** (Befund `test-manager`), Blueprint korrigiert und Test ergänzt | `test_ohne_sichere_position_zur_oeffnungszeit` |
| 7d | Beschattung: keine Meldung nach drei Versuchen nachts; Mitternacht in UTC statt Ortszeit; „verpasst“ nicht bei offenem Fenster, ohne Rollladen oder im Nachtmodus; Pausenende im Nachtmodus; Pause erst nach der Öffnungszeit; Zeitpunkte geschrieben trotz falsch eingestelltem Helfer – **erst nicht erkannt** (Befund `test-manager`), Tests ergänzt | `test_drei_versuche_dann_stopp`; `test_befehl_um_mitternacht_nie_als_null_uhr`; `test_verpasst_nur_wenn_die_pause_schon_vorher_lief`; `test_ende_einer_pause_im_nachtmodus`; `test_pause_beginnt_erst_nach_der_oeffnungszeit`; `test_falsch_eingestellter_helfer_schreibt_nichts` |

## Workflows

Die Dateien unter `.github/workflows/` legt der Repo-Inhaber an (die GitHub App von Claude Code darf
sie nicht ändern). Inhalt und Begründungen: `docs/ENTWURF.md` Abschnitt 6.

## Versionen

Die Version steht nur im Kopf jeder Blueprint-Datei; release-please hebt sie an. Die
Release-Kette (Markierung, `extra-files`, Upload per Muster, `scripts/check_version.py`) prüft
`tests/test_struktur.py`.
