# Klaviernoten aus frei zugänglichen Ausgaben

Der lokale Versuch umfasst 17 Stücke auf 26 Seiten aus dem [Mutopia Project](https://www.mutopiaproject.org/piece-list.html). PDFs, Modellgewichte und Vorschauen liegen im ignorierten Ordner .local. Der Test läuft ohne externe Erkennungsdienste. Die Stücke sind mit LilyPond gesetzt. Echte Kamerabilder, andere Satzprogramme und Handschriften fehlen.

## Prüfplan

Sieben Stücke dienten der ersten Entwicklung. Nach dem ersten Vergleich wurden fünf weitere Stücke in die Entwicklung übernommen. Die zweite Gruppe enthielt gemeinsame Notenköpfe und eine fehlende Zeile bei Beethoven. Die folgenden fünf Titel wurden bei keinem Modelltraining und bei keiner Erstellung der Symbolvorlagen verwendet. Eine nachträgliche Ersatzsuche bei ungerader Zeilenzahl wurde anhand von Beethoven entwickelt. Der erneute Lauf über die fünf Prüftitel lieferte dieselben Summen.

| Abschlusstest | Sichtbare Köpfe | Position und Tonhöhe im Raster | Position und Tonhöhe im simulierten Foto | PDF-Gruppen in MIDI-Reihenfolge |
|---|---:|---:|---:|---:|
| [Schumann, Pauvre orpheline](https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=687) | 231 | 229 | 230 | 85/88 |
| [Schumann, Chanson du chasseur](https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=691) | 318 | 315 | 316 | 118/140 |
| [Satie, Gymnopédie Nr. 3](https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=39) | 340 | 339 | 337 | 135/143 |
| [Burgmüller, Innocence](https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=214) | 215 | 211 | 212 | 112/142 |
| [Burgmüller, La Pastorale](https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=218) | 356 | 351 | 354 | 157/188 |
| Gesamt | 1460 | 1445 | 1449 | 607/701 |

Das Rasterverfahren bekommt nur Pixel. Referenz sind die Positionen der PDF-Symbole, pro Treffer höchstens 0,38 Notenlinienabstände entfernt. Doppelt gedruckte Köpfe an derselben Stelle zählen einmal. Die Zuordnung ist eins zu eins. 1455 richtige Positionen plus fünf zusätzliche im Raster, 1454 richtige plus sechs zusätzliche in der Fotosimulation. Beide Verfahren fanden 54 von 54 Fünfliniensystemen. Es gab 10 bzw. 5 Tonhöhenabweichungen an richtig lokalisierten Köpfen. Die PDF-Tonhöhen sind selbst berechnet und keine manuell geprüfte Wahrheit.

Die Simulation verzerrt die Seite, variiert die Helligkeit und fügt Rauschen, Unschärfe und JPEG-Kompression hinzu. Das Blatt liegt vollständig sichtbar auf dunklem Hintergrund. Die bekannte Verzerrungsmatrix wird nur beim Vergleich genutzt. Die Erkennung ermittelt die Ecken selbst.

MIDI vergleicht die längste gemeinsame Teilfolge identischer Tonhöhengruppen. Verglichen wurden 701 Gruppen im Druckbild und 846 MIDI-Anschläge einschließlich Akkorden. Wiederholungen, Bindungen, Verzierungen und seitlich versetzte Akkordtöne können die Werte verändern. Der Vergleich misst weder exakte Einsätze noch Dauer oder Fingerqualität. Ein ausgefüllter Kopf allein unterscheidet keine Viertel von Achteln. Bei mehrstimmigen Stücken darf aus den Standorten noch kein verbindlicher Fingersatz abgeleitet werden.

## Wiederholen unter Windows

Ab Projektwurzel mit Python 3.11, PyMuPDF, NumPy, OpenCV, FontTools und mido. Die Abhängigkeiten sind hier schon vorhanden. Nur der erste Befehl lädt Ausgaben herunter. Für ein Neutraining nach Änderungen an den Bildmerkmalen muss die Cache-Version in evaluate_pages.py geändert werden.

```powershell
python lab/fetch_scores.py
$env:OPENBLAS_NUM_THREADS = '1'
python lab/evaluate_pages.py --fit
python lab/raster_pitch.py
python lab/score_raster.py
python lab/score_raster.py --test
python lab/midi_check.py
python lab/midi_check.py --test
python lab/inspect_test.py
python lab/check_scores.py
```

Die Prüfansicht liegt unter `.local/corpus/Notenpruefung.html`. Auch ohne MIDI liest `python lab/read_score.py .local/corpus/39.pdf --pixels` die Seiten als Bilder. Ohne --pixels wird zuerst nach unterstützten Emmentaler-Symbolen gesucht. Eine Bilddatei kann anstelle des PDF-Pfads angegeben werden. Ergebnis sind JSON und HTML unter .local/auswertung. Bei gleichem Dateistamm ersetzt ein neuer Lauf den alten Export. Nummern der Notensysteme sind nullbasiert. Die Notenköpfe tragen MIDI-Tonhöhen oder null, falls kein Schlüssel bestimmt werden konnte.

Weitere Tests sollten einen anderen Notensatz und echte Fotos einbeziehen. Priorität haben Balken, Hälse, Pausen, Bindungen und Stimmenzuordnung, bevor der Fingersatz automatisch auf beliebige Stücke angewendet wird.
