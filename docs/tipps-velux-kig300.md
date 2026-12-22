# Tipps: VELUX KIG 300 mit Home Assistant

Erfahrungen aus der Installation eines VELUX App Control **KIG 300** mit einem
Solar-Rollladen **SSL** (io-homecontrol) an einem manuellen Dachfenster. Ziel:
eine `cover`-Entität mit Position in Home Assistant, die sich für die Blueprints
dieses Repos eignet.

> Stand: Dezember 2026. Getestet mit einem einzelnen Rollladen und
> Fernbedienung. Andere Setups können sich anders verhalten.

## Kurzfassung

- Weg: Rollladen per io-homecontrol am KIG 300 → KIG 300 über die Integration
  **HomeKit Controller** in Home Assistant. Die Integration „Velux“ (KLF 200)
  unterstützt den KIG 300 nicht.
- Ergebnis: `cover`-Entität mit Position, `cover.set_cover_position` funktioniert,
  **100 % = offen, 0 % = zu**.
- Läuft **lokal**: Auch mit gesperrtem Internetzugang und nach einem Neustart
  des Gateways funktioniert die Steuerung aus Home Assistant.

## Einrichtung

1. **VELUX-App „VELUX ACTIVE with NETATMO“** installieren und Konto anlegen.
   Ohne Konto geht es in der App nicht weiter.
   - Android ist praktisch: Die App drängt dort nicht zur Kopplung mit Apple Home.
2. **Nicht in Apple Home aufnehmen.** Ein HomeKit-Gerät lässt sich nur mit
   *einem* Controller koppeln. Fragt die App nach HomeKit/Apple Home: abbrechen.
3. In der App ein „Zuhause“ anlegen (gehört zur VELUX-App, nicht zu Apple Home).
4. **WLAN:** Der KIG 300 kann nur **2,4 GHz**.
   - Bei einer FRITZ!Box mit gleichem Namen für 2,4 und 5 GHz hat es geholfen,
     **5 GHz nur für die Einrichtung abzuschalten**.
   - Nach dem Wiedereinschalten von 5 GHz war das Gateway offline. Ein
     **Neustart des Gateways** (Stecker ziehen) hat es behoben; danach lief es
     mit beiden Bändern.
   - Alternative: 2,4 und 5 GHz dauerhaft getrennt benennen (VELUX-Empfehlung).
   - Gateway ins gleiche Netz wie Home Assistant, kein Gastnetz.
5. **Rollladen hinzufügen:** In der App „Rollladen oder Markise“ wählen, dann das
   vorhandene Bedienelement angeben. Die Typenbezeichnung (z. B. KLR …/KLI …)
   steht auf dem Gerät. Andere Nummern auf dem Aufkleber sind nicht die
   Produktbezeichnung.
6. Namen und Raum in der App vergeben, Funktion in der App testen.
7. **Home Assistant:** Unter *Einstellungen → Geräte & Dienste* erscheint das
   Gateway unter „Entdeckt“ (HomeKit Controller). Mit dem **HomeKit-Code vom
   Aufkleber auf der Unterseite** koppeln. Der Rollladen wird automatisch als
   Gerät mit `cover`-Entität angelegt.
8. **Namen jetzt sauber vergeben**, bevor Automationen oder Blueprints auf die
   Entität verweisen. Die automatisch erzeugte Entitäts-ID endet auf
   `_roller_shutter` und lässt sich in den Entitätseinstellungen kürzen.

## Funktionstest

Immer bei **geschlossenem Fenster** testen – laut VELUX darf der Rollladen nur
dann bedient werden.

Aktion in *Einstellungen → Werkzeuge (früher „Entwicklerwerkzeuge“) → Aktionen*
(YAML-Modus, `target` nicht vergessen):

```yaml
action: cover.set_cover_position
target:
  entity_id: cover.DEIN_ROLLLADEN
data:
  position: 50
```

| Test | Ergebnis |
|---|---|
| Ganz auf / ganz zu aus HA | funktioniert |
| Zwischenposition (50 %) aus HA | funktioniert, Rollladen hält an |
| Reaktion HA → Rollladen | unter 1 s |
| 100 % = offen | stimmt |
| In HA gestartet, von Hand gestoppt | Position in HA stimmt |

## Handbedienung in Home Assistant erkennen

Wichtig für Blueprints, die Handbedienung an einer Positionsabweichung erkennen.

- Bedienung mit der Fernbedienung kommt in HA an.
- **Während der Fahrt** zeigt HA keine Zwischenstände, sondern meldet die
  **Endposition**, etwa wenn der Rollladen stehen bleibt.
- Den Zustand `opening` bzw. `closing` zeigt HA sofort, wenn die Fahrt **aus HA** gestartet wurde.
  Bei der **Fernbedienung** bleibt es bis zum Ende beim alten Zustand (getestet am 22.12.2026).
- Messung ohne Internet (Zeit ab Tastendruck bis zur Meldung in HA):

  | Fahrt | Zeit bis Meldung in HA |
  |---|---|
  | 100 % → 0 % | 43 s |
  | 37 % → 0 % | 18 s |

  Beide Werte passen zu rund 0,45 s Fahrzeit pro Prozent. Die eigentliche
  Verzögerung nach dem Stillstand ist also gering (höchstens wenige Sekunden).
- Mit Internet wirkte die Meldung sofort; das wurde nicht gemessen.

Für Blueprints heißt das: Eine Handbedienung ist erst nach dem Ende der Fahrt
sicher erkennbar. Wer Handbedienung erkennen will, sollte die Prüfung nicht
unmittelbar nach einem eigenen Fahrbefehl machen, sondern warten, bis die
befohlene Position gemeldet ist. Als Höchstdauer nimmt die Beschattung 120 s:
Geht die Meldung verloren, holt HA die Position erst mit der Abfrage im
Minutentakt nach.

### Template zum Messen

In *Einstellungen → Werkzeuge → Template*:

```jinja
Zustand: {{ states('cover.DEIN_ROLLLADEN') }}
Position: {{ state_attr('cover.DEIN_ROLLLADEN', 'current_position') }}
Letzte Aktualisierung: {{ as_local(states.cover.DEIN_ROLLLADEN.last_updated).strftime('%H:%M:%S') }}
Letzter Zustandswechsel: {{ as_local(states.cover.DEIN_ROLLLADEN.last_changed).strftime('%H:%M:%S') }}
Jetzt: {{ now().strftime('%H:%M:%S') }}
```

- `last_updated` ändert sich auch bei reinen Positionsänderungen,
  `last_changed` nur bei Zustandswechseln (offen/zu/fährt).
- `now()` wird nicht sekundengenau neu berechnet. Zum Aktualisieren im Editor
  ein Zeichen eintippen und wieder löschen, oder die Handyuhr als Referenz
  nehmen.

### Fahrzeit per Skript messen

Genauer als mit der Uhr misst das Skript
[`rollladen-fahrzeit-messen.yaml`](rollladen-fahrzeit-messen.yaml): Es fährt den
Rollladen auf eine Zielposition und meldet als Benachrichtigung, nach wie vielen
Sekunden ab dem Befehl Home Assistant die neue Position bekommt und ob sie 60 s
später noch stimmt. So lässt sich auch prüfen, ob nach einer Teilfahrt genau die
befohlene Position gemeldet wird.

Nur bei **geschlossenem Fenster** ausführen (VELUX, siehe Funktionstest).

1. **Anlegen:** in Home Assistant ein neues Skript erstellen, in den
   YAML-Modus wechseln, den Inhalt der Datei einfügen und speichern.
2. **Ausführen:** über *Einstellungen → Werkzeuge → Aktionen* (das Skript
   „Rollladen Fahrzeit messen“ als Aktion wählen) oder über den Dialog des
   Skripts. Rollladen und Zielposition wählen.
3. **Reihenfolge:** zuerst auf **0 %** als Ausgangslage, dann **100 %**,
   **64 %**, **20 %**. Jede Fahrt dauert mit der Wartezeit gut eine Minute; das
   Ergebnis erscheint unter den Benachrichtigungen.

Gut zu wissen:

- Beim Speichern über die Oberfläche verwirft Home Assistant die Kommentare am
  Anfang der Datei. Das Skript funktioniert trotzdem.
- Ist der Rollladen nicht erreichbar (in HA „nicht verfügbar“), wartet das
  Skript 3 min und dann die übliche Minute; nach gut 4 min meldet es „Nach
  3 min keine neue Position gemeldet“.
- Steht der Rollladen schon auf der Zielposition, fährt er nicht; die
  Benachrichtigung sagt das.

Beispielergebnis ohne Internet (KIG 300, SSL, Zeit vom Befehl bis zur
Positionsmeldung in HA):

| Fahrt | Zeit bis Meldung in HA |
|---|---|
| 64 % → 0 % (Ausgangslage) | 24,1 s |
| 0 % → 100 % | 37,6 s |
| 100 % → 64 % | 15,7 s |
| 64 % → 20 % | 17,8 s |

Gemeldet wurde genau die befohlene Position, auch nach den Teilfahrten auf 64 %
und 20 %; 60 s später war sie unverändert.

## Betrieb ohne Internet

- Internetzugang des Gateways in der FRITZ!Box gesperrt (Zugangsprofil
  „gesperrt“), dann Gateway neu gestartet: Steuerung aus HA funktioniert weiter,
  Handbedienung kommt weiter an (siehe Messung oben).
- Nachteile: keine Bedienung über die VELUX-App von unterwegs, keine
  Firmware-Updates. Langzeitverhalten ohne Internet noch nicht beobachtet.

## Bekannte Stolperstellen

- **2,4 GHz:** siehe Einrichtung. Nach einem WLAN-Neustart der Router-Funknetze
  kann das Gateway offline bleiben → Gateway neu starten.
- **Kopplung schlägt fehl** mit „bereits mit anderem Controller gekoppelt“:
  Gateway ist schon in Apple Home oder einem anderen HomeKit-Controller. Dort
  entfernen und erneut versuchen.
- **Gateway wird in HA nicht entdeckt:** gleiches Netz prüfen (kein Gastnetz,
  kein VLAN ohne mDNS), ggf. Home Assistant neu starten.
