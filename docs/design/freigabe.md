# Freigabe
Stand 2026-12-18, Entscheidung des Nutzers im Chat.

Der Nutzer hat die Vorlagenbilder docs/design/v4-start.png bzw. vorlage-bibliothek.png (Bibliothek, Name Mano) und docs/design/v4-noten.png bzw. vorlage-leser.png (Leseansicht mit Seitenleiste Fingersätze und Handprofil) selbst mit Astra 6.3 erzeugt und sagt: "darauf bauen wir". Diese beiden Bilder sind verbindlich. Frühere Entwürfe (Entwurf A/B, Bildrunden 1 bis 3) sind verworfen.

Umfang der ersten Umsetzung (Prototyp, Beispieldaten, kein Upload, keine Erkennung):
1. Bibliothek wie Vorlage 1.
2. Leseansicht wie Vorlage 2 mit mehreren Systemen, Umschalter Aus, Wenige, Alle, Handprofil je Hand.
3. Noten aus echtem Notensatz (SVG aus Verovio), nicht gezeichnet.

Nutzerwunsch: Weiterleiten statt nachfragen, keine manuellen Weiter-Nachrichten. Ob "darauf bauen wir" für weiteren Umfang gilt (Upload, Erkennung, Foto), ist nicht erklärt. Dafür wieder eine Freigabe einholen.

## Freigabe 2 (2026-12-18)
Nutzer im Chat: Claude 1 soll "das restliche Programm fertig bauen, step by step mit Subagents". Damit freigegeben: lokaler Server, echter Upload (PDF/Foto), Erkennung, Korrektur, Fingersatz auf echten Daten, Meldung unerreichbarer Griffe, Bibliothek mit gespeicherten Stücken. Optik bleibt an v4-start.png und v4-noten.png gebunden. Datenvertrag: packages/contracts/score.md. Bauplan: docs/bauplan.md.
