# Glossar

Fachbegriffe von roof-window-blueprints. Verbindlich bleibt `docs/ENTWURF.md`; die Formelzeichen
stehen dort in 4.3 (Bezeichnungen).

## Fläche und Sonne

**Fläche**: Ebene mit Ausrichtung (Azimut A_f, Kompass) und Neigung β, z. B. die Dachfläche mit
Fenster und PV-Modulen. _Nicht:_ Dachseite, Ebene (nur als Erläuterung).

**Einfallswinkel θ**: Winkel zwischen Sonnenstrahl und Senkrechter der Fläche; 0° = senkrecht,
90° = streifend, über 90° = Sonne hinter der Fläche (Baustein 4.1).

## Helligkeit aus der PV (Baustein 4.2)

**Leistung P**: DC-Leistung der PV-Module genau dieser Fläche, gemessen vor dem Wechselrichter
(ein MPP-Tracker bzw. String). _Nicht:_ Einspeisung, AC-Leistung, Ertrag.

**kWp**: Spitzenleistung genau der Module, deren Leistung P gemessen wird (Leistung bei
1000 W/m² unter Standardbedingungen).

**Performance Ratio (`performance_ratio`)**: Faktor für die Verluste zwischen Einstrahlung und
**DC**-Leistung: Wärme, Verschmutzung, Fehlanpassung, Leitungen. Anders als in der PV-Fachsprache
(IEC 61724, AC-seitig) **ohne** Wechselrichter, weil P vor dem Wechselrichter gemessen wird.
Standard 0,85, am klaren Tag abgleichen (ADR-0001).

**Einstrahlung G**: geschätzte Bestrahlungsstärke auf der Fläche in W/m²,
G = P[kW] / (kWp · PR) · 1000. _Nicht:_ Globalstrahlung (die gilt für die Waagerechte).

**Helligkeit E**: geschätzte Beleuchtungsstärke auf der Fläche in lx, E = G · `lux_pro_w_m2`.
Schätzung, etwa ±15 %. _Nicht:_ Lichtstärke, Lux-Wert eines Lichtsensors.

**`lux_pro_w_m2`**: Lichtausbeute des Sonnenlichts, lx je W/m², Standard 110.

**Abregelung**: Der Wechselrichter liefert weniger, als die Sonne hergäbe (Nulleinspeisung,
Einspeisegrenze, voller Akku); E fällt dann zu niedrig aus.

## Beschattung (Baustein 4.3)

**Präsenz**: Aussage, ob der Raum bzw. der Schreibtisch benutzt wird, mit drei Werten: **belegt**,
**leer** und **unbekannt**. „Unbekannt“ heißt: kein Sensor gewählt oder er liefert keinen Wert.
_Nicht:_ „unbekannt“ mit „leer“ gleichsetzen; Anwesenheit (das meint Personen im Haus, Baustein 4.4).

**Letzter Befehl**: Position, die die Automatik zuletzt angefordert hat, mit Zeitpunkt. Er ist
**bestätigt**, sobald der Rollladen diese Position gemeldet hat (Toleranz 5 %).

**Ausgangsposition**: Position des Rollladens unmittelbar vor dem letzten Befehl. Steht er nach der
Wartezeit unbestätigt noch dort (höchstens 2 % Abweichung), gilt der Befehl als **nicht ausgeführt**.

**Fehlversuch**: nicht ausgeführter Befehl. Nach drei Fehlversuchen hintereinander folgt der **Stopp**:
keine Fahrt, bis der Rollladen eine andere Position meldet, eine Pause endet oder die nächste
Öffnungszeit kommt.
_Nicht:_ ein Befehl, der gar nicht gesendet wurde, weil der Rollladen nicht verfügbar ist.

**Handbedienung**: Verstellung, die nicht von der Automatik kommt (Fernbedienung, App,
Dashboard), erkannt an der Abweichung vom letzten Befehl. _Nicht:_ ein nicht ausgeführter Befehl.

**Wartezeit**: Zeit nach dem letzten Befehl, in der die Automatik weder fährt noch auf
Handbedienung prüft. Sie endet, sobald der Befehl bestätigt ist, spätestens nach der eingestellten
Dauer. _Nicht:_ der Mindestabstand zwischen zwei Fahrten (Fahrt-Filter).

**Handpause**: Zeit nach einer Handbedienung, in der die Automatik nicht beschattet; nur der
Nachtmodus schließt. **Kurz** bei 5–20 % Abweichung vom letzten Befehl, **lang** darüber. Sie beginnt,
wenn die Automatik die Verstellung erkennt; erneutes Verstellen um mehr als 2 % startet sie neu.
_Nicht:_ Pause (der hausweite Pause-Helfer oder der Schalter „Automatik Dachfenster“).

**Pause**: Der Pause-Helfer ist an oder der Schalter „Automatik Dachfenster“ aus; keine Fahrt, auch
nicht durch den Nachtmodus. Ihr Ende beendet auch eine Handpause. _Nicht:_ Handpause.

**Morgen-Öffnen**: erste Fahrt der Automatik ab der Öffnungszeit, auf das aktuelle Ziel der
Beschattung. **Ausstehend**, bis sie erfolgt ist; **verpasst** nur, wenn zur Öffnungszeit selbst
eine Pause lief. Auch Öffnen von Hand über 5 % nach einem verpassten Morgen-Öffnen zählt. Solange es
aussteht, beginnt keine Handpause.

**Laibungstiefe d**: Abstand der Innenseite des Glases von der Innenfläche der Schräge, senkrecht zur
Schräge.

**Sichtbares Glas**: der Teil der Scheibe, durch den von innen Licht fällt, begrenzt von den
Innenkanten des Fensterrahmens. Alle Glasmaße beziehen sich darauf. _Nicht:_ Rahmen, Außenmaß des
Fensters oder bestelltes Scheibenmaß.

**Freies Glas**: der Teil des sichtbaren Glases, den der Rollladen nicht abdeckt, senkrecht zum Glas
gesehen, in cm ab der unteren Innenkante des Rahmens. _Nicht:_ die Stelle, bis zu der schräge Sonne
reicht.

**Stützpunkt**: gemessenes Paar aus Motorposition (%) und freiem Glas (cm). Dazwischen rechnet der
Blueprint linear.

**Rollladen-Abstand a**: Abstand von der Innenseite der Lamellen, die zum Glas hin, bis zur Innenseite
des Glases, senkrecht zum Glas (Glasdicke mitgezählt). _Nicht:_ Laibungstiefe.
