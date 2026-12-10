---
description: Bild lokal bearbeiten (Qwen Image 2.1) und im Chat zeigen
argument-hint: <Bildpfad> <Änderung>
allowed-tools: mcp__media-creation-tool__edit_image
---
Nutze das Tool `edit_image` des MCP-Servers `media-creation-tool`. Bearbeite ein Bild: $ARGUMENTS

- Erstes Argument ist der Bildpfad (absolut). Ohne Pfad: das neueste Bild im out-Ordner aus den letzten Ergebnissen.
- Die Änderung knapp auf Englisch formulieren.
- Zeige das Ergebnis und nenne den Pfad in einer Zeile.

