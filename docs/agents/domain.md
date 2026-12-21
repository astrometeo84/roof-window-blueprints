# Fachdoku

Wie die Engineering-Skills die Fachdoku dieses Repos lesen.

## Vor dem Erkunden lesen

- **`docs/ENTWURF.md`**: die verbindliche Spezifikation. Sie hat Vorrang vor allem anderen.
- **`GLOSSARY.md`** im Wurzelverzeichnis
- **`docs/adr/`**: ADRs, die den Bereich betreffen, in dem gearbeitet wird
- Skill **`sonnengeometrie`** für Zählweisen (Azimut, Neigung) und Einheiten

Fehlen `GLOSSARY.md` oder `docs/adr/`, **ohne Hinweis weitermachen**. Nicht vorab anlegen und
das auch nicht vorschlagen. `/domain-modeling` legt sie an, sobald ein Begriff oder eine
Entscheidung tatsächlich geklärt wird. Beide werden auf Deutsch geschrieben.

## Aufbau (ein Kontext)

    /
    ├── GLOSSARY.md
    ├── docs/ENTWURF.md      ← verbindliche Spezifikation
    ├── docs/adr/
    │   └── 0001-….md
    └── blueprints/

## Begriffe des Glossars verwenden

Wo eine Ausgabe einen Fachbegriff nennt (Issue-Titel, Hypothese, Testname, Blueprint-Text),
den Begriff aus `GLOSSARY.md` verwenden, keine Synonyme, die das Glossar ausschließt.

Fehlt ein Begriff, ist das ein Signal: Entweder wird Sprache erfunden, die das Projekt nicht
nutzt, oder es gibt eine echte Lücke (für `/domain-modeling` vormerken).

## Widersprüche offen benennen

Widerspricht eine Ausgabe einem ADR oder `docs/ENTWURF.md`, das ausdrücklich sagen und nicht
stillschweigend übergehen:

> _Widerspricht ADR-0003 (…), sollte aber neu bewertet werden, weil …_

Änderungen an `docs/ENTWURF.md` nur nach Rückfrage beim Nutzer.
