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
