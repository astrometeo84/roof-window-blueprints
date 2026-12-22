# ADR-0003: Zustand der Beschattung in einzelnen Helfern

Status: angenommen (22.12.2026)

## Kontext

Baustein 4.3 muss sich über einen Neustart von Home Assistant hinweg etwas merken, z. B. den
letzten Befehl, den Modus, die Handpause, das Morgen-Öffnen und den erledigten Nachtmodus. Eine Automation hat dafür keinen
eigenen Speicher. Belegt (`ha-experte`, 21.12.2026, HA-Core 2026.11.2 und `dev`):

- `input_number`, `input_datetime` und `input_boolean` stellen ihren Wert nach einem Neustart
  wieder her, wenn kein `initial` gesetzt ist.
- HA sichert die Werte alle 15 min und beim regulären Stopp (`helpers/restore_state.py`).
- `input_text` fasst höchstens 255 Zeichen; einen längeren Wert verwirft HA mit einer Warnung im
  Log, der alte bleibt stehen.
- Triggerbasierte Template-Sensoren stellen Zustand und Attribute wieder her. Nicht belegt ist,
  ob die Definition eines Template-Blueprints `triggers:` zulässt.

## Entscheidung

- Jeder Wert, der einen Neustart überstehen muss, steht in einem eigenen Helfer, je Fenster.
- Die Helfer sind Pflichteingaben ohne Startwert, wie der Helfer „Letzte Regenmeldung“ in 4.4.
- Einen Helfer gibt es nur, wenn sich der Wert nicht aus vorhandenen Zuständen ableiten lässt. Das
  sind zehn (Tabelle in ENTWURF 4.3).
- „Letzter Befehl: Position“ hat Minimum −1; −1 heißt „kein Bezug“. Ein neuer `input_number` steht
  auf seinem Minimum. Zusammen mit der Uhrzeit 00:00:00 des letzten Befehls ist der erste Start
  erkennbar. Zeitstempel 0 heißt bei den Zeitpunkten „keine“.
- Einzige Ausnahme von „ein Wert je Helfer“: Die Nachkommastelle der Ausgangsposition zählt die
  Fehlversuche (ADR-0004). Positionen sind ganze Prozent, die Stelle ist sonst immer 0.

## Folgen

- Die Werte sind am Dashboard sichtbar und beim Testen von Hand änderbar, außer der Ausgangsposition
  (siehe unten).
- Die Einrichtung kostet mehr Schritte; die Anleitung braucht eine Tabelle zum Anlegen.
- Nach einem Absturz oder Stromausfall können die Werte bis zu 15 min alt sein. Eine eigene Fahrt aus
  dieser Zeit sieht danach wie Handbedienung aus und kann eine Handpause bis zur Öffnungszeit auslösen
  (in Kauf genommen).
- Minimum, Maximum und Schrittweite kann der Blueprint nicht erzwingen; sie stehen in der Anleitung.
- Wer die Ausgangsposition von Hand ändert, verfälscht Zähler und Bezug; die Anleitung warnt davor.
- Ein später hinzukommender Pflicht-Helfer bricht bestehende Einrichtungen (`feat!`).
- Verworfen: ein Template-Sensor als Speicher (nur YAML, zusätzlicher Blueprint, nicht
  vollständig belegt) und ein `input_text` mit allen Werten (stiller Verlust bei Überlänge).
