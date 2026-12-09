---
description: Sound-Effekt lokal generieren (Stable Audio 3 SFX) und im Chat ausgeben
argument-hint: <Beschreibung> [--sek 6]
allowed-tools: Bash(audiogen:*)
---
Erzeuge einen Sound-Effekt für: $ARGUMENTS

- Übersetze/verbessere die Beschreibung knapp ins Englische, bleibe beim Wunsch des Nutzers.
- `--sek N` im Text → Dauer in Sekunden (Standard 6, max 30).
- Befehl: `audiogen sfx "<prompt>" --seconds N` (Bash-Timeout 600000). Der Prozess endet von selbst; die letzte Zeile ist JSON mit `path` (oder `error`).
- Gib die Datei im Chat aus (SendUserFile, sonst Pfad als Link) und nenne den verwendeten Prompt in einer Zeile.
