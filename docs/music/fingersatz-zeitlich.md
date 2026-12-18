# Fingersatz mit Zeit (timed.py)

Modul packages/fingering-engine/timed.py, Funktion `suggest_timed(notes, hand, max_span, comfortable_span, mode="all")`. Die alte Funktion `fingering.suggest` bleibt unverändert und wird von timed.py nur mitbenutzt (Bewegungskosten).

## Schnittstelle
- `notes`: Liste von dicts `onset` (ganzzahlig >= 0 oder None, Zeiteinheiten, Sechzehntel = 1), `duration` (ganzzahlig >= 1 oder None = nicht gehalten), `pitch` (MIDI 0 bis 127 oder None), `voice` (beliebig, ändert nichts an der Wahl: alle Stimmen einer Hand teilen sich die fünf Finger). Reihenfolge und Zusatzfelder (z. B. `id`) sind frei.
- `hand` "R" oder "L", `max_span`/`comfortable_span` wie `griffweite.spans(...)` (0 <= comfortable <= max <= 24), `mode` "all" oder "minimal". Ungültige Werte: ValueError. Elemente, die keine dicts sind (alte Anschlagslisten): TypeError, damit `pipeline.fingering` (fängt TypeError) auf `fingering.suggest` zurückfällt.
- Ergebnis: Liste gleicher Länge und Reihenfolge, je Note `{"finger": 1..5|None, "issue": None|"span"|"count", "reason": str|None}`.
  - span: "Griff zu weit für dein Handprofil"; count: "Mehr als fünf Töne gleichzeitig"; onset None: "Rhythmus unsicher"; pitch None: "Erkennung unsicher". Sonst reason None.
- Einbau in pipeline.fingering (nicht verändert): je Hand die Noten (ohne uncertain) als `[{onset, duration, pitch, voice}]` in `timed(...)` geben; das Ergebnis je Note direkt nach Note-ID übernehmen (finger, issue, reason). Der bisherige Gruppierungsschritt zu Anschlägen entfällt, ebenso der Fallback auf Notenlisten.

## Kostenmodell (alle Gewichte geschätzt)
1. Anschläge: Noten gleichen Einsatzes (alle Stimmen) bilden einen Anschlag, gleiche Tonhöhe zählt einmal. Ein Ton klingt von onset bis onset+duration; ein erneuter Anschlag derselben Tonhöhe beendet den alten.
2. Gehaltene Töne: Der Finger eines noch klingenden Tons ist belegt; neue Töne bekommen nur freie Finger. Der Zustand der Optimierung (dynamische Programmierung) enthält die Finger der klingenden Töne.
3. Griffweite: nur für gleichzeitig klingende Töne (gehaltene plus neue), Paare benachbarter Töne gegen Fingerabstand wie in fingering.py. Vertauschte Fingerreihenfolge (R aufsteigend, L absteigend) kostet 8.
4. Bewegung zwischen Anschlägen wie in fingering.py (Untersatz, Überschlag, gleicher Finger, Lagenwechsel). Zusätzlich: Pause von mindestens 4 Einheiten halbiert die Bewegungskosten; Lagenwechsel bei gehaltenem Ton +4; Untersatz/Überschlag auf C, F, G -0,4; Untersatz/Überschlag am Halbton -0,5 (rechts beide, links nur Untersatz).
5. Schwarze Taste: Daumen oder kleiner Finger darauf +0,8 (nur Kosten, kein Verbot).
6. Probleme: Klingen mehr als fünf Töne gleichzeitig (auch mit gehaltenen), "count". Ist der Abstand der klingenden Töne größer als max_span, "span". Die neu angeschlagenen Noten bekommen finger None; gehaltene Noten behalten ihr Ergebnis von vorher. Die Kette wird dort getrennt (kein Planen über das Problem hinweg), nichts wird still ersetzt.
7. Einsatz None: nicht gefingert, erscheint in keinem Anschlag, bricht die Kette nicht.
8. "minimal" blendet nur aus (Wahl bleibt gleich): gezeigt werden Einstieg eines Abschnitts, Untersatz/Überschlag/Lagenwechsel, andere Tonzahl und Wechsel zwischen Halten und Nichthalten.

## Beispiele (Ergebnis des Moduls, Halbtonzahlen MIDI)
Profil max 12, bequem 9.

| Beispiel | Hand | Finger |
|---|---|---|
| C-Dur zwei Oktaven aufwärts C4 bis C6 | R | 1 2 3 1 2 3 4 1 2 3 1 2 3 4 5 |
| C-Dur zwei Oktaven abwärts C6 bis C4 | R | 5 4 3 2 1 3 2 1 4 3 2 1 3 2 1 |
| C-Dur aufwärts C2 bis C4 | L | 5 4 3 2 1 4 3 2 1 3 2 1 3 2 1 |
| C-Dur abwärts C4 bis C2 | L | 1 2 3 4 1 2 3 1 2 3 1 2 3 4 5 |
| Fünftonlage C D E F G F E D C | R | 1 2 3 4 5 4 3 2 1 |
| Fünftonlage C3 bis G3 und zurück | L | 5 4 3 2 1 2 3 4 5 |
| Alberti-Bass C3 G3 E3 G3 (je Achtel) | L | 5 1 3 1, wiederholt gleich |
| Gehaltenes E4 (Halbe/Ganze) unter G3 A3 G3 E3 | L | Halteton 1, Melodie 5 4 5 5 |
| Gehaltenes C4 unter E4 G4 F4 E4 | R | Halteton und Melodie nie gleicher Finger (Test) |
| Gehaltenes C3 unter Melodie G4 A4 | R | alle "span" (Abstand 19 > 12), nichts ersetzt |
| Zweiklänge C+E, D+F | R | 1+3, 1+4 |
| Schwarze Tasten Db Eb Gb Ab Bb | R | 2 3 1 2 3 (Daumen auf Gb ist die Kostenwahl, kein Verbot) |
| C4 + E6 gleichzeitig | R | beide "span" |
| Sechs Töne gleichzeitig | R | alle "count" |

Zur Tonleiter: Rechts entspricht das Ergebnis dem üblichen Fingersatz (Untersatz am Halbton E-F und H-C). Links liegen die Daumen bei G, D, G, C statt dem üblichen G, C, G, C (aufwärts) und der Wechsel kommt bei Gleichstand an anderer Stelle (abwärts 1 2 3 4 1 2 3 statt 1 2 3 1 2 3 4): beide Wege kosten im Modell gleich viel. Spielbar, aber nicht die Schulregel.

## Messung
Eine Seite mit 300 Noten je Hand (150 Anschläge, zwei Stimmen, jede vierte Unterstimme gehalten, dazu Zufallstöne): 0,04 s. Dichte Dreiklangsfolgen mit Halten: 0,014 s. Grenze im Test: unter 1 s.

## Grenzen
- Keine Pausen-, Takt-, Phrasen- oder Tonartkenntnis; die Daumen-Vorliebe für C, F, G ist eine Näherung.
- Ein lang gehaltener Ton, der weit von der laufenden Stimme entfernt liegt, macht jede gleichzeitige Note der Hand zum "span", auch wenn die Spielerin ihn in der Praxis loslassen würde (Pedal). Der Hinweis ist ehrlich, aber streng.
- Stimmenführung (zwei Hände tauschen Töne) wird nicht geplant; die Zuordnung zur Hand kommt von außen.
- Gewichte sind geschätzt und nicht an echten Spielern geprüft. Kein Versprechen anatomischer Spielbarkeit oder musikalischer Perfektion.
- Wiederholte Tonfolgen mit Fingerwechsel auf demselben Ton (Fingerwechsel, Glissando-Tricks) sind nicht modelliert.
