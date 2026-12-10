---
description: Bild lokal generieren (Qwen Image 2.1) und im Chat zeigen
argument-hint: <Beschreibung> [--fast] [--breit|--hoch]
allowed-tools: mcp__media-creation-tool__generate_image
---
Nutze das Tool `generate_image` des MCP-Servers `media-creation-tool`. Erzeuge ein Bild für: $ARGUMENTS

- Prompt auf Englisch, knapp und nah am Wunsch.
- `--fast` -> quality="fast" (Sekunden), sonst "best" (2-3 Minuten).
- `--model <id>` -> model=<id>, z. B. flux2-klein-4b, chroma1-hd, juggernaut-xl, illustrious-xl (nur installierte Modelle).
- `--breit` -> 1344x768, `--hoch` -> 768x1344, sonst 1024x1024.
- Zeige das Bild und nenne den Pfad in einer Zeile.

