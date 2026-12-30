# ADR-0005: Rollladen über Stützpunkte kalibrieren

Status: angenommen (30.12.2026)

## Kontext

Der Rollladen gibt das Glas nicht gleichmäßig zur Motorposition frei. Aufsetzpunkt und Glas-Endpunkt
rechnen linear und liegen dazwischen deutlich daneben. Außerdem liegt der Rollladen vor dem Glas:
Schräge Sonne reicht weiter, als er senkrecht gesehen abdeckt, je nach Sonnenstand verschieden weit.

## Entscheidung

- Stützpunkte aus Motorposition und freiem Glas in cm, dazwischen linear, immer senkrecht zum Glas
  gemessen.
- Der Rollladen-Abstand a ist eine eigene Eingabe; die Fleck-Regel rechnet ihn aus dem Sonnenstand ein.
- Eine ungültige Liste verhindert die Fahrt, statt still falsch zu rechnen.
- Startwerte leer und 0: Wer nichts einträgt, behält das bisherige Verhalten.

## Folgen

- Mindestversion Home Assistant 2025.7.0 (Objekt-Selektor mit Feldern).
- Wer nach dem Licht misst **und** a einträgt, rechnet doppelt. Anleitung und Beschreibungen warnen davor.
- Wer mit Rahmen gemessen hat, muss nachmessen.
- Verworfen: feste Zahl von Eingabepaaren, Kurvenformel, nach dem Licht messen.
