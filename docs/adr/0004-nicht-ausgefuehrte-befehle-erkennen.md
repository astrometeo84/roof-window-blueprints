# ADR-0004: Nicht ausgeführte Befehle über die Ausgangsposition erkennen

Status: angenommen (22.12.2026)

## Kontext

Baustein 4.3 erkennt Handbedienung an der Abweichung der Position vom letzten Befehl. Kommt ein
Befehl nicht an, sieht das genauso aus, und die Automatik ruht zu Unrecht für eine Handpause.
Belegt (`ha-experte`, 21.12.2026, HA-Core 2026.11.2 und `dev`, `aiohomekit` `main`):

- Ist der Rollladen `unavailable`, überspringt HA den Befehl nur mit einer Warnung im Log.
- Ist die Verbindung weg, aber noch nicht erkannt, bricht der Lauf beim Senden ab.
- Lehnt das Gerät den Befehl ab, verwirft HA den Status; es gibt keinen Fehler.
- HA zeigt keine Zielposition. Der Kontext verrät den Auslöser nur bis 5 s nach dem Befehl, die
  Position kommt aber erst am Ende der Fahrt.

## Entscheidung

- Ein Helfer merkt sich die Ausgangsposition. Meldet der Rollladen die befohlene Position
  (Toleranz 5 %), ist der Befehl bestätigt, und die Ausgangsposition wird auf ihn gesetzt.
- Steht der Rollladen nach der Wartezeit unbestätigt noch an der Ausgangsposition (höchstens 2 %
  Abweichung), gilt der Befehl als nicht ausgeführt: keine Handpause, neuer Versuch frühestens 5 min
  nach dem letzten.
- Nach 3 Fehlversuchen hintereinander hört die Automatik auf und schickt eine Meldung. Frei wird sie,
  wenn der Rollladen eine andere Position meldet oder eine Pause endet, sonst ab der nächsten
  Öffnungszeit. Die 3 ist fest.
- Beginnt eine Handpause, wird die Ausgangsposition auf den letzten Befehl gesetzt, Zähler 0.
- Der Zähler steht in der Nachkommastelle der Ausgangsposition (45,2 = 45 %, zwei Fehlversuche).
  Sie steigt erst mit dem nächsten Versuch bzw. mit dem Stopp, damit kein Versuch doppelt zählt.
- Die Ausgangsposition bleibt über alle Versuche die des ersten. Bei der Freigabe zur Öffnungszeit
  beginnt der Bezug neu, der Zähler steht auf 0.
- Position, Zeitpunkt und Ausgangsposition werden **vor** dem Senden geschrieben. Bricht der Lauf
  beim Senden ab, wird der Fall trotzdem richtig bewertet, ob der Rollladen fährt oder nicht.

## Folgen

- Ein kurzer Ausfall des Gateways schaltet die Beschattung nicht für Stunden ab.
- Wer von Hand auf die alte Position zurückstellt, nachdem der Befehl bestätigt war, wird richtig
  als Handbedienung erkannt.
- Ein klemmender Rollladen (z. B. festgefroren) bekommt nicht endlos Befehle; das schont den Akku.
- Fahrten unter 5 % gelten durch die Toleranz sofort als bestätigt; ein verlorener Befehl fällt dort
  nicht auf.
- Restfall: Stellt jemand zurück, bevor HA die befohlene Position gemeldet hat, fährt die Automatik
  nach 5 min noch einmal.
- Verworfen: ein elfter Helfer für den Zähler (mehr Einrichtung für eine einzige Ziffer), Helfer
  erst nach dem Senden schreiben (geht die Antwort verloren, sähe die eigene Fahrt wie Handbedienung
  aus) und keine Unterscheidung (jeder verlorene Befehl gäbe eine Handpause).
