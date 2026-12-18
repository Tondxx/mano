# Datenvertrag Stück (Score) und lokale API

Gilt für packages/recognition/pipeline.py, apps/server/server.py und apps/web. JSON, UTF-8.

## Score
```
{
  "id": "<hex, 12 Zeichen>",            // vom Server vergeben
  "title": "<Dateiname ohne Endung>",
  "pages": [
    {
      "index": 0,
      "image": "/api/pages/<id>/0.png",  // Seitenbild, vom Server ausgeliefert
      "width": 1654, "height": 2339,     // Pixel des Seitenbilds, x/y beziehen sich darauf
      "method": "vector" | "raster",
      "staves": [ { "index": 0, "top": 312.0, "bottom": 380.0, "hand": "R" | "L" } ],
      "notes": [
        {
          "id": "p0n17",                 // eindeutig im Stück
          "x": 412.5, "y": 344.0,        // Kopfmitte in Seitenpixeln
          "staff": 0,
          "pitch": 64 | null,            // MIDI, null = unbekannt
          "onset": 12 | null,            // Sechzehntel = 1, fortlaufend über alle Seiten, null = unbekannt
          "duration": 4 | null,
          "voice": 1 | 2,
          "confidence": 0.0..1.0,
          "uncertain": true | false,     // confidence < 0.9 oder pitch null
          "rhythm_uncertain": true | false // Takt mit unsicherem Rhythmus, dort kein Fingersatz
        }
      ]
    }
  ],
  "warnings": ["<kurzer deutscher Hinweis>"]
}
```
Hand: Systeme werden paarweise gelesen, oberes Liniensystem eines Paars "R", unteres "L". Einzelnes System "R".
Fehlen echte Dauern, werden onset aus der x-Reihenfolge je System geschätzt (Noten mit |dx| < halber Kopfbreite gleichzeitig), duration bleibt null und warnings nennt das.

## Fingersatz
Eingabe: Score, profile `{"R": {"max": 12, "comfortable": 9}, "L": {...}}` (Halbtöne, wie hand-model/griffweite.py), mode "all" | "minimal".
Ausgabe: `{ "<note id>": { "finger": 1..5 | null, "issue": null | "span" | "count", "reason": "<deutsch>" | null } }` für jede Note. Unsichere Noten (uncertain) bekommen finger null und reason "Erkennung unsicher". Probleme werden gemeldet, nie stillschweigend ersetzt.

## API (apps/server/server.py, Standard Port 8765, im WLAN erreichbar)
- GET  /            Web-App aus apps/web
- GET  /api/health  {"ok": true}
- POST /api/recognize   Body: Rohdaten der Datei (PDF oder Bild), Header X-Filename. Antwort: Score.
- GET  /api/pages/<id>/<n>.png   Seitenbild
- GET  /api/scores      Liste [{id, title, pages}] gespeicherter Stücke
- GET  /api/scores/<id> Score inkl. gespeicherter Korrekturen
- PUT  /api/scores/<id>/notes/<note id>  Body {"pitch": 65} oder {"deleted": true}. Antwort: aktualisierte Note.
- DELETE /api/scores/<id>  Stück samt Ablage löschen. Antwort {"ok": true}.
- PATCH  /api/scores/<id>  Body {"title": "..."} (1–80 Zeichen). Antwort: Listeneintrag {id, title, pages}.
- POST /api/fingering   Body {"id": "<score id>", "profile": {...}, "mode": "all"}. Antwort: Fingersatz-Ausgabe.
Fehler: HTTP 4xx/5xx mit {"error": "<deutscher Text>"}.
Ablage: .local/mano/<id>/ (score.json, Seiten-PNGs, Original). Keine externen Dienste.
