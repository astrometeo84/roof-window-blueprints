# Issue-Tracker: lokales Markdown

Issues und Spezifikationen für einzelne Vorhaben liegen als Markdown-Dateien unter `.scratch/`.
Der Ordner steht in der `.gitignore`. Dort stehen Arbeitsnotizen, die nicht ins Repo gehören.
Auch hier gelten die Sicherheitsregeln aus `CLAUDE.md`: keine echten Namen, Entitäts-IDs oder
Zugangsdaten, denn `.scratch/` liegt im Container. Was ins Repo übernommen wird (Doku, Tests,
Commits), muss den Sicherheitsregeln in `CLAUDE.md` genügen: keine echten Hausdaten, keine
Zugangsdaten.

Die verbindliche Spezifikation des Projekts bleibt `docs/ENTWURF.md`. Eine `spec.md` unter
`.scratch/` ist nur ein Arbeitsstand. Was davon in `ENTWURF.md` übergeht, wird vorher mit dem
Nutzer abgestimmt.

## Konventionen

- Ein Vorhaben pro Ordner: `.scratch/<feature-slug>/`
- Die Spezifikation des Vorhabens: `.scratch/<feature-slug>/spec.md`
- Umsetzungs-Issues: eine Datei pro Ticket unter `.scratch/<feature-slug>/issues/<NN>-<slug>.md`,
  nummeriert ab `01`, nie eine gemeinsame Ticketdatei
- Der Triage-Stand steht als Zeile `Status:` oben in jeder Issue-Datei (Werte siehe
  `triage-labels.md`)
- Kommentare und Verlauf werden unten unter der Überschrift `## Kommentare` angehängt
- Inhalte auf Deutsch

## Wenn ein Skill sagt „im Issue-Tracker veröffentlichen“

Eine neue Datei unter `.scratch/<feature-slug>/` anlegen (Ordner bei Bedarf erzeugen).

## Wenn ein Skill sagt „das zugehörige Ticket holen“

Die Datei unter dem angegebenen Pfad lesen. Meist nennt der Nutzer den Pfad oder die Nummer.

## Wayfinding

Für `/wayfinder`. Die **Karte** ist eine Datei, dazu eine **Kind**-Datei pro Ticket.

- **Karte**: `.scratch/<vorhaben>/map.md` (Abschnitte Notes / Decisions-so-far / Fog).
- **Kind-Ticket**: `.scratch/<vorhaben>/issues/NN-<slug>.md`, nummeriert ab `01`, die Frage im
  Text. Zeile `Type:` (`research`/`prototype`/`grilling`/`task`), Zeile `Status:`
  (`claimed`/`resolved`).
- **Blockiert**: Zeile `Blocked by: NN, NN` oben. Ein Ticket ist frei, wenn jede dort genannte
  Datei `resolved` ist.
- **Front**: in `.scratch/<vorhaben>/issues/` offene, freie, nicht beanspruchte Dateien suchen;
  die niedrigste Nummer gewinnt.
- **Beanspruchen**: `Status: claimed` setzen und speichern, bevor die Arbeit beginnt.
- **Erledigen**: Antwort unter `## Answer` anhängen, `Status: resolved` setzen, dann einen
  Verweis (Kern plus Link) in `map.md` unter Decisions-so-far eintragen.
