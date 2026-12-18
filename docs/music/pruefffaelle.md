# Prüffälle: musikalische Fehlerrisiken der Notenerkennung

Grundlage ist docs/notenerkennung.md. Dort ist belegt: Köpfe und Tonhöhen werden meist gefunden (1445 von 1460 im Raster), aber es gibt keine belastbare Unterstützung für Balken, Hälse, Pausen, Bindungen, Vorzeichen und Stimmen innerhalb einer Hand. Die MIDI-Reihenfolge stimmt nur bei 607 von 701 Gruppen. Ein ausgefüllter Kopf unterscheidet keine Viertel von Achteln. Daraus folgt: Positionen und Tonhöhen sind brauchbar, Dauer, Einsatz und Stimmenzuordnung sind es noch nicht.

Alle Beispiele sind selbst komponiert und enthalten keine privaten Daten. Es wird kein Produktcode vorausgesetzt. Die Beispiele sind Soll-Ausgaben für künftige Tests. Dauer in MusicXML-Einheiten bei divisions=2 (Viertel=2, Achtel=1, Halbe=4).

## Prioritäten

| Rang | Risiko | Folge bei Fehler | Fälle |
|---|---|---|---|
| P1 | Dauer und Taktsumme (Balken, Fähnchen, Hälse, Punkte) | Alle Folgeeinsätze verschoben, Fingersatz falsch | F1, F2, F3 |
| P1 | Stimmen innerhalb einer Hand, gehaltene Töne | Gleichzeitige Griffe falsch geplant, Handgrenze verfehlt | F4, F5 |
| P1 | Vorzeichen (Vorzeichnung, Versetzung im Takt) | Falsche Tonhöhe, falsche Griffweite | F6 |
| P2 | Pausen | Einsätze verschoben, Pausen als Töne gezählt | F7 |
| P2 | Bindungen und Haltebögen | Ton doppelt gespielt | F8 |
| P2 | Akkorde, versetzte Köpfe | Zweiklang als Folge gelesen oder umgekehrt | F9 |
| P3 | Mehrere Systeme, Systemwechsel, Klammer | Takte vertauscht, Hand falsch zugeordnet | F10 |
| P3 | Fotos (Perspektive, Schatten, Knicke) | Systeme übersehen, Linien verbogen | F11 |

## Allgemeine Abnahmekriterien

A1. Je Takt muss die Summe der Dauern je Stimme der Taktlänge entsprechen. Sonst wird der Takt als unsicher markiert und es wird kein Fingersatz berechnet.
A2. Gleichzeitige Griffe (gleicher Einsatz) und nacheinander gespielte Intervalle werden getrennt geprüft. Die Spannweite eines Griffs gilt gegen die Handgrenze der jeweiligen Hand. Folgeintervalle gelten gegen den Lagenwechsel.
A3. Ein unerreichbarer Griff wird gemeldet, nicht stillschweigend ersetzt.
A4. Unsichere Erkennung wird sichtbar und korrigierbar angezeigt. Es gibt keinen stillen Standardwert.
A5. Jeder Fall hat einen Regressionstest. Ein Fehler im Fall verhindert die Freigabe der Stufe.
A6. Testgrößen: je Fall mindestens drei Varianten (Raster, simuliertes Foto, anderer Notensatz). Zielwerte werden vor dem Lauf festgelegt. Ergebnisse werden nur als Messung für diese Testfälle berichtet.

## F1 Balken und Fähnchen (Dauer)

Eingabe: ein Takt 4/4 mit vier Achteln, zwei Gruppen mit je einem Balken (c1 d1 | e1 f1), danach eine Viertel und eine Halbe-Hälfte. Variante: dieselben Achtel mit Einzelfähnchen.

Erwartet (Auszug MusicXML):

```xml
<measure number='1'>
 <attributes><divisions>2</divisions><time><beats>4</beats><beat-type>4</beat-type></time></attributes>
 <note><pitch><step>C</step><octave>4</octave></pitch><duration>1</duration><type>eighth</type><beam number='1'>begin</beam></note>
 <note><pitch><step>D</step><octave>4</octave></pitch><duration>1</duration><type>eighth</type><beam number='1'>end</beam></note>
 <note><pitch><step>E</step><octave>4</octave></pitch><duration>1</duration><type>eighth</type><beam number='1'>begin</beam></note>
 <note><pitch><step>F</step><octave>4</octave></pitch><duration>1</duration><type>eighth</type><beam number='1'>end</beam></note>
 <note><pitch><step>G</step><octave>4</octave></pitch><duration>4</duration><type>half</type></note>
</measure>
```

Abnahme: Summe 8 = Taktlänge. Beide Varianten liefern dieselben Dauern. Ein Balken zwischen zwei Köpfen ohne Hals gilt als Fehler und wird gemeldet. Sechzehntel (zwei Balken) werden von Achteln getrennt.

## F2 Hälse, Halbe und Viertel

Eingabe: ausgefüllter Kopf mit Hals = Viertel, hohler Kopf mit Hals = Halbe, hohler Kopf ohne Hals = Ganze. Hals nach oben und nach unten.

Erwartet (Text):

```
T1 C4 q(2) | T1 E4 h(4) | T2 G4 w(8)
```

Abnahme: Hals oben und unten liefern dieselbe Dauer. Fehlender Hals wird nicht als Viertel angenommen, sondern als unsicher markiert (siehe docs/notenerkennung.md: ausgefüllter Kopf allein unterscheidet keine Viertel von Achteln).

## F3 Punktierte Noten und Triolen

Eingabe: punktierte Viertel plus Achtel, danach eine Achteltriole.

Erwartet: Dauern 3 und 1 bei divisions=2, die Triole als drei Köpfe mit time-modification 3:2 und Dauer je 2/3 Achtel. Die Taktsumme bleibt Taktlänge.

Abnahme: Ein Punkt neben dem Kopf wird als Verlängerung gezählt, ein Staccatopunkt unter oder über dem Kopf nicht. Die Triole darf nicht als drei volle Achtel gelten.

## F4 Zwei Stimmen in einer Hand

Eingabe: rechte Hand, Violinschlüssel, Oberstimme mit nach oben gerichteten Hälsen (Halbe e2), Unterstimme mit nach unten gerichteten Hälsen (zwei Viertel c1 d1). Beide Stimmen in einem System.

Erwartet (Auszug):

```xml
<note><pitch><step>E</step><octave>5</octave></pitch><duration>4</duration><voice>1</voice><staff>1</staff></note>
<backup><duration>4</duration></backup>
<note><pitch><step>C</step><octave>5</octave></pitch><duration>2</duration><voice>2</voice><staff>1</staff></note>
<note><pitch><step>D</step><octave>5</octave></pitch><duration>2</duration><voice>2</voice><staff>1</staff></note>
```

Abnahme: Es entstehen zwei getrennte Stimmen (voice 1 und 2) mit je voller Taktlänge. Der Einsatz des Tons in Stimme 1 gilt gleichzeitig mit dem ersten Ton von Stimme 2. Zusammengelegte Stimmen (alles als eine Folge) gelten als Fehler. Gleichzeitige Griffe werden gegen die Handgrenze der Hand geprüft.

## F5 Gehaltene Töne unter laufender Melodie

Eingabe: linke Hand hält ein ganzes C (c1) über vier Viertel der rechten Hand (g1 a1 g1 e1) im selben Takt. Außerdem: gehaltene Halbe in der Hand und laufende Viertel in derselben Hand.

Erwartet:

```
Takt 1, t=0: C3 (w, Stimme 2) + G4 (q, Stimme 1) = gleichzeitig
Takt 1, t=2: C3 gehalten + A4 = gleichzeitig
```

Abnahme: Der gehaltene Ton bleibt als belegter Finger bis zum Ende seiner Dauer. Der Fingersatz darf diesen Finger nicht für die laufende Stimme verwenden (Hinweis in docs/phase1.md: gehaltene Stimmen sind noch nicht berücksichtigt). Wechselt die Zahl gleichzeitiger Töne, ändert sich die Anzeige im Minimalmodus.

## F6 Vorzeichen

Eingabe a) Vorzeichnung G-Dur (ein Kreuz), Takt f1 g1 a1 f1. Eingabe b) Versetzungszeichen im Takt: c1 cis1 c1(ohne Zeichen) und Auflösung im Folgetakt. Eingabe c) b-Vorzeichen als Versetzung vor einem Ton, danach gleiche Tonhöhe im selben Takt.

Erwartet:

```
a) F#4 G4 A4 F#4  (Vorzeichnung gilt für alle F, auch in anderer Oktave)
b) C4 C#4 C#4 | C4   (Versetzung gilt bis Taktende, im neuen Takt wieder aufgehoben)
c) Bb4 Bb4
```

Abnahme: Vorzeichnung gilt in allen Oktaven. Versetzung gilt nur in derselben Oktave bis zum Taktstrich. Ein Auflösungszeichen hebt auf. Die MIDI-Tonhöhe stimmt in allen drei Fällen. Fehler hier verfälschen die Griffweite um einen Halbton und sind in der Handgrenze nicht erkennbar.

## F7 Pausen

Eingabe: ein Takt 4/4: Viertelpause, Viertel c1, Achtelpause, Achtel d1, Halbe e1 (Zählzeit 3 bis 4).

Erwartet:

```xml
<note><rest/><duration>2</duration><type>quarter</type></note>
<note><pitch><step>C</step><octave>4</octave></pitch><duration>2</duration><type>quarter</type></note>
<note><rest/><duration>1</duration><type>eighth</type></note>
<note><pitch><step>D</step><octave>4</octave></pitch><duration>1</duration><type>eighth</type></note>
<note><pitch><step>E</step><octave>4</octave></pitch><duration>4</duration><type>half</type></note>
```

Abnahme: Pausen werden nicht als Töne gezählt und nicht ignoriert. Die Taktsumme bleibt Taktlänge. Ganztaktpause (Ganzpause oder Halbepause) wird von Ganzer und Halber unterschieden (Lage unter oder auf der Linie). Bei Pausenfehlern wird der Takt als unsicher markiert und kein Fingersatz berechnet.

## F8 Bindungen und Haltebögen

Eingabe: c1 Halbe, übergebunden an c1 Viertel im Folgetakt. Zusätzlich ein Legatobogen über c1 d1 e1 (keine Bindung).

Erwartet:

```xml
<note><pitch><step>C</step><octave>4</octave></pitch><duration>4</duration><tie type='start'/></note>
<!-- Taktstrich -->
<note><pitch><step>C</step><octave>4</octave></pitch><duration>2</duration><tie type='stop'/></note>
```

Abnahme: Eine Bindung zwischen gleichen Tonhöhen erzeugt eine gehaltene Note, keinen zweiten Einsatz und keinen neuen Finger. Ein Legatobogen über verschiedene Tonhöhen wird nicht als Bindung gewertet. Ein Bogen über Taktstrich und Systemwechsel bleibt erhalten. Ein Bogen, der nur durch einen Tonhöhenwechsel getrennt ist, gilt nicht als Bindung.

## F9 Akkorde und versetzte Köpfe

Eingabe a) Dreiklang c1 e1 g1 mit gemeinsamem Hals. Eingabe b) Sekunde (c1 d1) mit seitlich versetzten Köpfen. Eingabe c) Akkord mit sechs Tönen in einer Hand.

Erwartet:

```
a) C4+E4+G4 gleichzeitig, Dauer q
b) C4+D4 gleichzeitig, nicht nacheinander
c) Meldung: mehr als fünf Töne in einer Hand, nicht spielbar
```

Abnahme: Gleichzeitige Griffe und nacheinander gespielte Intervalle werden getrennt geprüft. Seitlich versetzte Köpfe (Sekunde) zählen als zwei Töne zur selben Zeit (docs/notenerkennung.md: gemeinsame Köpfe nur einmal, doppelt gedruckte Köpfe zählen einmal). Der Dreiklang überschreitet die Grenze Maximalweite 12 Halbtöne nicht (C bis G sind 7). Ein Griff über der Grenze der Hand wird als unerreichbar gemeldet.

## F10 Mehrere Systeme und Klammer

Eingabe: zwei Systempaare (Violin- und Bassschlüssel mit Klammer) auf einer Seite, der Takt am Zeilenende endet mit Auftakt in der Folgezeile. Ein Notensystem pro Zeile ohne Klammer.

Erwartet: Takte 1 bis 4 im ersten Paar, 5 bis 8 im zweiten Paar, Hand pro System korrekt (oben rechte, unten linke Hand). Auftaktdauer plus Schlusstaktdauer ergibt volle Taktlänge.

Abnahme: Alle Systeme werden gefunden (Vergleich: 54 von 54 in docs/notenerkennung.md). Takte werden in Lesereihenfolge nummeriert. Ein Notensystem ohne Klammer wird nicht stillschweigend als zweite Hand genommen. Wiederholungen und Klammer 1 und 2 werden gemeldet, wenn sie nicht unterstützt werden.

## F11 Fotos

Eingabe: dieselben Takte wie F1, F4, F7 als simuliertes Foto mit Drehung, Schatten, Rauschen und Unschärfe, außerdem starke Perspektive vor Korrektur, Seitenknick in der Mitte, angeschnittener Rand und Fingerabdruck.

Erwartet: Ergebnis gleich dem Raster, außer Meldung bei schlechter Qualität.

Abnahme: Gleiche Dauern, Tonhöhen und Stimmen wie im Raster. Bei starker Perspektive wird abgelehnt oder nach Korrektur gelesen (wie in docs/phase1.md). Ein angeschnittener Rand wird gemeldet. Echte Fotos fehlen noch; ohne sie gilt kein Fall F11 als bestanden.

## Reihenfolge der Umsetzung

1. A1 als automatische Prüfung (Taktsumme) vor jedem Fingersatz einbauen.
2. F1, F2, F7 mit Testbildern ergänzen, weil sie die Einsätze bestimmen.
3. F4, F5, F9 mit einer Handgrenzen-Prüfung koppeln.
4. F6 und F8 gegen MIDI vergleichen.
5. F10 und F11 mit anderem Notensatz und echten Fotos wiederholen.

## Offene Punkte

- Zielwerte je Fall sind noch nicht festgelegt und müssen vor der Messung bestimmt werden.
- Alle Beispiele sind als Soll gedacht. Ob die vorhandene Erkennung sie erfüllt, ist nicht gemessen.
- Persönliche Vorlieben (Fingersatzstil) werden getrennt von musikalischen Regeln behandelt und sind hier nicht abgedeckt.
