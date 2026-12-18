# Noten · Phase 0
Google ist standardmäßig pausiert. Alle Google-Schritte unten entfallen. Zur späteren Aktivierung die leere Datei `.local/google-active` im Hauptordner anlegen. Im Desktop-Modus prüft der Modelltest nur aktive CLI-Rollen.
## Claude Desktop mit zwei bereits angemeldeten Fenstern
Lokal im Code-Reiter arbeiten. Fenster 2 im Ordner noten/team/noten-dev mit „Lies CLAUDE.md neu und aktiviere den automatischen Empfang“ starten. Fenster 1 in noten mit „Lies CLAUDE.md und docs/leitung.md neu und koordiniere die freigegebene Runde automatisch“ starten. Keine zusätzlichen Worktrees. Die lokale Markierung .local/desktop aktiviert die Übergabe per Datei. Claude 2 wartet mit inbox.py im Hintergrund, Claude 1 startet team.py run im Hintergrund. Eine Antwort landet automatisch zur Prüfung im Rollenbranch. Nur Claude 1 nimmt geprüfte Vorschläge an. Produktumsetzung braucht das Go des Nutzers. Nach Sitzungsende oder Rechnerneustart den Empfang neu aktivieren. Bei Bedarf über die Aufgabenansicht der Sitzung stoppen. Claude 1 wählt beim Anlegen von Designaufträgen über --model luna, sol oder astra. Standard ist Sol. Der Verbindungstest nutzt Luna. Die persönliche Codex-Konfiguration bleibt unverändert. Der Desktop-Modus verwendet keine Claude-CLI-Zugangsdaten.

## Optionaler CLI-Betrieb
Doppelklick auf **Start.cmd** im Ordner noten. Python 3.11 und Git sind vorhanden. Keine zusätzlichen Python-Pakete nötig.

## Einmalig einrichten
1. Taste 1. Im Browser Claude-Konto für die Projektleitung anmelden. Das Fenster bis zum Abschluss offen lassen. Bei einer Abfrage den Code nur im lokalen Terminal eingeben.
2. Taste 2. Anderes Claude-Konto für die Entwicklung wählen. Falls der Browser automatisch Konto 1 auswählt, den angezeigten Anmeldelink in einem separaten Browserprofil öffnen. Claude Code mit dem jeweiligen Abo verwenden. Keine API-Schlüssel eintragen. Optionale kostenpflichtige Zusatznutzung bei den Anbietern prüfen.
3. Taste 4. Beide Claude-Profile, Codex und Google prüfen. Falls Google eine Verifizierung verlangt, den Link aus der Ausgabe im Browser öffnen und Schritte mit dem privaten Google-Konto des Probeabos abschließen. Für eine erneute Anmeldung Taste 3. Erneut 4 wählen. Erst eine erfolgreiche Kontingentanzeige bestätigt die Nutzbarkeit. Ohne Google bleiben design und dev nutzbar.
4. Taste 7 und TEST schicken je eine winzige Probe an Codex, Claude Dev und Antigravity. Das zählt gegen die lokalen und Anbieterlimits. Kein Projektinhalt, keine Dateiänderungen. Bei Fehlern zuerst 4 prüfen. Ein Fehler einer Rolle stoppt die anderen nicht.
5. Taste 5 öffnet Claude Code im Hauptprojekt. Projektordner bei Bedarf bestätigen. Erster Auftrag etwa „Lies docs/leitung.md, prüfe Phase 0 und melde mir offene Punkte. Noch keine App bauen.“ Mit /exit zurück zum Menü.

## Betrieb
- main ist der Schreibtisch der Projektleitung. Die drei Git-Worktrees unter team/ noten-design, noten-dev und noten-qa gehören den anderen Rollen. Nur im Hauptordner steuern. Im Desktop-Modus bleibt Account 2 im eigenen Arbeitsbereich.
- python team.py status zeigt die lokale Warteschlange und offene Rückmeldungen. Die SQLite-Datei .local/team.db ist nur lokal. Bei einem Umzug separat sichern, wenn alle Prozesse beendet sind. Git enthält die langfristigen Regeln und die Software. Kein Remote und kein Hintergrunddienst.
- Aufträge und Abnahme siehe docs/leitung.md. Ein Aufruf von run startet eine Runde. Die Leitung entscheidet über Prüfungen und Folgeaufträge. archive ID verwirft einen Auftrag aus der Warteschlange und bewahrt fertige Vorschläge auf einem Archivbranch. Abhängige Aufträge dann neu planen.
- Automatisierte Rollen liefern kleine vollständige Textdateien als JSON. Der lokale Prozess schreibt nach Pfadprüfung in den jeweiligen Worktree. Die Rollen erhalten nur gewählte Dateien, bisherige Zieltexte, Aufgabe und Regeln als Prompt. CLI-eigene Einstellungen und Anmeldeverfahren bleiben anbieterabhängig. Nur unkritische Daten verwenden. Kein automatischer Testlauf von generiertem Code.
- budget.json enthält pro Rolle die maximale Zahl lokaler Startversuche in 5 und 168 Stunden. Es sind vorsichtige Startwerte, keine Angaben über echte Tokens oder Restquoten. Interaktive Chats, externe Nutzung und Kosten sind darin nicht enthalten. Bei Fehlern keine automatischen Wiederholungsschleifen.
- Claude-Profile liegen außerhalb des Repositories unter %LOCALAPPDATA%/Noten. Google verwendet die lokale Antigravity-Anmeldung, Codex den bestehenden ChatGPT-Login. Zugangsdaten und Verifizierungslinks nie in den Chat kopieren.
- python -m unittest -v prüft das Zusammenspiel ohne KI in temporären Git-Repositories. python team.py setup richtet auf einem neuen Rechner die Arbeitskopien ein. Windows-Pfade für die Programme stehen am Anfang von team.py.

## Nächster Meilenstein nach Freigabe
Notenerkennung und Fingersatzlogik mit selbst erstellten oder freigegebenen Beispielen prüfen. Eine gut lesbare und eine schwierige Seite vergleichen. Parallel kann Codex die Gestaltung vorbereiten. Architektur und Bibliotheken erst anhand der Ergebnisse festlegen.
