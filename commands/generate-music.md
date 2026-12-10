---
description: Musik lokal generieren (ACE-Step 1.5)
argument-hint: <Stil/Stimmung> [--text "Songtext"] [--sek 60]
allowed-tools: mcp__media-creation-tool__generate_music
---
Nutze das Tool `generate_music` des MCP-Servers `media-creation-tool`. Erzeuge einen Song für: $ARGUMENTS

- caption: Stil, Stimmung, Instrumente knapp auf Englisch. Ohne `--text` instrumental.
- `--text` -> lyrics mit [Verse]/[Chorus]-Tags; Gesangssprache als language.
- `--sek N` -> seconds (10-180, Standard 60). Gib die Datei aus und nenne den Pfad.

