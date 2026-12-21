# ADR-0001: `performance_ratio` gilt DC-seitig, Standard 0,85, Name bleibt

Status: angenommen (21.12.2026)

## Kontext

Baustein 4.2 schätzt die Einstrahlung G aus der DC-Leistung der Module einer Fläche:
G = P[kW] / (kWp · PR) · 1000. ENTWURF 4.2 nannte für PR den Standard 0,8 und begründete ihn mit
„Verlusten durch Wechselrichter, Wärme, Leitungen“. Gemessen wird aber vor dem Wechselrichter;
dessen Verlust (typisch 2–4 %) steckt nicht im Messwert. Ein rein DC-seitiger Faktor liegt nach
Lehrbuchwerten bei etwa 0,85–0,9. Mit 0,8 wird G um gut 6 % überschätzt.

In der PV-Fachsprache (IEC 61724) meint „Performance Ratio“ das AC-seitige Verhältnis.

## Entscheidung

- Standard 0,85; Beschreibung: Verluste auf der DC-Seite (Wärme, Verschmutzung, Fehlanpassung,
  Leitungen), ohne Wechselrichter; Hinweis auf den Abgleich an einem klaren Tag (ENTWURF 9).
- Eingabe und Attribut heißen weiter `performance_ratio`. Die DC-Bedeutung steht in der
  Eingabebeschreibung und in `GLOSSARY.md`.

## Folgen

- Die Testwerte in ENTWURF 4.2 bleiben gültig, weil sie PR = 0,8 ausdrücklich setzen. Ein
  zusätzlicher Test liest den Standard über `input_default()` und prüft 0,85.
- Der Name weicht von der Fachsprache ab. Umbenennen später nur als `feat!` (Breaking Change).
- Verworfen: `dc_faktor` (eindeutig, aber unbekannt) und 0,8 mit korrigiertem Text (vorsichtiger,
  aber begründungslos).
