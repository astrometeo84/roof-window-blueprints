# ENTWURF – roof-window-blueprints

Stand: 22.12.2026 · Status: verbindliche Spezifikation, Änderungen nur per PR

Vorbilder: [`wled-matrix-display`](https://github.com/astrometeo84/wled-matrix-display) für Aufbau,
Tests und den automatischen Release-Workflow; [`aiocontrome`](https://github.com/astrometeo84/aiocontrome)
und `ha-controme-insights` für die Regeln und Rechte von Claude Code. Beide nur lesen.

## 1. Ziel

Home-Assistant-Blueprints rund um ein manuelles Dachfenster mit Solar-Rollladen:

1. **Sonneneinfall auf einer Fläche** berechnen (Einfallswinkel aus Sonnenstand, Ausrichtung und Neigung).
2. **Helligkeit auf einer Dachfläche** aus der Leistung einer PV-Anlage ableiten, die in derselben Ebene liegt.
3. **Beschattung** (Hitzeschutz) über den Rollladen steuern.
4. **Warnen**, wenn das Dachfenster offen ist (Regen, Weggehen, Abend, Wetterwarnung).

Vorbild für Aufbau, Werkzeuge und Doku:
[`astrometeo84/wled-matrix-display`](https://github.com/astrometeo84/wled-matrix-display) (öffentlich, nur lesen).

## 2. Hintergrund

Anlage, für die das Projekt entsteht (nur zur Orientierung, **keine echten Werte ins Repo**).
Gemeint sind Anlagenwerte wie Maße und Kalibrierung, nicht Messwerte zum Verhalten der Geräte.

- Klapp-Schwingfenster VELUX GPU, **manuell**, ohne Motor und ohne Regensensor
  → nur warnen, nicht automatisch schließen.
- Solar-Außenrollladen VELUX SSL (io-homecontrol), in HA über VELUX KIG 300 und HomeKit-Controller.
  Der Rollladen sitzt auf dem Flügel, das Fenster lässt sich auch bei geschlossenem Rollladen öffnen
  → **keine Kollisionslogik**; gefahren wird er trotzdem nur bei geschlossenem Fenster (4.3).
  Akku über Solarzelle → **wenige Fahrten**. An klaren, warmen Tagen sind mit den Startwerten aus 4.3
  etwa 8–10 Beschattungsfahrten zu erwarten (Schätzung aus einer Simulation: Süddach, Beispielmaße
  aus 4.3, Breite 50°, angenommene Einstrahlung, 22.12.2026); ob der Akku reicht, im ersten
  Sommer beobachten.
- KIG 300 über HomeKit-Controller, am Gerät getestet:
  - läuft lokal, auch ohne Internet
  - 100 % = offen bestätigt
  - `cover.set_cover_position` reagiert unter 1 s
  - Die Position meldet HA erst am Ende der Fahrt. Gemessen ohne Internet am Gateway:
    - erste Messung: 37 % → 0 % nach 18 s, 100 % → 0 % nach 43 s (von Hand ab Tastendruck)
    - per Skript, vom Befehl bis zur Positionsmeldung in HA: 64 % → 0 % nach 24,1 s, 0 % → 100 % nach
      37,6 s, 100 % → 64 % nach 15,7 s, 64 % → 20 % nach 17,8 s
  - Gemeldet wird genau die befohlene Position, auch nach Teilfahrten (64 % und 20 %); 60 s später war
    sie unverändert.
  - `opening`/`closing` zeigt HA bei Fahrten aus HA sofort, bei der Fernbedienung nicht (22.12.2026).
  - Nach einem WLAN-Neustart war das Gateway einmal offline und brauchte einen Neustart.
- Fensterkontakt: Shelly BLU Door/Window Mini ZB (SBDW-203C) über Zigbee2MQTT, `binary_sensor`,
  `on` = offen.
  - Derselbe Kontakt sendet zusätzlich über Bluetooth (BTHome) an eine zweite HA-Instanz. Die gibt
    die Drehung (Winkel in Grad) per MQTT weiter. Zigbee und Bluetooth laufen gleichzeitig.
  - Gemessene Drehung: geschlossen 0,0°, kleiner Spalt 4,4°, weit offen 23,5°, ganz aufgeklappt
    ca. 50°, Putzstellung 79°.
  - Der Kontakt schaltet beim Öffnen und beim Schließen bei 2,0°; ein kleiner Spalt (4,4°) gilt
    also als offen. In der Putzstellung ist er `on` (09.12.2026).
  - Nach einem HA-Neustart ist der Kontakt kurz `unknown` und hat nach gut 1 min (Ende des Starts)
    seinen Wert zurück, ohne dass sich das Fenster bewegt; `last_changed` liegt danach beim
    Neustart (09.12.2026).
  - Wird auf der zweiten Instanz die MQTT-Integration deaktiviert, zeigt das Haupt-HA weiter den
    letzten Winkel (09.12.2026).
- Companion-App unter Android: Eine zweite Meldung mit gleichem `tag` ersetzt die erste,
  `clear_notification` löscht sie (09.12.2026).
  - Die Drehung kam 0,0 bis 0,2 s vor dem Zigbee-Kontakt an.
- PV-Anlage auf derselben Dachfläche wie das Fenster. Ausrichtung, Neigung und kWp sind in
  Solar Forecast ML (SFML) hinterlegt. SFML zählt den Azimut wie HA.
- Raumtemperatursensor, Wetter über Met.no, amtliche Warnungen über DWD-Warnwetter.

## 3. Entscheidungen

| Thema | Entscheidung | Begründung |
|---|---|---|
| Sonnengeometrie | Einfallswinkel auf die Fläche statt Azimut-/Höhenfenster | exakt für jede Ausrichtung und Neigung |
| Helligkeit | absolut (lx bzw. W/m²) aus PV-Leistung und kWp | Der Wärmeeintrag hängt von der Einstrahlung auf der Scheibe ab. Die PV liegt in derselben Ebene und misst genau diese. |
| Relative „sonnig“-Quote (Ansatz Smart Cover Automation) | nicht verwendet | sagt nur „sonnig ja/nein“, nicht wie stark; kennt die Ebene nicht |
| Raumtemperatur | nur zusammen mit der Außentemperatur für den Modus kalt/warm (4.3), kein alleiniger Auslöser | läuft der Aufheizung hinterher; bei ΔT > 5 K greift der Hitzeschutz auch in einem noch kühlen Raum |
| Position des Rollladens | folgt der Sonne (Fleck- und Hitze-Regel, 4.3) statt fester Beschattungsposition | deckt nur so viel Glas ab, wie Tisch, Boden oder Hitzeschutz brauchen |
| Cover Automation v2 | fürs Dachfenster nicht zusätzlich; dieselben Helfer für Pause, Nachtmodus und Öffnungszeit | zwei Automationen würden gegeneinander fahren; die Helfer gelten im ganzen Haus |
| Sensoren | Template-Blueprints | Automations-Blueprints können keine Entitäten anlegen |
| Stellschrauben (Schwellen, Maße, Grenzen, Zeiten) | Eingaben im Automations-Blueprint | in der Oberfläche änderbar; Helfer nur für Dashboard-Schalter und hausweite Zustände (4.3), dazu für interne Zustände, die einen Neustart überstehen müssen (4.4: letzte Regenmeldung; 4.3: zehn Helfer, ADR-0003) |
| Azimut-Zählweise | Kompass: 0 = N, 90 = O, 180 = S, 270 = W | wie HA und SFML |
| SFML | keinen Code übernehmen | proprietäre Lizenz, teils verschleiert; die Physik hier ist Lehrbuchwissen |
| Lizenz | MIT | wie wled-matrix-display |
| Release | automatisch mit release-please wie wled-matrix-display | Version, CHANGELOG, Tag und Release entstehen aus den Commits; der Release-PR ist eine Vorschau |
| Versionsnummer | nur im Kopf jeder Blueprint-Datei; `pyproject.toml` bleibt bei `version = "0"` | sonst läuft `uv.lock` weg und die CI ausgerechnet des Release-PR scheitert an `--locked` (Erfahrung aus wled-matrix-display) |
| Sprache | Doku, Blueprint-Texte, Commits und PRs auf Deutsch | wie wled-matrix-display; Zielgruppe deutschsprachig |
| Rechte von Claude Code | wie bei aiocontrome: Feature-Branches, PRs, keine Tags, keine Workflows | die GitHub App hat nur Contents und Pull requests |
| Prüf-Agenten | zwei schreibgeschützte Subagents nach dem Vorbild von aiocontrome: `test-manager` und `ha-experte`, vor jedem Push | unabhängige Gegenprüfung: wer den Code schreibt, prüft ihn nicht selbst |
| Live-Prüfung | optionale Tests gegen das echte HA, nur vom PC des Nutzers, nie in CI oder Container | macht die Prüfung im Winter wiederholbar; Muster aus aiocontrome |

## 4. Bausteine

### 4.1 Template-Blueprint „Fläche – Sonneneinfall“ (`sensor`)

**Eingaben**

- `azimut`: Ausrichtung der Fläche, 0–360° (Kompass)
- `neigung`: 0–90° (0 = waagerecht, 90 = senkrecht)

**Berechnung**

```
cos θ = sin(h) · cos(β) + cos(h) · sin(β) · cos(A_s − A_f)
θ     = acos(cos θ)
```

- h = Sonnenhöhe, A_s = Sonnenazimut (beide aus HA), β = Neigung, A_f = Azimut der Fläche
- Grad in Bogenmaß umrechnen; cos θ vor `acos` auf [−1, 1] begrenzen (Rundungsfehler)

**Ausgabe**

- Zustand: Einfallswinkel θ in ° mit einer Nachkommastelle
  (0 = Sonne senkrecht auf der Fläche, 90 = streifend, > 90 = Sonne hinter der Fläche)
- Attribute: `cos_einfall` (vier Nachkommastellen), `sonne_trifft_flaeche` (wahr, wenn h > 0 und
  cos θ > 0; cos θ dafür auf vier Stellen gerundet, sonst zählte Rundungsrauschen bei θ = 90°
  als „trifft“, Skill `sonnengeometrie` Abschnitt 2), `azimut`, `neigung` (die eingetragenen
  Werte; zur Kontrolle und für die Live-Prüfung in 7.5)
- Sonnenstand aus den Attributen `elevation` und `azimuth` von `sun.sun` (entschieden 23.11.2026,
  Skill `sonnengeometrie` Abschnitt 3); fehlt er, ist der Sensor nicht verfügbar
- `azimut` und `neigung` sind Pflichteingaben ohne Standardwert (entschieden 23.11.2026): Jede
  Fläche ist anders, ein Standardwert gäbe still falsche Winkel

**Testwerte**

| Fläche A_f / β | Sonne A_s / h | erwartetes θ |
|---|---|---|
| 180 / 40 | 180 / 60 | 10,0° |
| 180 / 40 | 0 / 10 | 120,0° (Sonne hinter der Fläche) |
| beliebig / 0 | beliebig / 30 | 60,0° |
| 90 / 90 | 90 / 10 | 10,0° |

Der Baustein gilt für jede Fläche, auch ohne PV (weitere Fenster, Fassaden).

### 4.2 Template-Blueprint „Fläche – Helligkeit aus PV“ (`sensor`)

**Eingaben**

- `pv_leistung`: Leistungssensor der Module **dieser** Fläche, DC-Seite; Einheit automatisch erkennen
  (siehe Berechnung)
- `kwp`: Spitzenleistung genau dieser Module; Pflichteingabe ohne Standardwert (wie 4.1)
- `performance_ratio`: Standard 0,85 (Verluste auf der DC-Seite: Wärme, Verschmutzung,
  Fehlanpassung, Leitungen; ohne Wechselrichter, weil vor ihm gemessen wird; am klaren Tag
  abgleichen, ADR-0001)
- `lux_pro_w_m2`: Standard 110

**Berechnung**

```
G  = P[kW] / (kWp · PR) · 1000      # Einstrahlung auf die Fläche in W/m²
lx = G · lux_pro_w_m2
```

Negative Werte (Rauschen in der Nacht) auf 0 setzen.

Einheit bei jeder Berechnung aus `unit_of_measurement` des PV-Sensors lesen; erkannt werden `W`,
`kW`, `mW`, `MW`. Fehlende oder andere Einheit → Sensor nicht verfügbar (ADR-0002). `kwp`,
`performance_ratio` oder `lux_pro_w_m2` ≤ 0 oder keine Zahl → nicht verfügbar (HA prüft
Selektorgrenzen bei YAML-Instanzen nicht).

**Ausgabe**

- Zustand: Helligkeit in lx (Vorgabe des Nutzers: Schwellen in Helligkeit, nicht in Watt)
- Zustand in ganzen lx; `einstrahlung_w_m2` mit einer, `pv_leistung_kw` mit drei Nachkommastellen
- Attribute: `einstrahlung_w_m2`, `pv_leistung_kw` (der verwendete Wert), `kwp`,
  `performance_ratio`, `lux_pro_w_m2` (für die Live-Prüfung in 7.5)
- `device_class: illuminance`, Einheit `lx`, `state_class: measurement`; Eingabe mit Filter
  `domain: sensor`, `device_class: power` (in YAML geht auch ein Sensor ohne `device_class`, wenn
  er eine Einheit hat)
- `unavailable`, wenn der PV-Sensor nicht verfügbar ist

**Testwerte**

| P | kWp | PR | erwartet |
|---|---|---|---|
| 4 kW bzw. 4000 W | 10 | 0,8 | 500 W/m², 55 000 lx |
| 0 W | 10 | 0,8 | 0 lx |
| −15 W | 10 | 0,8 | 0 lx |
| unavailable | 10 | 0,8 | unavailable |
| 4 000 000 mW | 10 | 0,8 | 500 W/m², 55 000 lx |
| 0,004 MW | 10 | 0,8 | 500 W/m², 55 000 lx |
| 4000 ohne Einheit | 10 | 0,8 | unavailable |
| 4000 BTU/h | 10 | 0,8 | unavailable |

Dazu ein Test, der den Standard von `performance_ratio` (0,85) über `input_default()` liest.

**Größenordnung** (für Doku und Standardwerte): bedeckter Himmel grob unter 20 000 lx, direkte Sonne
auf der Fläche ab etwa 40 000 lx. Die Umrechnung ist eine Schätzung (etwa ±15 %).

**Grenzen (gehören in die Doku)**

- nur Module derselben Ebene; bei mehreren Dachseiten den Sensor der passenden Gruppe bzw. des MPP-Trackers
- DC-Leistung verwenden, nicht Einspeisung oder Wechselrichter-Ausgang
- Hinweis für Blueprint-Beschreibung und Anleitung: „Regelt der Wechselrichter ab (Nulleinspeisung
  oder Einspeisegrenze), liefert die PV weniger, als die Sonne hergäbe. E fällt dann zu niedrig aus.“
- Schnee oder Teilverschattung der Module verfälschen den Wert

### 4.3 Automations-Blueprint „Beschattung“

Neu gefasst am 29.11.2026, ergänzt am 04.12.2026 nach Tests am Gerät und am 22.12.2026 um die
offenen Punkte aus Abschnitt 8. Gebaut wird in Etappe 7 in vier PRs (Umsetzung). Die früheren Varianten A/B/C und die feste `position_beschattung` entfallen.
Grundlage ist der Entscheidungsbaum; die Maße zeigt die
[Skizze](bilder/dachfenster-geometrie.svg). Maßgeblich ist der Text, das Bild ist die Übersicht.

![Entscheidungsbaum der Beschattung: oben Prüfung, Modus, Regeln und Ziel, unten die Ausführung](bilder/flow-beschattung.svg)

Für das Dachfenster läuft **nur dieser Blueprint**, nicht zusätzlich Cover Automation v2
([CA v2](https://github.com/TheRealSimon42/ha-blueprints/blob/main/docs/cover_automation_v2.md)).
Er nutzt dieselben hausweiten Helfer. Wo er sich wie CA v2 verhält oder davon abweicht, steht beim
jeweiligen Schritt.

**Bezeichnungen** (ebenso im Skill `sonnengeometrie`)

| Zeichen | Bedeutung |
|---|---|
| x | waagerecht in den Raum, ab dem Kniestock |
| y | entlang des Kniestocks, ab der linken Seitenwand (von innen aufs Fenster geschaut) |
| z | Höhe über dem Boden |
| s | entlang der Schräge, ab der Kniestock-Oberkante (Bezugslinie) |
| b, t, l | Breite (entlang y), Tiefe (entlang x), Länge (entlang der Schräge) |
| z_K | Kniestockhöhe |
| s_F, l_F | Unterkante des sichtbaren Glases entlang der Schräge, Länge des sichtbaren Glases |
| y_F, b_F | linke Kante und Breite des sichtbaren Glases |
| x_S, y_S | Schreibtisch: nähere bzw. linke Kante |
| t_S, b_S, z_S | Schreibtisch: Tiefe, Breite, Höhe der Platte |
| x_max | Boden-Ziel: so weit darf der Fleck in den Raum reichen |
| p_Fleck, p_Hitze, p_min | Ergebnis der Regeln „Fleck“ und „Hitze“, Mindestposition |
| p_unten | unterste Position der Hitze-Regel (p_min oder 0 %) |
| k | Anteil der Hitze-Regel, 0 = offen … 1 = p_unten |
| θ_auf, θ_zu | Einfallswinkel, ab dem die Hitze-Regel zu schließen beginnt bzw. p_unten erreicht |
| g | Glasanteil: freier Teil des Glases, 0 … 1 (Ergebnis der Regeln in % / 100) |
| p_Motor | Position für den Rollladen nach der Glas-Kalibrierung |
| h, A_s, A_f, β, θ, Δ | Sonnenhöhe, Sonnenazimut, Azimut der Fläche, Neigung, Einfallswinkel, Δ = A_s − A_f |
| z_Ziel | Höhe des Ziels: z_S beim Tisch, 0 beim Boden |
| x_T, y_T | Punkt, an dem der Strahl die Höhe z_Ziel erreicht |
| s_Treffer | unterster Glasstreifen s, dessen Strahl das Ziel trifft |
| a | Rollladen-Abstand: von der Innenseite der Lamellen, die zum Glas hin, bis zur Innenseite des Glases, senkrecht zum Glas |
| v | Versatz der Lichtkante je Länge Abstand, abhängig vom Sonnenstand |
| s_Kante | Stelle s, über der die Rollladenkante stehen muss, senkrecht zum Glas gesehen |
| ΔT | T_außen − T_innen |
| d | Laibungstiefe: Abstand der Innenseite des Glases von der Innenfläche, senkrecht zur Schräge |
| E, G, P, T | Helligkeit (lx), Einstrahlung (W/m²), Leistung, Temperatur |

Großbuchstaben nur für A_f, A_s, P, G, E und T. Positionen in % wie in HA: 0 = zu, 100 = offen.

**Sichtbares Glas** ist der Teil der Scheibe, durch den von innen Licht fällt, begrenzt von den
Innenkanten des Fensterrahmens. Alle Glasmaße beziehen sich darauf, nicht auf Rahmen, Außenmaß oder
bestelltes Scheibenmaß.

**Eingänge**

- `sun.sun` (h, A_s), Sensor aus 4.1 (θ; β und A_f aus seinen Attributen `neigung` und `azimut`),
  Sensor aus 4.2 (E)
- Raumtemperatur T_innen, Außentemperatur T_außen (eigener Sensor im Schatten)
- Präsenz als `binary_sensor`: „Raum belegt“ und „Schreibtisch belegt“. Beide sind
  optional und eine Mehrfachauswahl mit Startwert `[]` (ein geleertes Einzelfeld kann HA als `""`
  speichern, das macht die Automation ungültig). Einer an = belegt, alle aus = leer, sonst unbekannt.
  Fehlt einer oder hat er keinen Wert, ist die Präsenz **unbekannt**: kein Boden- bzw.
  Tisch-Ziel, p_unten = p_min, und eine Handpause endet nur über ihre Höchstdauer. Wie die Sensoren
  aus Präsenzsensor und Leistungssensor entstehen, klärt ein eigenes Arbeitspaket.
- Dashboard-Schalter „Fleck-Regel“ und „Automatik Dachfenster“
- Hausweit, dieselben Helfer wie für CA v2: Pause-Helfer (`input_boolean`, an = pausiert),
  Nachtmodus-Helfer (`input_boolean`), Öffnungszeit (`input_datetime`, nur Uhrzeit)
- Rollladen (`cover`) mit seiner Position
- Fensterkontakt (derselbe Kontakt wie in 4.4): `binary_sensor`, an = offen, Geräteklasse `window`
  oder `door`. Zigbee2MQTT legt Kontakte als `door` an
  ([`homeassistant.ts`](https://github.com/Koenkk/zigbee2mqtt/blob/master/lib/extension/homeassistant.ts):
  `contact: {device_class: "door"}`); bei beiden Klassen heißt `on` offen
  ([HA-Doku](https://www.home-assistant.io/integrations/binary_sensor/)).

**Helfer für den Zustand** (Pflicht, je Fenster eigene; ADR-0003)

| Helfer | Art |
|---|---|
| Letzter Befehl: Position (Motorposition) | `input_number` |
| Letzter Befehl: Zeitpunkt | `input_datetime` |
| Ausgangsposition, mit Zahl der Fehlversuche (ADR-0004) | `input_number` |
| Handpause seit | `input_datetime` |
| Morgen-Öffnen zuletzt erfolgt | `input_datetime` |
| Morgen-Öffnen zuletzt verpasst | `input_datetime` |
| Nachtmodus zuletzt erledigt | `input_datetime` |
| Modus warm | `input_boolean` |
| Sonne | `input_boolean` |
| Schwelle gekreuzt um | `input_datetime` |

Alle `input_datetime` mit Datum und Uhrzeit. Vereinbarte Werte für „nichts“:

- **Letzter Befehl: Position = −1** heißt „kein Bezug“; der Helfer braucht deshalb Minimum −1 und
  Maximum 100. Die nächste brauchbare Position wird dann der Bezug. −1 gilt nach dem Anlegen (ein neuer
  `input_number` steht auf seinem Minimum), solange eine Pause läuft und am Ende einer Handpause.
- **„Handpause seit“ und „Schwelle gekreuzt um“ = Zeitstempel 0** (01.01.1970) heißt „keine“.
- **Ausgangsposition:** ganze Prozent, die Nachkommastelle zählt die Fehlversuche (45,2 = 45 %, zwei
  Fehlversuche). Minimum 0, Maximum 101, Schrittweite 0,1.
- „Erfolgt“ und „verpasst“ zählen nur ab der letzten Öffnungszeit, „Nachtmodus zuletzt erledigt“ nur ab
  dem Einschalten des Nachtmodus (`last_changed`).

Ein neuer `input_datetime` steht nicht auf 0, sondern auf 00:00 Uhr des Tages, an dem er angelegt wurde.
Der allererste Start wird deshalb an Position −1 und Uhrzeit 00:00:00 des letzten Befehls erkannt, an
einem beliebigen Tag außer dem 01.01.1970. Der erste Lauf setzt alle Zeitpunkte auf „keine“
(Zeitstempel 0), Modus kalt und „Sonne“ aus. Steht der Rollladen dann nach der Öffnungszeit über 5 %,
gilt das Morgen-Öffnen als erfolgt, sonst wird es nachgeholt. Der erste Lauf fährt nicht, auch nicht
für das Morgen-Öffnen; das übernimmt der nächste.

Minimum, Maximum und Schrittweite der beiden `input_number` prüft der Blueprint. Passen sie nicht, fährt
er nicht und nennt im Trace „Helfer falsch eingestellt“ (entschieden 22.12.2026).

**Ausfall eines Eingangs** (`unavailable`, `unknown` oder kein brauchbarer Wert)

| Eingang | Verhalten |
|---|---|
| Helligkeit E | zählt wie unter der Schwelle, nach 30 min also „keine Sonne“ |
| T_innen oder T_außen | der letzte Modus bleibt |
| Einfallswinkel (4.1) | keine Beschattungsfahrt; der Nachtmodus läuft weiter, das Morgen-Öffnen fährt auf 100 % |
| `sun.sun` | keine Beschattungsfahrt; der Nachtmodus läuft weiter, das Morgen-Öffnen wartet |
| Fensterkontakt | zählt wie offen: keine Fahrt, auch nicht durch den Nachtmodus, danach nachholen (anders als in 4.4) |
| Pause- oder Nachtmodus-Helfer, Schalter „Automatik Dachfenster“, Öffnungszeit, Zustands-Helfer | keine Fahrt, bis alle wieder einen Wert haben |
| Schalter „Fleck-Regel“ | zählt wie aus |

**1. Sonne auf dem Glas?**

h > 0 und cos θ > 0 und E ≥ 40 000 lx, mit Verzögerung ein 10 min / aus 30 min.
Nein → Ziel 100 % (offen). Die Verzögerung gilt nur für die Helligkeit und wird jede Minute aus dem
Helfer „Schwelle gekreuzt um“ geprüft: Passt E zum Stand von „Sonne“, steht er auf „keine“; weicht E
erstmals ab, wird er auf jetzt gesetzt. Beim HA-Start beginnt eine laufende Verzögerung neu, beim Neuladen
der Automationen nicht (entschieden 22.12.2026). Die Schwelle gilt für alle Regeln, auch für das Tisch-Ziel.
cos θ wird wie `sonne_trifft_flaeche` in 4.1 auf vier Stellen gerundet verglichen.

Bei h ≤ 0 oder cos θ ≤ 0 trifft kein Strahl das Glas: p_Fleck = 100 und p_Hitze = 100, auch während
der Verzögerung.

**2. Modus kalt / warm** mit ΔT = T_außen − T_innen

- warm, wenn ΔT > 5 K oder (T_außen > 28 °C und T_innen > 23 °C)
- zurück zu kalt, wenn ΔT < 3 K und (T_außen < 27 °C oder T_innen < 22 °C)
- Jeder Modus gilt mindestens 30 min. Keine weitere Notgrenze. Nach einem Neustart bleibt der Modus
  (Helfer), die 30 min zählen neu.
- Mit den Startwerten entscheidet nur ΔT und die Grenze von T_außen; die Grenzen von T_innen wirken
  erst, wenn andere Werte verstellt sind.

**3. Fleck-Regel** (kalt und warm), nur bei Präsenz und Schalter „Fleck-Regel“ an, sonst
p_Fleck = 100.

- Boden-Ziel bei „Raum belegt“: Fleck am Boden höchstens bis x_max, untere Grenze p_min.
- Tisch-Ziel bei „Schreibtisch belegt“: kein Strahl auf den Tisch (Rechteck x_S … x_S + t_S,
  y_S … y_S + b_S auf Höhe z_S), darf bis 0 %.
- x_max = 0 schaltet das Boden-Ziel ab, t_S = 0 oder b_S = 0 das Tisch-Ziel.
- p_Fleck = kleinster Wert der aktiven Ziele.

Rechnung je Glasstreifen s (s_F … s_F + l_F):

```
z   = z_K + s · sin β + d · cos β
x   = s · cos β − d · sin β
x_T = x + (z − z_Ziel) · cos Δ / tan h
y_T = y − (z − z_Ziel) · sin Δ / tan h      für y = y_F … y_F + b_F
```

Alles ist linear in s, die Treffer auf dem Ziel bilden ein Intervall. Der Rollladen kommt von
oben und deckt bis zum untersten Treffer ab.

**Rollladen-Abstand:** Der Rollladen liegt um a vor dem Glas, schräge Sonne fällt deshalb unter seiner
Kante durch. Gerechnet wird mit der Kante statt mit dem Treffer:

```
v        = (sin β · sin h − cos β · cos h · cos Δ) / cos θ
s_Kante  = s_Treffer + a · v
p_Fleck  = 100 · (s_Kante − s_F) / l_F      auf 0 … 100 begrenzt (Boden-Ziel: p_min … 100)
```

Bei tiefer Sonne ist v negativ, der Rollladen muss weiter zu. Mit a = 0 (Startwert) ändert sich nichts.
Liegt die Kante unter dem Glas, ist p = 0. Liegt sie darüber, ist p = 100; ein Streifen von höchstens
a · v am oberen Glasrand bleibt dann frei (in Kauf genommen). Beim Tisch der Beispielmaße und
a = 10 cm ist das unter 1 cm. Steht der Tisch fast unter dem Fenster und kommt die Sonne von der Seite
oder von hinten, können es 10 cm und mehr sein. Die Hitze-Regel rechnet ohne a.

Ohne Treffer ist p = 100. Boden-Ziel: z_Ziel = 0, Fläche x ≥ x_max. Raumbreite und Raumtiefe sind
keine Eingaben: Strahlen auf Seiten- oder Rückwand zählen als Treffer, und der Schatten des Tisches
auf dem Boden zählt nicht (schließt eher zu viel). Glasstreifen mit z ≤ z_Ziel treffen nicht.

Laibung: Das Glas liegt d = 20–30 cm hinter der Innenfläche. Der Fleck fällt dadurch um
d · (cos β / tan h − sin β) tiefer in den Raum (Sonne von vorn, Δ = 0°), bei β = 40° und d = 30 cm
sind das bei h = 18° gut 0,5 m, bei h = 10° rund 1,1 m. Die Rechnung berücksichtigt das über die
Eingabe d (Startwert 0). Dass die Laibung selbst Strahlen abfängt, wird nicht gerechnet.

**4. Hitze-Regel** (nur warm)

```
k       = (cos θ − cos θ_auf) / (cos θ_zu − cos θ_auf)    auf 0 … 1 begrenzt
p_Hitze = 100 − (100 − p_unten) · k
```

θ_auf = 60°, θ_zu = 20°; p_unten = 0 %, wenn der Raum leer ist, sonst p_min (belegt oder
unbekannt).

**5. Ziel**

- keine Sonne → 100; kalt → p_Fleck; warm → min(p_Fleck, p_Hitze).
- Glasanteil g in die Motorposition umrechnen. 100 % und 0 % bleiben Endlagen.
  - **Mit Stützpunkten:** Liste aus Motorposition (%) und freiem Glas (cm, senkrecht zum Glas
    gemessen). Gesucht ist die Position zum freien Glas f = g · l_F, linear zwischen den zwei
    benachbarten Punkten. Bei mehreren Punkten mit 0 cm zählt der höchste, bei mehreren mit ganz
    freiem Glas der niedrigste. Liegt f über dem größten Wert, gilt dessen Position.
  - **Ohne Stützpunkte** (leere Liste, Startwert): p_Motor = Aufsetzpunkt + g · (Glas-Endpunkt −
    Aufsetzpunkt), wie bei CA v2. Mit Stützpunkten zählen Aufsetzpunkt und Glas-Endpunkt nicht.
  - **Gültig** ist die Liste mit mindestens 2 Punkten, nur Zahlen, Positionen 0–100 ohne Doppelte,
    einem Punkt mit 0 cm, mit der Position steigendem Glas (gleich nur bei 0 cm und ganz frei) und
    einem größten Wert höchstens 5 cm neben l_F. Sonst keine Fahrt, im Trace „Stützpunkte ungültig“.
  - Gesamtziel und Tisch-Ziel nutzen dieselbe Umrechnung.

  **Abweichung von CA v2:** Dort fährt die Beschattung bei 0 % Glas nur bis zum Aufsetzpunkt und
  bei 100 % Glas bis zum Glas-Endpunkt, und die Mindestposition begrenzt die Motorposition. Hier
  begrenzt p_min den Glasanteil vor der Umrechnung.
- p_Motor wird auf ganze Prozent gerundet, bevor verglichen, gespeichert und gesendet wird
  (`cover.set_cover_position` nimmt nur ganze Zahlen).

**6. Ausführung** in dieser Reihenfolge

1. **Pausiert**, wenn der Pause-Helfer an ist oder der Schalter „Automatik Dachfenster“ aus:
   keine Fahrt, auch kein Hitzeschutz. Ende der Pause wie CA v2: Nachtmodus nachholen,
   Beschattung neu bewerten, verpasstes Morgen-Öffnen nicht nachholen. Fiel das Morgen-Öffnen in
   die Pause, bleibt der Rollladen zu, bis ihn jemand von Hand öffnet. Dieses Öffnen zählt als
   Morgen-Öffnen, nicht als Handbedienung. Seine Position gilt als neuer Bezug (Schritt 5), und die
   Automatik übernimmt wieder. Steht der Rollladen am Ende einer Pause nach der Öffnungszeit schon
   über 5 %, gilt das Morgen-Öffnen als erfolgt; auch das Öffnen von Hand zählt ab über 5 %. Verpasst
   ist das Morgen-Öffnen nur, wenn zur Öffnungszeit selbst eine Pause lief. Stand es schon aus und
   beginnt erst danach eine Pause, wird es nachgeholt, ebenso wenn Home Assistant zur Öffnungszeit nicht
   lief. Das Ende der Pause beendet auch eine Handpause. „Modus warm“ und „Sonne“ laufen während der
   Pause weiter; sonst begännen ihre Verzögerungen danach neu.
2. **Rollladen nicht verfügbar** (`unavailable` oder `unknown`): keine Fahrt, keine Prüfung auf
   Handbedienung. Nach der Rückkehr dieselbe Wartezeit wie in Schritt 5 (gemessen ab
   `last_changed` des Rollladens), dann normal weiter:
   Handbedienung prüfen, verpasste Fahrten nachholen.
3. **Fenster offen:** keine Fahrt, nach dem Schließen nachholen (VELUX: Rollladen nur bei
   geschlossenem Fenster bedienen). **Abweichung von CA v2:** Dort fährt der Rollladen beim Öffnen
   des Fensters hoch und danach zurück.
4. **Nachtmodus an:** einmal je Einschalten zu (0 %), mit Vorrang vor einer laufenden Handpause. Gelingt
   das nicht (Fenster offen, nicht verfügbar, Pause, Befehl nicht ausgeführt), wird es nachgeholt,
   solange der Nachtmodus an ist. Erledigt ist es, wenn 0 % bestätigt ist oder der Rollladen beim
   Einschalten schon zu ist (Helfer „Nachtmodus zuletzt erledigt“); das bleibt auch nach dem Ende einer
   Handpause oder Pause so. Wer danach von Hand öffnet, behält seine Position; nur ein
   HA-Neustart in der Nacht schließt noch einmal (in Kauf genommen). Öffnen nur nach dem
   Morgen-Öffnen zur Öffnungszeit (nicht während der Pause aus Schritt 1) und vor Sonnenuntergang,
   sonst bleibt der Rollladen stehen. War zur Öffnungszeit nur der Nachtmodus noch an, das Fenster offen
   oder der Rollladen nicht verfügbar, oder lief Home Assistant nicht, wird das
   Öffnen nachgeholt; nach einer Pause aus Schritt 1 gilt die Regel dort. CA v2 hat eine ähnliche Grenze wie den Sonnenuntergang nur beim
   Öffnen nach dem Ende des Nachtmodus und bei Bewegung. „Vor Sonnenuntergang“ heißt: Der Untergang von
   heute steht noch bevor (`next_setting` liegt am heutigen Tag), nicht `above_horizon`; so öffnet er im
   Winter auch vor Sonnenaufgang. Das Morgen-Öffnen fährt direkt auf das Ziel aus Schritt 5 der
   Rechnung („Ziel“) und gilt auch dann als erfolgt, wenn dieses 0 % ist. Gesetzt wird
   „erfolgt“, wenn der Befehl bestätigt ist oder der Rollladen schon am Ziel steht.

   Ergänzt am 02.01.2027:
   - Solange der Nachtmodus an ist, fährt nur er. Beschattung und Morgen-Öffnen warten.
   - Schließt der Nachtmodus, endet eine laufende Handpause. Wer danach von Hand öffnet, beginnt eine neue.
   - Solange das Morgen-Öffnen aussteht, beginnt keine Handpause. Das Morgen-Öffnen fährt auf das Ziel,
     auch wenn kurz vorher oder inzwischen von Hand verstellt wurde.
   - „Verpasst“ gilt, wenn der Pause-Helfer schon vor der Öffnungszeit an oder „Automatik Dachfenster“
     schon vorher aus war (`last_changed`) und die Pause danach noch läuft.
   - Der Zeitpunkt des letzten Befehls wird nie als 00:00:00 gespeichert, sondern eine Sekunde später.
     Sonst kann eine spätere Pause wie der allererste Start aussehen.
5. **Handbedienung**, gemessen als Abweichung der Position vom letzten Befehl der Automatik.
   **Wartezeit:** Nach einem Befehl gibt es weder eine Prüfung noch eine weitere Fahrt (auch nicht durch
   den Nachtmodus), bis der Rollladen die befohlene Position meldet (Befehl bestätigt), höchstens 120 s
   (einstellbar). Grund: HA meldet die Position erst am Ende der Fahrt, nach bis zu 43 s (Abschnitt 2);
   geht die Meldung verloren, kommt sie mit der Abfrage im Minutentakt. Meldet der Rollladen `opening`
   oder `closing`, sendet die Automatik nichts und bewertet danach neu. Fahrten mit der Fernbedienung
   zeigt HA nicht an; dass die Automatik sie übersteuern kann, ist in Kauf genommen.

   **Nicht ausgeführt** (ADR-0004): Steht der Rollladen nach der Wartezeit unbestätigt noch an der
   Ausgangsposition (höchstens 2 % Abweichung), ist das keine Handbedienung. Neuer Versuch frühestens 5
   min nach dem letzten, auf das dann gültige Ziel. Diese Zeit ersetzt den Abstand aus Schritt 6, die
   Mindeständerung gilt weiter. Ist gerade keine Fahrt nötig oder erlaubt, wird nichts gesendet, und der
   Zähler bleibt stehen. Sonst entscheidet die Abweichung (Liste unten).

   **Obergrenze** (entschieden 22.12.2026; die 3 ist fest, keine Eingabe): Nach 3 erfolglosen Versuchen
   hintereinander, der erste Befehl mitgezählt, sendet die Automatik nichts mehr, auch nicht für
   Nachtmodus und Morgen-Öffnen, und schickt eine Meldung. Gezählt wird ein Versuch, wenn die Wartezeit
   unbestätigt abgelaufen ist und der Rollladen noch an der Ausgangsposition steht. Damit der Minutentakt
   keinen Versuch doppelt zählt, wird die Ziffer im Helfer erst beim Senden des nächsten Versuchs erhöht,
   nach dem dritten zusammen mit Stopp und Meldung. Wieder frei ist sie, wenn der Rollladen eine andere
   Position als die Ausgangsposition meldet (mehr als 2 % Abweichung, auch nach einer Handbedienung, die
   dann wie üblich bewertet wird) oder ab der nächsten Öffnungszeit; danach zählt sie wieder ab 0. Die
   Rückkehr aus `unavailable` mit unveränderter Position genügt nicht. Auch das Ende einer Pause gibt
   frei: Der Bezug beginnt neu, der Zähler steht auf 0. Solange der Rollladen nicht verfügbar ist, wird
   weder gesendet noch gezählt. Die Ausgangsposition bleibt über alle Versuche die des ersten. Gibt die
   Öffnungszeit frei, beginnt auch der Bezug neu, damit wieder drei Versuche möglich sind. Der Stopp wird
   vor der Meldung gespeichert: Schlägt sie fehl, kommt keine zweite.

   **Meldung:** Empfänger, Dienstaufruf und Grenzfälle wie in 4.4 (Geräteauswahl), der Empfänger ist hier
   aber optional (entschieden 30.12.2026). Leer = keine Meldung; der Stopp nach 3 Versuchen wirkt trotzdem
   und steht im Trace unter `fahrt_grund` („Stopp nach 3 Versuchen“). Titel
   „🪟 Rollladen reagiert nicht“, Text „Der Rollladen am Dachfenster hat 3 Befehle nicht ausgeführt. Die
   Automatik versucht es ab der nächsten Öffnungszeit wieder oder sobald er sich bewegt.“ Je Stopp genau
   eine Meldung. Der `tag` entsteht aus der Entitäts-ID des Rollladens, damit er die Meldungen aus 4.4
   (Entitäts-ID des Kontakts) nicht ersetzt.

   Abweichung vom letzten Befehl:
   - unter 5 %: Toleranz, nichts
   - 5–20 %: kurze Pause, bis der Raum 30 min leer ist, höchstens 2 h
   - über 20 %: lange Pause, bis der Raum 30 min leer ist, spätestens bis zur nächsten Öffnungszeit

   Während einer solchen Handpause fährt die Automatik nicht, nur der Nachtmodus schließt. Jede Handpause
   endet spätestens zur Öffnungszeit, und das Morgen-Öffnen läuft normal. Erneutes Verstellen startet die
   Zeit neu, die Art richtet sich nach der neuen Abweichung vom letzten Befehl; unter 5 % endet die
   Handpause sofort. Beginnt eine Handpause, wird die Ausgangsposition auf den letzten Befehl gesetzt,
   Zähler 0; sonst sähe ein späteres Zurückstellen wie ein nicht ausgeführter Befehl aus. Erneutes
   Verstellen wird erkannt am Auslöser (alte und neue Position), deshalb nicht, während Home Assistant
   nicht läuft oder der Rollladen nicht verfügbar ist. „Raum 30 min leer“ zählt frühestens ab dem
   Verstellen. Die Handpause zählt ab dem Lauf, der die Verstellung erkennt, wegen der Wartezeit bis zu
   etwa 3 min danach. Als erneutes Verstellen gilt eine Änderung um mehr als 2 % gegenüber der zuletzt
   gemeldeten Position, auch während der Wartezeit. Sind die Höchstdauer oder „Raum 30 min leer“ erreicht,
   während der Rollladen fährt, endet die Handpause frühestens nach der Fahrt. Hat sich die Position um
   mehr als 2 % geändert, gilt das als erneutes Verstellen.
   Fällt ein Präsenzsensor aus oder startet Home Assistant neu, beginnt „Raum 30 min leer“ von vorn.
   „Nächste Öffnungszeit“ richtet sich nach dem aktuellen Wert des Helfers.

   **Bezug nach einer Pause:** Endet eine Handpause oder die Pause aus Schritt 1, gilt die aktuelle
   Position als neuer Bezug. Das gilt auch, solange es noch keinen letzten Befehl gibt. Ist
   der Rollladen am Pausenende nicht verfügbar oder fährt er, gilt die erste Position nach Rückkehr
   und Wartezeit als neuer Bezug; sie entscheidet auch, ob das Morgen-Öffnen als erfolgt gilt (über 5 %).
   Ob das Morgen-Öffnen als erfolgt gilt (über 5 %), entscheidet die Position nur nach der Pause aus
   Schritt 1, nicht wenn zur Öffnungszeit eine Handpause oder der Stopp endet. Dann bleibt der letzte
   Befehl der Bezug, bis die Position sicher ist, und das Morgen-Öffnen fährt.
   War er nicht verfügbar, ohne dass dabei eine Pause endete (Schritt 2), wird weiter mit dem letzten
   Befehl verglichen. Ausnahme: Endet die Handpause, weil der Rollladen wieder unter 5 % am letzten Befehl
   steht, bleibt dieser der Bezug.

   **Abweichung von CA v2:** Dort zählt die Abweichung vom berechneten Sollwert, und bei 5–20 %
   wird normal nachgeführt. Hier nicht, weil eine Korrektur von Hand um 10–20 % sonst gleich
   wieder zurückgefahren würde. Über 20 % ruht CA v2 bis zum Ende der laufenden Beschattung; hier
   enden die Pausen, wenn der Raum leer ist, oder nach der genannten Höchstdauer.
6. **Fahrt-Filter:** Verglichen wird das Ziel mit der gemeldeten Position, beides als Motorposition.
   Steht der Rollladen schon am Ziel, wird nichts gesendet, auch nicht bei 0 %, 100 % und im Nachtmodus
   (HA würde den Befehl sonst erneut schicken). Dasselbe gilt, wenn der letzte Befehl bestätigt ist,
   dem neuen Ziel entspricht und die gemeldete Position um weniger als 5 % davon abweicht, z. B. wenn der
   Rollladen nach 100 % nur 99 % meldet.

   | Fahrt | mind. Änderung | Abstand |
   |---|---|---|
   | Beschattung | 20 % | 20 min |
   | Schließen für den belegten Tisch | 10 % | 5 min |
   | Beschattung auf 0 % oder 100 % | keine | 20 min, Schließen für den Tisch 5 min |
   | Nachtmodus, Morgen-Öffnen | keine | keiner, nur die Wartezeit |

   „Schließen für den belegten Tisch“ gilt, wenn das Tisch-Ziel allein, als Motorposition, mindestens
   10 % unter der gemeldeten Position liegt. Gefahren wird dann auf das Gesamtziel, auch wenn die
   Hitze-Regel oder das Boden-Ziel noch tiefer liegt. Liegt das Tisch-Ziel selbst bei 0 %, gilt keine
   Mindeständerung, nur der Abstand von 5 min (entschieden 22.12.2026).

7. `cover.set_cover_position`. Position, Zeitpunkt und Ausgangsposition werden **vor** dem Senden in die
   Helfer geschrieben (ADR-0004).

**Umsetzung:** `min_version: 2025.7.0`; `mode: queued`, `max: 10`, `max_exceeded: silent`; alle Werte erst in `actions:` lesen, weil HA oberste `variables:` und
`conditions:` vor dem Warten in der Schlange auswertet; kein `delay` und kein `wait` im Lauf.

Auslöser: ein Minutentakt, der HA-Start, das Neuladen der Automationen und Änderungen von Rollladen,
Fensterkontakt, Präsenz, Pause-Helfer, Nachtmodus-Helfer und den zwei Schaltern. Helligkeit,
Einfallswinkel, Sonnenstand und Temperaturen lösen nicht aus; für sie genügt der Minutentakt (die
PV-Leistung kann sich alle paar Sekunden ändern, jeder Lauf kostet Trace, Logbucheintrag und
Schreibungen in die Datenbank).

Der Blueprint bringt `trace: stored_traces: 60` mit, sonst verdrängt der Minutentakt die 5 Traces von
HA in 5 min. Keine Eingabe; `trace:` in der Automation hat Vorrang.

Gebaut wird in vier PRs: 7a Rechnung und Ziel (ohne Fahrt), 7b Fahren am Tag, 7c Handbedienung und
Fehlversuche, 7d Nachtmodus und Morgen-Öffnen; dazwischen, vor 7c, ein eigener PR für Stützpunkte und
Rollladen-Abstand. Neue Pflichteingaben dazwischen sind kein `feat!`, weil
der Blueprint noch nie veröffentlicht war; ein Release gibt es erst nach 7d.

Voraussetzung für 7b: Keine andere Automation steuert den Rollladen (vom Nutzer bestätigt am 22.12.2026).

Bei Frost bleibt „Automatik Dachfenster“ aus, weil der Blueprint Frost nicht erkennt. Anleitung und README
sagen das deutlich.

Die Mindestposition hat im Blueprint einen eigenen Abschnitt nach der Hitze-Regel, weil sie auch für das
Boden-Ziel gilt (entschieden 02.01.2027).

**Eingaben** (alle Zahlen sind Startwerte, im Blueprint einstellbar)

| Bereich | Startwerte |
|---|---|
| Sonne | ab 40 000 lx · ein 10 min · aus 30 min |
| Modus | ΔT 5 / 3 K · T_außen 28 / 27 °C · T_innen 23 / 22 °C · mind. 30 min |
| Hitze | θ_auf 60° · θ_zu 20° · p_min 20 % · Raum leer: bis 0 % |
| Fleck | x_max 0 (aus) · Schreibtisch x_S, y_S, t_S, b_S, z_S je 0 (aus) |
| Fenster (Messwerte) | z_K, s_F, y_F, l_F, b_F ohne Startwert (Pflicht) · Laibungstiefe d 0 · Aufsetzpunkt 0 % · Glas-Endpunkt 100 % · Stützpunkte leer · Rollladen-Abstand a 0 cm |
| Fahrten | Änderung 20 % · Abstand 20 min · Schließen für Tisch 10 % und 5 min |
| Hand | Wartezeit nach Befehl höchstens 120 s · neuer Versuch nach 5 min (höchstens 3 Versuche, fest) · Toleranz 5 % · kurze Pause ab 5 %, bis Raum 30 min leer, höchstens 2 h · lange Pause über 20 %, bis Raum 30 min leer, spätestens zur Öffnungszeit |

Pflicht ohne Startwert sind außerdem Rollladen, Fensterkontakt, die Sensoren aus 4.1 und 4.2, beide
Temperaturen, Pause-Helfer, Nachtmodus-Helfer, Öffnungszeit, die zwei Dashboard-Schalter und die zehn
Helfer für den Zustand. Optional sind die beiden Präsenzsensoren und der Empfänger der Meldung.

Die Schlüssel sind festgelegt (wie in 4.4); eine spätere Umbenennung bricht Einrichtungen (`feat!:`):

| PR | Schlüssel |
|---|---|
| 7a, Eingänge | `sonneneinfall`, `helligkeit`, `temperatur_innen`, `temperatur_aussen`, `raum_belegt`, `schreibtisch_belegt`, `fleck_regel` |
| 7a, Helfer | `modus_warm_helfer`, `sonne_helfer`, `schwelle_helfer` |
| 7a, Regeln | `helligkeit_schwelle`, `sonne_ein_minuten`, `sonne_aus_minuten`, `delta_t_warm`, `delta_t_kalt`, `aussen_warm`, `aussen_kalt`, `innen_warm`, `innen_kalt`, `modus_minuten`, `winkel_auf`, `winkel_zu`, `mindestposition` |
| 7a, Maße | `z_k`, `s_f`, `l_f`, `y_f`, `b_f`, `laibungstiefe`, `x_s`, `y_s`, `t_s`, `b_s`, `z_s`, `x_max`, `aufsetzpunkt`, `glas_endpunkt` |
| 7b | `rollladen`, `fensterkontakt`, `pause`, `automatik`, `oeffnungszeit`, `befehl_position_helfer`, `befehl_zeit_helfer`, `ausgangsposition_helfer`, `fahrt_aenderung`, `fahrt_abstand`, `tisch_aenderung`, `tisch_abstand`, `wartezeit`, `toleranz` |
| Kalibrierung, vor 7c | `stuetzpunkte`, `rollladen_abstand` |
| 7c | `empfaenger`, `handpause_helfer`, `versuch_abstand`, `handpause_lang_ab`, `handpause_kurz_stunden`, `raum_leer_minuten` |
| 7d | `nachtmodus`, `morgen_erfolgt_helfer`, `morgen_verpasst_helfer`, `nacht_erledigt_helfer` |

**Spätere Optionen:** Tageshöchsttemperatur aus der Vorhersage statt der aktuellen
Außentemperatur; Eingabe für die Raumbreite; eigene Schwelle für das Tisch-Ziel; Korrektur
bei Handbedienung als Versatz mitführen (braucht einen Speicher-Helfer); Warnung, wenn der Rollladen länger nicht verfügbar ist (Gateway
offline).

**Prüfwerte** (Beispielmaße: β 40°, z_K 1,0 m, s_F 0,3 m, l_F 1,18 m, y_F 1,0 m, b_F 0,94 m; Tisch
x_S 2,0 m, t_S 0,8 m, y_S 0,6 m, b_S 1,6 m, z_S 0,75 m; d = 0, wenn nichts anderes dasteht; Ergebnis auf 0,1 genau)

| Regel | Sonne h / Δ | erwartet |
|---|---|---|
| Tisch | 39° / 0° | 66,5 |
| Tisch | 39° / 30° | 75,6 |
| Tisch | 20° / 0° | 18,5 |
| Tisch | 60° / 0° | 100 |
| Tisch, trifft seitlich noch | 20° / 40° | 33,5 |
| Tisch, seitlich vorbei | 20° / −40° | 100 |
| Tisch, schon die Glas-Unterkante trifft | 12° / 0° | 0 |
| Tisch, Fleck ganz hinter dem Tisch | 9° / 0° | 100 |
| Boden, x_max 3,0 m | 39° / 0° | 70,5 |
| Boden, x_max 3,6 m | 39° / 0° | 100 |
| Boden, x_max 3,0 m, p_min 20 % greift | 20° / 0° | 20 |
| Hitze, p_unten 20 / 0 | 18° / 0° | 36,7 / 20,8 |
| Hitze, p_unten 20 / 0 | 40° / 60° | 56,6 / 45,7 |
| Hitze, p_unten 20 / 0 | 55° / 150° | 100 / 100 |
| Hitze, p_unten 20 / 0 | 60° / 0° | 20 / 0 |
| Kalibrierung, Aufsetzpunkt 8 %, Glas-Endpunkt 92 % | 66,5 % Glas | 63,9 % Motor |
| Kalibrierung, ebenso | 20 % Glas | 24,8 % Motor |
| Kalibrierung, Endlagen | 0 % / 100 % Glas | 0 / 100 % Motor |
| Tisch, d 0,3 m | 39° / 0° | 61,5 |
| Tisch, d 0,3 m | 39° / 30° | 72,5 |
| Boden, x_max 3,0 m, d 0,3 m | 39° / 0° | 65,5 |
| Tisch, d 0,3 m, seitlich vorbei | 20° / 40° | 100 |
| Boden und Tisch zugleich, x_max 3,0 m | 39° / 0° | 66,5 |
| Boden (31,8) und Tisch (45,2) zugleich, x_max 3,0 m | 30° / 0° | 31,8 |
| warm: Tisch 18,5 und Hitze (p_unten 20) 33,4 | 20° / 0° | 18,5 |
| warm: Tisch 75,6 und Hitze (p_unten 20) 24,5 | 39° / 30° | 24,5 |
| Fleck und Hitze, h ≤ 0 | −5° / 0° | 100 / 100 |
| Fleck und Hitze, h genau 0 (keine Division durch 0) | 0° / 0° | 100 / 100 |
| Fleck und Hitze, cos θ ≤ 0 | 10° / 180° | 100 / 100 |
| Tisch, cos Δ < 0, x_S 0,4 m | 60° / 120° | 43,5 |
| Boden, cos Δ < 0, x_max 0,4 m | 60° / 120° | 75,1 |
| Tisch, Glasstreifen mit z ≤ z_Ziel, z_K 0,4 m, x_S 0,2 m | 39° / 0° | 20,7 |
| Tisch abgeschaltet, t_S = 0 oder b_S = 0 | 39° / 0° | 100 |
| Boden abgeschaltet, x_max = 0 | 39° / 0° | 100 |
| Boden (x_max 3,0 m) und Tisch, Präsenz unbekannt | 39° / 0° | 100 |
| Hitze, Präsenz unbekannt (p_unten = p_min = 20) | 18° / 0° | 36,7 |
| Tisch, a 10 cm | 39° / 0° | 64,8 |
| Tisch, a 10 cm | 20° / 0° | 13,6 |
| Tisch, a 10 cm | 39° / 30° | 74,6 |
| Tisch, a 10 cm, x_S 1,8 m (ohne a 87,8) | 55° / 0° | 88,6 |
| Boden, x_max 3,0 m, a 10 cm | 39° / 0° | 68,8 |

Bei der Kalibrierung ist der Eingang 66,5 % gerundet. Rechnet man mit dem ungerundeten Tischwert
weiter, ergibt sich 63,8 %.

| Stützpunkte (l_F 118 cm) | Glas | erwartet |
|---|---|---|
| 10 % = 0 cm, 50 % = 40 cm, 100 % = 120 cm | 20 % | 33,6 % Motor |
| ebenso | 66,5 % | 74,0 % Motor |
| zusätzlich 0 % = 0 cm | 20 % | 33,6 % Motor |

| Modus bisher | T_außen / T_innen | erwartet |
|---|---|---|
| kalt | 25,0 / 20,0 °C (ΔT 5,0) | kalt |
| kalt | 25,1 / 20,0 °C | warm |
| kalt | 28,1 / 23,1 °C (ΔT 5,0) | warm |
| warm | 25,0 / 22,0 °C (ΔT 3,0) | warm |
| warm | 25,0 / 22,1 °C | kalt |
| warm | 27,5 / 24,6 °C (ΔT 2,9) | warm |
| kalt | 28,0 / 23,1 °C | kalt |
| kalt | 26,0 / 24,0 °C | kalt |
| warm | 27,0 / 24,1 °C | warm |
| warm | 26,5 / 24,0 °C | kalt |
| warm, seit 29 min | 20,0 / 22,0 °C | warm |
| warm, seit 30 min | 20,0 / 22,0 °C | kalt |
| kalt, seit 29 min | 30,0 / 20,0 °C | kalt |

| Fahrt-Filter: Position → Ziel, letzte Fahrt vor | erwartet |
|---|---|
| 60 → 41 %, 30 min | keine Fahrt |
| 60 → 40 %, 30 min | Fahrt |
| 60 → 40 %, 19 min | keine Fahrt |
| 60 → 50 %, 5 min, Schließen für den Tisch | Fahrt |
| 94 → 100 %, 30 min | Fahrt |
| 94 → 100 %, 10 min | keine Fahrt |
| 100 → 100 %, 30 min | nichts senden |
| 60 → 40 %, 20 min | Fahrt |
| 60 → 51 %, 5 min, Schließen für den Tisch | keine Fahrt |
| 60 → 50 %, 4 min, Schließen für den Tisch | keine Fahrt |
| 6 → 0 %, 5 min, Tisch-Ziel 0 % | Fahrt |
| 6 → 0 %, 4 min, Tisch-Ziel 0 % | keine Fahrt |
| 40 → 60 %, 5 min, Öffnen bei belegtem Tisch | keine Fahrt |
| 99 → 100 %, 30 min, letzter Befehl 100 % bestätigt | nichts senden |
| 100 → 0 %, Nachtmodus geht an, letzter Befehl 0 % bestätigt, danach von Hand geöffnet | Fahrt |
| 100 → 0 %, Nachtmodus weiter an und schon erledigt, danach von Hand geöffnet | nichts senden |
| 3 → 0 %, 3 min, Nachtmodus, letzter Befehl 3 % bestätigt | Fahrt |

| Letzter Befehl / Ausgangsposition / Position, Wartezeit vorbei | erwartet |
|---|---|
| 40 / 40 / 44 % (bestätigt) | nichts |
| 40 / 40 / 45 % (bestätigt) | kurze Handpause |
| 40 / 40 / 60 % (bestätigt) | kurze Handpause |
| 40 / 40 / 61 % (bestätigt) | lange Handpause |
| 40 / 40 / 100 % (bestätigt, von Hand zurück) | lange Handpause |
| 40 / 100 / 100 % (nie bestätigt) | nicht ausgeführt, neuer Versuch nach 5 min |
| 40 / 100 / 99 % (nie bestätigt) | nicht ausgeführt, neuer Versuch nach 5 min |
| 40 / 100 / 70 % (nie bestätigt) | lange Handpause, Ausgangsposition 40,0 |
| danach von Hand auf 100 % | weiter lange Handpause, keine Fahrt |
| −1 / – / 70 % | 70 % wird der Bezug, keine Handpause |

| Fehlversuche (Befehl 40 %, Ausgangsposition 100 %) | erwartet |
|---|---|
| 2, Helfer 100,1, Position 100 %, 5 min nach dem letzten Versuch | dritter Versuch, Helfer 100,2, keine Meldung |
| 2, Position 100 %, 4 min nach dem letzten Versuch | nichts |
| dritter Versuch, Position 100 %, Wartezeit abgelaufen | Stopp, Helfer 100,3, genau eine Meldung |
| 3, Position 100 %, nächste Minute | nichts, keine zweite Meldung |
| 3, Nachtmodus geht an | keine Fahrt |
| 3, Position 40 % gemeldet | frei, Helfer 40,0, Befehl bestätigt |
| 3, Position 70 % gemeldet | frei, Helfer 40,0, lange Handpause |
| 3, Pause an und wieder aus, Position 100 % | frei, Helfer 100,0, 100 % ist der neue Bezug |
| 3, `unavailable`, dann wieder 100 % | weiter Stopp |
| 3, Position 100 %, nächste Öffnungszeit erreicht | frei, Zähler 0, nächster Versuch |

### 4.4 Automations-Blueprint „Dachfenster offen – Warnung“

Grundlage ist die bestehende Automation in Anhang A. Daraus einen Blueprint machen, beide Teile
(Warnen und Meldung entfernen) in einem.

Vorbild für Empfänger, Meldung bei langer Öffnung und Verzicht auf Wiederholung ist Cover
Automation v2: [`automations/cover_automation_v2.yaml`](https://github.com/TheRealSimon42/ha-blueprints/blob/main/automations/cover_automation_v2.yaml),
Eingaben im Abschnitt `notification_section`, Zweige `window_open_long`, `window_tilted_long` und
`window_closed` (Stand 09.12.2026). Übernommen wird nur das Prinzip, kein Code. CA v2 liest
„gekippt“ aus dem Zustand des Fenstersensors; hier kommt die Stufe aus dem Winkelsensor.

**Eingaben**

Die Schlüssel (in Klammern) sind festgelegt: deutsch, `snake_case`, ohne Umlaute, wie `azimut`
und `neigung` in 4.1. Eine spätere Umbenennung bricht Einrichtungen (`feat!:`). **Pflicht** heißt
ohne `default`; das sind Fensterkontakt, Personen, Empfänger, Wetter-Entität und Regen-Helfer
(Grundlage für den Struktur-Test „Pflicht = ohne `default`“ und die Minimalinstanz der
CI-Fixture).

Die Eingaben stehen in fünf Abschnitten (entschieden 17.12.2026): „Fenster und Empfänger“
(`fenster`: Fensterkontakt, Personen, Empfänger), „Abend und lange Öffnung“ (`zeiten`), „Regen“
(`regen`), „DWD-Warnungen (optional)“ (`dwd`, zugeklappt) und „Winkelsensor (optional)“
(`winkel`, zugeklappt). Die Namen der Abschnitte stehen nicht in den Einrichtungen; sie zu ändern
bricht nichts.

- Fensterkontakt (`fensterkontakt`; `binary_sensor`, `on` = offen), Pflicht
- Personen (`personen`; `person`, mehrere möglich), Pflicht. Gemeldet wird nur, wenn die letzte
  der gewählten Personen geht (siehe Verhalten, Weggehen); nicht über `zone.home`.
- Empfänger (`empfaenger`): Geräte mit der Companion-App (Geräteauswahl, gefiltert auf die
  Integration `mobile_app`, mehrere möglich), wie CA v2. Pflicht: Ohne Empfänger tut der
  Blueprint nichts. Ersetzt den festen Benachrichtigungsdienst aus Anhang A.
- Wetter-Entität (`wetter`) mit stündlicher Vorhersage (Met.no), Pflicht
- Vorhersagezeitraum (`regen_stunden`; 1–6 h, Schrittweite 1, Startwert 2)
- Regenschwelle (`regen_schwelle`; mm, 0,1–50, Schrittweite 0,1, Startwert 0,1). Minimum 0,1,
  weil bei 0 jede Öffnung eine Regenmeldung bekäme (Abschnitt 8).
- Prüfintervall Regen (`regen_pruefintervall`; Auswahl `/5`, `/10`, `/15`, `/30` mit Beschriftung
  „alle 5 min“ usw., Startwert `/15`). Eine Auswahl statt einer Zahl, weil `time_pattern` keine
  Vorlagen annimmt, wohl aber `!input`
  ([Time-Pattern-Trigger](https://www.home-assistant.io/triggers/time_pattern/): „Use `/n` to
  match values divisible by `n`“; Quelltext `time_pattern.py`, `TimePattern` liest nur `/n` oder
  eine Zahl).
- Helfer „Letzte Regenmeldung“ (`regen_helfer`; `input_datetime` mit Datum und Uhrzeit), Pflicht,
  je Fenster ein eigener. Er merkt sich, wann die Regenprüfung zuletzt gemeldet hat, und übersteht
  so einen Neustart (Abschnitt 3: Helfer für interne Zustände).
- Uhrzeit Abendkontrolle (`abendkontrolle`; Startwert 22:30)
- DWD-Warnstufe (`dwd_warnstufe`; Sensor `…_current_warning_level`, optional). Entitäts-Selektor
  mit `multiple: true` und Startwert `[]`: Eine leere Liste besteht die Prüfung der
  Entitäts-IDs, `""` nicht (Quelltext `config_validation.py`, `entity_ids_or_uuids`).
- DWD-Warnarten (`dwd_warnarten`; Auswahl-Selektor mit `multiple: true`, Startwert
  `[gewitter, sturm, regen, schnee]`). Nur die gewählten Warnarten lösen eine Meldung aus.
  Optionen und Codes siehe Verhalten, DWD.
- Meldung bei langer Öffnung, Minuten einstellbar (0–480, Schrittweite 5, 0 = aus), Startwerte
  wie CA v2:
  - `minuten_offen`: 45; gilt für „ganz offen“, für „offen“ ohne Winkelsensor und für „Stufe
    unbestimmt“
  - `minuten_kleine_oeffnung`: 60; gilt für „kleine Öffnung“ (nur mit Winkelsensor)
- Abschnitt „Winkelsensor (optional)“ (`winkel`), zugeklappt, ohne `visible`. Abschnitte gibt es
  seit HA 2024.6; jede Eingabe in einem zugeklappten Abschnitt braucht einen Startwert
  ([Blueprint-Schema](https://www.home-assistant.io/docs/blueprint/schema/)). Startwerte aus den
  Messwerten in Abschnitt 2 (geschlossen 0,0°, kleiner Spalt 4,4°, weit offen 23,5°, ganz
  aufgeklappt ca. 50°, Putzstellung 79°):
  - Winkelsensor (`winkelsensor`; `sensor`, Grad), Startwert `""`; `""` und `None` heißen
    „ohne Winkelsensor“
  - Winkel für „geschlossen“: bis 1° (`geschlossen_bis`)
  - Bereich „kleine Öffnung“: von 2°, bis 12° (`kleine_oeffnung_von`, `kleine_oeffnung_bis`)
  - Bereich „ganz offen“: von 15°, bis 90° (`ganz_offen_von`, `ganz_offen_bis`; schließt ganz
    aufgeklappt und Putzstellung ein)

  Das sind fünf Zahlen-Eingaben, je 0–180°, Schrittweite 0,1. Ihre Anzahl ist festgelegt; eine
  spätere Änderung bricht Einrichtungen (`feat!:`).
- Ausfall des Winkelsensors überbrücken (`winkel_ueberbrueckung`), im Abschnitt „Winkelsensor
  (optional)“: 0–10 min, Schrittweite 1, Startwert 2; 0 = aus (entschieden 21.12.2026 nach dem
  Live-Test: kurze Ausfälle des Bluetooth-Sensors bei ruhendem Fenster).
- Mindestversion: `min_version: 2024.10.0`. Das Neueste, was der Blueprint braucht, ist die
  Schreibweise `triggers:`/`conditions:`/`actions:` („Renamed in Home Assistant 2024.10“,
  [Automation-YAML](https://www.home-assistant.io/docs/automation/yaml/)); Abschnitte gibt es
  seit 2024.6, `weather.get_forecasts` seit 2023.12, alles andere (`device_attr`, `slugify`,
  `has_value`, `is_number`, Selektor-Filter) ist älter (für diese ohne Versionsbeleg, aber
  sicher vor 2024.10).

**Verhalten**

- **Der Kontakt entscheidet, ob das Fenster offen ist.** Er ist die Bedingung jeder Meldung
  (`on`), und sein Wechsel auf `off` löscht die Meldung. Der Winkel bestimmt nur die Stufe, also
  Meldetext und Minuten der langen Öffnung. Widersprechen sich Kontakt und Winkel, gilt der
  Kontakt; eine Wartezeit für den Widerspruch braucht es nicht.
- **Stufe** (nur mit Winkelsensor): aus dem Betrag des Winkels; die Grenzen gehören zum Bereich.
  - im Bereich „kleine Öffnung“ → „kleine Öffnung“
  - im Bereich „ganz offen“ → „ganz offen“
  - sonst „Stufe unbestimmt“: in einer Lücke, außerhalb aller Bereiche, im Bereich
    „geschlossen“ bei offenem Kontakt oder wenn der Winkel keine Zahl ist (`unavailable`,
    `unknown`, leer, Text; etwa nach einem Neustart ohne Retain). Dann gilt alles wie ohne
    Winkelsensor: Meldung „offen“, `minuten_offen` (Startwert 45). Für die lange Öffnung wird
    ein kurzer Ausfall überbrückt (siehe dort).

  „Ganz offen“ wird zuerst geprüft: Überlappen sich die Bereiche trotz Hinweis, gilt „ganz offen“
  (die vorsichtigere Stufe mit der früheren Meldung). Sonst werden die Eingaben nicht
  gegeneinander geprüft (ein Blueprint kann das nicht). Überlappende Bereiche oder „von“ größer
  als „bis“ stehen nur als Hinweis in der Anleitung.
- Die Stufe wird beim Senden gelesen, ohne Wartezeit: Kein Auslöser meldet im Moment des Öffnens,
  die früheste Meldung kommt nach der langen Öffnung. Ändert sich die Stufe, während eine Meldung
  steht, wird deshalb nicht neu gesendet; Ausnahme ist die zweite Meldung zur langen Öffnung
  (siehe dort).
- **Eine Öffnung** reicht vom Wechsel des Kontakts auf `on` bis zum Wechsel auf `off`. Ein
  Stufenwechsel beginnt keine neue Öffnung. `unavailable` und `unknown` zählen als nicht offen;
  kehrt der Kontakt danach auf `on` zurück, beginnt eine neue Öffnung (dann ist eine zweite
  Meldung zur langen Öffnung möglich).
- Auslöser: Weggehen, Abendkontrolle, DWD-Warnung, Regenprüfung und lange Öffnung; dazu das
  Schließen, das nur die Meldung löscht
- **Weggehen**: Gemeldet wird nur, wenn die letzte der gewählten Personen geht. Auslöser: Eine
  gewählte Person verlässt das Zuhause (State-Trigger `from: home`, wie Anhang A, dazu
  `not_to: [unknown, unavailable]`: Fällt nur die Ortung aus, kommt kein „ist losgegangen“).
  Bedingung: Keine der gewählten Personen ist mehr `home`, und `trigger.to_state` ist nicht
  `None` (eine entfernte Person meldet nicht). Nicht über `zone.home`. Mit einer einzigen Person
  verhält sich das wie Anhang A. Gehen zwei Personen fast gleichzeitig, sehen beide Läufe „keiner
  mehr home“; zwei Meldungen, die zweite ersetzt die erste (harmlos).
- **Lange Öffnung**: Die Zeit läuft ab dem Öffnen (`last_changed` des Kontakts), nicht ab einem
  Stufenwechsel. Eine einzige Regel: Gemeldet wird, wenn die Zeit der aktuellen Stufe größer als
  0 ist und die Öffnung mindestens so lange dauert. Zeit der Stufe ist `minuten_kleine_oeffnung`
  bei „kleine Öffnung“, sonst `minuten_offen` (also auch bei „offen“ ohne Winkelsensor und bei
  „Stufe unbestimmt“).
  - Mit den Startwerten: nach 45 min bei „ganz offen“, unbestimmt oder ohne Winkelsensor, nach
    60 min bei „kleine Öffnung“. Ab der größeren der beiden Zeiten meldet jede Stufe; das folgt
    aus der Regel, ein eigener Zweig dafür entfällt.
  - Eine Zeit von 0 schaltet die Meldung für diese Stufe ab, auch nach der größeren Zeit. Steht
    `minuten_offen` auf 0, meldet ohne Winkelsensor nie eine lange Öffnung, egal was
    `minuten_kleine_oeffnung` sagt.
  - Ist die Zeit für „kleine Öffnung“ kleiner als die für „ganz offen“, meldet „kleine Öffnung“
    eben früher.
  - **Kurzer Ausfall des Winkelsensors** (entschieden 21.12.2026): Ist ein Winkelsensor gewählt
    und als Entität vorhanden, sein Zustand keine Zahl und sein `last_changed` weniger als
    `winkel_ueberbrueckung` Minuten her, wartet der Trigger ab. Er ist dann falsch, außer das
    Fenster war bei Beginn des Ausfalls schon so lange offen, dass jede Stufe gemeldet hätte
    (beide Zeiten größer als 0 und abgelaufen). Dann bleibt er wahr und meldet nach der Rückkehr
    nicht noch einmal. Kommt der Winkel zurück, gilt die Regel mit dem echten Winkel; ist die
    Zeit der Stufe schon abgelaufen, meldet der Trigger sofort, mit der richtigen Klammer.
    Dauert der Ausfall länger, gilt wie bisher „Stufe unbestimmt“, erkannt zu Beginn der
    nächsten Minute. Fehlt die Entität, gilt sofort „Stufe unbestimmt“. 0 schaltet die
    Überbrückung ab.
    - Die Variable `stufe` überbrückt nicht. Während eines kurzen Ausfalls ist sie „unbestimmt“;
      das betrifft nur die Klammer in den Texten der anderen Auslöser.
    - In Kauf genommen: Beginnt der Ausfall nach einer Meldung bei „ganz offen“ oder „Stufe
      unbestimmt“ zwischen den beiden Zeiten (mit den Startwerten zwischen Minute 45 und 60),
      oder steht eine der Zeiten auf 0, kommt nach der Rückkehr eine zweite Meldung zur langen
      Öffnung. Ohne gespeicherten Zustand ist nicht zu erkennen, ob schon gemeldet wurde.
      Ebenso: Wechselt der Sensor dauerhaft alle paar Sekunden zwischen `unavailable` und
      `unknown` und steht eine der Zeiten auf 0, ist der Trigger immer im Abwarten, und es kommt
      keine Meldung zur langen Öffnung. Sind beide Zeiten größer als 0, kommt sie spätestens bei
      der größeren.
    - Jeder Wechsel zwischen Nicht-Zahlen (z. B. `unavailable` → `unknown`) setzt `last_changed`
      neu und verlängert die Überbrückung.

  Ohne Winkelsensor heißt das: Meldung, wenn der Kontakt seit 45 min offen ist. Wechselt die
  Stufe, wechselt die Vorlage unter Umständen von falsch auf wahr: Wer zwischen Minute 45 und 60
  von „ganz offen“ auf „kleine Öffnung“ stellt, bekommt bei Minute 60 eine zweite Meldung, und
  jeder weitere Wechsel zurück auf „ganz offen“ vor Minute 60 gibt eine weitere; das ist in Kauf
  genommen.

  Umsetzung als Template-Trigger mit `now()` und `last_changed` statt `for:`. Er feuert beim Wechsel
  der Vorlage von falsch auf wahr und wird zu Beginn jeder Minute neu ausgewertet
  ([Template-Trigger](https://www.home-assistant.io/triggers/template/)).
  Beim Neuladen der Automationen bleibt `last_changed` erhalten: Die Meldung kommt pünktlich und
  nicht doppelt; ein `for:` beginnt dagegen neu und meldet bei einem schon offenen Fenster nie. Nach
  einem Neustart beginnt `last_changed` neu (Quelltext `core.py`, live bestätigt, Abschnitt 2),
  die Zeit „lange offen“ zählt dann neu, und die Meldung kommt später. Einen Start-Auslöser
  braucht es nicht: Der Kontakt hat nach dem Start von selbst seinen Wert zurück.
  Die Einträge des Blueprints kommen über `trigger_variables` in den Trigger; dort steht nur
  `!input` (dort gibt es nur „limited templates“, kein `states` und kein `now`,
  [Automation-YAML](https://www.home-assistant.io/docs/automation/yaml/)). Die Vorlage enthält
  `is_state(kontakt, 'on')`, sonst ist sie bei geschlossenem Fenster schon wahr und feuert nach
  dem Öffnen nicht.
- **Meldetexte.** Die Stufe steht in Klammern dahinter, „(kleine Öffnung)“ oder „(ganz offen)“;
  ist sie unbestimmt oder kein Winkelsensor gewählt, fällt die Klammer weg.
  - Titel „🪟 Dachfenster ist offen“, außer bei Regen.
  - Lange Öffnung: „Seit 45 Minuten offen (ganz offen).“ Minuten seit `last_changed`,
    abgerundet, immer in Minuten (auch „Seit 75 Minuten“). Abgerundet, damit die Meldung nie
    eine längere Zeit nennt als die tatsächliche; der Trigger feuert zu Beginn der Minute, also
    steht dort praktisch immer genau die eingestellte Zeit.
  - Weggehen: „{Name} ist losgegangen, das Dachfenster ist noch offen (…).“ Name aus
    `trigger.to_state.name` (der Anzeigename der Person, die zuletzt ging). Kein „Du“, weil
    mehrere Geräte die Meldung bekommen können.
  - Abend: „Es ist spät, und das Dachfenster ist noch offen (…).“
  - DWD: „DWD: {Warnung}, und das Dachfenster ist offen (…).“ {Warnung} ist `warning_<n>_name`
    der höchsten gewählten Warnung (bei Gleichstand die mit dem kleinsten n), so wie der DWD
    ihn liefert (Großbuchstaben, z. B. „STARKES GEWITTER“).
  - Regen: Titel „☔ Dachfenster ist offen“, Text „Regen in den nächsten {n} h angesagt, das
    Dachfenster ist offen (…).“ mit n = `regen_stunden`; „h“ erspart „Stunde/Stunden“.
- **Keine Wiederholung**, wie CA v2: Jeder Auslöser meldet einmal.
  - Weggehen und Abendkontrolle melden je Ereignis: Wer erneut geht, bekommt eine neue Meldung,
    ebenso am nächsten Abend, wenn das Fenster über Nacht offen bleibt.
  - DWD: Jeder Anstieg meldet (z. B. 1 → 3), nicht nur der Wechsel von 0 auf eine Warnung wie in
    Anhang A. Was als Anstieg zählt, steht unter **DWD**.
  - Regenprüfung: läuft im Prüfintervall (Startwert alle 15 min), meldet aber je Öffnung
    höchstens einmal. Anders als Anhang A, wo sie bei jeder Prüfung erneut meldet. Einzelheiten
    unter **Regen**.
- **DWD.** Maßgeblich ist nicht der Zustand des Sensors (das Maximum aller Warnungen, auch Frost
  und Hitze), sondern die höchste Stufe der gewählten Warnarten:
  - Für jede Warnung n = 1 … `warning_count` gehört `warning_<n>_type` (DWD-Ereigniscode EC_II,
    eine Zahl) zu einer Warnart; berücksichtigt werden nur Warnungen, deren Art gewählt ist.
    Stufe ist `warning_<n>_level` (Zahl 0–4); ohne passende Warnung 0. Werte mit `| int(0)`
    lesen. Ohne Warnung hat der Sensor `warning_count: 0` und keine `warning_<n>_*`-Attribute
    (Quelltext `dwd_weather_warnings/sensor.py`; `_type` aus `ec_ii`, `_name` aus `event`,
    `_level` aus der Schwere 1–4, Bibliothek `dwdwfsapi` 1.2.1).
  - Auslöser: State-Trigger auf `dwd_warnstufe` **ohne** `to` und `from`, damit er auch reine
    Attributänderungen sieht („fires on all state changes. It also fires when only an attribute
    changes“, [State-Trigger](https://www.home-assistant.io/triggers/state/)). Nötig, weil eine
    gewählte Warnart dazukommen kann, ohne dass sich der Zustand ändert (z. B. Gewitter Stufe 2
    zu einer schon laufenden Frostwarnung Stufe 2).
  - Gemeldet wird, wenn die Stufe der gewählten Warnarten in `trigger.to_state` größer ist als
    in `trigger.from_state`. Alle übrigen Auslösungen (z. B. `last_update`, eine Warnart, die
    nicht gewählt ist, gleiche oder sinkende Stufe) enden ohne Meldung. Damit gilt der frühere
    Satz „reine Attributänderungen lösen nicht aus“ in dieser Form nicht mehr: Sie lösen den
    Trigger aus, melden aber nur bei einem Anstieg.
  - Ist `from_state` `unknown`, `unavailable` oder fehlt er (`None`), zählt seine Stufe als 0:
    Ein Wechsel daraus auf eine gewählte Warnung ist ein Anstieg (z. B. wenn der Sensor nach
    einem Neustart von `unavailable` auf eine laufende Warnung wechselt; ob dieser Wechsel nach
    dem Start überhaupt einen Trigger erreicht, ist UNBELEGT, Abschnitt 8). Ein Sensor `unavailable` hat ohnehin keine
    `warning_<n>_*`-Attribute.
  - Ist `to_state` `None` (Entität entfernt) oder `unknown`/`unavailable`, ist seine Stufe 0:
    keine Meldung (entschieden 17.12.2026).
  - In Kauf genommen (entschieden 17.12.2026): Fällt der Sensor kurz aus oder wird die
    Integration neu geladen (`from_state` `None`), meldet eine laufende Warnung erneut. Endet eine
    Warnung und beginnt im selben Abruf eine gleich hohe gewählte, ist das kein Anstieg, also
    keine Meldung.
  - Optionen der Auswahl (Wert, Beschriftung, EC_II-Codes; Quelle: DWD, „Warnungen (WW/WU)“, Stand
    01.02.2024, [warning_codes_pdf](https://www.dwd.de/DE/leistungen/opendata/help/warnungen/warning_codes_pdf.pdf),
    verlinkt aus der [Integrations-Doku](https://www.home-assistant.io/integrations/dwd_weather_warnings/)):

    | Wert | Beschriftung | EC_II |
    |---|---|---|
    | `gewitter` | Gewitter | 31, 33, 34, 36, 38, 40, 41, 42, 44, 45, 46, 48, 49, 90, 91, 92, 93, 95, 96 |
    | `sturm` | Sturm (Windböen bis Orkan) | 51–56 |
    | `regen` | Regen (Stark- und Dauerregen) | 61–66 |
    | `schnee` | Schnee (Schneefall, Schneeverwehung) | 70–76 |
    | `glaette` | Glätte und Glatteis | 84–87 |
    | `tauwetter` | Tauwetter | 88, 89 |
    | `frost` | Frost | 22, 82 |
    | `nebel` | Nebel | 59 |
    | `hitze` | Hitze | 247, 248 |
    | `uv` | UV-Index | 246 |

    Startwert die ersten vier. Nicht aufgenommen: Küsten-, Hochsee- und Binnenseewarnungen (11–16,
    57, 58), Leiterseilschwingungen (79), Testwarnungen (98, 99). Vorabinformationen (WP) haben
    dieselben Codes, landen aber im Sensor `advance_warning_level`, nicht in
    `current_warning_level`. Die Zuordnung steht als Tabelle in der Vorlage; ein Code, den der DWD
    neu einführt, wird bis zur Aufnahme nicht gemeldet.
- **Regen.**
  - Vor dem Aufruf `has_value(wetter)` prüfen; sonst gilt „kein Regen“.
  - `weather.get_forecasts` mit `type: hourly` und `response_variable`; die Antwort mit `in`
    lesen. Fehlt der Eintrag der Entität oder ist `forecast` leer, gilt „kein Regen“. Die
    Antwortform `{<entity_id>: {forecast: [...]}}` und ein fehlendes `precipitation` in einzelnen
    Einträgen zeigt die [Weather-Doku](https://www.home-assistant.io/integrations/weather/);
    dass ein nicht verfügbares Ziel den Aufruf nicht scheitern lässt, steht in der
    [Skript-Doku](https://www.home-assistant.io/docs/scripts/), was dann in der Antwort steht,
    ist UNBELEGT.
  - Betrachtet werden die Einträge, deren Stunde noch läuft oder innerhalb der nächsten
    `regen_stunden` Stunden beginnt (nach `datetime`, je Eintrag eine Stunde). Um 14:05 mit 2 h
    sind das 14, 15 und 16 Uhr. Vergangene Einträge und Einträge ohne lesbares `datetime` zählen
    nicht. Regen ja, wenn das **Maximum** (nicht die Summe) von `precipitation` mindestens
    `regen_schwelle` ist; ein fehlendes `precipitation` und `precipitation: null` zählen als 0.
    Anhang A vergleicht mit `> 0.1`.
  - **Fehlt die laufende Stunde** in einer nicht leeren Vorhersage, zählt für sie der Zustand der
    Wetter-Entität: Regen ja bei `rainy`, `pouring`, `lightning-rainy`, `snowy-rainy`, `snowy` und
    `hail`, bei jeder `regen_schwelle`, weil der Zustand keine Menge nennt. `lightning` und
    `exceptional` zählen nicht. Grund: Die Met.no-Integration in HA liefert die Stundenvorhersage
    ab der nächsten vollen Stunde nach dem Abruf (etwa einmal je Stunde), die laufende fehlt dann
    bis zum Stundenwechsel. Ist die laufende Stunde enthalten, zählt nur die Menge in mm.
  - Gemeldet wird nur, wenn der Regen-Helfer älter ist als die Öffnung:
    `state_attr(regen_helfer, 'timestamp') < as_timestamp(<kontakt>.last_changed)`. Nicht
    `as_datetime(states(regen_helfer))`: Das ist ohne Zeitzone und lässt sich nicht mit
    `last_changed` vergleichen.
  - Nach dem Senden setzt der Lauf den Helfer mit `input_datetime.set_datetime` und
    `timestamp: "{{ now().timestamp() }}"` auf jetzt, mit voller Genauigkeit: Der Helfer behält
    die Mikrosekunden (Quelltext `input_datetime`). Nach einem Neustart stellt er nur ganze
    Sekunden wieder her, dann beginnt aber auch `last_changed` neu, und eine zweite Regenmeldung
    ist ohnehin möglich (in Kauf genommen).
  - Hat der Helfer keinen Zahlwert für `timestamp` (`unknown`, `unavailable`, gelöscht), wird
    trotzdem gemeldet. Das Setzen läuft dann ins Leere, es kommt bei Regen in jedem Prüfintervall
    eine Meldung, und der Fehler fällt auf.
  - Ein neuer Helfer ohne gespeicherten Zustand steht auf heute 00:00 (Quelltext
    `input_datetime`). Ein Fenster, das seit gestern offen ist, bekommt dann am ersten Tag keine
    Regenmeldung; in Kauf genommen (Anleitung).
  - Ein Helfer nur mit Uhrzeit hat als `timestamp` die Sekunden seit Mitternacht, gilt also
    immer als älter, und es kommt in jedem Prüfintervall eine Regenmeldung. Der Blueprint prüft
    `has_date` nicht: Der Fehler fällt so sofort auf, eine Prüfung machte daraus eine stille,
    fehlende Regenwarnung (Anleitung).
- Alle Meldungen des Fensters tragen denselben `tag`; eine neuere ersetzt die ältere auf dem Gerät
  und nennt nur ihren eigenen Grund. Der `tag` wird zur Laufzeit aus der Entitäts-ID des Kontakts
  gebildet (Punkt durch `_` ersetzt), so stören sich zwei Fenster nicht. Priorität hoch, `ttl: 0`,
  iOS `time-sensitive` (wie Anhang A).
- Kontakt geht auf `off` → `clear_notification` mit diesem `tag` an alle gewählten Geräte.
  State-Trigger `to: "off"` ohne `from` und ohne `for:`: Er feuert auch bei `unknown` oder
  `unavailable` → `off` ([Trigger-Doku](https://www.home-assistant.io/docs/automation/trigger/),
  Abschnitt zu `unavailable`/`unknown`: „The State changed trigger does react to that change“).
  Wurde das Fenster geschlossen, während HA nicht lief, holt das das Löschen nach: Der Kontakt
  wechselt nach dem Start von `unknown` auf seinen Wert (live bestätigt, Abschnitt 2). Dass das
  Löschen dabei tatsächlich ausgelöst wird, ist noch nicht live getestet (Abschnitt 8). Flattert der
  Kontakt, löscht das höchstens die Meldung.
- Ist ein Winkelsensor gewählt und die Stufe bestimmt, nennt die Meldung sie: „kleine Öffnung“ oder
  „ganz offen“.
- **Dienstaufruf:** je gewähltem Gerät ein eigener Aufruf
  `notify.<slugify('mobile_app_' ~ Gerätename)>`, gebildet wie in HA. Gerätename ist der Name des
  Geräts (`device_attr(…, 'name')`), nicht der in HA vergebene Anzeigename (`name_by_user`). Die
  Notify-Entitäten von `mobile_app` kennen nur Titel und Text, kein `data` (Quelltext
  `mobile_app/notify.py`); `tag`, `clear_notification` und die iOS-Daten gehen nur über den Dienst.
  Ein gewähltes Gerät, das es im Geräteregister nicht mehr gibt (`device_attr` ist `None`), wird
  übersprungen; sonst bräche der Lauf ab, und die übrigen Geräte bekämen nichts (entschieden
  17.12.2026).
- `mode: parallel`, damit gleichzeitige Auslöser (z. B. Abendkontrolle und Regenprüfung um 22:30)
  nicht wegfallen. Direkt vor dem Senden prüft jeder Warnlauf den Kontakt noch einmal; so bleibt
  zwischen Löschen und einer verspäteten Warnung nur ein Wettlauf von Millisekunden. Treffen zwei
  Meldungen zugleich ein, ersetzt die spätere die frühere (gleicher `tag`).
- Der hausweite Pause-Helfer (Abschnitt 3) ist keine Eingabe: Die Warnung kommt immer.
- Die Beschattung (4.3) nutzt den Winkel nicht; dort reicht der Kontakt.

**Für die Anleitung vormerken**

- Einheit des Winkelsensors: Der Selektor kann nicht nach Einheit filtern, der Blueprint prüft sie
  nicht. Der Sensor muss Grad liefern.
- Veralteter Winkel: Der Blueprint achtet nicht auf das Alter des Werts. In der Instanz, die den
  MQTT-Sensor definiert, `expire_after` setzen; dann wird der Wert nach Ablauf `unavailable`
  ([MQTT-Sensor](https://www.home-assistant.io/integrations/sensor.mqtt/)). Schlimmstenfalls nennt
  die Meldung sonst eine falsche Stufe.
  - Live gesehen (Abschnitt 2): Fällt die Weitergabe aus, bleibt der letzte Winkel stehen.
  - `expire_after` setzt den Wert nach Ablauf auf `unavailable`, wenn in dieser Zeit keine
    Nachricht kam (BELEGT, MQTT-Sensor-Doku). Es taugt nur, wenn der Winkel auch im Stillstand
    regelmäßig neu gesendet wird; sonst wird ein ruhendes Fenster nach Ablauf „unbestimmt“. Ob
    der Sensor bzw. die zweite Instanz den Winkel im Stillstand erneut sendet, ist UNBELEGT.
  - Sonst die Verfügbarkeit über den Online-Status der zweiten Instanz steuern (Option
    `availability` der MQTT-Entitäten; Einzelheiten für die Anleitung nachlesen, UNBELEGT).
- Nullpunkt: die Winkel nach dem Einbau und nach einem Batteriewechsel messen und die Bereiche
  anpassen.
- Bereiche dürfen sich nicht überlappen, „von“ muss kleiner sein als „bis“.
- Empfänger, Grenzfälle des Dienstaufrufs (Quelltext, vom ha-experten geprüft):
  - Zwei Geräte mit gleichem Namen: Nur eines hat einen Dienst, beide Einträge treffen dasselbe
    Telefon. Geräte in der Companion-App unterschiedlich benennen.
  - Fehlt der Dienst eines gewählten Geräts (z. B. App entfernt), bricht der Lauf ab, und die
    übrigen Geräte bekommen nichts; `continue_on_error` fängt einen fehlenden Dienst nicht ab.
  - Wird ein Gerät aus der Auswahl entfernt, während eine Meldung steht, löscht
    `clear_notification` sie dort nicht mehr.
- iOS: `clear_notification` wirkt laut Doku mitunter nur, wenn die App kürzlich benutzt wurde.
- Helfer „Letzte Regenmeldung“: mit Datum und Uhrzeit anlegen (der Selektor kann das nicht
  erzwingen) und je Fenster einen eigenen. Mit einem gemeinsamen Helfer unterdrückt die
  Regenmeldung des einen Fensters die des anderen.
- Die Eingabe „geschlossen“ wirkt wie eine Lücke (bei offenem Kontakt „Stufe unbestimmt“); ihren
  Zweck in der Beschreibung der Eingabe nennen, damit sie nicht als Fehler gilt.
- Überlappen sich die Bereiche doch, gilt „ganz offen“.
- Regen-Helfer: Ein neu angelegter Helfer steht auf heute 00:00; ein schon offenes Fenster bekommt
  am Tag der Einrichtung keine Regenmeldung. Ein Helfer nur mit Uhrzeit führt zu einer
  Regenmeldung in jedem Prüfintervall.
- Wetter-Entität nicht verfügbar: keine Regenmeldung, ohne Hinweis.
- DWD: Der Zustand des Sensors zählt alle Warnarten, der Blueprint nur die gewählten. Ein neuer
  DWD-Code wird erst nach Aufnahme in die Tabelle gemeldet. `dwd_warnarten: []` heißt: DWD meldet
  nie. Kurzer Ausfall oder Neuladen meldet eine laufende Warnung erneut.
- Regen: Der Zeitraum umfasst die laufende Stunde und alle Stunden, die innerhalb von
  `regen_stunden` beginnen, reicht also bis zu knapp einer Stunde weiter als eingestellt. Fehlt die
  laufende Stunde in der Vorhersage, zählt der Zustand der Wetter-Entität. Dann kommt die Meldung
  auch bei Regen unter der Regenschwelle, und der Zustand kann bis zu etwa eine Stunde alt sein.
  Der Text „in den nächsten {n} h“ bleibt auch dann gleich. Je Öffnung kommt nur eine
  Regenmeldung: Kam sie schon bei leichtem Regen, folgt bei stärkerem keine zweite. Die Vorhersage
  muss einen Eintrag je Stunde haben; Abstände von 3 Stunden werden nicht unterstützt.

**Prüfung**

- Jinja-Tests (Vorlagen direkt aus dem Blueprint):
  - Stufe einschließlich Grenzen, Betrag, Lücken, Nicht-Zahlen und Überlappung („ganz offen“
    gewinnt); leerer Winkelsensor.
  - Lange Öffnung mit festem `now()` und `last_changed`: beide Zeiten, Zeit 0 je Stufe (auch ohne
    Winkelsensor: `minuten_offen` 0, `minuten_kleine_oeffnung` 60 → nach 60 min keine Meldung),
    „kleine Öffnung“ kürzer als „ganz offen“, geschlossener Kontakt (Vorlage falsch). Gegenprobe
    gegen die Regel „ab der größeren Zeit“: bei „kleine Öffnung“ und 45 < t < 60 keine Meldung.
  - Überbrückung: Ausfall kürzer und länger (Grenze ausschließlich), 0 = aus, Rückkehr nach
    Ablauf mit Klammer, Entität fehlt, Neustart (`unknown`, frisches `last_changed`), bleibt wahr
    nach abgelaufener Zeit, Restfall zwischen den Zeiten; die Variable `stufe` überbrückt nicht.
  - Regen: Maximum statt Summe, genau die Schwelle, Grenzen des Zeitraums (laufende Stunde,
    vergangene Stunde, Beginn genau am Ende), `datetime` mit anderer Zeitzone, ohne und mit
    unlesbarem Wert, fehlendes `precipitation`, fehlender Eintrag und leere `forecast`. Bedingung
    ohne Wirkung, solange die laufende Stunde enthalten ist; fehlt sie, jeder der sechs Zustände
    einzeln, `lightning`, `exceptional` und `cloudy` ohne Wirkung, leere `forecast` bei `rainy`
    ohne Meldung.
  - Regen-Helfer: älter / jünger als `last_changed`, ohne `timestamp` (meldet).
  - Weggehen: eine von zwei Personen geht (keine Meldung), die letzte geht (Meldung).
  - DWD: höchste Stufe der gewählten Arten aus Attributen mit z. B. `_type` 33, 52, 63, 71 und
    einer nicht gewählten Art (22); Anstieg, gleiche Stufe, Abfall; `from_state` `unknown`,
    `unavailable` und `None`; nur `last_update` geändert; Name der höchsten Warnung im Text.
  - Meldetexte je Auslöser mit und ohne Stufe, Minuten abgerundet; `tag`; Dienstname.
- Struktur-Tests: Schlüssel der Eingaben wie oben, Pflicht = ohne `default` genau für die fünf
  Pflichteingaben, Selektoren, Startwerte (`dwd_warnstufe: []`, `dwd_warnarten` die ersten vier),
  Abschnitt mit Startwerten, `mode`, `min_version: 2024.10.0`, in `trigger_variables` nur
  `!input`, DWD-Trigger ohne `to`/`from`, Schließen-Trigger `to: "off"` ohne `from`.
- **Testgerüst** (`tests/conftest.py`), jeder Nachbau mit einem Test in `TestNachbau` und einem
  Beleg in der HA-Doku bzw. im Quelltext: Zustandsobjekte mit `last_changed` und `name`
  (`states[...]`), festes `now()`, `as_timestamp`, `is_number`, `int` mit Standardwert,
  `device_attr` aus einer Gerätetabelle, `slugify`, die Auflösung von `trigger_variables` wie
  `blueprint_variablen`, ein `trigger`-Objekt (`to_state`, `from_state`). Die Antwort von
  `weather.get_forecasts` ist nur ein Wörterbuch in der Form aus der Doku.
- **`slugify` ohne neue Abhängigkeit:** eigener Nachbau statt `python-slugify`. HA rechnet ohnehin
  mit der echten Bibliothek; getestet wird nur, was der Dienstname braucht. Schritte wie
  `python-slugify`: ASCII-`'` → Trenner, Umschrift (NFKD, Akzente weg, ß → ss), `’` entfernen,
  klein schreiben, alles außer `a-z0-9` → `_`, doppelte `_` zusammenfassen, `_` an den Rändern
  weg. Testfälle: „Jörg’s Handy“ → `jorgs_handy` (typografischer Apostroph, typisch für
  iPhone-Namen), „Jörg's Handy“ → `jorg_s_handy`, „Straße“ → `strasse`, Leerzeichen und
  Bindestrich → `_`. Live bestätigt am 17.12.2026 (Abschnitt 8, L5).
- Nur live (Skill `ha-testen`): keine Wiederholung, „je Öffnung“, Ersetzen per `tag`. Ein
  HA-Testgerüst wäre eine neue Abhängigkeit.
- CI-Fixture (`tests/fixtures/automations.yaml`): erfundene Geräte-ID für die Empfänger und
  erfundene Entitäts-ID für den Regen-Helfer (kein `input_datetime:` in
  `tests/fixtures/configuration.yaml`). Minimalinstanz mit den fünf Pflichteingaben. Der HA-Job der CI
  wird bei Fehlern einer Automations-Instanz nicht rot (Gegenprobe PR #12, 6.1); ob die Instanzen
  sauber laden, zeigt nur das Log des Jobs (keine Zeile `ERROR:`; im Endstand von PR #12
  belegt: Erfundene Entitäten und Geräte, `entity_id: []` und der leere Startwert des
  Winkelsensors ergeben keine Meldung). `min_version` selbst kann der CI-Lauf mit aktuellem HA
  nicht prüfen.

**Bewusst nicht aus CA v2 übernommen**

- Schlafmodus-Helfer (dort unterdrückt ein `input_boolean` die Meldungen): nicht gewünscht.
- Knopf „Rollladen schließen“ in der Meldung: Der VELUX-Rollladen wird nach Herstellerempfehlung
  nur bei geschlossenem Fenster bedient (Abschnitt 2, 4.3), die Meldung kommt aber gerade bei
  offenem Fenster.

**Spätere Option:** Regensensor. Bei Regen und offenem Fenster „Bitte schließen“, abhängig von der
Stufe. Ob eine Regel nach Stufe eine Wartezeit braucht (beim Öffnen durchläuft der Winkel „kleine
Öffnung“), wird mit der Option geklärt, nicht vor Etappe 6.

## 5. Repo-Aufbau

Analog zu wled-matrix-display, ergänzt um die Claude-Code-Dateien aus aiocontrome:

```
.claude/
  settings.json                  # Rechte für Claude Code (Abschnitt 7.2)
  agents/
    test-manager.md              # prüft, ob die Tests das Verhalten wirklich beweisen (7.4)
    ha-experte.md                # trennt Belegtes von Annahmen: HA-Verhalten und Physik (7.4)
  skills/
    sonnengeometrie/SKILL.md     # Fachreferenz: Formeln, Zählweisen, Testwerte, Grenzen
    neuer-blueprint/SKILL.md     # alle Stellen, die ein neuer Blueprint / eine neue Eingabe berührt
    ha-testen/SKILL.md           # Blueprints vor dem Commit im echten HA ausprobieren
    security-secrets/SKILL.md    # HA-Token, GitHub-App-Schlüssel, private Hausdaten
.github/
  ISSUE_TEMPLATE/fehler.yml      # HA-Version, Blueprint-Version, Trace
  workflows/validate.yml         # legt der Nutzer an (Abschnitt 6)
  workflows/release-please.yml   # legt der Nutzer an (Abschnitt 6)
blueprints/
  template/dachfenster/flaeche_sonneneinfall.yaml
  template/dachfenster/flaeche_helligkeit_pv.yaml
  automation/dachfenster/beschattung.yaml
  automation/dachfenster/dachfenster_offen_warnung.yaml
docs/
  ENTWURF.md                     # diese Datei, verbindlich
  anleitung.md                   # Checkliste in Teilen, use_blueprint-Beispiele, Gut zu wissen, Fehlersuche
  entwicklung.md                 # Physik, Testaufbau, „Taugen die Tests etwas?“, Workflows, Versionen
  LIVE_TESTS.md                  # optionale Live-Prüfung gegen das echte HA (7.5)
  tipps-velux-kig300.md          # Erfahrungen mit KIG 300 und HomeKit Controller
  rollladen-fahrzeit-messen.yaml # HA-Skript: Fahrzeit und gemeldete Position messen
  bilder/                        # SVG-Bilder, erzeugt von den Skripten skizze_… und flow_…
scripts/
  check_version.py               # Version im Kopf jedes Blueprints gegen den Tag prüfen
  ha_deploy.py                   # Blueprints aus dem Arbeitsverzeichnis ins echte HA spielen
  skizze_dachfenster.py          # zeichnet docs/bilder/dachfenster-geometrie.svg
  skizze_messung.py              # zeichnet docs/bilder/rollladen-messung.svg
  flow_beschattung.py            # zeichnet docs/bilder/flow-beschattung.svg (Entscheidungsbaum 4.3)
  run-live-tests.ps1             # startet die Live-Prüfung auf dem Windows-PC (Token per Read-Host)
tests/
  conftest.py                    # HA-Template-Umgebung nachgebaut, Vorlagen direkt aus den Blueprints
  test_struktur.py               # Aufbau: Eingaben, Selektoren, Standardwerte, Versionen, Fixtures
  test_vorlagen.py               # Logik: Einfallswinkel, Helligkeit, Bedingungen
  test_deploy.py                 # scripts/ha_deploy.py
  live/                          # Marker „live“, läuft nur auf ausdrücklichen Wunsch (7.5)
  fixtures/configuration.yaml    # HA-Testkonfiguration für die CI, inkl. template: use_blueprint
  fixtures/automations.yaml      # je Automations-Blueprint eine Instanz minimal, eine vollständig
  fixtures/secrets.yaml          # Platzhalter
CLAUDE.md                        # Projektregeln für Claude Code (Abschnitt 7.1)
README.md                        # Funktionen, Installation, Voraussetzungen, Mitmachen, Lizenz
CONTRIBUTING.md                  # Ablauf, Commit-Präfixe, wie ein Release entsteht, GitHub-Einstellungen
CHANGELOG.md                     # pflegt release-please
LICENSE                          # MIT
.release-please-config.json
.release-please-manifest.json
.yamllint                        # aus wled übernehmen (ignoriert .github/, .venv/, venv/, ha/)
.gitattributes                   # * text=auto eol=lf (yamllint), *.ps1 text eol=crlf (PowerShell)
.gitignore                       # .venv/, ha/, .ha.env, Caches; uv.lock gehört ins Repo
.ha.env.example                  # Vorlage für scripts/ha_deploy.py
pyproject.toml
uv.lock
```

**`pyproject.toml`** wie bei wled: Das Projekt liefert kein Python-Paket aus, uv verwaltet nur die
Werkzeuge. `[tool.uv] package = false`, `version = "0"` (eingefroren, mit Kommentar warum),
`[dependency-groups] dev` mit pytest, PyYAML, Jinja2, yamllint; pytest mit `testpaths`/`pythonpath = tests`.

**Testaufbau** wie bei wled (`tests/conftest.py`):

- Die Tests rendern die Jinja-Vorlagen **direkt aus den Blueprint-Dateien**, nie aus Kopien.
- YAML-Loader, der `!input` als Platzhalter einliest; `FakeHass` als Zustandstabelle für `states`,
  `state_attr`, `is_state`; Filter wie in HA; `native()` wandelt das Ergebnis wie HA in Python-Typen.
- Für dieses Projekt zusätzlich nachbauen, was die Vorlagen nutzen: `sin`, `cos`, `acos`, `pi`,
  `float()` als Funktion, ggf. `has_value`.
- Standardwerte in Tests über `input_default()` aus dem Blueprint lesen, nicht abschreiben.
- Werte, die im Blueprint stehen, nur an **einer** Stelle im Test ausgeschrieben, wenn sie eine
  äußere Vorgabe dokumentieren (hier: die Testwerte aus Abschnitt 4).

## 6. Automatischer Workflow

Übernommen von wled-matrix-display. Die Workflow-Dateien legt der **Nutzer** an; Claude Code liefert
den Inhalt als Text (die GitHub App darf `.github/workflows/` nicht ändern).

### 6.1 `validate.yml` – bei Push auf `main`, jedem Pull Request und von Hand

`permissions: contents: read`. Die Job-Namen sind zugleich die erforderlichen Prüfungen im Ruleset:

| Job-Name | Inhalt |
|---|---|
| `YAML-Stil` | `uv run --locked yamllint --strict .` |
| `Tests (Python …)` | Matrix 3.13 und 3.14 (entschieden 23.11.2026), `uv sync --locked`, `uv run pytest -v` |
| `Home Assistant lädt die Blueprints` | HA-Konfiguration aus `tests/fixtures/` bauen, Automations-Blueprints nach `ha/blueprints/automation/dachfenster/`, Template-Blueprints nach `ha/blueprints/template/dachfenster/` kopieren, `secrets.yaml` nach `ha/`, dann `check_config --fail-on-warnings` per `docker run` im Image `ghcr.io/home-assistant/home-assistant:stable` (vorher `--version` fürs Log) |

Der dritte Job lässt Home Assistant selbst die Konfiguration laden; was er erkennt, steht unter
„Grenze“. Die Fixtures enthalten je Blueprint eine minimale und eine vollständig belegte Instanz,
die Template-Blueprints über `template:` → `use_blueprint:` in `configuration.yaml`.
Grenze (geklärt in Etappe 2, Skill `sonnengeometrie` Abschnitt 5): Schemafehler einer
Template-Blueprint-Instanz verwirft HA – auch dieser Job bleibt dabei grün, HA schreibt nur
eine Meldung ins Log. Ladefehler (falscher `path`, fehlende Pflichteingabe) und unbekannte
Integrationen sind in `check_config` nur Warnungen; deshalb läuft die Prüfung mit
`--fail-on-warnings` (entschieden 23.11.2026). Gegenprobe in PR #3 (Skill `sonnengeometrie`
Abschnitt 5): **falscher `path` → rot** und **unbekannter Schlüssel in einer Instanz → grün**
(nur die Tests rot) sind belegt; dass eine fehlende Pflichteingabe ebenso rot wird, folgt nur
aus dem Quelltext (nicht gegengeprüft).
Bei Automations-Blueprints wird der Job **nie** rot, auch nicht mit `--fail-on-warnings`
(Gegenprobe in PR #12 am 17.12.2026, HA 2026.12.2, je Commit und Revert): Eine fehlende
Pflichteingabe (Lauf 50115195730) und ein falscher `path` (Läufe 50115648023 und 50115649983)
ließen den HA-Job grün, nur die Tests wurden rot. `check_config` schreibt dann nur
`ERROR:homeassistant.components.automation:Failed to generate automation from blueprint: Missing
input wetter` bzw. `… Failed to load blueprint: Unable to find dachfenster/gibt_es_nicht.yaml`
ins Log und endet mit 0; die Automation validiert mit `raise_on_errors=False` (Skill
`sonnengeometrie` Abschnitt 5). Der Endstand (Lauf 50115959355) hat im Log des HA-Jobs keine
Zeile mit ERROR, WARNING oder CRITICAL. Vorlagen wertet `check_config` gar nicht aus. Die
eigentliche Sicherung sind deshalb die Tests (`tests/test_struktur.py`, `tests/test_vorlagen.py`).

`frenck/action-home-assistant@v1` reicht `--fail-on-warnings` nicht durch. Der Job macht deshalb
selbst, was die Action macht: `secrets.yaml` nach `ha/` kopieren, Image ziehen, mit
`--entrypoint ""` (sonst startet das Image HA selbst) erst `python -m homeassistant --version` fürs
Log, dann `python -m homeassistant --config … --script check_config --fail-on-warnings`. Was dabei
wegfällt: die Fehler-Annotationen der Action (Problem-Matcher); die Meldungen stehen im Log.
Bringt `default_config` in der CI eigene Warnungen mit, wird die Fixture-Konfiguration auf die
nötigen Integrationen verkleinert – Warnungen werden **nicht** unterdrückt. **Belegt:** Der
erste Lauf mit `--fail-on-warnings` (PR #2, 23.11.2026) war grün, `default_config` bringt also
keine eigenen Warnungen mit. Ändert sich das mit einer neuen HA-Version, gilt die Regel oben.

### 6.2 `release-please.yml` – bei Push auf `main` und von Hand

`permissions: contents: write, issues: write, pull-requests: write` (`issues` verlangt die README
der Action; vermutlich für die Labels am Release-PR – Annahme). Zwei Jobs:

1. `googleapis/release-please-action@v5` mit `config-file` und `manifest-file`. Pflegt den
   Release-PR; wird er gemergt, entstehen Tag und GitHub-Release.
2. Nur wenn ein Release entstanden ist (`needs` + `if: release_created == 'true'`): auschecken,
   `scripts/check_version.py` gegen den Tag laufen lassen (Sicherheitsnetz), dann **alle
   Blueprint-Dateien unter `blueprints/`** per Muster (`shopt -s globstar nullglob`,
   `blueprints/**/*.yaml`) mit `gh release upload "$TAG" … --clobber` ans Release hängen. Keine
   feste Liste: Ein neuer Blueprint braucht keine Workflow-Änderung. Voraussetzung: Die
   Dateinamen sind eindeutig, weil Release-Anhänge keine Ordner haben (Test in 6.4). Findet das
   Muster nichts, bricht der Schritt ab.

Der zweite Job steht bewusst im selben Workflow: Was der Bot mit dem Standard-Token anlegt (Tag,
Release, PR), startet keine anderen Workflows. Ein eigener Workflow auf `release: published` liefe nie.

### 6.3 release-please-Konfiguration

- `.release-please-config.json`: `release-type: simple`, `package-name: roof-window-blueprints`,
  `changelog-path: CHANGELOG.md`, `include-component-in-tag: false`, `draft: false`,
  `prerelease: false`, `extra-files`: die Blueprint-Dateien. Startet leer (Etappe 2, noch keine
  Blueprints) und wächst mit jedem Blueprint; das ist die einzige Stelle der Release-Kette, die
  ein neuer Blueprint berührt (Skill `neuer-blueprint`).
- `changelog-sections` deutsch wie bei wled: `feat` → Hinzugefügt, `fix` → Behoben,
  `perf` → Geändert; `docs`, `test`, `ci`, `chore` versteckt (`hidden: true`).
- Jeder **sichtbare** Abschnitt löst einen Release-PR aus. Bei wled ist `refactor` sichtbar,
  CONTRIBUTING.md sagt aber „keine Version“. Hier einheitlich: `refactor` ebenfalls verstecken,
  und die Tabelle in CONTRIBUTING.md muss zur Konfiguration passen.
- `.release-please-manifest.json` startet mit `{".": "0.0.0"}`; das erste `feat:` ergibt 0.1.0.
- `bump-minor-pre-major: true` (entschieden 23.11.2026): In der 0.x-Phase hebt ein `feat!:` die
  zweite Stelle an statt sofort 1.0.0 (wled nutzt `false`, startete aber bei 1.0.0).

### 6.4 Versionsnummer

Steht nur im Kopf jeder Blueprint-Datei, weil das Blueprint-Schema kein Versionsfeld kennt:

```yaml
# Version: 0.0.0 # x-release-please-version
#
# Die Zeile darüber pflegt release-please automatisch. Die Markierung
# "x-release-please-version" nicht entfernen; scripts/check_version.py
# prüft beim Release, dass sie zum Tag passt.
```

Tests halten fest: Markierung in jedem Blueprint vorhanden und gleich der Version im Manifest;
`pyproject.toml` bleibt bei `"0"` und steht nicht in `extra-files`; `uv.lock` führt die
Projektversion `"0"` (Datei lesen wie bei wled; ob sie sonst aktuell ist, prüft die CI mit
`--locked`); `extra-files` nennt genau die Dateien unter `blueprints/`; die Dateinamen unter
`blueprints/` sind eindeutig; der Release-Workflow hängt per Muster an statt per Liste (Test
läuft, sobald die Datei im Repo liegt).

### 6.5 Festgenagelte Versionen (jeweils mit Begründung als Kommentar)

- Runner `ubuntu-26.04` statt `ubuntu-latest`: ein Wechsel der Ubuntu-Version kommt als eigener
  Commit mit eigener CI, nicht unbemerkt zwischen zwei Läufen.
- `actions/checkout@v7`, `astral-sh/setup-uv@v10.4.0`, `googleapis/release-please-action@v5`,
  Image `ghcr.io/home-assistant/home-assistant:stable` (6.1).
- `setup-uv` mit vollständiger Versionsnummer (entschieden 23.11.2026): Seit v8.0.0 veröffentlicht
  setup-uv nur noch unveränderliche Releases und keine Major-/Minor-Tags mehr – `@v10` gibt es
  nicht. Ein Wechsel ist deshalb immer ein eigener Commit.
- `setup-uv` mit fester `version:` gleich der lokalen uv (`uv --version` im Container: 0.13.8).
  Ohne Angabe nimmt die Action eine uv, die das Format der `uv.lock` womöglich nicht kennt, und
  `--locked` scheitert, obwohl lokal alles stimmt.
- Geprüft beim Wechsel v7 → v10.4.0 (Release-Hinweise v8.0.0–v10.4.0, `action.yml` v7.6.0 gegen
  v10.4.0), nur für die Eingaben, die wir nutzen (`version`, `python-version`, `enable-cache`):
  - `version` und `python-version`: unverändert. Neu ist nur der Wert `latest-known` (v10.0.0),
    den wir nicht nutzen.
  - `enable-cache`: Standard `auto` schaltet den Cache seit v10.0.0 bei `release`, Tag-Push,
    `pull_request_target` und `workflow_run` ab (Schutz vor Cache-Vergiftung; Release-Hinweise
    v10.0.0 nennen drei Ereignisse, den Tag-Push nennt die Beschreibung von `enable-cache` in
    `action.yml` v10.4.0). Wir setzen ihn
    ausdrücklich: `true` in `validate.yml`; im Release-Job `false`, weil er veröffentlicht und
    selten läuft – dort zählt Sauberkeit mehr als die paar Sekunden.
  - `prune-cache` (nicht gesetzt): Standard seit **v9.0.0** `false` statt `true`. Der Cache
    enthält damit auch die heruntergeladenen Pakete; bei unseren vier Werkzeugen unerheblich,
    deshalb Standard belassen.
  - `save-cache`: Standard `auto` statt `true` (v10.2.0), speichert nur in Merge-Queues nicht –
    nutzen wir nicht.
  - Unverändert ohne Wirkung für uns: entfernter alter `manifest-file`-Aufbau (v8.0.0), neue
    Eingaben `python-arch`, `no-project`, `require-checksums`, `download-from-astral-mirror`
    (Standard `true`, seit v8.2.0 ohne GitHub-Token an den Spiegel), `quiet`.
- Überall `--locked`: fällt auf, wenn `uv.lock` und `pyproject.toml` auseinanderlaufen.

### 6.6 Wie ein Release entsteht (gehört in CONTRIBUTING.md)

1. PR nach `main` mergen.
2. Der Bot legt den PR `chore(main): release X.Y.Z` an oder aktualisiert ihn: CHANGELOG und
   Version in den Blueprints.
3. Weitere Merges sammeln sich im selben Release-PR.
4. Zum Veröffentlichen den Release-PR mergen → Tag, GitHub-Release, Blueprint-Dateien angehängt.

Keine Version von Hand, kein Tag, `CHANGELOG.md` nicht anfassen. Zurücknehmen:
`gh release delete vX.Y.Z --yes`, Tag löschen, Version in `.release-please-manifest.json`
zurücksetzen.

### 6.7 GitHub-Einstellungen (einmalig, Nutzer)

- Ruleset für `main`: Löschen und Force-Push sperren, PR erforderlich, Approvals 0 (allein
  gearbeitet), erforderliche Prüfungen = die drei Job-Namen aus 6.1. Die Namen erscheinen in der
  Auswahl erst nach dem ersten Lauf.
- Settings → Actions → General: „Allow GitHub Actions to create and approve pull requests“ an,
  sonst darf der Bot den Release-PR nicht anlegen.
- Secret Scanning und Push Protection an (wie bei den Controme-Repos).
- Beschreibung: „Home-Assistant-Blueprints fürs Dachfenster (roof window, skylight): Sonneneinfall,
  Helligkeit aus der PV, Beschattung, Warnung bei offenem Fenster“. Topics: `home-assistant`,
  `home-assistant-blueprint`, `roof-window`, `skylight`, `sun-position`, `shading`. „skylight“
  steht dort, damit das Repo auch unter dem gängigeren Wort gefunden wird.
- Das Ruleset `release-tags` der Controme-Repos **nicht unverändert** übernehmen: Dort setzt der
  Nutzer Tags selbst, hier legt release-please den Tag an. Verbietet das Ruleset das Anlegen von
  `v*`-Tags, scheitert das Release.
- **Entschieden (23.11.2026):** Ein Release-PR, den release-please mit dem Standard-Token öffnet,
  startet keine Workflows; mit Pflichtprüfungen bliebe er blockiert. Der Nutzer schließt den
  Release-PR vor dem Merge einmal und öffnet ihn wieder, dann laufen die Prüfungen (Schritt in
  CONTRIBUTING.md). Verworfen: eigenes App-Token für release-please, Ausnahme der
  Release-Branches von den Pflichtprüfungen.

## 7. Claude Code im Repo

### 7.1 `CLAUDE.md`

Zusammengesetzt aus den CLAUDE.md von wled-matrix-display, aiocontrome und ha-controme-insights:

- **Projekt** in drei Zeilen; „Die verbindliche Spezifikation ist `docs/ENTWURF.md`.“
- **Sprache:** mit dem Nutzer Deutsch; Doku, Blueprint-Texte, Commits und PRs Deutsch.
  Befehle für den Nutzer einzeln und mit erwarteter Ausgabe.
- **Vor jeder Änderung lesen:** `README.md`, `CONTRIBUTING.md`, `docs/entwicklung.md` und die
  Kommentare in den Blueprints. Was dort begründet ist, nicht „aufräumen“.
- **Sicherheitsregeln (nicht verhandelbar)**
  1. Keine Geräte im Heimnetz ansprechen; der Container hat absichtlich keinen Weg dorthin.
     Live-Tests macht der Nutzer (Skill `ha-testen`, `docs/LIVE_TESTS.md`).
  2. Keine Zugangsdaten anlegen, erfragen, speichern oder ausgeben (Skill `security-secrets`).
  3. Keine echten Daten aus dem Haus des Nutzers ins Repo: keine Koordinaten, Adressen,
     Entitäts-IDs oder Anlagenwerte, nur Beispielwerte.
  4. GitHub: nur Feature-Branches (`feat/…`, `fix/…`, `docs/…`, `chore/…`, `ci/…`), Pushes nur
     nach Rückfrage, PRs mit `ghb pr create`. Nie direkt nach `main`, nie Force-Push, nie Tags,
     nie Releases.
  5. `.github/workflows/` nicht ändern; Vorschläge als Text an den Nutzer.
  6. Neue Abhängigkeiten nur nach Rückfrage.
  7. Nichts aus dem Code von SFML übernehmen.
- **Releases:** release-please erzeugt Version, CHANGELOG und Release-PR. Keine Version von Hand,
  keinen Tag, `CHANGELOG.md` nicht anfassen. Commits nach Conventional Commits, so formuliert, dass
  sie im CHANGELOG verständlich sind. Bricht eine Änderung bestehende Einrichtungen (Eingabe
  umbenannt oder entfernt): `feat!:` plus `BREAKING CHANGE:` im Rumpf.
- **Tests:** Vorlagen direkt aus den Blueprints lesen, keine Kopien. Neue Logik: erst der Test,
  dann prüfen, dass er ohne die Funktion fehlschlägt (Blueprint absichtlich kaputt machen);
  erkannte Fehler in die Tabelle „Taugen die Tests etwas?“ in `docs/entwicklung.md`.
- **Prüf-Agenten:** vor jedem Push den Subagent `test-manager` aufrufen, bei Änderungen an
  Vorlagen, Physik, Selektoren oder HA-Verhalten zusätzlich `ha-experte`. Befunde unter
  BLOCKIERT beheben, die Berichte im PR-Text kurz zusammenfassen. Gegenproben (läuft der Test
  ohne die Änderung rot?) mit `git stash` oder `git worktree`, nie mit `git checkout --` oder
  `git restore`.
- **Arbeitsweise:** vor größeren Schritten einen kurzen Plan zeigen und auf Freigabe warten.
  Spezifikation nur nach Rückfrage ändern, Abweichungen in `docs/ENTWURF.md` nachziehen.
  Unklarheiten: erst Doku und Skill prüfen, dann fragen, nicht raten. Verhalten von Home Assistant
  in der aktuellen Doku prüfen, HA kündigt regelmäßig Muster ab.
- **Befehle:** `uv sync --locked`, `uv run pytest`, `uv run yamllint --strict .`

### 7.2 `.claude/settings.json`

Wie bei aiocontrome:

- erlaubt: `uv run pytest`, `uv run yamllint`, `git status`, `git diff`, `git log`, `git branch`,
  `git show`, `git stash list` (braucht der `test-manager`, 7.4)
- verboten: `curl`, `wget`, `nc`, `ssh`, `scp`, `git push --force`, `git push -f`,
  `git push origin main`, `git tag`, Lesen von `.env`, `.env.*` und `.ha.env`
- zusätzlich verboten (neu gegenüber aiocontrome): Push-Varianten auf `main`
  (`git push origin HEAD:main`, `git push origin main:main`, `git push origin +main` u. Ä.)
  und das Lesen von `.ha.env` per Bash (`cat`, `head`, `tail`, `less`, `grep`).
- zusätzlich verboten (entschieden in Etappe 3): `git checkout --` und `git restore` – sie
  verwerfen Änderungen im Arbeitsbaum ohne Rückfrage; Gegenproben laufen über `git stash` oder
  `git worktree` (7.1). Anlass: In Etappe 3 wurde `git checkout -- .` in einem Wegwerf-Worktree
  benutzt.
- zusätzlich erlaubt (neu gegenüber aiocontrome): `WebFetch` nur für `www.home-assistant.io`,
  `developers.home-assistant.io`, `github.com` und `raw.githubusercontent.com` – Home Assistant
  dokumentiert sein Verhalten online, Controme nicht. `raw.githubusercontent.com` (seit Etappe
  3): github.com leitet Quelltext-Dateien von HA-Core dorthin weiter.

Die Verbote in `settings.json` sind nur eine **zusätzliche Hürde**: Muster auf Befehlszeilen
lassen sich umgehen (andere Schreibweise, anderes Programm). Die eigentliche Sicherung ist
das Ruleset auf GitHub (kein direkter Push nach `main`, kein Bypass, 6.7), und `.ha.env` liegt
nur auf dem PC des Nutzers, nie im Container.

### 7.3 Skills

| Skill | Vorbild | Inhalt |
|---|---|---|
| `sonnengeometrie` | `controme-api` (aiocontrome) | Fachreferenz: Formeln, Zählweise von Azimut und Neigung, Quelle des Sonnenstands in HA, Umrechnung PV → W/m² → lx mit Annahmen, Testwerte, Grenzen. Jede dort genannte Eigenheit braucht einen Test. |
| `neuer-blueprint` | `neue-app` (wled) | Checkliste aller Stellen bei einem neuen Blueprint oder einer neuen Eingabe: Versionskopf, `extra-files`, `check_version.py`, Upload-Liste im Release-Workflow (als Text an den Nutzer), Tests, CI-Fixtures (minimal und vollständig), README, `anleitung.md`. Am Ende die Gegenprobe. |
| `ha-testen` | `ha-testen` (wled) | Ablauf: Claude Code pusht den Arbeitszweig. Der Nutzer holt den Blueprint über „Blueprint importieren“ mit der GitHub-URL vom PR-Zweig und übernimmt den vorgeschlagenen Pfad `astrometeo84/<datei>`. Danach Instanz anlegen, Konfiguration prüfen und die Template-Entitäten neu laden (bei Automations-Blueprints die Automationen). Neuer Stand: mit unverändertem Pfad erneut importieren, der Dialog überschreibt die Datei. „Erneut importieren“ in der Blueprint-Liste gibt es für Template-Blueprints nicht. Beim Import gehen alle Kommentare verloren. Optional `ha_deploy.py` mit demselben Pfad. Dann die Zustände prüfen, bei Automationen auch die Traces. Der Container erreicht HA nicht; der PR wird erst nach dem Test gemergt. |
| `security-secrets` | `security-secrets` (aiocontrome) | gekürzt: HA-Token nur in `.ha.env` auf dem PC des Nutzers (in `.gitignore`, nie ausgeben), GitHub-App-Schlüssel, keine privaten Hausdaten, Prüfliste vor jedem Commit (`git diff --cached`). |

Ein Skill `release` wie bei aiocontrome entfällt, das übernimmt release-please.

`scripts/ha_deploy.py` aus wled erweitern: beide Blueprint-Arten kopieren
(`blueprints/automation/dachfenster/`, `blueprints/template/dachfenster/`; Ziel:
`blueprints/<art>/astrometeo84/<datei>` wie beim Import), Konfiguration prüfen,
Automationen **und** Template-Entitäten neu laden. Einstellungen in `.ha.env` (Vorlage
`.ha.env.example`, Ziel per Samba-Freigabe oder `scp`).

### 7.4 Prüf-Agenten (`.claude/agents/`)

Nach dem Vorbild von `test-manager` und `api-expert` in aiocontrome und ha-controme-insights.
Beide sind **schreibgeschützt** (Werkzeuge `Read, Grep, Glob, Bash`, beim `ha-experte` zusätzlich
`WebFetch` für die HA-Doku; nichts bearbeiten, nicht committen, nicht pushen), antworten auf Deutsch, erfinden keine Befunde und schließen mit
„merge-fähig“ oder „nicht merge-fähig“. Die Dateien sind projekteigen; der Satz „Keep this file
identical in both repositories“ aus den Vorbildern entfällt.

**`test-manager`** – skeptischer Testprüfer, schreibt keinen Produktivcode.

- Erlaubt: `uv run pytest …`, `uv run yamllint …`, `git status`, `git diff …`, `git log …`,
  `git show …`, `git stash list`. Kein Netz, kein `git checkout`, kein `git restore`.
- Liest zuerst `CLAUDE.md`, die Skills `sonnengeometrie` und `security-secrets`,
  `docs/ENTWURF.md`, dann `git diff origin/main...HEAD` und die zugehörigen Tests.
- Prüft:
  1. Jede Eigenheit aus `sonnengeometrie` und jeder Testwert aus Abschnitt 4 ist durch einen
     Test belegt.
  2. Randfälle: Sonne unter dem Horizont, θ genau 90°, cos θ durch Rundung außerhalb [−1, 1],
     Neigung 0 und 90, Azimut 0 und 360, negative PV-Leistung, W und kW, `unavailable` und
     `unknown`, fehlende Attribute beim Sonnenstand.
  3. Asserts, die beißen: exakte Werte mit Toleranz statt „ist eine Zahl“.
  4. Gegenprobe: Würde der Test ohne die Änderung rot? Wenn unklar, sagen, wie man es prüft
     (`git stash` oder `git worktree`), nicht selbst ausführen.
  5. Vorlagen kommen aus den Blueprint-Dateien, keine Kopien; Standardwerte über `input_default()`.
  6. CI-Fixtures: nur echte Eingaben, jede Eingabe in der vollständigen Instanz belegt, ein
     Minimalfall vorhanden.
  7. Release-Kette stimmig: Versionsmarkierung in jedem Blueprint, `extra-files`, Upload-Liste im
     Release-Workflow, `check_version.py`.
  8. Keine privaten Daten in Tests und Fixtures.
  9. `yamllint --strict` sauber, alle Tests grün.
- Bericht: `Testlauf` · `BLOCKIERT` · `SOLLTE` · `HINWEIS` · `Fazit`

**`ha-experte`** – skeptischer Experte für Blueprints, Vorlagen und Sonnengeometrie
(Gegenstück zu `api-expert`).

- Vertraut in dieser Reihenfolge: Tests und CI-Lauf (Home Assistant prüft die Blueprints), Skill
  `sonnengeometrie`, aktuelle HA-Doku. Alles andere ist eine Annahme und wird so benannt.
- Erlaubt: `git status`, `git diff …`, `git log …`, `git show …`, lesendes `grep`/`head`. Keine
  Tests ausführen, das ist Aufgabe des `test-manager`. Anders als `api-expert` darf er die HA-Doku
  lesen (`WebFetch` nur für die Domains aus 7.2), weil HA sein Verhalten dort dokumentiert. Nie
  etwas im Heimnetz.
- Prüft:
  1. Beleg für jedes HA-Verhalten, auf das sich die Änderung stützt: Selektor, Template-Funktion,
     Blueprint-Funktion, `device_class` und Einheit, Dienstaufruf. Ohne Beleg: im Code als Annahme
     kennzeichnen, Test- oder Live-Test-Plan.
  2. Mindestversion: alles Genutzte gibt es ab `min_version`, nichts davon ist abgekündigt.
  3. Physik: Formeln, Zählweisen (Kompass-Azimut, Neigung 0–90), Umrechnung Grad/Bogenmaß und
     Begrenzung vor `acos` wie im Skill.
  4. Grenzen dokumentiert, z. B. bei der PV-Umrechnung: DC-Seite, gleiche Ebene, Nulleinspeisung,
     Schnee.
  5. Robustheit: nicht verfügbare Eingaben, fehlender Sonnenstand, Verhalten nach einem
     HA-Neustart, kein Flattern (Verzögerungen).
  6. Bestehende Einrichtungen: umbenannte oder entfernte Eingaben sind ein Bruch → `feat!:` und
     `BREAKING CHANGE:`.
  7. Rollladen: nie während einer Handpause einen von Hand weiter geschlossenen Rollladen hochfahren;
     wenige Fahrten pro Tag.
- Live-Test-Plan für den Windows-PC des Nutzers: ein Befehl je Schritt mit erwarteter Ausgabe,
  HA-Token nur per `Read-Host`, nur lesend, sofern nichts anderes abgesprochen ist.
- Bericht: `BELEGT` · `UNBELEGT (Annahme)` · `VERSTÖSSE` · `LIVE-TEST-PLAN` · `Fazit`

### 7.5 Live-Prüfung (optional, nur vom PC des Nutzers)

Nach dem Muster der Live-Tests von aiocontrome (`docs/LIVE_TESTS.md`, `tests/live/`,
`scripts/run-live-tests.ps1`):

- Marker `live` in `pyproject.toml`; der normale Lauf schließt ihn aus (`addopts = '-m "not live"'`),
  ohne Konfiguration werden die Tests übersprungen. Nie in CI, nie im Container.
- Start über `scripts/run-live-tests.ps1`: HA-Adresse und Token per `Read-Host` (Token mit
  `-AsSecureString`), also nie auf der Kommandozeile oder in der PowerShell-Historie. Token eines
  eigenen HA-Benutzers ohne Adminrechte.
- Nur lesend über die REST-API von HA (Zustände abfragen).
- Prüft mit Toleranz: Der Sonneneinfall-Sensor stimmt mit einer unabhängigen Python-Rechnung aus
  dem aktuellen Sonnenstand und seinen Attributen `azimut`/`neigung` überein; der
  Helligkeits-Sensor passt zu seinen Attributen nach der Formel aus 4.2; der Sonnenstand liefert,
  was die Vorlagen erwarten.
- Gibt nur Zahlen, Zustände und Schlüsselnamen aus, nie Adresse, Token oder Koordinaten. Ein Test
  belegt, dass der Bericht Adresse und Token nicht enthält.

## 8. Vor dem Bauen prüfen (nicht annehmen)

- ~~Template-Blueprints: Optionen, Mindestversion~~ geklärt in Etappe 3: eine Entität je
  Blueprint, nur YAML; Optionen laut Quelltext (`state`, `availability`, `attributes`,
  `unit_of_measurement`, `device_class`, `state_class`, `icon` …); seit wann es
  Template-Blueprints gibt, ist nicht genau belegt (spätestens 2024.4), maßgeblich ist `clamp`
  → `min_version: 2025.4.0` (Skill `sonnengeometrie` Abschnitt 5)
- ~~Sonnenstand: Attribute von `sun.sun` oder Sensoren~~ entschieden: Attribute `elevation` und
  `azimuth` von `sun.sun`; die Sensoren sind standardmäßig deaktiviert. Aktualisierung am Tag
  alle 2–4 min, nachts bis 20 min; nichts abgekündigt (Skill `sonnengeometrie` Abschnitt 3)
- ~~Jinja in HA: `sin`, `cos`, `acos`, `pi`~~ belegt (Skill `sonnengeometrie` Abschnitt 2 und 5)
- ~~Bringt `default_config` in der CI eigene Warnungen mit?~~ geklärt: nein, erster Lauf mit
  `--fail-on-warnings` grün (6.1)
- ~~Pfad nach dem Import~~ geklärt: `use_blueprint: path:` relativ zu `blueprints/template/`
  (Skill `sonnengeometrie` Abschnitt 5)
- ~~Empfänger der Meldungen (4.4)~~ entschieden: Geräteauswahl, je Gerät ein Aufruf
  `notify.mobile_app_…` aus dem Gerätenamen (4.4)
- `device_class` und Einheiten: `illuminance` (lx), `irradiance` (W/m²)
- ~~Baustein 4.2: Einheit des PV-Sensors, Verlustfaktor, Attribute~~ geklärt am 21.12.2026 gegen
  die Anlage des Nutzers (4.2, ADR-0001, ADR-0002; Belege `ha-experte`: `UnitOfPower`,
  Anzeigeeinheit ändert Zustand und `unit_of_measurement`, kein Rate-Limit bei einzelnen
  Entitäten)
- ~~Live-Test der Helligkeit aus PV (PR #16)~~ erledigt am 22.12.2026 (Nutzer, HA 2026.11).
  Bestanden:
  - Import vom Zweig und Instanz in YAML; Konfiguration gültig, ohne Warnung; Protokoll ohne
    Einträge.
  - Sensor mit Einheit `lx`, `device_class: illuminance` und den fünf Attributen aus 4.2.
  - Gegenrechnung in einer Vorlage (Werkzeuge → Template) ergibt denselben Wert.
  - Wechsel der Anzeigeeinheit des PV-Sensors zwischen W und kW ändert das Ergebnis nicht
    (ADR-0002).
- ~~Prüft `frenck/action-home-assistant` auch Template-Blueprints mit?~~ geklärt: Sie lädt sie,
  macht aber nie rot – Schemafehler werden still verworfen, Ladefehler sind nur Warnungen (6.1,
  Skill `sonnengeometrie` Abschnitt 5).
- ~~HA-Job mit `--fail-on-warnings`?~~ entschieden: ja, per `docker run` statt der Action (6.1).
  Gegenprobe in PR #3: falscher `path` → rot, unbekannter Schlüssel (Schemafehler) → grün;
  fehlende Pflichteingabe → rot nur laut Quelltext.
- ~~`setup-uv` v7 oder neuer?~~ entschieden: `@v10.4.0`, Änderungen geprüft (6.5).
- ~~Lädt `template.reload` geänderte Template-Blueprints neu?~~ geklärt: ja, der Dienst leert
  vorher den Blueprint-Zwischenspeicher (Quelltext); Live-Bestätigung beim ersten Deploy.
- ~~Positionswerte und `cover.set_cover_position` über KIG 300 und HomeKit-Controller~~ geklärt,
  am Gerät getestet (Abschnitt 2)
- ~~Beschattung (4.3), vor Etappe 7 klären~~ entschieden am 22.12.2026, siehe 4.3, ADR-0003 und
  ADR-0004: Speicher in zehn Helfern; nicht ausgeführte Befehle mit Obergrenze und Meldung; Wartezeit 120 s mit Ende bei
  Bestätigung (die 60 s reichten nur, wenn die Positionsmeldung ankommt); Verstellen während Handpause,
  Pause und Nachtmodus; Morgen-Öffnen; Ausfall von Eingängen; Fahrt-Filter; Laibungstiefe als Eingabe;
  Randfälle der Fleck-Regel; Pflichteingaben; Anfangszustand; Prüfwerte.
- ~~Live-Test der Beschattung, Rechnung und Ziel (7a, PR #18)~~ erledigt am 22.12.2026 (Nutzer, HA
  2026.11, mit eigenen Maßen, die nicht im Repo stehen). Bestanden:
  - Import vom Zweig ohne Fehler; Automation aktiviert, Protokoll ohne Eintrag.
  - Ein Lauf je Minute. Im Trace zeigt der Schritt „Rechnen“, Reiter „Geänderte Variablen“, `ziel`,
    `p_motor` und `grund`; ohne Präsenz-Eingaben sind `raum` und `schreibtisch` „unbekannt“.
  - Über der Schwelle geht „Sonne“ an, „Schwelle gekreuzt um“ steht auf 01.01.1970, 01:00
    (Zeitstempel 0, „keine Verzögerung läuft“).
  - Schwelle auf 120 000 lx gestellt: „Schwelle gekreuzt um“ springt auf jetzt; nach der Verzögerung
    geht „Sonne“ aus, und der Helfer steht wieder auf 1970.
  - Neustart: Helfer unverändert, Protokoll ohne Fehler, danach wieder ein Lauf je Minute.
  - `trace: stored_traces: 10` in der Automation hat Vorrang vor den 60 aus dem Blueprint.
- Beschattung (4.3), offen:
  - Live-Test mit Präsenz (Boden- und Tisch-Ziel): entfiel bei 7a, weil es noch keinen Präsenzsensor
    gibt; nachholen mit dem Arbeitspaket Präsenz.
  - Live-Test Modus warm und Hitze-Regel im Sommer: kamen bei 7a nicht vor (Dezember, Modus kalt).
  - Präsenz „Raum belegt“ und „Schreibtisch belegt“ aus Präsenz- und Leistungssensor: eigenes
    Arbeitspaket. Blockiert Etappe 7 nicht, beide Eingaben sind optional.
  - Präsenz nach einem Neustart: Haben eingetragene Präsenzsensoren noch keinen Wert, entfällt ihr Ziel,
    und der Rollladen kann unnötig öffnen und gleich wieder schließen. Mit dem Arbeitspaket Präsenz lösen:
    nicht öffnen, solange ein eingetragener Sensor keinen Wert hat.
  - Im Winter eine ganze Fahrt nachmessen: Dauert sie bei Kälte oder schwachem Akku länger als 120 s,
    sieht sie wie ein nicht ausgeführter Befehl aus.
  - Akku im ersten Sommer beobachten (Abschnitt 2).
  - ~~Prüfwerte für cos Δ < 0, Glasstreifen mit z ≤ z_Ziel, abgeschaltete Ziele und p_unten bei
    unbekannter Präsenz~~ festgelegt am 22.12.2026 (4.3, Prüfwerte), unabhängig nachgerechnet.
  - Über den Winter mit 4.1 und 4.2 prüfen, ob 40 000 lx auch für das Tisch-Ziel passen.
  - Live-Test Gateway aus: Meldet HA beim Senden einen Fehler, und nach wie vielen Minuten ist der
    Rollladen `unavailable`? Geht `opening`/`closing` danach von selbst zurück? Sonst wartet die
    Automatik auf das Ende der Fahrt und zählt keinen Fehlversuch.
- ~~Warnung (4.4) mit Winkelsensor~~ und ~~Meldungen (4.4)~~ entschieden am 09.12.2026: Kontakt
  entscheidet über offen und zu, Winkel nur über die Stufe; Stufe, lange Öffnung, keine
  Wiederholung, Regen-Helfer, DWD, `tag`, Löschen, Dienstaufruf, `mode` und Pause siehe 4.4
  (Eingaben, Verhalten, „Für die Anleitung vormerken“, Prüfung).
- ~~Warnung (4.4), vor Etappe 6 klären~~ entschieden am 16.12.2026: Namen der Eingaben, Überlappung
  („ganz offen“ gewinnt), Zeit 0 min (eine Regel je Stufe), Regen ja/nein (Maximum der ersten
  `regen_stunden` Einträge, nur mm (geändert am 30.12.2026, siehe „Vorhersage ab welcher
  Stunde?“), Zeitraum und Schwelle als Eingaben, Prüfintervall als Auswahl), Regen-Helfer
  (Vergleich und Setzen über `timestamp`, ohne Wert trotzdem melden,
  neuer Helfer und Nur-Uhrzeit-Helfer in der Anleitung, Sekunden-Grenze entfällt), DWD (Wechsel
  aus `unknown`/`unavailable` zählt als Anstieg von 0, Einschlussliste `dwd_warnarten` nach
  EC_II-Code, Trigger sieht Attributänderungen), Weggehen (nur die letzte der gewählten
  Personen), Meldetexte (abgerundet, immer Minuten), Pflichteingaben und Fixture,
  `min_version: 2024.10.0`, Testgerüst, `slugify` ohne neue Abhängigkeit; siehe 4.4.
- ~~Live-Tests L5–L7~~ erledigt am 17.12.2026 (Nutzer, Entwicklerwerkzeuge):
  - **L5 `slugify`:** „Jörg’s Handy“ → `jorgs_handy`, „Jörg's Handy“ → `jorg_s_handy`,
    „Straße“ → `strasse`, wie erwartet. Die Werte sind Testfälle in `TestNachbau`.
  - **L6 Helfer:** `input_datetime.set_datetime` mit `timestamp: "{{ now().timestamp() }}"`
    behält die Nachkommastellen (z. B. `…616.983086`).
  - **L7 Vorhersage:** `weather.get_forecasts` (`hourly`) liefert `{<entität>: {forecast:
    [...]}}`; `datetime` in UTC als ISO-Text; der erste Eintrag beginnt zur vollen Stunde
    (laufende oder nächste); `precipitation` ist eine Zahl und kann ganzzahlig sein (`0`).
- ~~Warnung (4.4), Randfälle vom 16.12.2026~~ entschieden am 17.12.2026, siehe 4.4:
  Weggehen mit `not_to: [unknown, unavailable]`; `to_state` `None` → beim DWD Stufe 0, beim
  Weggehen keine Meldung; DWD-`to_state` `unavailable` → Stufe 0; erneute DWD-Meldung nach
  kurzem Ausfall oder Neuladen in Kauf genommen; gleich hohe Folgewarnung meldet nicht (in Kauf
  genommen); `regen_schwelle` ab 0,1, Winkel 0–180° in Schritten von 0,1, `winkelsensor`
  Startwert `""`; `regen_stunden | int`; `precipitation: null` zählt 0; zwei Personen zugleich
  harmlos; `dwd_warnarten: []` in der Anleitung; Lücken im Prüfplan und Testgerüst in Etappe 6
  umgesetzt (`docs/entwicklung.md`). Neu dazu: Ein Empfänger-Gerät, das es nicht mehr gibt, wird
  übersprungen; die Eingaben stehen in fünf Abschnitten.
- ~~Live-Test der Warnung (PR #12)~~ erledigt vom 18. bis 21.12.2026 (Nutzer, HA 2026.11,
  Android). Das Protokoll war vor und nach den Tests ohne Einträge. Bestanden:
  - **Import und Eingaben:** Import vom Zweig, Automation aktiviert. Nicht gesetzte Eingaben
    (`winkelsensor`, `dwd_warnstufe`) speichert HA nicht, es gelten die Startwerte.
  - **Dienstname:** Die `slugify`-Vorlage stimmt mit der `notify`-Aktion überein.
  - **Lange Öffnung:** Meldung nach der eingestellten Zeit. Neuladen nach 2 min ändert den
    Zeitpunkt nicht, Neuladen nach 7 min löst keine zweite Meldung aus.
  - **Winkel:** kleine Öffnung (10 min, Klammer „kleine Öffnung“), ganz offen (5 min, Klammer
    „ganz offen“).
  - **Überbrückung** (`winkel_ueberbrueckung` = 2): Bei einem kurzen Ausfall wartet die Meldung
    und kommt nach der Rückkehr mit Klammer. Bei einem längeren Ausfall kommt sie nach Ablauf
    „unbestimmt“, ohne Klammer. Ein Ausfall nach der Meldung löst keine zweite aus.
  - **Löschen** beim Schließen unter Android, jedes Mal.
  - **Abendkontrolle** pünktlich zur eingestellten Uhrzeit.
  - **Weggehen:** Geht die erste von zwei Personen, kommt keine Meldung. Geht die letzte, kommt
    eine Meldung mit Namen. Ein Wechsel `home` → `unknown` löst keinen Lauf aus.
  - **Regen ohne angesagten Regen:** Vorhersage abgerufen, nichts gesendet, Helfer unverändert.
  - **DWD** (Zustand von Hand gesetzt): Eine gewählte Art löst eine Meldung aus. Eine nicht
    gewählte Art mit höherer Stufe löst keine aus, eine sinkende Stufe ebenfalls nicht.
  - **Neustart:** Das Fenster wurde während des Neustarts geschlossen. Nach dem Start löst
    `unknown` → `off` den Auslöser „zu“ aus, die Meldung wird gelöscht.
  - Beobachtungen, in die Anleitung übernommen („Gut zu wissen“): Zeiten in Schritten von
    5 min; Auswertung zu jeder vollen Minute und bei jeder Änderung von Kontakt oder Winkel;
    Speichern oder Neuladen nach Ablauf der Zeit meldet diese Öffnung nicht mehr (Template-Trigger
    feuert nur beim Wechsel von falsch auf wahr); Bluetooth-Winkelsensoren werden bei ruhendem
    Fenster kurz „nicht verfügbar“; das Logbuch zeigt Sensoren mit Einheit nicht.
- Warnung (4.4), offen:
  - **L8 DWD.** Bei der nächsten echten Warnung am Sensor `…_current_warning_level`
    `warning_count` und je Warnung `_type`, `_level` und `_name` ablesen. Erwartet: `_type` und
    `_level` als Zahl, `_type` aus der Tabelle in 4.4. Nur diese Werte zurückmelden, ohne Region.
  - DWD nach einem Neustart: Ist der Sensor schon geladen, bevor die Automation ihre Trigger
    anhängt, gibt es kein Ereignis und keine Meldung (Annahme, UNBELEGT). Live-Test: Neustart bei
    aktiver gewählter Warnung, im Trace nachsehen; nur „Trace ja/nein, Meldung ja/nein“
    zurückmelden.
  - ~~**Regen mit angesagtem Regen**~~ erledigt am 21.12.2026 (Nutzer): Bei offenem Fenster kam
    genau eine Meldung, mit Klammer; der Helfer „Letzte Regenmeldung“ wurde gesetzt; im nächsten
    Prüfintervall kam keine zweite Meldung.
  - ~~**Vorhersage ab welcher Stunde?**~~ entschieden am 30.12.2026: Ja, die laufende Stunde kann
    fehlen, und das war eine Lücke (Regen jetzt, danach nichts angesagt: keine Meldung). Die
    Met.no-Integration lässt sie beim Abruf weg (Quelltext PyMetno 0.13.0, `range_start=1`), und
    `weather.get_forecasts` ergänzt sie nicht. Der Zustand der Entität kommt dagegen aus dem ersten
    Eintrag der Rohdaten von met.no. Dass dieser zur laufenden Stunde gehört, zeigt eine Stichprobe
    an einem Beispielort (29.12.2026, Abruf 44 Minuten nach der vollen Stunde: erster Eintrag =
    laufende Stunde). Eine erste (28.12.2026) lag kurz nach der vollen Stunde und unterschied die
    laufende nicht von der nächstgelegenen. Zugesichert ist das nicht. Regel: Einträge nach
    `datetime` auswählen, für eine fehlende laufende Stunde den Zustand nehmen (4.4).
  - ~~Live-Tests L1–L4~~ erledigt am 09.12.2026, Ergebnisse in Abschnitt 2 und 4.4: Kontakt
    schaltet bei 2,0° (L1, Startwert „ganz offen“ deshalb bis 90°); Kontakt nach Neustart von
    selbst zurück, kein Start-Auslöser nötig (L2); letzter Winkel bleibt bei ausgefallener
    Weitergabe stehen (L3, Anleitung); Ersetzen und Löschen per `tag` unter Android (L4).
  - Noch offener Live-Test (Nutzer, Skill `ha-testen`; nur Zustände und Zeiten zurückmelden,
    keine Entitäts-IDs):
    - **iOS: Ersetzen und Löschen per `tag`** (bisher kein Gerät vorhanden). Unter
      Einstellungen → Werkzeuge → Reiter Aktionen an ein iOS-Gerät eine Meldung mit
      `data: {tag: test}` senden, dann eine zweite mit demselben `tag` und anderem Text, dann
      `message: clear_notification` mit `tag: test`. Erwartet: Die zweite Meldung ersetzt die
      erste, das Löschen entfernt sie; eventuell nur, wenn die App kürzlich offen war.
- ~~Erforderliche Prüfungen auf dem Release-PR~~ entschieden: schließen und wieder öffnen (6.7)
- ~~`bump-minor-pre-major`~~ entschieden: `true` (6.3)

## 9. Etappen

0. **Nutzer, einmalig:** Repo `roof-window-blueprints` mit MIT-Lizenz anlegen, GitHub App freigeben, Einstellungen aus 6.7
   (die Pflichtprüfungen erst nach dem ersten CI-Lauf eintragen).
1. **Regeln zuerst (Claude Code, eigener PR):** `docs/ENTWURF.md`, `CLAUDE.md`,
   `.claude/settings.json`, die zwei Agenten, die vier Skills. Danach Claude Code neu starten,
   damit Regeln, Rechte und Agenten greifen.
2. **Grundgerüst:** `pyproject.toml` + `uv.lock`, `.yamllint`, `.gitattributes`, `.gitignore`,
   `.ha.env.example`, release-please-Konfiguration und Manifest, `scripts/check_version.py` und
   `scripts/ha_deploy.py`, `tests/conftest.py` mit den Grundprüfungen in `test_struktur.py`,
   Gerüste für README und CONTRIBUTING, Issue-Vorlage. Workflow-Inhalte als Text an den Nutzer,
   der sie anlegt.
3. Template-Blueprint 4.1 mit Tests
4. Template-Blueprint 4.2 mit Tests
5. Live-Prüfung (optional, 7.5)
6. Automations-Blueprint 4.4 (Warnung)
7. Automations-Blueprint 4.3 (Beschattung), in vier PRs 7a–7d (4.3, Umsetzung)
8. `docs/anleitung.md` und `docs/entwicklung.md`
9. Release 0.1.0: Release-PR mergen

Parallel beim Nutzer: Sensoren aus 4.1 und 4.2 über den Winter mit echten Werten laufen lassen und
prüfen – Uhrzeit, ab der die Sonne ins Fenster scheint; Abgleich der Umrechnung an einem klaren Tag.

## Anhang A: Bestehende Warn-Automation

Platzhalter: `binary_sensor.dachfenster_kontakt`, `person.DEIN_NAME`, `notify.mobile_app_DEIN_HANDY`,
`sensor.DEINE_REGION_current_warning_level`, `weather.forecast_home`

```yaml
alias: Dachfenster offen – Warnung
mode: single
max_exceeded: silent
triggers:
  - trigger: state
    entity_id: person.DEIN_NAME
    from: home
    id: weg
  - trigger: time
    at: "22:30:00"
    id: abend
  - trigger: numeric_state
    entity_id: sensor.DEINE_REGION_current_warning_level
    above: 0
    id: dwd
  - trigger: time_pattern
    minutes: /15
    id: regencheck
conditions:
  - condition: state
    entity_id: binary_sensor.dachfenster_kontakt
    state: "on"
actions:
  - choose:
      - conditions:
          - condition: trigger
            id: regencheck
        sequence:
          - action: weather.get_forecasts
            target:
              entity_id: weather.forecast_home
            data:
              type: hourly
            response_variable: vorhersage
          - variables:
              naechste: "{{ vorhersage['weather.forecast_home'].forecast[:2] }}"
              regen_kommt: >-
                {% set mm = (naechste | map(attribute='precipitation', default=0)
                             | map('float', 0) | list) + [0] %}
                {% set nass = naechste | map(attribute='condition')
                             | select('in', ['rainy', 'pouring', 'lightning-rainy',
                                             'hail', 'snowy-rainy'])
                             | list | count %}
                {{ (mm | max) > 0.1 or nass > 0 }}
          - condition: template
            value_template: "{{ regen_kommt }}"
          - action: notify.mobile_app_DEIN_HANDY
            data:
              title: "☔ Dachfenster ist offen"
              message: "In den nächsten zwei Stunden ist Regen angesagt."
              data:
                tag: dachfenster
                priority: high
                ttl: 0
                push:
                  interruption-level: time-sensitive
    default:
      - action: notify.mobile_app_DEIN_HANDY
        data:
          title: "🪟 Dachfenster ist offen"
          message: >-
            {% if trigger.id == 'weg' %}
              Du bist losgegangen, das Dachfenster steht noch offen.
            {% elif trigger.id == 'dwd' %}
              DWD: {{ state_attr(trigger.entity_id, 'warning_1_name') or 'Wetterwarnung' }}
              – und das Dachfenster ist offen.
            {% else %}
              Es ist spät und das Dachfenster ist noch offen.
            {% endif %}
          data:
            tag: dachfenster
            priority: high
            ttl: 0
            push:
              interruption-level: time-sensitive
```

```yaml
alias: Dachfenster zu – Meldung entfernen
mode: single
triggers:
  - trigger: state
    entity_id: binary_sensor.dachfenster_kontakt
    to: "off"
actions:
  - action: notify.mobile_app_DEIN_HANDY
    data:
      message: clear_notification
      data:
        tag: dachfenster
```
