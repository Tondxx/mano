# Bauplan Mano (Claude 1, Subagenten)
Stand 2026-12-18. Vertrag: packages/contracts/score.md. Freigabe 2 in docs/design/freigabe.md.

| Schritt | Inhalt | Dateien | Stand |
|---|---|---|---|
| 1a | Erkennungs-Pipeline als Bibliothek, Score nach Vertrag, Hand je System, geschätzte Einsätze, Fingersatz-Brücke | packages/recognition/pipeline.py, tests/unit/test_pipeline.py | fertig, geprüft |
| 1b | Lokaler Server mit API und Ablage, Startdatei fürs WLAN | apps/server/server.py, Mano.cmd, tests/unit/test_server.py | fertig, geprüft |
| 1c | Web: echte Seiten mit Fingersatz-Ebene, echter Upload, Bibliothek aus API (Beispielstück bleibt als Fallback) | apps/web/* | fertig, geprüft |
| 2 | Korrektur unsicherer Noten, Neuberechnung, Meldung unerreichbarer Griffe an der Stelle | apps/web, server | fertig, geprüft |
| 3 | Integration Claude 2: durations.py (Auftrag 11), timed.py (Auftrag 12) | pipeline.py | fertig, geprüft (Basis Claude 1, Vorzeichen von Claude 2) |
| 4 | Ende-zu-Ende-Test mit echten Testnoten, iPad-Querformat 1180x820, Touch-Ziele | — | offen |

Tests: `$env:PYTHONPATH="packages/fingering-engine"; python -X utf8 -m unittest discover -s tests/unit`
