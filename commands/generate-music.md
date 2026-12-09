---
description: Musik lokal generieren (ACE-Step 1.5) und im Chat ausgeben
argument-hint: <Stil/Stimmung> [--text "Songtext"] [--sek 60]
allowed-tools: Bash(audiogen:*)
---
Erzeuge einen Song für: $ARGUMENTS

- Stil/Stimmung/Instrumente als knappe englische Beschreibung (`caption`). Ohne `--text` ist der Song instrumental.
- `--text` → Songtext mit `[Verse]`/`[Chorus]`-Tags, als `--lyrics` übergeben; Sprache des Gesangs mit `--lang de|en|...`.
- `--sek N` → Dauer (Standard 60, 10 bis 180).
- Befehl: `audiogen music "<caption>" --lyrics "<text>" --seconds N --lang de` (Bash-Timeout 600000; dauert etwa so lang wie der Song). Die letzte Zeile ist JSON mit `path` (oder `error`).
- Gib die Datei im Chat aus (SendUserFile, sonst Pfad als Link) und nenne die Caption in einer Zeile.
