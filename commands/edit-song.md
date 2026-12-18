---
description: Song lokal verändern – neuer Songtext oder Stil (ACE-Step 1.5)
argument-hint: <Pfad zum Song> <Änderung> [--teil 30-60] [--nah 0.5]
allowed-tools: mcp__media-creation-tool__edit_song
---
Nutze das Tool `edit_song` des MCP-Servers `media-creation-tool`: $ARGUMENTS

- Das erste Argument ist der Pfad zum Song (WAV, MP3, FLAC, OGG, M4A) -> song_path.
- Neuer Songtext -> lyrics mit [Verse]/[Chorus]-Tags; Gesangssprache als language.
- caption: Stil, Stimmung, Instrumente knapp auf Englisch (bei gleichem Stil den alten Stil beschreiben).
- `--teil A-B` -> how=repaint, start=A, end=B (Sekunden; nur dieser Teil wird neu). Sonst how=cover.
- `--nah X` -> closeness (0-1): wie viel von Melodie und Arrangement bleibt, Standard 0.5.
- Gib die Datei aus und nenne den Pfad.
