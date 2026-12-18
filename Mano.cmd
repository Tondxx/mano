@echo off
rem Mano starten: Server hochfahren und den Browser auf diesem PC öffnen.
chcp 65001 >nul
rem In den Ordner dieser Datei wechseln
cd /d "%~dp0"
rem Browser nach kurzer Wartezeit öffnen (Server startet parallel)
start "" cmd /c "timeout /t 2 /nobreak >nul & start http://localhost:8765"
rem Server im Vordergrund; dieses Fenster offen lassen
python -X utf8 apps\server\server.py --port 8765 --host 0.0.0.0
pause
