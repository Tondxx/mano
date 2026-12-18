# Phase 1 – Machbarkeit
Google bleibt pausiert. Codex testet lokal die Erkennung einer selbst komponierten Klavierübung als PDF und als simuliertes Foto. Abgleich mit der Vorlage nach Tonhöhe, Einsatz, Dauer und System. Keine privaten Uploads.

Claude Dev liefert einen kleinen Fingersatz-Prototyp mit Tests über den aktuellen Desktop-Auftrag. Python 3.11, nur Standardbibliothek. Schnittstelle in packages/contracts/fingering.md.

Auftrag 2 wurde von Codex geprüft und übernommen. Kein erneutes collect. Claude Lead kann den integrierten Stand unabhängig prüfen. Keine neuen Modellaufrufe und kein Polling.

## Messung
Zwei eigene viertaktige Übungen, je eine Stimme pro Hand, Viertel, Halbe und Zweiklänge. Die Referenz wird vor dem Setzen erstellt. Abgleich per Mehrfachmenge aus Notensystem, Einsatz, Tonhöhe und Dauer. Der Erkenner sieht nur Pixel. Er setzt Violin- und Bassschlüssel sowie ein einzelnes Systempaar voraus. Die Ausgabe verwendet die ursprüngliche MusicXML-Vorlage zur Positionierung der berechneten Finger. Keine freie Rekonstruktion des Seitenlayouts.

| Eingabe | Übung 1 | Übung 2 |
|---|---|---|
| Raster-PDF | 26/26 | 25/25 |
| Simuliertes JPEG mit Drehung, Schatten, Rauschen und Unschärfe | 26/26 | 25/25 |
| Starke Perspektive vor Korrektur | abgelehnt | abgelehnt |
| Nach Korrektur anhand der äußeren Linien | 26/26 | 25/25 |

Beide Übungen wurden zur Abstimmung verwendet. Der zweite Test deckte ein übersehenes C auf der Hilfslinie auf, das alle Folgeeinsätze verfälschte. Vor dem Fingersatz künftig die Taktdauer prüfen. Für fremde Seiten fehlen belastbare Messwerte. Audiveris ließ sich wegen Windows-Anwendungssteuerung nicht starten. Der lokale OpenCV-Versuch hat keine Unterstützung für Pausen, Vorzeichen, mehrere Systeme, Balken oder unabhängige Stimmen innerhalb einer Hand.

## Fingersätze
Die Vorschau nutzt die erkannten Ereignisse der entzerrten Bilder. Beispielprofil pro Hand maximal 12, bequem 9 Halbtöne. Das ist keine Messung der tatsächlichen Hand. 128 Kombinationen aus Hand, Maximalweite und Intervall prüfen simultane und aufeinanderfolgende Töne sowie mehr als fünf Töne. Die Einzeltests prüfen auch C-Dur in beiden Richtungen. Der Minimalmodus zeigt Einstieg, Unter- und Übersatz, Lagenwechsel und Änderungen der Anzahl gleichzeitiger Töne. Musikalische Eignung am Instrument bleibt offen. Der Algorithmus berücksichtigt noch keine gehaltenen Stimmen oder schwarzen Tasten. Die Zahlen sind keine Qualitätsbewertung durch Pianisten.

## Wiederholen
Im Hauptordner unter Windows mit Python 3.11, NumPy, OpenCV, PyMuPDF, Node und Arial Bold. Für die lokal bereits installierten Notensatzmodule genügt beim ersten Einrichten auf einem anderen Rechner `npm.cmd install --prefix .local --ignore-scripts verovio@6.4.1 @resvg/resvg-wasm@2.6.2`. Danach `python lab/run.py` ausführen und `.local/phase1/Vorschau.html` öffnen. Das Skript arbeitet lokal. Die Datei enthält die Bilder und braucht keine Internetverbindung.

## Erweiterter Test

[Messwerte zu 17 Klavierstücken und lokale Prüfansicht](notenerkennung.md)
