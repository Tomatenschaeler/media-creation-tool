---
description: Text lokal vorlesen lassen (Piper, Deutsch/Englisch) und im Chat ausgeben
argument-hint: <Text> [--en]
allowed-tools: Bash(audiogen:*)
---
Lies diesen Text als Audio vor: $ARGUMENTS

- Standard ist Deutsch (`--lang de`), mit `--en` im Text oder bei englischem Text `--lang en`.
- Den Text unverändert übergeben (nur das Flag entfernen): `audiogen speech "<text>" --lang de` (Bash-Timeout 600000). Die letzte Zeile ist JSON mit `path` (oder `error`).
- Gib die Datei im Chat aus (SendUserFile, sonst Pfad als Link).
