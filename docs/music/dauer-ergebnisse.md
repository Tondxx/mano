# Dauer, Pausen, Takte: Ergebnisse (Auftrag 3a)

Code: packages/recognition/durations.py, Tests: tests/unit/test_durations.py (synthetische Bilder, ohne .local). pipeline.recognize nutzt annotate/timeline seit dem Einbau (Abschnitt unten).

## Schnittstelle für pipeline.py

Einheit überall: Sechzehntel = 1 (Viertel 4, Halbe 8, Ganze 16). Ganze Zahlen. Nicht darstellbares (32tel, punktierte Sechzehntel, Triolen) wird nie gerundet: duration/onset sind dann `None`.

```python
import durations
res = durations.annotate(page_image, heads, staves, page=None, scale=3.0, timesig=None, pickup_ok=False)
tl  = durations.timeline(res, staves)
```

Eingaben genau wie in pipeline.py `_read_pages`:

| Eingabe | Vektorweg (PDF mit Emmentaler-Glyphen) | Rasterweg (Foto, Scan, Raster-PDF) |
|---|---|---|
| page_image | wird ignoriert (None) | `pg["gray"]`, das gelieferte (entzerrte) Seitenbild |
| heads | `pg["notes"]` nach `3*x, 3*y, 3*gap` (Dicts mit x, y, staff, gap, pitch, head) | `pg["notes"]` (Dicts mit x, y, staff, head 's0'/'s1'/'s2', confidence, optional pitch) |
| staves | `[(3*c, 3*g), ...]` wie in pipeline | `pg["staves"]` = `[(center, gap), ...]` |
| page | die pymupdf-Seite (muss innerhalb von `with doc` und der Seitenschleife aufgerufen werden, also in `_read_pages` mitgeben, z. B. `dict(..., page=page)`) | fehlt |
| scale | 3.0 (Pixel je PDF-Punkt) | ignoriert |
| timesig | `(n, d)` der Vorseite (`res["timesig"]`), sonst Glyphen (Ziffern/C) | wie links; Raster liest die Taktart nicht aus dem Bild, sondern schätzt sie (häufigste Taktsumme, mindestens 3 Takte, 60 % Mehrheit) |
| pickup_ok | `True` nur für Seite 0 (erster Takt darf Auftakt sein) | gleich |

Der alte Aufruf `annotate(score_dict)` gibt das Dict unverändert zurück (nur noch Übergangsregel, pipeline nutzt ihn nicht mehr).

Ausgabe `res` (Reihenfolge von `res["notes"]` = Reihenfolge von `heads`):

- `notes[i]`: `duration` (int|None), `dots`, `voice` (1 oben/2 unten), `confidence` (0..1), `stem` ('up'|'down'|None), `chord` (Akkord-ID), `bar` (Takt im System, 0-basiert), `staff`, `x`, `y`, `grace` (Vorschlagsnote, duration None), `reason` (deutscher Text oder None). Vektorweg zusätzlich `pitch_check` (Tonhöhe, unabhängig aus Schlüssel, Vorzeichnung und Versetzungszeichen mit Taktgültigkeit neu berechnet) und `pitch_ok` (stimmt mit `heads[i]["pitch"]` überein).
- `rests`: `staff, x, y, duration, dots, voice, confidence, bar, kind` ('rests.0' Ganzpause = ganzer Takt, '.1' Halbe, '.2' Viertel, '.3' Achtel, '.4' Sechzehntel).
- `measures`: je System und Takt `staff, bar, x0, x1, expected, sums {Stimme: Summe}, uncertain (bool), reason (Text), pickup`. Unsicher heißt: Summe je Stimme ≠ Taktlänge, eine Dauer unklar oder Taktart unbekannt (A1). In unsicheren Takten ist `confidence` höchstens 0,5; es gibt keinen Standardwert.
- `timesig`, `timesig_source` ('parameter'|'glyph'|'geschaetzt'|None), `bars` (Taktstrich-x je System), im Vektorweg `accidentals`.

`timeline(res, staves)` ergänzt `onset` in `res["notes"]` und `res["rests"]` und gibt `notes=[{index, onset, duration, voice, uncertain}]`, `measures=[{pair, bar, start, length, uncertain}]`, `total` zurück. Systeme werden paarweise gelesen (2k rechts, 2k+1 links), Takt b eines Paars beginnt bei der Summe der Taktlängen davor, die Paare laufen auf der Seite hintereinander. Onset in unsicheren Takten und nach unbekannter Taktlänge: `None`. Triolen werden nicht als solche erkannt, sondern fallen als Summenabweichung auf (Takt unsicher, onset None).

Übernahme in den Score: `duration`, `onset`, `voice` aus `res`/`tl`; `uncertain = onset is None or confidence < 0.9 or pitch is None`; Warnung je unsicherem Takt ("Seite p, System s, Takt b: Dauer unsicher: <reason>") und kein Fingersatz für Noten mit onset None (A1).

## Verfahren

Vektor: Kopfart (s0/s1/s2), Halsrechtecke, Balkenpolygone, Fähnchen-Glyphen (flags.u3/d3/u4/…), Pausenglyphen (rests.0–4), Punkte (dots.dot, nach Position vom Staccato getrennt) direkt aus den Pfaden. Akkorde über gemeinsamen Hals. Stimmen je Takt: einstimmig oder nach Halsrichtung, es gewinnt die Zuordnung, deren Summen der Taktlänge entsprechen. Taktart aus Glyphen (C, Ziffernpaar). Ganzpause = Taktlänge. Auftakt und durch Wiederholungszeichen geteilte Takte werden akzeptiert, wenn sich zwei Teile zur Taktlänge ergänzen (oder erster Takt auf Seite 0).

Raster: Seite auf 12 Pixel je Linienabstand normalisiert und binarisiert, dünne Linien entfernt. Kopf hohl/gefüllt aus der Klasse des Kopferkenners (Gegenprobe: Füllmessung, bei Widerspruch confidence 0,6). Hals als senkrechter Lauf am Kopfrand, Halsende über den Balken hinaus verlängert, Balken als Abtastung zwischen benachbarten Hälsen (Stufen im Abstand 9 Pixel), Fähnchen als Kreuzungen neben dem Halsende, Punkte als kleine Flecken im Zwischenraum rechts vom Kopf, Pausen als freistehende Komponenten nach Größe und Lage (in Linienabständen: Ganz/Halbe 1,5×0,6 gefüllt, Viertel 1,0×2,9, Achtel 1,0×1,9, Sechzehntel 1,3×2,9; Vorspann aus Schlüssel/Vorzeichnung und Zeichen direkt vor einem Kopf werden ausgeschlossen). Taktstriche: volle Höhe, ohne Kopf in der Nähe, je Systempaar vereinigt.

## Messung

Wahrheit: die aus den PDF-Glyphen abgeleiteten Vektorwerte. Sie sind nicht von Hand geprüft, sondern unabhängig gegengeprüft (Taktsummen, MIDI). Der Raster-Lauf sieht nur Pixel (Kopfpositionen aus pipeline._raster_page). Foto = die Simulation aus lab/evaluate_pages.py (Perspektive, Verlauf, Unschärfe, Rauschen, JPEG). Fünf Prüftitel (687, 691, 39, 214, 218), 7 Seiten, 1460 Köpfe, 122 Pausen, 318 Takte.

**Vektorweg (Glyphen)**

| Messung | Ergebnis |
|---|---|
| Köpfe mit Dauer | 1445 von 1460 (15 ohne: 32tel und punktierte Sechzehntel in 687, 691, 218) |
| Takte unsicher markiert (Summe ≠ Taktlänge o. Ä.) | 23 von 318 (7,2 %) |
| (Tonhöhe, Dauer) gegen die Mutopia-MIDI (Multiset je Stück) | 1388 von 1445 (96,1 %): 687 99,6 %, 691 98,1 %, 218 99,1 %, 39 92,4 % (MIDI fasst Bindungen zusammen), 214 90,2 % |
| Tonhöhe gegen MIDI | 1413 von 1449 (97,5 %); die 20 Fehler in 214 sind eine 8va-Klammer (eine Oktave zu tief); 39: Bindungen |
| Vorzeichen: `pitch_check` gegen `read_page`-Tonhöhe | 1460 von 1460 gleich (gleiche Regel, daher keine unabhängige Aussage). Gegen MIDI siehe oben |
| Pausen | alle Pausenglyphen erkannt (122), Dauer aus Glyph und Punkten |

**Rasterweg, Scan (Raster-PDF)**

| Messung | Ergebnis |
|---|---|
| Köpfe gefunden und zugeordnet | 1444 von 1460 |
| Dauer gleich Vektorwert | 1406 von 1444 (97,4 %) |
| als sicher gemeldet (confidence ≥ 0,9, Takt nicht unsicher) | 1151 (79,7 %), davon richtig 1151 (100 %) |
| Takte unsicher markiert | 53 von 316 (16,8 %; Vektor 7,2 %) |
| Pausen mit richtiger Dauer | 112 von 122 (91,8 %), 9 zusätzliche falsche |
| Tonhöhe (raster_pitch, unverändert) | 1445 gleich, 10 abweichend (alle um einen Halbton: Vorzeichen) |

**Rasterweg, simuliertes Foto**

| Messung | Ergebnis |
|---|---|
| Köpfe zugeordnet | 1442 von 1460 |
| Dauer gleich Vektorwert | 1364 von 1442 (94,6 %) |
| als sicher gemeldet | 897 (62,2 %), davon richtig 897 (100 %) |
| Takte unsicher markiert | 99 von 314 (31,5 %) |
| Pausen mit richtiger Dauer | 86 von 122 (70,5 %), 12 zusätzliche falsche |
| Tonhöhe (raster_pitch, unverändert) | 1449 gleich, 5 abweichend (Halbton) |

Das Raster verfehlt also Dauern lieber sichtbar (unsicherer Takt, confidence ≤ 0,5) als still: Auf diesen Titeln war keine einzige als sicher gemeldete Dauer falsch. Dieses Ergebnis ist nicht hart belastbar (siehe unten).

**Entwicklungsstücke zur Kontrolle (202, 203, 650, 804, 5; Kopferkenner dort trainiert, Dauerlogik nicht an ihnen abgestimmt)**: viele Mehrstimmigkeit, Triolen und 32tel, der Vektorweg markiert dort 227 von 518 Takten unsicher. Raster Scan: 2316 von 2487 Dauern richtig (93,1 %), 984 als sicher gemeldet, 983 richtig; Pausen 303 von 374. Foto: 2299 von 2487 (92,4 %), 923 sicher, 916 richtig (99,2 %); Pausen 259 von 374. Hier tauchen also falsche "sichere" Werte auf (1 bzw. 7).

## Grenzen und offene Fehler

- Die fünf Prüftitel wurden beim Abstimmen der Schwellen (Hals-, Balken-, Pausenformen) mitbenutzt. Es gab keine getrennte Validierung; die Zahlen oben sind optimistisch. Die Kontrolle auf den Entwicklungsstücken zeigt schlechtere Werte.
- Nur ein Notensatz (LilyPond/Emmentaler) und simulierte Fotos. Echte Fotos, Handschrift, andere Satzprogramme fehlen. Im Foto sind Notenlinien unscharf und dick: Fähnchen und Balkenstufen werden oft verfehlt oder falsch gezählt, daher 31,5 % unsichere Takte und 70 % Pausen-Trefferquote.
- Nicht darstellbar in Sechzehntel-Ganzzahlen: 32tel, punktierte Sechzehntel, Triolen. Ergebnis ist `None`, Takt unsicher. Triolen werden nicht als Triolen erkannt (keine Ziffer 3 gelesen).
- Zwei Stimmen mit gemeinsamem Hals (691, Seite 2, drittes System), zwei Stimmen mit gleicher Halsrichtung (218), nicht gezeichnete (unsichtbare) Pausen: Takt wird als unsicher gemeldet, nicht korrigiert.
- Vorschlagsnoten im Vektorweg: erkannt (kleine Glyphen) und ohne Dauer. Im Raster nicht unterschieden.
- Taktart im Raster nicht lesbar; Schätzung aus Taktsummen, 3/4 und 6/8 sind gleich lang und nicht zu unterscheiden. Ohne Mehrheit bleibt alles unsicher.
- Wiederholungszeichen, Klammern 1 und 2, 8va-Klammern (Oktavfehler in 214, 20 Köpfe) und Tonartwechsel innerhalb einer Zeile werden nicht gelesen. Vektorweg: Vorzeichen stammen aus lab/vector_score.py, durations.py prüft sie nur nach (`pitch_ok`). Rasterweg: siehe Abschnitt Tonhöhe.
- Ganzpause gilt als ganzer Takt (richtig für alle Taktarten); eine Ganzpause als Dauer 16 in Takten mit anderer Länge wird nie angenommen.
- Takte von Seite zu Seite (Auftakt hinten, Wiederholung) werden nur innerhalb der Seite ergänzt. Bei Folgeseiten `timesig` weiterreichen.
- Spätere Zielwerte nach A6 waren vorab nicht festgelegt; diese Messung ist nur eine Bestandsaufnahme.

## Einbau in pipeline.py und Tonhöhe im Rasterweg

**Tonhöhe (Rasterweg)**: `raster_pitches()` in durations.py übernimmt von Claude 2 (Commit 32995350) nur die Vorzeichenlogik: Schlüssel und Vorzeichen per Mittelwertbild suchen, Vorzeichnung am Zeilenanfang (Oktaven-unabhängig), Versetzungszeichen gelten bis zum Taktstrich in genau der Lage, Auflösung hebt auf, Schlüsselwechsel, daraus MIDI. Taktstriche kommen aus dem Dauerweg (`res["bars"]`). `annotate` setzt im Rasterweg `notes[i]["pitch"]`, `alter`, `alter_source` ('Versetzung'|'Vorzeichnung'|'keine') und `accidental`; ohne erkannten Schlüssel bleibt die Tonhöhe aus `heads` und `alter_source` ist None. pipeline.recognize übernimmt `pitch` aus dieser Antwort. Die Mittelwertbilder sind nur aus Entwicklungsstücken (Emmentaler) gebildet.

| Tonhöhe richtig (Köpfe, Wahrheit = Vektorwert) | vorher (lab/raster_pitch) | nachher |
|---|---|---|
| Prüftitel Scan | 1445 von 1455 | 1455 von 1455 |
| Prüftitel Foto | 1449 von 1454 | 1450 von 1454 |
| Entwicklung Scan | 3361 von 3398 | 3393 von 3398 |
| Entwicklung Foto | 2483 von 2493 | 2492 von 2493 |

Nie schlechter. Messskript: .local/arbeit/einbau/pitch_new.py.

**Gegenprobe der Dauer mit der Heuristik von Claude 2: nicht eingebaut.** Die Rasterdauer von L meldet als sicher (confidence >= 0,9, Takt nicht unsicher): Prüftitel Scan 1135 von 1351 Noten (0 falsch), Prüftitel Foto 889 von 1349 (0 falsch); Entwicklung Scan 1394 von 2255 (0 falsch), Entwicklung Foto 888 von 1486 (4 falsch). Es gibt also kaum falsch-sichere Noten, die eine Gegenprobe abfangen könnte, aber 4 von 888 im schwersten Fall. Die C2-Dauer meldet selbst weniger sichere Noten (Prüftitel Foto 711 von 1349 = 52,7 %), eine Schnittmenge läge darunter und damit nahe oder unter der 50-%-Grenze, und der Einbau brauchte die gesamte C2-Auswertung (Hals, Balken, Pausen, rund 600 Zeilen) zusätzlich. Messskript: .local/arbeit/einbau/sure_stat.py.

**pipeline.recognize**: je Seite `annotate` (Vektorweg mit pymupdf-Seite, sonst Raster; `timesig` von Seite zu Seite, `pickup_ok` nur Seite 0), dann `timeline`. `onset` läuft über Seiten fortlaufend (Seitenoffset = Summe der Taktlängen der Seite davor; bei unbekannter Länge ab dem Ende der letzten bekannten Note). Pausen werden nicht ausgegeben. Je Note `duration`, `voice`, `rhythm_uncertain` (onset oder duration None); `uncertain` bleibt reine Erkennungsunsicherheit (Tonhöhe fehlt oder Kopf-confidence < 0,9). warnings: "N Takte: Rhythmus unsicher, dort keine Fingersätze." Die x-Schätzung der Einsätze gilt nur noch als Rückfall (Dauererkennung fehlt oder scheitert), mit Warnung, und setzt `rhythm_uncertain`.

**pipeline.fingering**: `suggest_timed` je Hand mit dict-Noten (onset, duration, pitch, voice), Ergebnis je Note-id. Noten mit onset None bekommen Finger None und "Rhythmus unsicher", unsichere Erkennung bleibt "Erkennung unsicher". Rückfall auf `fingering.suggest` nur bei ImportError von timed.

**Ende-zu-Ende ohne Server** (Skript .local/arbeit/einbau/e2e.py, Ausgaben .local/arbeit/einbau/):

| Quelle | Noten | mit onset | Takte unsicher | Fingersatz-Issues | Laufzeit |
|---|---|---|---|---|---|
| melodie.pdf (Vektorweg, 1 Seite) | 254 | 236 (93 %; vor Vektorfix 168 = 66 %) | 2 (vorher 22) | 0 | annotate 0,04 s, gesamt 0,2 s |
| 2b/foto.jpg (Raster, 1 Seite) | 254 | 233 (92 %) | 3 | 0 | annotate 0,37 s, gesamt 1,3 s |

Erste Zeile melodie (rechte Hand): E5-D5-C5-H4 (Viertel, Finger 5-4-3-2), dann Achtel A4-C5-H4-D5 (Finger 1-3-2-5) und Viertel C5-G4 (4, 1), danach G5-F5-E5-C5. Der gedruckte Finger 5 auf E5 stimmt, der Lauf 5-4-3-2-1 ist natürlich. Der vierte Takt (H-A-Fis-G, Viertelpause vor dem Wiederholungszeichen) ist nach dem Vektorfix (Abschnitt unten) sicher.

## Vektorweg: Korrekturen an melodie.pdf (Auftrag Vektorweg)

Ausgangslage: melodie.pdf (Schumann Op. 68 Nr. 1) hatte nur 66 % Noten mit Einsatz, obwohl es der sauberste Eingang ist (Foto-Simulation 92 %). Zwei Ursachen, beide in durations.py:

1. **Hälse als Taktstriche.** Die Taktstrich-Suche nimmt schmale Rechtecke mit Systemhöhe. Hälse von Achteln in der linken Hand reichen genau von der obersten Linie über vier Linienabstände und erfüllten dieselbe Bedingung (Breite 0,3 statt 0,9 Punkte). Die linke Hand bekam 9 statt 4 Taktstriche, die Takte zerfielen in Stücke mit Summen 2, 4, 6, 8. Fix `_clean_bars`: ein Kandidat, der am Rand eines Notenkopfs ansetzt (0,3 Linienabstände), ist ein Hals. Dasselbe fing nebenbei Takte in 691 und 650 (dort 6 unsichere Takte weniger).
2. **Wiederholungszeichen als Verlängerungspunkte.** Die zwei Punkte des Wiederholungszeichens sind Glyphen `dots.dot` und wurden der Viertelpause davor zugeschlagen (Pause 6 statt 4, Takt 18 statt 16). Fix `_drop_repeat_dots`: zwei Punkte übereinander (Abstand eine Linie) neben einem Taktstrich oder am Systemanfang sind keine Dauerpunkte; ein einzelner Punkt neben dem Taktstrich bleibt.

Regressionstests: `VectorHelpers` in tests/unit/test_durations.py (ohne PDF, Hilfsfunktionen mit Punktkoordinaten). Ähnliche Stellen geprüft: Doppelstrichvereinigung und Systemanfangsstrich laufen jetzt in derselben Funktion; die Rasterwege nutzen keinen dieser Codepfade und sind unverändert (Messung gleich vorher/nachher).

| Vektorweg (Messskript .local/arbeit/vektor/meas.py) | vorher | nachher |
|---|---|---|
| melodie: Noten mit onset | 168 von 254 (66 %) | 236 von 254 (93 %) |
| melodie: Takte unsicher | 25 von 55 (inkl. Fehltakte) | 2 von 40 |
| 691 onset / unsichere Takte | 285 von 316 / 9 | 301 von 316 / 5 |
| 650 onset / unsichere Takte | 199 von 212 / 6 | 212 von 212 / 0 |
| 687, 39, 214, 218, 202, 203, 5 | unverändert | unverändert |
| als sicher gemeldet, (Tonhöhe, Dauer) gegen MIDI (Prüf- und Entwicklungstitel) | z. B. 691: 266 von 272, 650: 199 von 199 | 691: 282 von 288, 650: 212 von 212 |

Die als sicher gemeldeten, nicht MIDI-gleichen Noten bleiben dieselben (691: 6 wie zuvor, nicht untersucht; 39 und 214 wie zuvor: MIDI fasst Bindungen zusammen, 8va); es kamen keine falsch-sicheren hinzu. Rasterweg Prüf- und Entwicklungstitel (evalr, Scan und Foto): alle Zahlen identisch (zum Beispiel 691 Foto sicher 231 von 231, 5 Foto sicher 109 davon 103 richtig wie bisher).

**Verbleibende unsichere Takte in melodie (2 von 40)**: System 2 Takt 4 und System 6 Takt 4 (je Takt 8 der rechten Hand, Takt 12 und 20 im Stück). Obere Stimme dotted Viertel plus Achtel (8), untere Stimme zwei Vierergruppen Achtel (16): die obere Stimme beginnt mit einer im Notenbild nicht gedruckten Pause (LilyPond-Platzhalter) über 8. Das ist die bekannte Grenze "unsichtbare Pausen": nicht geraten, Takt bleibt unsicher (Einsätze None, kein Fingersatz). Die Foto-Simulation hat dort 3 unsichere Takte.

Nicht behandelt: 804 (32 % mit Einsatz, 192 von 268 Takten unsicher) bleibt wie zuvor; die Ursache ist nicht untersucht (die Taktstrichfehler sind es nur zu einem kleinen Teil: 196 auf 192 unsichere Takte).
