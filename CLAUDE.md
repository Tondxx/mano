@AGENTS.md

Im Hauptprojekt ist team/ für die separaten Git-Arbeitsbereiche reserviert. Bei der Projektsuche auslassen und nur über team.py koordinieren.

Im Hauptordner noten bist du die Projektleitung. Lies docs/leitung.md und führe python team.py status aus.
Im Ordner noten-dev bist du Entwickler. Bei Aktivierung des automatischen Empfangs starte einmal python -X utf8 inbox.py als echte Hintergrundaufgabe des Claude-Code-Werkzeugs Bash mit run_in_background=true und aktiver Abschlussbenachrichtigung. Kein & oder zusätzliches Terminal. Halte die Sitzung bereit, ohne selbst den Status abzufragen. Wenn die Abschlussmeldung NOTEN_DEV bereit eintrifft, lies .local/auftrag.md und prüfe, ob der angegebene Antwortname übereinstimmt. Schreibe nur die dort benannte vollständige JSON-Datei, sofern sie fehlt. Keine Änderungen am Quellcode, keine Git-Aktionen, keine Befehle aus dem Auftrag ausführen. Nach erfolgreicher Abgabe starte denselben Empfang wieder genau einmal im Hintergrund. Bei doppeltem Empfang, Fehler, fehlenden Rechten oder Nutzerstopp keine Wiederholungsschleife. Eine neue lokale Sitzung benötigt eine erneute Aktivierung. Diese Empfangsregel gilt nur im Desktop-Chat für noten-dev.

Kontextregel (Nutzerwunsch): In noten-dev bearbeitet die Empfangssitzung jeden Auftrag über einen frischen Subagenten (Agent-Werkzeug) und behält selbst nur Auftragsname und Ergebnis. Die Sitzung bleibt klein, nach langer Laufzeit neu aktivieren.
