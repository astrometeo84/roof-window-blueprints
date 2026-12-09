# ENTWURF – roof-window-blueprints

Stand: 09.12.2026 · Status: verbindliche Spezifikation, Änderungen nur per PR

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
  Akku über Solarzelle → **wenige Fahrten** (2–4 pro Tag unkritisch).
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
  - Nach einem WLAN-Neustart war das Gateway einmal offline und brauchte einen Neustart.
- Fensterkontakt: Shelly BLU Door/Window Mini ZB (SBDW-203C) über Zigbee2MQTT, `binary_sensor`,
  `on` = offen.
  - Derselbe Kontakt sendet zusätzlich über Bluetooth (BTHome) an eine zweite HA-Instanz. Die gibt
    die Drehung (Winkel in Grad) per MQTT weiter. Zigbee und Bluetooth laufen gleichzeitig.
  - Gemessene Drehung: geschlossen 0,0°, kleiner Spalt 4,4°, weit offen 23,5°.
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
| Stellschrauben (Schwellen, Maße, Grenzen, Zeiten) | Eingaben im Automations-Blueprint | in der Oberfläche änderbar; Helfer nur für Dashboard-Schalter und hausweite Zustände (4.3), dazu evtl. für interne Zustände, die einen Neustart überstehen müssen (Abschnitt 8) |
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

- `pv_leistung`: Leistungssensor der Module **dieser** Fläche, DC-Seite; W oder kW, Einheit automatisch erkennen
- `kwp`: Spitzenleistung genau dieser Module
- `performance_ratio`: Standard 0,8 (Verluste durch Wechselrichter, Wärme, Leitungen)
- `lux_pro_w_m2`: Standard 110

**Berechnung**

```
G  = P[kW] / (kWp · PR) · 1000      # Einstrahlung auf die Fläche in W/m²
lx = G · lux_pro_w_m2
```

Negative Werte (Rauschen in der Nacht) auf 0 setzen.

**Ausgabe**

- Zustand: Helligkeit in lx (Vorgabe des Nutzers: Schwellen in Helligkeit, nicht in Watt)
- Attribute: `einstrahlung_w_m2`, `pv_leistung_kw` (der verwendete Wert), `kwp`,
  `performance_ratio` (für die Live-Prüfung in 7.5)
- `unavailable`, wenn der PV-Sensor nicht verfügbar ist

**Testwerte**

| P | kWp | PR | erwartet |
|---|---|---|---|
| 4 kW bzw. 4000 W | 10 | 0,8 | 500 W/m², 55 000 lx |
| 0 W | 10 | 0,8 | 0 lx |
| −15 W | 10 | 0,8 | 0 lx |
| unavailable | 10 | 0,8 | unavailable |

**Größenordnung** (für Doku und Standardwerte): bedeckter Himmel grob unter 20 000 lx, direkte Sonne
auf der Fläche ab etwa 40 000 lx. Die Umrechnung ist eine Schätzung (etwa ±15 %).

**Grenzen (gehören in die Doku)**

- nur Module derselben Ebene; bei mehreren Dachseiten den Sensor der passenden Gruppe bzw. des MPP-Trackers
- DC-Leistung verwenden, nicht Einspeisung oder Wechselrichter-Ausgang
- Hinweis für Blueprint-Beschreibung und Anleitung: „Regelt der Wechselrichter ab (Nulleinspeisung
  oder Einspeisegrenze), liefert die PV weniger, als die Sonne hergäbe. E fällt dann zu niedrig aus.“
- Schnee oder Teilverschattung der Module verfälschen den Wert

### 4.3 Automations-Blueprint „Beschattung“

Neu gefasst am 29.11.2026, ergänzt am 04.12.2026 nach Tests am Gerät (nur Spezifikation, gebaut
wird in Etappe 7). Die früheren Varianten A/B/C und die feste `position_beschattung` entfallen.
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
| s_F, l_F | Glas-Unterkante entlang der Schräge, Glaslänge |
| y_F, b_F | linke Glaskante, Glasbreite |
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
| ΔT | T_außen − T_innen |
| d | Laibungstiefe: Abstand des Glases von der Innenfläche, senkrecht zur Schräge |
| E, G, P, T | Helligkeit (lx), Einstrahlung (W/m²), Leistung, Temperatur |

Großbuchstaben nur für A_f, A_s, P, G, E und T. Positionen in % wie in HA: 0 = zu, 100 = offen.

**Eingänge**

- `sun.sun` (h, A_s), Sensor aus 4.1 (θ), Sensor aus 4.2 (E)
- Raumtemperatur T_innen, Außentemperatur T_außen (eigener Sensor im Schatten)
- Präsenz als `binary_sensor`: „Raum belegt“ und „Schreibtisch belegt“. Wie sie aus
  Präsenzsensor und Leistungssensor entstehen, klärt ein eigenes Arbeitspaket.
- Dashboard-Schalter „Fleck-Regel“ und „Automatik Dachfenster“
- Hausweit, dieselben Helfer wie für CA v2: Pause-Helfer (`input_boolean`, an = pausiert),
  Nachtmodus-Helfer (`input_boolean`), Öffnungszeit (`input_datetime`, nur Uhrzeit)
- Rollladen (`cover`) mit seiner Position
- Fensterkontakt (derselbe Kontakt wie in 4.4): `binary_sensor`, an = offen, Geräteklasse `window`
  oder `door`. Zigbee2MQTT legt Kontakte als `door` an
  ([`homeassistant.ts`](https://github.com/Koenkk/zigbee2mqtt/blob/master/lib/extension/homeassistant.ts):
  `contact: {device_class: "door"}`); bei beiden Klassen heißt `on` offen
  ([HA-Doku](https://www.home-assistant.io/integrations/binary_sensor/)).

**1. Sonne auf dem Glas?**

h > 0 und cos θ > 0 und E ≥ 40 000 lx, mit Verzögerung ein 10 min / aus 30 min.
Nein → Ziel 100 % (offen).

Bei h ≤ 0 oder cos θ ≤ 0 trifft kein Strahl das Glas: p_Fleck = 100 und p_Hitze = 100, auch während
der Verzögerung.

**2. Modus kalt / warm** mit ΔT = T_außen − T_innen

- warm, wenn ΔT > 5 K oder (T_außen > 28 °C und T_innen > 23 °C)
- zurück zu kalt, wenn ΔT < 3 K und (T_außen < 27 °C oder T_innen < 22 °C)
- Jeder Modus gilt mindestens 30 min. Keine weitere Notgrenze.

**3. Fleck-Regel** (kalt und warm), nur bei Präsenz und Schalter „Fleck-Regel“ an, sonst
p_Fleck = 100.

- Boden-Ziel bei „Raum belegt“: Fleck am Boden höchstens bis x_max, untere Grenze p_min.
- Tisch-Ziel bei „Schreibtisch belegt“: kein Strahl auf den Tisch (Rechteck x_S … x_S + t_S,
  y_S … y_S + b_S auf Höhe z_S), darf bis 0 %.
- p_Fleck = kleinster Wert der aktiven Ziele.

Rechnung je Glasstreifen s (s_F … s_F + l_F):

```
z   = z_K + s · sin β
x   = s · cos β
x_T = x + (z − z_Ziel) · cos Δ / tan h
y_T = y − (z − z_Ziel) · sin Δ / tan h      für y = y_F … y_F + b_F
```

Alles ist linear in s, die Treffer auf dem Ziel bilden ein Intervall. Der Rollladen kommt von
oben und deckt bis zum untersten Treffer ab:

```
p_Fleck = 100 · (s_Treffer − s_F) / l_F     auf 0 … 100 begrenzt (Boden-Ziel: p_min … 100)
```

Ohne Treffer ist p = 100. Boden-Ziel: z_Ziel = 0, Fläche x ≥ x_max über die ganze Raumbreite.

Laibung: Das Glas liegt d = 20–30 cm hinter der Innenfläche. Der Fleck fällt dadurch um
d · (cos β / tan h − sin β) tiefer in den Raum als gerechnet (Sonne von vorn, Δ = 0°). Bei β = 40°
und d = 30 cm sind das bei h = 18° gut 0,5 m, bei h = 10° rund 1,1 m. Die Anleitung empfiehlt
deshalb einen Rand um den Tisch.

**4. Hitze-Regel** (nur warm)

```
k       = (cos θ − cos θ_auf) / (cos θ_zu − cos θ_auf)    auf 0 … 1 begrenzt
p_Hitze = 100 − (100 − p_unten) · k
```

θ_auf = 60°, θ_zu = 20°; p_unten = p_min bei „Raum belegt“, sonst 0 %.

**5. Ziel**

- keine Sonne → 100; kalt → p_Fleck; warm → min(p_Fleck, p_Hitze).
- Glasanteil g in die Motorposition umrechnen (Glas-Kalibrierung wie bei CA v2):
  p_Motor = Aufsetzpunkt + g · (Glas-Endpunkt − Aufsetzpunkt). 100 % und 0 % bleiben Endlagen.
  **Abweichung von CA v2:** Dort fährt die Beschattung bei 0 % Glas nur bis zum Aufsetzpunkt und
  bei 100 % Glas bis zum Glas-Endpunkt, und die Mindestposition begrenzt die Motorposition. Hier
  begrenzt p_min den Glasanteil vor der Umrechnung.

**6. Ausführung** in dieser Reihenfolge

1. **Pausiert**, wenn der Pause-Helfer an ist oder der Schalter „Automatik Dachfenster“ aus:
   keine Fahrt, auch kein Hitzeschutz. Ende der Pause wie CA v2: Nachtmodus nachholen,
   Beschattung neu bewerten, verpasstes Morgen-Öffnen nicht nachholen. Fiel das Morgen-Öffnen in
   die Pause, bleibt der Rollladen zu, bis ihn jemand von Hand öffnet. Dieses Öffnen zählt als
   Morgen-Öffnen, nicht als Handbedienung. Seine Position gilt als neuer Bezug (Schritt 5), und die
   Automatik übernimmt wieder. Steht der Rollladen am Ende einer Pause nach der Öffnungszeit schon
   über 5 %, gilt das Morgen-Öffnen als erfolgt.
2. **Rollladen nicht verfügbar** (`unavailable` oder `unknown`): keine Fahrt, keine Prüfung auf
   Handbedienung. Nach der Rückkehr dieselbe Wartezeit wie in Schritt 5, dann normal weiter:
   Handbedienung prüfen, verpasste Fahrten nachholen.
3. **Fenster offen:** keine Fahrt, nach dem Schließen nachholen (VELUX: Rollladen nur bei
   geschlossenem Fenster bedienen). **Abweichung von CA v2:** Dort fährt der Rollladen beim Öffnen
   des Fensters hoch und danach zurück.
4. **Nachtmodus an:** zu (0 %), mit Vorrang vor der Handbedienung. Öffnen nur nach dem
   Morgen-Öffnen zur Öffnungszeit (nicht während der Pause aus Schritt 1) und vor Sonnenuntergang,
   sonst bleibt der Rollladen stehen. War zur Öffnungszeit nur der Nachtmodus noch an, das Fenster offen
   oder der Rollladen nicht verfügbar, wird das Öffnen nachgeholt; nach einer Pause aus
   Schritt 1 gilt die Regel dort. CA v2 hat eine ähnliche Grenze wie den Sonnenuntergang nur beim
   Öffnen nach dem Ende des Nachtmodus und bei Bewegung.
5. **Handbedienung**, gemessen als Abweichung der Position vom letzten Befehl der Automatik.
   Geprüft wird erst, wenn der Rollladen steht und seit dem letzten Befehl der Automatik
   mindestens 60 s vergangen sind (Wartezeit, einstellbar). Grund: Über KIG 300 und
   HomeKit-Controller meldet HA die Position erst am Ende der Fahrt, bei einer ganzen Fahrt nach
   bis zu 43 s (Messwerte in Abschnitt 2).
   - unter 5 %: Toleranz, nichts
   - 5–20 %: kurze Pause, bis der Raum 30 min leer ist, höchstens 2 h
   - über 20 %: lange Pause, bis der Raum 30 min leer ist, spätestens bis zur nächsten Öffnungszeit

   Während einer solchen Handpause fährt die Automatik nicht, nur der Nachtmodus schließt. Jede
   Handpause endet spätestens zur Öffnungszeit, und das Morgen-Öffnen läuft normal.

   **Bezug nach einer Pause:** Endet eine Handpause oder die Pause aus Schritt 1, gilt die aktuelle
   Position als neuer Bezug. Das gilt auch, solange es noch keinen letzten Befehl gibt. Ist
   der Rollladen am Pausenende nicht verfügbar oder fährt er, gilt die erste Position nach Rückkehr
   und Wartezeit als neuer Bezug. War er nicht verfügbar, ohne dass dabei eine Pause endete
   (Schritt 2), wird weiter mit dem letzten Befehl verglichen.

   **Abweichung von CA v2:** Dort zählt die Abweichung vom berechneten Sollwert, und bei 5–20 %
   wird normal nachgeführt. Hier nicht, weil eine Korrektur von Hand um 10–20 % sonst gleich
   wieder zurückgefahren würde. Über 20 % ruht CA v2 bis zum Ende der laufenden Beschattung; hier
   enden die Pausen, wenn der Raum leer ist, oder nach der genannten Höchstdauer.
6. **Fahrt-Filter:** Änderung ≥ 10 %, Abstand ≥ 20 min; Schließen für den belegten Tisch schon
   nach 5 min; 100 % und 0 % immer anfahren.
7. `cover.set_cover_position`

**Eingaben** (alle Zahlen sind Startwerte, im Blueprint einstellbar)

| Bereich | Startwerte |
|---|---|
| Sonne | ab 40 000 lx · ein 10 min · aus 30 min |
| Modus | ΔT 5 / 3 K · T_außen 28 / 27 °C · T_innen 23 / 22 °C · mind. 30 min |
| Hitze | θ_auf 60° · θ_zu 20° · p_min 20 % · Raum leer: bis 0 % |
| Fleck | x_max · Schreibtisch x_S, y_S, t_S, b_S, z_S |
| Fenster (Messwerte) | z_K, s_F, y_F, l_F, b_F · Aufsetzpunkt und Glas-Endpunkt |
| Fahrten | Änderung 10 % · Abstand 20 min, Schließen für Tisch 5 min · 100 % und 0 % immer |
| Hand | Wartezeit nach Befehl 60 s · Toleranz 5 % · kurze Pause ab 5 %, bis Raum 30 min leer, höchstens 2 h · lange Pause über 20 %, bis Raum 30 min leer, spätestens zur Öffnungszeit |

**Spätere Optionen:** Tageshöchsttemperatur aus der Vorhersage statt der aktuellen
Außentemperatur; Eingabe für die Laibungstiefe; Korrektur bei Handbedienung als Versatz mitführen
(braucht einen Speicher-Helfer); Warnung, wenn der Rollladen länger nicht verfügbar ist (Gateway
offline).

**Prüfwerte** (Beispielmaße: β 40°, z_K 1,0 m, s_F 0,3 m, l_F 1,18 m, y_F 1,0 m, b_F 0,94 m; Tisch
x_S 2,0 m, t_S 0,8 m, y_S 0,6 m, b_S 1,6 m, z_S 0,75 m; Ergebnis auf 0,1 genau)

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

Bei der Kalibrierung ist der Eingang 66,5 % gerundet. Rechnet man mit dem ungerundeten Tischwert
weiter, ergibt sich 63,8 %.

### 4.4 Automations-Blueprint „Dachfenster offen – Warnung“

Grundlage ist die bestehende Automation in Anhang A. Daraus einen Blueprint machen, beide Teile
(Warnen und Meldung entfernen) in einem.

Vorbild für Empfänger, Meldung bei langer Öffnung und Verzicht auf Wiederholung ist Cover
Automation v2: [`automations/cover_automation_v2.yaml`](https://github.com/TheRealSimon42/ha-blueprints/blob/main/automations/cover_automation_v2.yaml),
Eingaben im Abschnitt `notification_section`, Zweige `window_open_long`, `window_tilted_long` und
`window_closed` (Stand 09.12.2026). Übernommen wird nur das Prinzip, kein Code. CA v2 liest
„gekippt“ aus dem Zustand des Fenstersensors; hier kommt die Stufe aus dem Winkelsensor.

**Eingaben**

- Fensterkontakt (`binary_sensor`, `on` = offen)
- Winkelsensor (`sensor`, Grad), optional. Ohne ihn arbeitet der Blueprint nur mit dem
  Fensterkontakt.
- Nur wenn ein Winkelsensor gewählt ist (Startwerte aus den Messwerten in Abschnitt 2:
  0,0° / 4,4° / 23,5°):
  - Winkel für „geschlossen“: bis 1°
  - Bereich „kleine Öffnung“ (von–bis): 2–12°
  - Bereich „ganz offen“ (von–bis): 15–35°
- Person(en): Auslöser, wenn eine das Zuhause verlässt (Variante „letzte Person geht“ über `zone.home` prüfen)
- Wetter-Entität mit stündlicher Vorhersage (Met.no); Vorhersagezeitraum 2 h, Regenschwelle 0,1 mm
- DWD-Warnstufe (optional). Achtung: reagiert auf jede Warnung, auch Frost und Hitze → optionaler Filter nach Warnart
- Uhrzeit Abendkontrolle (22:30), Prüfintervall Regen (15 min)
- Meldung bei langer Öffnung, Minuten einstellbar, Startwerte wie CA v2:
  - nach 45 min „ganz offen“, ohne Winkelsensor „offen“
  - nach 60 min „kleine Öffnung“ (nur mit Winkelsensor)
- Empfänger: Geräte mit der Companion-App (Geräteauswahl, gefiltert auf die Integration
  `mobile_app`, mehrere möglich), wie CA v2. Ersetzt den festen Benachrichtigungsdienst aus
  Anhang A.

**Verhalten**

- Bedingung für jede Meldung: Kontakt offen (gilt nicht für das Löschen beim Schließen)
- Auslöser: Weggehen, Abendkontrolle, DWD-Warnung, Regenprüfung und lange Öffnung; dazu das
  Schließen, das nur die Meldung löscht
- Lange Öffnung wie CA v2: Ohne Winkelsensor meldet der Blueprint, wenn der Kontakt seit 45 min
  offen ist. Mit Winkelsensor gilt die Zeit je Stufe: 45 min „ganz offen“, 60 min „kleine Öffnung“.
- **Keine Wiederholung**, wie CA v2: Jeder Auslöser meldet einmal. Die Regenprüfung läuft alle
  15 min, meldet aber je Öffnung höchstens einmal. Anders als Anhang A, wo sie bei jeder Prüfung
  erneut meldet.
- Alle Meldungen des Fensters tragen denselben `tag`; eine neuere ersetzt die ältere auf dem Gerät.
  Priorität hoch, iOS `time-sensitive`.
- Kontakt geht auf `off` → `clear_notification` mit diesem `tag` an alle gewählten Geräte
- Ist ein Winkelsensor gewählt, nennt die Meldung die Stufe: „kleine Öffnung“ oder „ganz offen“.

**Bewusst nicht aus CA v2 übernommen**

- Schlafmodus-Helfer (dort unterdrückt ein `input_boolean` die Meldungen): nicht gewünscht.
- Knopf „Rollladen schließen“ in der Meldung: Der VELUX-Rollladen wird nach Herstellerempfehlung
  nur bei geschlossenem Fenster bedient (Abschnitt 2, 4.3), die Meldung kommt aber gerade bei
  offenem Fenster.

**Spätere Option:** Regensensor. Bei Regen und offenem Fenster „Bitte schließen“, abhängig von der
Stufe.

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
Bei Automations-Blueprints ist es nach dem Quelltext vermutlich ähnlich
(Annahme, Gegenprobe in Etappe 6). Vorlagen wertet `check_config` gar nicht aus. Die eigentliche
Sicherung sind deshalb die Tests (`tests/test_struktur.py`, `tests/test_vorlagen.py`).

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
- Empfänger der Meldungen (4.4): Geräteauswahl entschieden; wie daraus der Dienstaufruf wird,
  steht unter „Meldungen (4.4)“ weiter unten
- `device_class` und Einheiten: `illuminance` (lx), `irradiance` (W/m²)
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
- Beschattung (4.3), vor Etappe 7 klären:
  - Präsenz „Raum belegt“ und „Schreibtisch belegt“ aus Präsenz- und Leistungssensor: eigenes
    Arbeitspaket
  - Wo stehen letzter Befehl (Position, Zeitpunkt), Modus, Handpause und „Morgen-Öffnen heute
    erfolgt“, sodass sie einen HA-Neustart überstehen (Helfer)?
  - Geht ein Befehl verloren, weil das Gateway ausfällt, sieht die Abweichung danach wie
    Handbedienung aus, weil weiter mit dem letzten Befehl verglichen wird. Wie unterscheiden?
  - Woran erkennt man, dass der Rollladen steht: Meldet HomeKit-Controller `opening`/`closing`?
  - β und A_f aus den Attributen `neigung` und `azimut` des Sensors aus 4.1 oder als Eingaben?
  - Verhalten, wenn Helligkeit, Temperatur, Präsenz oder Fensterkontakt nicht verfügbar sind
  - Prüfwerte für Modus, Fahrt-Filter und Endlagen der Kalibrierung
  - Startmodus (kalt oder warm) nach einem Neustart
  - Was ruht in der Wartezeit: nur die Prüfung auf Handbedienung oder auch Fahrten?
  - Fahrt-Filter: Änderung gegenüber der Position oder dem letzten Befehl, als Glasanteil oder
    Motorposition?
  - Welche Eingaben sind Pflicht ohne Startwert (Maße, x_max, Kalibrierung)?
  - Reicht der Akku des Solar-Rollladens für die Zahl der Fahrten?
  - Soll die Tisch-Regel auch unter 40 000 lx greifen?
  - Nachts von Hand geöffnet: Schließt der Nachtmodus sofort wieder?
  - Raum schon 30 min leer (Bedienung per App): Endet die Handpause sofort?
  - Hebt „100 % und 0 % immer“ auch den Abstand von 20 min auf?
  - ~~Reicht die Wartezeit von 60 s auch für die Öffnungsfahrt?~~ geklärt: ja. Die längste Fahrt
    dauerte per Skript 37,6 s (0 % → 100 %), von Hand ab Tastendruck gemessen 43 s (100 % → 0 %)
    (Abschnitt 2).
  - ~~Genauigkeit nach Teilfahrten~~ geklärt für die gemeldete Position: Der Rollladen meldet genau die
    befohlene Position (Abschnitt 2). Wo der Behang wirklich steht, zeigt das Ausmessen der
    Glas-Kalibrierung.
  - Dauert eine Fahrt bei Kälte oder schwachem Akku länger als die Wartezeit, sieht die alte Position
    wie Handbedienung aus. Im Winter eine ganze Fahrt nachmessen.
  - Während einer Fahrt von Hand meldet HA bis zu 43 s lang noch die alte Position: Wie verhindert die
    Automatik, dass sie in dieser Zeit einen eigenen Befehl sendet?
  - Erneute Verstellung während einer Handpause: Beginnt die Zeit neu, wird aus der kurzen eine lange
    Pause?
  - Handpause und Pause-Helfer gleichzeitig: Läuft die Handpause danach weiter?
  - „Vor Sonnenuntergang“ (Schritt 4) darf im Winter das Öffnen vor Sonnenaufgang nicht verhindern,
    also nicht einfach `above_horizon` abfragen.
  - Ist der Rollladen am Pausenende nicht verfügbar oder fährt er: Entscheidet die erste Position nach
    Rückkehr und Wartezeit auch, ob das Morgen-Öffnen als erfolgt gilt (über 5 %)?
  - Ab welcher Position zählt das Öffnen von Hand nach einem verpassten Morgen-Öffnen (Schritt 1):
    ebenfalls über 5 %?
  - Steht das Morgen-Öffnen noch aus (Fenster offen, Nachtmodus an oder Rollladen nicht verfügbar) und
    beginnt erst danach eine Pause aus Schritt 1: Wird es nach der Pause nachgeholt oder gilt es als
    verpasst?
  - Läuft Home Assistant zur Öffnungszeit nicht (Neustart, Update): Wird das Morgen-Öffnen nachgeholt?
  - Laibung: Der nötige Rand hängt von h und Δ ab (β = 40°, d = 30 cm, Δ = 0°: rund 1,1 m bei h = 10°,
    fast 0 bei h = 50°, darüber leicht negativ). Reicht ein fester Rand, oder kommt die Laibungstiefe
    gleich als Eingabe in die Rechnung? Bei schräger Sonne verschiebt sich der Fleck auch seitlich um
    d · cos β · sin Δ / tan h.
  - Steht der Rollladen schon auf 0 % oder 100 %: Wie verhindert die Automatik, dass „100 % und 0 %
    immer“ und der Nachtmodus bei jeder Auswertung denselben Befehl erneut senden (Akku, Beginn der
    Wartezeit)?
  - Prüfwerte für h ≤ 0, cos θ ≤ 0 und die beiden Minima (Boden- und Tisch-Ziel, p_Fleck und p_Hitze)
  - Boden-Ziel „über die ganze Raumbreite“: Die Raumbreite ist keine Eingabe. Strahlen mit y_T
    außerhalb des Raums treffen die Seitenwand, nicht den Boden. Zählen sie als Treffer (der
    Rollladen schließt dann mehr als nötig), oder braucht es eine Eingabe für die Raumbreite? Die
    linke Wand (y_T < 0) ist ohne Eingabe erkennbar, nur die rechte braucht die Raumbreite.
  - Ebenso die Raumtiefe (Rückwand oder Gegenschräge): Ein Strahl auf die Wand zählt beim
    Boden-Ziel als Treffer. Das ist die vorsichtige Richtung, ist aber nicht festgelegt.
  - Sonne seitlich von hinten bei hoher Sonne (cos Δ < 0, cos θ > 0): Der Fleck fällt Richtung
    Kniestock, x_T kann kleiner als 0 werden (der Strahl trifft die Kniestockwand; z. B. β = 40°,
    h = 60°, Δ = 180°: x_T an der Glas-Unterkante −0,46 m). Für Boden- und Tisch-Ziel ohne Folgen,
    solange x_max > 0 und x_S > 0; als Mindestwert im Selektor? Ohne Prüfwert.
  - Glasstreifen unterhalb der Zielhöhe (z_K + s · sin β ≤ z_S, z. B. niedriger Kniestock): Dann
    ist z − z_Ziel ≤ 0, und die Formel rechnet rückwärts. Festlegen, dass ein solcher Streifen den
    Tisch nicht trifft.
  - Boden- und Tisch-Ziel zugleich: Der Tisch beschattet einen Teil des Bodens, gerechnet wird
    trotzdem mit dem ganzen Boden. Schließt eher zu viel, also unkritisch.
  - Sonderfall cos θ ≤ 0 (4.3, Schritt 1): auf vier Stellen gerundet verglichen wie
    `sonne_trifft_flaeche` in 4.1 oder ungerundet?
- Warnung (4.4) mit Winkelsensor, vor Etappe 6 klären:
  - Kontakt und Winkel widersprechen sich (Kontakt zu, Winkel offen oder umgekehrt): Was gilt?
    Ein kurzer Widerspruch ist normal (Drehung 0,0–0,2 s vor dem Kontakt, Abschnitt 2). Ab welcher
    Dauer zählt er?
  - Gilt „Bedingung für jede Meldung: Kontakt offen“ mit Winkelsensor unverändert, oder reicht auch
    ein Winkel in „kleine Öffnung“ oder „ganz offen“? Ebenso für `clear_notification`.
  - Der Winkel liegt zwischen den Bereichen („geschlossen“, „kleine Öffnung“, „ganz offen“) oder
    außerhalb aller Bereiche: Was gilt, und welche Stufe nennt die Meldung?
  - Gehören die Grenzen zum Bereich (z. B. genau 1°, 2°, 12°, 15°, 35°)?
  - Negative Winkel: BTHome überträgt die Drehung mit Vorzeichen (Auflösung 0,1°). Gilt z. B.
    −0,5° als „geschlossen“, oder ist „bis 1°“ als Betrag gemeint?
  - Der Winkelsensor ist nicht verfügbar (`unavailable` oder `unknown`, z. B. zweite Instanz oder
    MQTT weg): Was gilt? Ebenso für andere Zustände, die keine Zahl sind (leer, Text).
  - Veralteter Winkel: Ohne `expire_after` oder `availability` kann der MQTT-Sensor den letzten Wert
    behalten, statt `unavailable` zu werden. Achtet der Blueprint auf das Alter des Werts, oder ist
    das Sache der MQTT-Konfiguration und der Anleitung?
  - Neustart des Haupt-HA: Ohne Retain ist der Winkel `unknown`, bis sich das Fenster bewegt. Was
    nennt eine Meldung in dieser Zeit?
  - Weg der Weitergabe (Statestream, eigene Automation oder MQTT-Discovery; mit oder ohne Retain):
    Davon hängt ab, ob Einheit, `unavailable` und der letzte Wert im Haupt-HA ankommen. Festhalten,
    Live-Test.
  - Reihenfolge: Der Winkel kam gemessen vor dem Kontakt, garantiert ist das nicht. Kommt der
    Kontakt zuerst, ist der Winkel noch der alte. Wird die Stufe erst beim Senden gelesen, braucht
    die Meldung eine kurze Wartezeit?
  - Die Stufe ändert sich, während die Meldung steht: mit demselben `tag` neu senden, oder gilt die
    Stufe zum Zeitpunkt der Meldung?
  - Eingaben passen nicht zusammen (von > bis, Bereiche überlappen): Ein Blueprint kann Eingaben
    nicht gegeneinander prüfen. Was gilt, und meldet der Blueprint das?
  - Einheit: HA hat keine Geräteklasse für Winkel, der Selektor kann nur nach `domain: sensor`
    filtern, und nach MQTT kann die Einheit fehlen. Prüft der Blueprint `unit_of_measurement`,
    oder steht das nur in der Anleitung?
  - Eingaben nur sichtbar, wenn ein Winkelsensor gewählt ist (`visible`, laut Doku ab HA 2026.11,
    dann `min_version: 2026.11.0`), oder in einem zugeklappten Abschnitt, der immer sichtbar ist?
  - Namen und Anzahl der Winkel-Eingaben (je zwei Zahlen für „von“ und „bis“, also fünf) vor
    Etappe 6 festlegen; eine spätere Änderung bricht Einrichtungen (`feat!:`).
  - Schwingstellung (GPU): Welchen Winkel und welchen Kontaktzustand meldet sie, und in welchen
    Bereich fällt sie?
  - Der Nullpunkt verschiebt sich (Batteriewechsel, Kalibrierung, mit der Zeit), z. B. auf 1,5°
    bei geschlossenem Fenster: Hinweis in der Anleitung, die Werte nach dem Einbau zu messen?
  - Spätere Option Regensensor: Beim Öffnen durchläuft der Winkel „kleine Öffnung“. Braucht eine
    Regel nach Stufe eine Wartezeit (`for:`), und beginnt sie nach einem Neustart neu?
  - Soll die Beschattung (4.3, „nur bei geschlossenem Fenster fahren“) den Winkel ebenfalls nutzen?
- Meldungen (4.4), vor Etappe 6 klären:
  - Wie merkt sich die Regenprüfung ohne Helfer, dass sie in dieser Öffnung schon gemeldet hat?
    Oder doch mit Helfer (Abschnitt 3 erlaubt Helfer für interne Zustände, die einen Neustart
    überstehen müssen)? `last_triggered` taugt nicht: ein Wert je Automation, gesetzt bei jedem
    Lauf über die oberste Bedingung hinaus, auch durch Weggehen, Abend und Schließen, und er
    übersteht einen Neustart.
  - Was ist „eine Öffnung“: vom Öffnen bis zum Schließen laut Kontakt? Beginnt mit dem Winkelsensor
    bei einem Stufenwechsel eine neue? Kurzes Zu und wieder Auf (Kontakt flattert): neue Öffnung?
    CA v2 entprellt das Schließen mit `for:` 2 s; beginnt eine solche Wartezeit nach einem
    Neustart neu? Ist der Kontakt bei offenem Fenster kurz `unavailable` (Zigbee-Aussetzer) und
    kehrt zu `on` zurück, beginnt die lange Öffnung neu: zweite Meldung in derselben Öffnung?
  - Lange Öffnung nach einem Neustart oder Neuladen: Eine Wartezeit mit `for:` beginnt dann neu
    (HA-Doku, State-Trigger). Beim Neuladen ändert sich der Zustand eines schon offenen Fensters
    danach nicht mehr. Annahme, nicht belegt: Nach einem Neustart kann der Kontakt über
    Zigbee2MQTT erst `unknown` oder `unavailable` sein und dann auf `on` wechseln, dann beginnen
    die 45 min neu. Meldet der Blueprint in dieser Öffnung gar nicht mehr, später oder sofort?
    Live-Test.
  - Lange Öffnung mit Winkelsensor: Der Winkel ändert sich in Schritten von 0,1°, ein `for:` auf
    den Zustand des Sensors begänne bei jeder Änderung neu. Ein `numeric_state`-Trigger mit
    `above`/`below` und `for:` hält laut Doku Werte innerhalb der Grenzen aus; ob Änderungen
    innerhalb der Grenzen die Zeit neu starten, sagt sie nicht ausdrücklich. Woran hängt die Zeit
    je Stufe?
  - „Jeder Auslöser meldet einmal“: je Ereignis oder je Öffnung? Bleibt das Fenster über Nacht
    offen, meldet die Abendkontrolle am nächsten Tag wieder? Geht jemand, kommt zurück und geht
    erneut: zweite Meldung? Steigt die DWD-Stufe von 1 auf 3, löst `numeric_state` mit
    `above: 0` nicht neu aus: gewollt?
  - Stufenwechsel (ganz offen ↔ kleine Öffnung): Beginnt die Zeit der neuen Stufe ab dem Wechsel
    (so CA v2, dort `for:` je Zustand), und meldet dann jede Stufe je einmal? Zusammen mit dem
    Punkt „Die Stufe ändert sich, während die Meldung steht“ unter „Warnung (4.4) mit
    Winkelsensor“ entscheiden.
  - Bereich der Minuten-Eingaben (min, max, Schrittweite; CA v2: 5–240 und 5–480): Gibt es „aus“
    (0 oder leer)?
  - Meldetext für die lange Öffnung festlegen (Anhang A hat Texte nur für Weggehen, DWD, Abend und
    Regen); `ttl: 0` aus Anhang A übernehmen?
  - Regenschwelle: Anhang A vergleicht mit `> 0.1`, genau 0,1 mm löst nicht aus. `>` oder `≥`?
  - Wie wird das Verhalten getestet? Die Tests rendern nur Jinja-Vorlagen. Vorschlag: Stufe,
    Regen ja/nein, Meldetext und Dienstname als Jinja-Test; Selektor, Startwerte und `mode` als
    Struktur-Test; keine Wiederholung, „je Öffnung“ und Ersetzen per `tag` nur als Live-Test
    (Skill `ha-testen`). Ein HA-Testgerüst wäre eine neue Abhängigkeit.
  - CI-Fixture: Die Instanz in `tests/fixtures/automations.yaml` braucht für die Geräteauswahl
    Geräte, in der CI gibt es keine `mobile_app`-Geräte. Hängt an „Keine Geräte gewählt“.
  - Winkel zwischen den Bereichen, außerhalb oder nicht verfügbar: Welche Zeit gilt für die lange
    Öffnung, die 45 min für „offen“ ohne Winkelsensor?
  - Dienstaufruf zur Geräteauswahl: CA v2 bildet `notify.mobile_app_<Gerätename>` aus dem Namen
    des Geräts. Laut Quelltext ändert Umbenennen in HA nur `name_by_user`, Name und Dienst
    bleiben; Umbenennen in der App ändert beides. Offen: zwei Geräte mit gleichem Namen, und CA v2
    rechnet `"mobile_app_" + slugify(name)`, HA `slugify("mobile_app_" + name)`. Gibt es ein
    belastbareres Muster, das `tag`, `clear_notification` und die iOS-Daten weiterhin erlaubt?
  - Fehlt der Dienst eines gewählten Geräts (Companion-App entfernt, Gerät ohne Namen), bricht
    der Lauf ab, und die übrigen Geräte bekommen nichts? CA v2 setzt `continue_on_error: true`;
    ob das einen fehlenden Dienst abfängt, ist nicht nachgelesen.
  - Wird ein Gerät aus der Auswahl entfernt, während eine Meldung steht, löscht
    `clear_notification` sie dort nicht mehr (höchstens Anleitung).
  - Keine Geräte gewählt: Pflichteingabe, oder wie CA v2 „leer = keine Meldungen“?
  - Der `tag` muss je Fenster eindeutig sein, sonst stören sich zwei Instanzen. CA v2 leitet ihn
    aus der Entitäts-ID des Sensors ab, Anhang A nutzt fest `dachfenster`. Woraus hier?
  - Gemeinsamer `tag`: Eine spätere Meldung (z. B. lange Öffnung) ersetzt eine frühere mit anderem
    Grund (z. B. Regen). Nennt die neue nur ihren eigenen Grund oder alle bisherigen?
  - Ersetzen per `tag` und `clear_notification`: auf Android und iOS gleich? Live-Test.
  - Fenster wird geschlossen, während HA nicht läuft: `clear_notification` fehlt, die Meldung
    bleibt auf dem Gerät stehen. Beim Start nachholen?
  - Zwei Auslöser zugleich (z. B. Abendkontrolle und Regenprüfung um 22:30): Anhang A läuft mit
    `mode: single` und `max_exceeded: silent`, der zweite Lauf fiele weg. Ohne Wiederholung fehlt
    dann dessen Meldung. Welcher Modus (CA v2: `parallel`)? Wettlauf zwischen Warnen und Löschen:
    Mit `single` fällt das Schließen weg, solange ein Warnlauf läuft (z. B. während
    `weather.get_forecasts`), und `clear_notification` fehlt. Mit `parallel` kann ein Warnlauf,
    der den Kontakt noch offen gelesen hat, seine Meldung nach dem Löschen senden; sie bleibt
    stehen.
  - Hausweiter Pause-Helfer (Abschnitt 3): In CA v2 sperrt die Pause die Meldungen bei langer
    Öffnung, das Löschen beim Schließen aber nicht. Gilt das für die Warnung ebenfalls, oder warnt
    sie immer?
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
7. Automations-Blueprint 4.3 (Beschattung)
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
