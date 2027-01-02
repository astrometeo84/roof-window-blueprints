# Anleitung

Einrichtung der Blueprints in Home Assistant. Diese Datei wächst mit jedem Blueprint; die
vollständige Fassung (Checkliste, Gut zu wissen, Fehlersuche für alle Bausteine) folgt in
Etappe 8 (`docs/ENTWURF.md` Abschnitt 9).

Alle Entitäts-IDs und Zahlen hier sind **Beispiele**.

## Template-Blueprints einbinden – so funktioniert es

Template-Blueprints legen Sensoren an. Anders als Automations-Blueprints werden sie nicht in der
Oberfläche eingerichtet, sondern in `configuration.yaml` unter `template:` mit `use_blueprint:`.

1. **Blueprint importieren.** Einstellungen → Automationen & Szenen → Blueprints → „Blueprint
   importieren“, dort die GitHub-URL der Datei von `main` eintragen:
   `https://github.com/astrometeo84/roof-window-blueprints/blob/main/blueprints/template/dachfenster/flaeche_sonneneinfall.yaml`

   Die Vorschau zeigt Name und Beschreibung des Blueprints und ein Feld für den Pfad. Home
   Assistant schlägt dort `astrometeo84/flaeche_sonneneinfall` vor (Besitzer des Repos und
   Dateiname). **Den Vorschlag übernehmen** und speichern. Die Datei liegt danach unter
   `blueprints/template/astrometeo84/flaeche_sonneneinfall.yaml`, und alle Beispiele hier passen
   (`path: astrometeo84/flaeche_sonneneinfall.yaml`). Nur mit dem vorgeschlagenen Pfad lässt
   sich der Blueprint später durch erneutes Importieren aktualisieren (siehe unten).

   Das Repo muss dafür öffentlich sein: Home Assistant holt die Datei ohne Anmeldung von
   `raw.githubusercontent.com`.

   Ein Template-Blueprint erscheint danach **nicht** in der Liste der Blueprints; sie zeigt nur
   Automations- und Skript-Blueprints. Ob der Import geklappt hat, zeigt erst Schritt 5.
2. In `configuration.yaml` unter `template:` eine Instanz anlegen. `path` ist relativ zu
   `blueprints/template/`.
3. Konfiguration prüfen: Einstellungen → Werkzeuge (früher „Entwicklerwerkzeuge“) → Reiter
   YAML, Bereich „Überprüfen und neu starten“ → „Konfiguration prüfen“. Die Werkzeuge sehen nur
   Administratoren.
4. Neu laden: dort im Bereich „YAML-Konfiguration neu laden“ den Punkt „Template-Entitäten“.
   Steht er nicht in der Liste (es gab vorher weder `template:` in der Konfiguration noch einen
   Template-Helfer), Home Assistant einmal neu starten.

   Ausweichweg ist „Alle YAML-Konfigurationen“. Das lädt aber alles neu, was ohne Neustart
   geht, auch noch nicht übernommene Änderungen an anderen Automationen und Skripten; deren
   laufende Abläufe brechen dann ab. Meldet die Prüfung irgendwo einen Fehler, lädt der Punkt
   nichts; bei Warnungen lädt er trotzdem.
5. Nachsehen, ob der Sensor da ist (Werkzeuge → Reiter Zustände, Feld „Entitäten filtern“).
   **Fehlt er, hat HA die Instanz
   verworfen** – Einstellungen → System → Protokolle und die Benachrichtigungen ansehen. Ein
   unbekannter Schlüssel neben `use_blueprint`, `name` und `unique_id` führt dazu; die
   Konfigurationsprüfung meldet das nicht.
6. **Namen und Werte der Eingaben prüft HA nicht.** Ein falsch geschriebener Eingabename wird
   still ignoriert, und ein Wert außerhalb des Bereichs (z. B. `neigung: 400`) wird übernommen.
   Schreibweise genau wie im Beispiel, Azimut 0–360, Neigung 0–90; die Attribute `azimut` und
   `neigung` am Sensor zeigen, was angekommen ist.

**Achtung bei einem falschen `path`, einer fehlenden Pflichteingabe oder einem unbekannten
Schlüssel unter `use_blueprint:`:** Dann richtet Home Assistant beim nächsten Start **keine
einzige** Template-Entität aus `configuration.yaml` ein, nicht nur diese Instanz fehlt; es
erscheint die Meldung „Invalid config“ für `template`. Beim Neuladen der Template-Entitäten wird
in diesem Fall gar nichts übernommen, die bisherigen Entitäten bleiben mit dem alten Stand. Die
Konfigurationsprüfung zeigt den Fehler vorher als Warnung an – vor dem Neuladen oder Neustart
beheben.

### Gut zu wissen zum Import

- **Kommentare gehen verloren.** Home Assistant schreibt die Datei beim Import neu und lässt
  dabei alle YAML-Kommentare weg, auch die Kopfzeile `# Version: …`. Welche Version
  installiert ist, sieht man in der Datei deshalb nicht. Die Vorlagen selbst bleiben
  unverändert.
- Beim Import trägt Home Assistant die eingegebene URL als `source_url` in die Datei ein.
- **Entfernen** geht nur über den Zugriff auf die Dateien (File-Editor-Add-on, Samba), weil die
  Liste der Blueprints Template-Blueprints nicht zeigt. Vorher alle Instanzen aus
  `configuration.yaml` entfernen und die Template-Entitäten neu laden; solange eine geladene
  Instanz den Blueprint nutzt, verweigert Home Assistant das Löschen, und eine Instanz ohne
  Datei legt beim nächsten Start alle Template-Entitäten lahm (siehe „Achtung“ oben).
- **Meldet der Import „Unsupported domain“**, ist die Template-Integration vermutlich nicht
  eingerichtet: Es steht weder `template:` in der Konfiguration noch gibt es einen
  Template-Helfer (Annahme nach dem Quelltext, noch nicht im echten HA gesehen). Dann zuerst die
  Template-Integration einrichten, z. B. einen Template-Helfer in der Oberfläche anlegen, und
  den Import wiederholen.

### Blueprint aktualisieren

Eine neue Version kommt über denselben Weg:

1. Wie in Schritt 1 mit derselben URL erneut importieren und den vorgeschlagenen Pfad
   unverändert lassen. Der Dialog meldet, dass es den Blueprint schon gibt, und **überschreibt
   die Datei** beim Speichern (bestätigt im Live-Test mit Home Assistant 2026.11).
2. Konfiguration prüfen und „Template-Entitäten“ neu laden (Schritt 3 und 4 oben). Das
   Neuladen liest geänderte Blueprint-Dateien neu ein; ein Neustart ist nicht nötig.

Die Instanz in `configuration.yaml`, `unique_id` und damit die Entität bleiben, wie sie sind.

„Erneut importieren“ im Menü der Blueprint-Liste gibt es für Template-Blueprints nicht, weil
die Liste sie nicht zeigt. Wurde der Pfad beim ersten Import geändert, scheitert der zweite
Import mit „File already exists“: Der Dialog überschreibt nur, wenn die Datei unter dem
**vorgeschlagenen** Pfad liegt.

Die Menüpunkte und ihre Beschriftungen sind im Live-Test mit Home Assistant 2026.11 (deutsche
Oberfläche) bestätigt; ältere oder neuere Versionen können anders heißen.

Steht in `configuration.yaml` schon `template: !include templates.yaml` o. Ä., gehört die
Instanz in diese Datei (als weiterer Listeneintrag `- use_blueprint: …`).

## Fläche – Sonneneinfall

Einfallswinkel der Sonne auf eine Fläche (Dachfenster, Fassade, Dachfläche).

**Voraussetzung:** Sun-Integration (`sun.sun`; Teil von `default_config`, in einer normalen
Installation vorhanden). Home Assistant ab 2025.4.

**Eingaben** (beide Pflicht, kein Standardwert):

| Eingabe | Bedeutung | Beispiel |
|---|---|---|
| `azimut` | Richtung, in die die Fläche **schaut**, wie ein Kompass: 0 = Nord, 90 = Ost, 180 = Süd, 270 = West | 180 |
| `neigung` | 0 = waagerecht, 90 = senkrecht; beim Dachfenster die Dachneigung | 40 |

Die Skizze zeigt Ausrichtung A_f (`azimut`), Neigung β (`neigung`) und den Einfallswinkel θ. Der
untere Teil gehört zur Beschattung (siehe unten). Alle Zahlen sind Beispiele.

![Skizze: Ausrichtung, Neigung, Einfallswinkel, Helligkeit aus der PV und Maße des Raums](bilder/dachfenster-geometrie.svg)

Liegt eine PV-Anlage in derselben Dachfläche, stehen Ausrichtung und Neigung meist in ihrer
Planung bzw. in der Prognose-Integration. Hier gilt immer der Kompass. Die Zahlen im Beispiel unten
durch die eigenen ersetzen:

- **Direkt übernehmen** (gleiche Zählweise, Neigung 0° = waagerecht): die Werte je Panel-Gruppe aus
  Solar Forecast ML und die Werte aus der Integration Forecast.Solar in Home Assistant.
- **Azimut umrechnen:** Die Forecast.Solar-API zählt ab Süden (0 = Süd, −90 = Ost, 90 = West), also
  180 addieren. Solcast zählt ab Norden, aber mit Westen positiv (−90 = Ost, 90 = West), also bei
  negativen Werten das Minus weglassen und positive von 360 abziehen.

**Beispiel für `configuration.yaml`:**

```yaml
template:
  - use_blueprint:
      path: astrometeo84/flaeche_sonneneinfall.yaml
      input:
        azimut: 180
        neigung: 40
    name: Dachfenster Sonneneinfall
    unique_id: dachfenster_sonneneinfall
```

`name` und `unique_id` sind optional, aber empfohlen: Mit `unique_id` lässt sich der Sensor in
der Oberfläche umbenennen und einem Bereich zuordnen. Für weitere Flächen einfach weitere
Einträge `- use_blueprint: …` mit eigenem `name` und eigener `unique_id` anlegen.

**Was der Sensor zeigt:**

- **Zustand:** Einfallswinkel θ in Grad, eine Nachkommastelle. 0° = Sonne steht senkrecht auf
  der Fläche, 90° = streifend, über 90° = Sonne hinter der Fläche.
- `cos_einfall`: cos θ mit vier Nachkommastellen (1 = voll, 0 = streifend, negativ = von hinten).
  Grob der Anteil der direkten Sonne, der auf die Fläche fällt.
- `sonne_trifft_flaeche`: `true`, wenn die Sonne über dem Horizont **und** vor der Fläche steht.
- `azimut`, `neigung`: die eingetragenen Werte, zur Kontrolle.

**Gut zu wissen:**

- Der Sensor rechnet neu, sobald sich der Sonnenstand an `sun.sun` ändert: am Tag etwa alle
  2–4 Minuten, nachts alle 20 Minuten. Er springt deshalb in kleinen Schritten.
- Fehlt der Sonnenstand (z. B. kurz nach einem Neustart), ist der Sensor „nicht verfügbar“ statt
  einen falschen Wert zu zeigen.
- Bei ganz streifendem Licht kann der Zustand `90.0` zeigen und `sonne_trifft_flaeche` trotzdem
  `true` sein: Der Zustand ist auf eine Stelle gerundet, `cos_einfall` auf vier. Maßgeblich ist
  `sonne_trifft_flaeche`.
- Nachts zeigt der Zustand trotzdem einen Winkel (die Sonne steht dann „unter“ der Erde);
  maßgeblich ist `sonne_trifft_flaeche`.
- Der Sensor kennt keine Verschattung durch Nachbarhäuser, Bäume oder Gauben; er rechnet rein
  geometrisch.

**Plausibel prüfen:** Bei einer Südfläche ist θ mittags am kleinsten; im Winter ist θ bei
steilen Flächen kleiner als bei flachen, im Sommer umgekehrt. Nachrechnen lässt es sich mit dem
aktuellen Sonnenstand (Werkzeuge → Zustände → `sun.sun`, Attribute `elevation`,
`azimuth`) und der Formel in `docs/entwicklung.md`.

## Fläche – Helligkeit aus PV

Einstrahlung (W/m²) und Helligkeit (lx) auf einer Fläche, geschätzt aus der Leistung von
PV-Modulen, die in **derselben Ebene** liegen.

**Voraussetzung:** ein Leistungssensor der PV-Module **dieser** Fläche, DC-Seite, also vor dem
Wechselrichter (meist ein MPP-Tracker bzw. String). Einheit `W`, `kW`, `mW` oder `MW`. Home
Assistant ab 2025.4.

Import wie oben, mit der URL
`https://github.com/astrometeo84/roof-window-blueprints/blob/main/blueprints/template/dachfenster/flaeche_helligkeit_pv.yaml`;
vorgeschlagener Pfad `astrometeo84/flaeche_helligkeit_pv`.

**Eingaben:**

| Eingabe | Bedeutung | Standard | Beispiel |
|---|---|---|---|
| `pv_leistung` | DC-Leistung genau der Module dieser Fläche | – (Pflicht) | `sensor.beispiel_pv_dc` |
| `kwp` | Spitzenleistung genau dieser Module | – (Pflicht) | 10 |
| `performance_ratio` | Verluste auf der DC-Seite (Wärme, Verschmutzung, Fehlanpassung, Leitungen), ohne Wechselrichter | 0,85 | 0,85 |
| `lux_pro_w_m2` | Lichtausbeute des Sonnenlichts | 110 | 110 |

**Beispiel für `configuration.yaml`:**

```yaml
template:
  - use_blueprint:
      path: astrometeo84/flaeche_helligkeit_pv.yaml
      input:
        pv_leistung: sensor.beispiel_pv_dc
        kwp: 10
    name: Dachfenster Helligkeit
    unique_id: dachfenster_helligkeit
```

**Was der Sensor zeigt:**

- **Zustand:** Helligkeit in lx, ganze Zahl. Grob: bedeckter Himmel unter 20 000 lx, direkte
  Sonne auf der Fläche ab etwa 40 000 lx.
- `einstrahlung_w_m2`: G = P[kW] / (kWp · PR) · 1000, eine Nachkommastelle.
- `pv_leistung_kw`: die verwendete Leistung in kW (negative Werte als 0).
- `kwp`, `performance_ratio`, `lux_pro_w_m2`: die eingetragenen Werte, zur Kontrolle.

**Gut zu wissen:**

- Die Umrechnung ist eine **Schätzung (etwa ±15 %)**. Die Performance Ratio schwankt mit der
  Modultemperatur (im Sommer niedriger) und bei sehr flachem Einfall. An einem klaren Tag
  abgleichen, z. B. mit der Einstrahlung, die eine PV-Prognose für dieselbe Ebene angibt, und
  `performance_ratio` entsprechend anpassen.
- Nur die **DC-Leistung** verwenden, nicht die Einspeisung oder den Ausgang des
  Wechselrichters, und nur Module **dieser** Ebene; bei mehreren Dachseiten den Sensor des
  passenden MPP-Trackers.
- Regelt der Wechselrichter ab (Nulleinspeisung oder Einspeisegrenze), liefert die PV weniger,
  als die Sonne hergäbe. Die Helligkeit fällt dann zu niedrig aus.
- Schnee oder Teilverschattung der Module verfälschen den Wert.
- Die Einheit liest der Sensor bei jeder Berechnung; eine geänderte Anzeigeeinheit (W ↔ kW)
  schadet also nicht. **Fehlt die Einheit** oder ist sie eine andere als `W`, `kW`, `mW`, `MW`,
  ist der Sensor nicht verfügbar. Abhilfe: Einheit in der Entität nachtragen (Anpassen mit
  `homeassistant: customize:`, Schlüssel `unit_of_measurement`) oder eine eigene
  Template-Entität mit Einheit dazwischenschalten.
- `kwp`, `performance_ratio` und `lux_pro_w_m2` müssen Zahlen größer 0 sein (in YAML prüft Home
  Assistant das nicht); sonst ist der Sensor nicht verfügbar.
- Der Sensor rechnet bei jeder Änderung der PV-Leistung neu.

**Plausibel prüfen:** `einstrahlung_w_m2` · `lux_pro_w_m2` ergibt den Zustand (beim Standard
110 auf etwa 6 lx genau, wegen der Rundung). Nachts 0 lx, solange der PV-Sensor 0 W meldet;
meldet der Wechselrichter nachts „nicht verfügbar“, ist es auch dieser Sensor.

## Dachfenster offen – Warnung

Meldung aufs Handy, solange ein Fenster offen ist: wenn die letzte gewählte Person geht, abends
zur eingestellten Uhrzeit, bei einer DWD-Warnung, wenn Regen angesagt ist und wenn das Fenster
lange offen steht. Wird es geschlossen, verschwindet die Meldung auf allen Geräten.

**Voraussetzungen:** Home Assistant ab 2024.10; Companion-App auf jedem Empfänger-Gerät;
Fensterkontakt (`binary_sensor`, an = offen); eine Wetter-Entität mit stündlicher Vorhersage
(z. B. Met.no); optional die DWD-Integration (Warnwetter) und ein Winkelsensor.

### Einrichten

1. **Helfer anlegen:** Einstellungen → Geräte & Dienste → Helfer → „Helfer erstellen“ →
   „Datum und/oder Uhrzeit“, Name z. B. „Dachfenster letzte Regenmeldung“, **„Datum und
   Uhrzeit“** wählen. Je Fenster ein eigener Helfer.
2. **Blueprint importieren:** Einstellungen → Automationen & Szenen → Blueprints → „Blueprint
   importieren“ mit der URL
   `https://github.com/astrometeo84/roof-window-blueprints/blob/main/blueprints/automation/dachfenster/dachfenster_offen_warnung.yaml`.
   Den vorgeschlagenen Pfad `astrometeo84/dachfenster_offen_warnung` übernehmen; die Datei liegt
   danach unter `blueprints/automation/astrometeo84/dachfenster_offen_warnung.yaml`. Anders als
   ein Template-Blueprint steht er danach in der Liste der Blueprints.
3. **Automation anlegen:** in der Liste den Blueprint öffnen („Automation erstellen“), die
   Pflichtfelder ausfüllen, speichern. Ein Neuladen ist nicht nötig.
4. **Aktualisieren:** in der Liste der Blueprints ⋮ → „Erneut importieren“ (oder wie in Schritt 2
   mit derselben URL und demselben Pfad). Beim Überschreiben lädt Home Assistant die
   Automationen, die den Blueprint nutzen, selbst neu (laut Quelltext; im Live-Test noch zu
   bestätigen).

### Eingaben

Pflicht sind Fensterkontakt, Personen, Empfänger, Wetter und Helfer. Alle anderen haben
Startwerte.

| Abschnitt | Eingabe | Startwert | Bedeutung |
|---|---|---|---|
| Fenster und Empfänger | `fensterkontakt` | – | an = offen; entscheidet allein, ob das Fenster offen ist |
| | `personen` | – | Meldung, wenn die letzte von ihnen das Zuhause verlässt |
| | `empfaenger` | – | Geräte mit der Companion-App |
| Abend und lange Öffnung | `abendkontrolle` | 22:30 | Uhrzeit der Abendkontrolle |
| | `minuten_offen` | 45 min | lange Öffnung: ganz offen, ohne Winkelsensor, Stufe unbestimmt; 0 = aus |
| | `minuten_kleine_oeffnung` | 60 min | lange Öffnung: kleine Öffnung; 0 = aus |
| Regen | `wetter` | – | Wetter-Entität mit stündlicher Vorhersage |
| | `regen_helfer` | – | der Helfer aus Schritt 1 |
| | `regen_stunden` | 2 h | laufende Stunde und alle, die innerhalb dieser Zeit beginnen |
| | `regen_schwelle` | 0,1 mm | Regen, wenn eine Stunde mindestens so viel bringt |
| | `regen_pruefintervall` | alle 15 min | wie oft die Vorhersage geprüft wird |
| DWD-Warnungen (optional) | `dwd_warnstufe` | leer | Sensor `…_current_warning_level`; leer = keine DWD-Meldungen |
| | `dwd_warnarten` | Gewitter, Sturm, Regen, Schnee | nur diese Arten melden |
| Winkelsensor (optional) | `winkelsensor` | leer | Drehung in Grad; leer = ohne |
| | `geschlossen_bis` | 1° | zur Übersicht; offener Kontakt in diesem Bereich = Stufe unbestimmt |
| | `kleine_oeffnung_von`, `_bis` | 2°, 12° | Bereich „kleine Öffnung“ |
| | `ganz_offen_von`, `_bis` | 15°, 90° | Bereich „ganz offen“ |
| | `winkel_ueberbrueckung` | 2 min | kurzen Ausfall des Winkels abwarten; 0 = aus |

### Meldungen

Titel „🪟 Dachfenster ist offen“, bei Regen „☔ Dachfenster ist offen“. Mit Winkelsensor steht die
Stufe in Klammern dahinter, „(kleine Öffnung)“ oder „(ganz offen)“; ist sie unbestimmt, fällt die
Klammer weg.

| Anlass | Text |
|---|---|
| lange Öffnung | „Seit 45 Minuten offen (ganz offen).“ – abgerundet, immer in Minuten |
| Weggehen | „Anna ist losgegangen, das Dachfenster ist noch offen.“ |
| Abend | „Es ist spät, und das Dachfenster ist noch offen.“ |
| DWD | „DWD: STARKES GEWITTER, und das Dachfenster ist offen.“ |
| Regen | „Regen in den nächsten 2 h angesagt, das Dachfenster ist offen.“ |

Jeder Anlass meldet einmal, es gibt keine Wiederholung. Die Regenprüfung meldet höchstens einmal je
Öffnung, DWD bei jedem Anstieg der Stufe. Alle Meldungen eines Fensters tragen denselben `tag`:
Eine neue ersetzt die alte auf dem Gerät.

### Gut zu wissen

- **Der Kontakt entscheidet.** Der Winkel bestimmt nur die Stufe für Text und Zeit der langen
  Öffnung. Widersprechen sich beide, gilt der Kontakt.
- **Stufe:** „ganz offen“ wird zuerst geprüft. Bereiche dürfen sich nicht überlappen, und „von“
  muss kleiner sein als „bis“; der Blueprint prüft das nicht. Überlappen sie sich doch, gilt
  „ganz offen“. Liegt der Winkel in einer Lücke, im Bereich „geschlossen“ oder ist er keine Zahl,
  ist die Stufe unbestimmt und es gilt alles wie ohne Winkelsensor.
- **Winkelsensor:** Er muss Grad liefern; der Blueprint prüft die Einheit nicht. Nach dem Einbau
  und nach einem Batteriewechsel die Winkel messen und die Bereiche anpassen.
- **Veralteter Winkel:** Fällt die Weitergabe aus, bleibt der letzte Winkel stehen, und die
  Meldung nennt schlimmstenfalls eine falsche Stufe. Abhilfe in der Instanz, die den
  MQTT-Sensor definiert: `expire_after` (der Wert wird dann nach Ablauf `unavailable`); das taugt
  aber nur, wenn der Winkel auch im Stillstand regelmäßig neu gesendet wird. Sonst die
  Verfügbarkeit über den Online-Status der zweiten Instanz steuern (`availability`).
- **Lange Öffnung:** Die Zeit läuft ab dem Öffnen, nicht ab einem Wechsel der Stufe. Sie lässt
  sich in Schritten von 5 min einstellen. Geprüft wird zu jeder vollen Minute und bei jeder
  Änderung von Kontakt oder Winkel; die Meldung kommt daher zur nächsten vollen Minute oder sofort
  nach einer solchen Änderung. Nach einem Neustart von Home Assistant beginnt die Zeit neu, die
  Meldung kommt dann später. Beim Neuladen der Automationen kommt sie pünktlich und nicht doppelt.
  Wird die Automation aber erst gespeichert oder neu geladen, wenn das Fenster schon länger als
  die eingestellte Zeit offen ist, kommt für diese Öffnung keine Meldung zur langen Öffnung mehr.
  Wer zwischen Minute 45 und 60 von „ganz offen“ auf „kleine Öffnung“ stellt, bekommt bei
  Minute 60 eine zweite Meldung.
- **Kurzer Ausfall des Winkelsensors:** Ist der Winkel kurz keine Zahl (z. B. `unavailable`),
  wartet die Meldung zur langen Öffnung bis zu `winkel_ueberbrueckung` Minuten auf ihn und kommt
  dann mit der richtigen Zeit und Klammer. Fällt der Sensor nach Ablauf der einen, aber vor
  Ablauf der anderen Zeit aus (mit den Startwerten zwischen Minute 45 und 60) oder steht eine
  der Zeiten auf 0, kann nach der Rückkehr eine zweite Meldung kommen. Andere Meldungen kommen
  während des Ausfalls ohne Klammer. Bluetooth-Winkelsensoren werden auch bei ruhendem Fenster
  mitunter kurz „nicht verfügbar“; dafür ist die Überbrückung da.
- **Kontrolle:** Das Logbuch zeigt Sensoren mit Einheit nicht, also auch den Winkel nicht. Zur
  Kontrolle den Verlauf nutzen.
- **Weggehen:** gemeldet, wenn die letzte der gewählten Personen geht. Fällt nur die Ortung aus
  (`unknown`, `unavailable`), kommt keine Meldung. Gehen zwei Personen fast gleichzeitig, können
  zwei Meldungen kommen; die zweite ersetzt die erste.
- **Regen:** Betrachtet werden die laufende Stunde und alle Stunden, die innerhalb von
  `regen_stunden` beginnen, um 14:05 mit 2 h also 14, 15 und 16 Uhr. Gezählt wird die Menge in mm,
  das größte Stundenmaß, nicht die Summe. Ist die Wetter-Entität nicht verfügbar oder die Vorhersage
  leer, gibt es keine Regenmeldung, ohne Hinweis.
- **Regen in der laufenden Stunde:** Bei Met.no fehlt die laufende Stunde oft in der Vorhersage, bis
  zur nächsten vollen Stunde. Dann zählt für sie der Zustand der Wetter-Entität: Bei Regen, Schnee
  oder Hagel kommt die Meldung, auch wenn die Menge unter `regen_schwelle` liegt (der Zustand nennt
  keine Menge). Er kann bis zu etwa eine Stunde alt sein. Der Text der Meldung bleibt „Regen in den
  nächsten … h angesagt“. Je Öffnung kommt nur eine Regenmeldung: Kam sie schon bei leichtem Regen,
  folgt bei stärkerem keine zweite.
- **Wetter-Integration:** Die Vorhersage muss einen Eintrag je Stunde haben. Vorhersagen im
  Abstand von 3 Stunden werden nicht unterstützt.
- **Helfer „Letzte Regenmeldung“:** Ein neu angelegter Helfer steht auf heute 00:00. Ein Fenster,
  das schon seit gestern offen ist, bekommt am Tag der Einrichtung deshalb keine Regenmeldung. Ein
  Helfer nur mit Uhrzeit führt bei Regen zu einer Meldung in **jedem** Prüfintervall, ebenso ein
  gelöschter Helfer. Mit einem gemeinsamen Helfer für zwei Fenster unterdrückt die Regenmeldung
  des einen die des anderen.
- **DWD:** Der Zustand des DWD-Sensors zählt alle Warnarten, auch Frost und Hitze; der Blueprint
  nur die gewählten. Gemeldet wird bei jedem Anstieg (z. B. Stufe 1 → 3). Ist keine Warnart
  gewählt, meldet DWD nie. Fällt der Sensor kurz aus oder wird die Integration neu geladen,
  meldet eine laufende Warnung erneut. Endet eine Warnung und beginnt zugleich eine gleich hohe,
  kommt keine Meldung. Ein neuer DWD-Code wird erst gemeldet, wenn er in die Tabelle im
  Blueprint aufgenommen ist. Nur den Sensor `…_current_warning_level` wählen, nicht
  `…_advance_warning_level`.
- **Empfänger:** Der Dienst `notify.mobile_app_…` entsteht aus dem Namen, den die Companion-App
  meldet, nicht aus dem in Home Assistant vergebenen Anzeigenamen.
  - Zwei Geräte mit gleichem Namen treffen dasselbe Telefon; in der App unterschiedlich benennen.
  - Fehlt der Dienst eines gewählten Geräts (z. B. App entfernt), bricht der Lauf ab, und die
    übrigen Geräte bekommen nichts. Ein Gerät, das es in Home Assistant gar nicht mehr gibt, wird
    übersprungen.
  - Wird ein Gerät aus der Auswahl entfernt, während eine Meldung steht, löscht das Schließen sie
    dort nicht mehr.
  - iOS: Das Löschen wirkt laut Doku der App mitunter nur, wenn die App kürzlich benutzt wurde.
- Der hausweite Pause-Helfer gilt hier nicht: Die Warnung kommt immer.

### Fehlersuche

Automation öffnen → ⋮ → **Traces**. Jeder Lauf zeigt den Auslöser (`weg`, `abend`, `dwd`,
`regen`, `lange`, `zu`), die berechneten Variablen (`stufe`, `melden`, `dienste`, `text`) und
welcher Zweig lief. Bei der Regenprüfung steht dort auch die Antwort der Vorhersage.

- Keine Meldung bei offenem Fenster: Stand der Kontakt beim Senden auf `on`? Ist `dienste`
  leer (Gerät nicht gefunden)?
- Fehler „Action notify.mobile_app_… not found“: Name des Geräts in der Companion-App prüfen,
  unter Werkzeuge → Aktionen nach `notify.mobile_app_` suchen.
- Regenmeldung in jedem Intervall: Helfer ohne Datum oder gelöscht (siehe oben).

## Beschattung

> **Bei Frost den Schalter „Automatik Dachfenster“ aus lassen.** Der Blueprint erkennt Eis und Schnee nicht.
> War er zur Öffnungszeit schon aus, bleibt ein geschlossener Rollladen auch nach dem Einschalten zu, bis
> du ihn von Hand öffnest, sonst bis zur nächsten Öffnungszeit. Schaltest du noch vor der Öffnungszeit ein,
> öffnet er wie jeden Morgen.

Am Tag folgt der Rollladen der Sonne, mit dem Nachtmodus schließt er, ab der Öffnungszeit öffnet er wieder.

> **Soll der Rollladen morgens zu bleiben, schalte vor der Öffnungszeit den Pause-Schalter ein.** Verstellen
> von Hand vor der Öffnungszeit verhindert das Morgen-Öffnen nicht.

**Wer von einem älteren Stand kommt:** Nach dem Import fehlen der Nachtmodus-Helfer und drei weitere Helfer
(Morgen-Öffnen zuletzt erfolgt und verpasst, Nachtmodus zuletzt erledigt), von noch älteren Ständen auch
„Handpause seit“. Bis sie eingetragen sind, lädt die Automation nicht. Vorher „Automatik Dachfenster“
ausschalten.

Keine andere Automation darf den Rollladen steuern.

### Einrichten

Braucht Home Assistant ab 2025.7.

1. Die Sensoren „Fläche – Sonneneinfall“ und „Fläche – Helligkeit aus PV“ für die Dachfläche mit dem
   Fenster anlegen (oben).
2. Schalter und Helfer anlegen (Tabellen unter „Helfer“). **„Automatik Dachfenster“ aus lassen.**
3. Blueprint importieren, in der Liste „Automation erstellen“, Eingaben ausfüllen:
   `https://github.com/astrometeo84/roof-window-blueprints/blob/main/blueprints/automation/dachfenster/beschattung.yaml`
4. Automation öffnen → ⋮ → Traces, einen Lauf wählen, „Geänderte Variablen“:
   - Schritt „Rechnen“: `p_fleck`, `p_hitze`, `ziel` (offener Teil des Glases in %), `p_motor` (Position
     für den Rollladen) und `grund`.
   - Schritt „Fahrt entscheiden“: `fahren` und `fahrt_grund`.

Ist `ziel` leer (`null`), nennt `grund` die Ursache: „Helfer ohne Wert“ (auch: „Schwelle gekreuzt um“ ohne Datum
angelegt), „Sonnenstand fehlt“, „Einfallswinkel fehlt“, „Maße des Fensters ungültig“ oder „Stützpunkte
ungültig“ (Regeln unter „Rollladen einmessen“).

Der allererste Lauf setzt die Helfer auf ihre Anfangswerte und fährt nicht. Die Zeitpunkte zeigen danach
den 01.01.1970, das heißt „keine“.

**Warum fährt er nicht?** `fahrt_grund` nennt den ersten Punkt, der zutrifft:

| `fahrt_grund` | Bedeutung |
|---|---|
| Helfer ohne Wert | Ein Helfer, ein Schalter oder die Öffnungszeit ist nicht verfügbar oder ohne Datum bzw. Uhrzeit angelegt |
| Helfer falsch eingestellt | Minimum, Maximum oder Schrittweite eines Nummer-Helfers stimmt nicht (Tabelle unten) |
| erster Lauf | Anfangswerte gesetzt, ab der nächsten Minute geht es los |
| pausiert | Pause-Helfer an oder „Automatik Dachfenster“ aus |
| Rollladen nicht verfügbar | keine Verbindung oder keine Position |
| Rollladen fährt gerade | – |
| wartet auf die Position | nach einem Befehl oder nach der Rückkehr des Rollladens, höchstens 120 s |
| Stopp nach 3 Versuchen | Der Rollladen hat drei Befehle nicht ausgeführt, siehe „Gut zu wissen“ |
| Handpause | nach einer Verstellung von Hand, siehe „Gut zu wissen“ |
| Nachtmodus | Er hat schon geschlossen; bis zum Ende des Nachtmodus fährt nichts |
| Fenster offen | auch, wenn der Kontakt keinen Wert hat |
| kein Ziel, siehe grund | `grund` im Schritt „Rechnen“ |
| am Ziel | – |
| vor der Öffnungszeit, nach Sonnenuntergang | Er würde öffnen, darf es aber erst wieder am Tag. Schließen geht immer |
| Morgen-Öffnen verpasst | Zur Öffnungszeit lief eine Pause. Er bleibt zu, bis du ihn von Hand öffnest |
| neuer Versuch wartet | Der letzte Befehl blieb ohne Wirkung; neuer Versuch frühestens 5 min danach |
| Änderung zu klein | unter 20 %, für den belegten Tisch unter 10 % |
| Abstand zur letzten Fahrt | noch keine 20 min her, für den belegten Tisch keine 5 min |
| Fahrt | Befehl gesendet |

**Anhalten:** Stopp auf der Fernbedienung hält eine laufende Fahrt an. „Automatik Dachfenster“ aus
verhindert jede weitere, stoppt aber keine laufende. Immer beides tun: Bleibt der Schalter an, fährt er nach
der Handpause weiter. Beim Morgen-Öffnen gibt es keine Handpause, da kommt der nächste Befehl schon nach gut
2 min. Stoppst du gleich nach dem Start (nicht mehr als 2 % gefahren), gilt der Befehl sogar
als nicht ausgeführt, und nach 5 min kommt der nächste Versuch.

### Traces und Logbuch

Die Automation läuft jede Minute.

- **Traces:** Der Blueprint behält die letzten 60, also höchstens eine Stunde. Für mehr oder weniger:
  Automation öffnen → ⋮ → „In YAML bearbeiten“, auf oberster Ebene eintragen und speichern:

  ```yaml
  trace:
    stored_traces: 120
  ```

  Mehr Traces brauchen mehr Arbeitsspeicher.
- **Logbuch und Datenbank:** Jeder Lauf erzeugt einen Eintrag, rund 1440 am Tag. Wer das nicht will,
  nimmt die Automation in `configuration.yaml` aus (Beispielname ersetzen) und startet Home Assistant
  neu. Das Logbuch richtet sich laut Doku nach demselben Filter (am Gerät noch nicht geprüft):

  ```yaml
  recorder:
    exclude:
      entities:
        - automation.beispiel_beschattung
  ```

  Gibt es schon einen Abschnitt `recorder:`, die Zeile dort ergänzen.

### Maße

**Sichtbares Glas** ist der Teil der Scheibe, durch den von innen Licht fällt, begrenzt von den Innenkanten
des Fensterrahmens. Alle Glasmaße beziehen sich darauf, nicht auf Rahmen, Außenmaß oder bestelltes
Scheibenmaß. Wer mit Rahmen gemessen hat, misst nach.

Alle Maße in Metern, nur der Rollladen-Abstand a und die Stützpunkte in Zentimetern. Die Zeichen stehen im unteren Teil der
[Skizze](bilder/dachfenster-geometrie.svg).

| Zeichen | Was messen |
|---|---|
| z_K | Höhe des Kniestocks über dem Boden, bis zu der Kante, an der die Schräge beginnt |
| s_F | entlang der Schräge: von dieser Kante bis zur Unterkante des sichtbaren Glases, nicht bis zum Rahmen. Die Glaskante dafür rechtwinklig zur Schräge auf die Innenfläche übertragen, nicht die Kante der Verkleidung messen |
| l_F | entlang der Schräge: Länge des sichtbaren Glases, ohne Rahmen |
| y_F | von der linken Seitenwand (Blick zum Fenster) bis zur linken Kante des sichtbaren Glases |
| b_F | Breite des sichtbaren Glases, ohne Rahmen |
| x_S | waagerecht vom Kniestock bis zur näheren Kante des Schreibtischs |
| y_S | von der linken Seitenwand bis zur linken Kante des Schreibtischs |
| t_S, b_S, z_S | Schreibtisch: Tiefe (in den Raum), Breite (entlang des Kniestocks), Höhe der Platte |
| x_max | waagerecht vom Kniestock: so weit darf der Sonnenfleck am Boden reichen |
| d | Laibungstiefe: von der Innenfläche der Schräge bis zur Innenseite des Glases, rechtwinklig zur Schräge gemessen |
| a | Rollladen-Abstand, siehe „Rollladen einmessen“ |

**Laibungstiefe messen.** Das Glas liegt meist 20–30 cm hinter der Innenfläche. Der Fleck fällt
deshalb tiefer in den Raum: bei 40° Neigung und 30 cm Laibung gut 0,5 m, wenn die Sonne 18° hoch
steht, und rund 1,1 m bei 10°. Mit d rechnet der Blueprint das ein, auch zur Seite. Ein Rand um den
Tisch ist dann nicht nötig. Ohne Angabe (0) reicht die Sonne weiter auf den Tisch als berechnet.

**Werte eintippen und nicht mit dem Mausrad über einem Zahlenfeld scrollen:** Das kann sie unbemerkt
verstellen (z. B. 0,99 statt 1,0). Vor dem Speichern über ⋮ → „In YAML bearbeiten“ prüfen.

Ohne x_max (0) ist das Boden-Ziel aus, ohne Tiefe oder Breite des Schreibtischs das Tisch-Ziel.
Die Maße des Fensters (z_K, s_F, l_F, y_F, b_F) sind Pflicht.

### Rollladen einmessen

Für die erste Fahrt ist das nicht nötig: Mit den Startwerten fährt der Rollladen richtig, nur der freie Teil
des Glases stimmt nicht genau. Miss ihn ein, bevor du prüfst, ob die Sonne wirklich vom Schreibtisch
wegbleibt.

![Schnitt durch das Fenster: Rollladen-Abstand a, sichtbares Glas, freies Glas und die Stelle, bis zu der schräge Sonne aufs Glas fällt](bilder/rollladen-messung.svg)

**Immer senkrecht zum Glas messen, nie danach, wie weit das Licht reicht.** Der Rollladen liegt vor dem Glas,
schräge Sonne fällt unter seiner Kante durch. Das rechnet der Blueprint aus dem Rollladen-Abstand a und dem
Sonnenstand. Wer nach dem Licht misst **und** a einträgt, rechnet doppelt.

1. **Rollladen-Abstand a** (in cm): von der Innenseite der Lamellen, die zum Glas hin, bis zur Innenseite
   des Glases, senkrecht zum Glas. Die Glasdicke zählt mit. Das ist der Abstand der Lamellen zur
   Außenseite des Glases plus die Dicke der Scheibe. **Dafür nie aufs Dach steigen.** Kommst du von innen
   nicht sicher heran, nimm das Maß aus den Unterlagen des Herstellers oder lass a auf 0.
2. Fenster schließen, „Automatik Dachfenster“ aus, Rollladen auf 100 % fahren.
3. Unter Einstellungen → Werkzeuge → Aktionen die Positionen anfahren:

   ```yaml
   action: cover.set_cover_position
   target:
     entity_id: cover.DEIN_ROLLLADEN
   data:
     position: 95
   ```

4. **Ganz frei:** in Schritten von 5 schließen (95, 90, …), bis oben die Rollladenkante ins sichtbare Glas
   kommt. Die niedrigste Position, bei der das Glas noch ganz frei ist, notieren, dazu die Länge des
   sichtbaren Glases in cm. Um diese Stelle in Schritten von 1 oder 2 genauer suchen.
5. **Dazwischen:** etwa alle 10 bis 20 % anhalten und das freie Glas messen: von der unteren Innenkante des
   Rahmens am Glas entlang bis zu der Stelle, die senkrecht unter der Rollladenkante liegt. Schau dafür so
   aufs Glas, dass das Spiegelbild deines Auges genau auf der Rollladenkante liegt.
6. **0 cm:** weiter schließen und die höchste Position notieren, bei der senkrecht gesehen kein sichtbares
   Glas mehr frei ist. Lichtschlitze zwischen den Lamellen zählen nicht.
7. In der Automation unter „Laibung und Glas-Kalibrierung“ den Rollladen-Abstand und die Stützpunkte
   eintragen (je Punkt Motorposition und freies Glas). Neue Einträge beginnen mit 0 und 0: Sieh die Liste
   danach noch einmal durch, ein vergessener Wert zählt sonst als 0 cm.

So sieht die Liste in YAML aus (Beispielwerte):

```yaml
rollladen_abstand: 10
stuetzpunkte:
  - position: 10
    glas: 0
  - position: 50
    glas: 40
  - position: 100
    glas: 120
```

**Regeln für die Liste.** Passt etwas nicht, fährt der Rollladen nicht, und `grund` im Trace zeigt „Stützpunkte
ungültig“:

- mindestens 2 Punkte, nur Zahlen, Positionen von 0 bis 100, keine doppelt;
- ein Punkt mit 0 cm;
- das freie Glas wächst mit der Position. Gleich bleiben darf es nur bei 0 cm und bei ganz freiem Glas;
- der größte Wert liegt höchstens 5 cm neben der Länge des Glases l_F.

Die Reihenfolge ist egal. 0 % und 100 % bleiben immer ganz zu und ganz offen.

**Einfacher, aber ungenauer:** Ohne Stützpunkte gelten **Aufsetzpunkt** (die Position aus Schritt 6) und
**Glas-Endpunkt** (die Position aus Schritt 4); dazwischen rechnet der Blueprint gleichmäßig. Mit
Stützpunkten zählen die beiden nicht.

**Prüfen:** Im Trace, Schritt „Rechnen“, steht unter `punkte` die gelesene Liste, unter `ziel` der freie Teil
des Glases in % und unter `p_motor` die Position dazu. Das geht nur, solange die Sonne auf die Dachfläche
scheint (`sonne_trifft_flaeche` am Sensor „Sonneneinfall“ ist `true`), bei einem Fenster nach Osten also
vormittags, nach Süden um die Mittagszeit, nach Westen nachmittags.

### Helfer

Anlegen unter Einstellungen → Geräte & Dienste → Helfer → Helfer erstellen.

Die Namen beginnen mit „Dachfenster“, damit die Helfer in der Liste zusammenstehen; hausweite Helfer
bleiben ohne. Die Namen sind ein Vorschlag, der Blueprint verlangt keine bestimmten. In dieser Anleitung
und im Blueprint stehen die Helfer ohne diesen Zusatz am Anfang; „Dachfenster Automatik“ heißt dort
„Automatik Dachfenster“.

**Schalter und hausweite Helfer**

| Name | Art | Einstellung | Symbol | Eingabe im Blueprint |
|---|---|---|---|---|
| Dachfenster Automatik | Schalter | – | `mdi:window-shutter-auto` | Schalter „Automatik Dachfenster“ |
| Dachfenster Fleck-Regel | Schalter | – | `mdi:desk` | Schalter „Fleck-Regel“ |
| Pause | Schalter | hausweit, an = pausiert | `mdi:pause-circle-outline` | Pause-Helfer |
| Öffnungszeit | Datum und/oder Uhrzeit | hausweit, **nur Uhrzeit** | `mdi:weather-sunset-up` | Öffnungszeit |
| Nachtmodus | Schalter | hausweit, an = einmal schließen | `mdi:weather-night` | Nachtmodus-Helfer |

Ein neuer Helfer „Öffnungszeit“ steht auf 00:00. Stell ihn gleich ein, sonst kann der Rollladen nachts
öffnen.

Pause, Öffnungszeit und Nachtmodus sind dieselben wie für Cover Automation v2; gibt es sie schon, die vorhandenen
nehmen.

**Helfer für den Zustand.** Der Blueprint merkt sich seinen Zustand in zehn Helfern, damit er einen Neustart
von Home Assistant übersteht. Alle zehn sind Pflicht, jedes Fenster braucht eigene.

| Name | Art | Einstellung | Symbol |
|---|---|---|---|
| Dachfenster Letzter Befehl Position | Nummer | Minimum **−1**, Maximum 100, Schrittweite 1 | `mdi:target` |
| Dachfenster Letzter Befehl Zeitpunkt | Datum und/oder Uhrzeit | Datum und Uhrzeit | `mdi:clock-check-outline` |
| Dachfenster Ausgangsposition | Nummer | Minimum 0, Maximum **101**, Schrittweite **0,1** | `mdi:ray-start` |
| Dachfenster Handpause seit | Datum und/oder Uhrzeit | Datum und Uhrzeit | `mdi:hand-back-right-outline` |
| Dachfenster Morgen-Öffnen zuletzt erfolgt | Datum und/oder Uhrzeit | Datum und Uhrzeit | `mdi:weather-sunny` |
| Dachfenster Morgen-Öffnen zuletzt verpasst | Datum und/oder Uhrzeit | Datum und Uhrzeit | `mdi:weather-sunny-off` |
| Dachfenster Nachtmodus zuletzt erledigt | Datum und/oder Uhrzeit | Datum und Uhrzeit | `mdi:weather-night` |
| Dachfenster Modus warm | Schalter | – | `mdi:thermometer-high` |
| Dachfenster Sonne | Schalter | – | `mdi:white-balance-sunny` |
| Dachfenster Schwelle gekreuzt um | Datum und/oder Uhrzeit | Datum und Uhrzeit | `mdi:timer-sand` |

Die Eingaben im Blueprint heißen wie die Helfer ohne „Dachfenster“ am Anfang. Bei den Nummern-Helfern als
Anzeige das Eingabefeld wählen, nicht den Schieberegler, damit sich nichts versehentlich verstellt.
Geräteklasse und Maßeinheit leer lassen.

Home Assistant prüft diese Einstellungen nicht. Bei einem falschen Bereich oder ohne Datum fährt der
Blueprint nicht; der Trace nennt den Grund.

**„Ausgangsposition“ nicht von Hand ändern.** In der Nachkommastelle zählt der Blueprint Befehle, die
der Rollladen nicht ausgeführt hat (45,2 = 45 %, zwei Fehlversuche). Ein geänderter Wert kann die
Automatik anhalten oder den Schutz vor endlosen Versuchen aushebeln, und sie verwechselt dann
Handbedienung und verlorene Befehle. Zum Neustarten nach einer Störung stattdessen die
Ursache beheben (siehe „Rollladen reagiert nicht“ unten) und „Automatik Dachfenster“ aus- und wieder
einschalten.

### Gut zu wissen

- **Handbedienung:** Verstellst du den Rollladen von Hand, ruht die Beschattung (Handpause). Bis die
  Automatik das erkennt, vergehen bis zu etwa 3 min. Maßstab ist der letzte Befehl der Automatik:

  | Abweichung | Handpause |
  |---|---|
  | unter 5 % | keine |
  | 5 bis 20 % | bis der Raum 30 min leer ist, höchstens 2 h |
  | über 20 % | bis der Raum 30 min leer ist |

  Zur nächsten Öffnungszeit endet jede Handpause. Verstellst du ihn noch einmal um mehr als 2 %, zählt die
  Zeit von vorn. Ohne Sensor bei „Raum belegt“ gelten nur Höchstdauer und Öffnungszeit.
- **Danach fährt sie oft sofort:** Liegt der letzte Befehl länger als 20 min zurück, fährt die Automatik
  gleich nach der Handpause auf ihr Ziel.
- **Handpause abkürzen:** den Rollladen auf die letzte Position der Automatik zurückstellen oder „Automatik
  Dachfenster“ aus- und wieder einschalten.
- **Rollladen reagiert nicht:** Führt er einen Befehl nicht aus, versucht es die Automatik frühestens nach
  5 min noch einmal. Nach drei Befehlen ohne Wirkung hört sie auf; `fahrt_grund` zeigt „Stopp nach 3
  Versuchen“. Eine Meldung aufs Handy kommt nur, wenn du unter „Handbedienung und nicht ausgeführte
  Befehle“ einen Empfänger gewählt hast. Sie versucht es wieder, sobald der Rollladen eine neue Position
  meldet, sonst ab der nächsten Öffnungszeit. **Schalte zuerst „Automatik Dachfenster“
  aus**, damit er nicht plötzlich anfährt. Sieh dann nach, warum er steht (Eis, Schnee, Hindernis, leerer
  Akku), nur von innen, nie aufs Dach steigen. Ist das behoben, den Schalter wieder einschalten.
  **Der Rollladen kann dann sofort anfahren**, also vorher Hände und Werkzeug weg. Bei Frost den Schalter aus
  lassen.
- **Nachts:** Geht der Nachtmodus an, schließt der Rollladen einmal, auch in einer Handpause. Öffnest du ihn
  danach von Hand, bleibt er offen. Startet Home Assistant in der Nacht neu, schließt er noch einmal.
  Solange der Nachtmodus an ist, gibt es keine Beschattung, auch tagsüber nicht.
- **Morgens:** Ab der Öffnungszeit fährt er auf das aktuelle Ziel, bei Sonne also vielleicht nicht ganz auf.
  Ist der Nachtmodus noch an, das Fenster offen oder der Rollladen nicht verfügbar, holt er das später nach,
  bis zum Sonnenuntergang.
- **Morgens zu lassen:** vor der Öffnungszeit den Pause-Schalter einschalten (oder „Automatik Dachfenster“
  aus). Dann gilt das Morgen-Öffnen als verpasst: Auch nach der Pause bleibt er zu, bis du ihn von Hand
  öffnest, sonst bis zur nächsten Öffnungszeit. **Verstellen von Hand genügt nicht:** Bis das Morgen-Öffnen
  erledigt ist, gibt es keine Handpause. Den Pause-Schalter erst nach der Öffnungszeit einzuschalten,
  verschiebt das Öffnen nur.
- **Öffnungszeit für morgen ändern:** erst nach Sonnenuntergang. Stellst du tagsüber eine Uhrzeit ein, die
  nach dem heutigen Morgen-Öffnen liegt, folgt heute ein zweites, auch in einer Handpause
  oder nach einem verpassten Morgen-Öffnen.
- **Fensterkontakt ohne Wert** (z. B. leere Batterie): Der Rollladen fährt dann nicht, auch nachts
  nicht.

### Ablauf

Oben steht, welche Position der Rollladen haben soll, unten, ob und wann er fährt.

![Entscheidungsbaum der Beschattung: oben Prüfung, Modus, Regeln und Ziel, unten die Ausführung](bilder/flow-beschattung.svg)
