# ADR-0002: Einheit der PV-Leistung bei jeder Berechnung lesen, unbekannt → nicht verfügbar

Status: angenommen (21.12.2026)

## Kontext

ENTWURF 4.2 verlangt, W oder kW automatisch zu erkennen. Offen war, was bei fehlender oder
unbekannter Einheit passiert (Skill `sonnengeometrie` Abschnitt 4). Belegt (`ha-experte`,
21.12.2026, HA-Core `dev`):

- HA kennt für Leistung `mW`, `W`, `kW`, `MW`, `GW`, `TW` und `BTU/h` (`homeassistant/const.py`,
  `UnitOfPower`).
- Ändert der Nutzer die Anzeigeeinheit eines Sensors mit `device_class: power`, ändern sich
  Zustand **und** Attribut `unit_of_measurement` (`components/sensor/entity.py`).
- Blueprint-`variables` werden nur beim Laden ausgewertet (Skill Abschnitt 2).

## Entscheidung

- Die Einheit wird in jeder Vorlage aus `state_attr(pv, 'unit_of_measurement')` gelesen.
- Erkannt werden `W`, `kW`, `mW` und `MW`. Fehlt die Einheit oder ist sie eine andere (z. B.
  `BTU/h`, `GW`), ist der Sensor nicht verfügbar.

## Folgen

- Ein falscher Faktor 1000 (Dauersonne oder nie Sonne) kann nicht still entstehen.
- Sensoren ohne Einheit gehen nicht; die Doku sagt, wie man eine Einheit nachträgt
  (Anpassen der Entität bzw. eigene Template-Entität).
- Tests: je Einheit ein Wert, dazu fehlende und unbekannte Einheit → nicht verfügbar.
- Verworfen: „ohne Einheit = W“ (rät still) und nur W/kW (mW und MW kosten je nur einen Faktor).
