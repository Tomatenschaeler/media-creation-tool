---
description: Text lokal vorlesen (10 Sprachen, 9 Stimmen, Stimme klonen)
argument-hint: <Text> [--stimme serena|ryan|…|my:<Name>] [--klonen <Audiodatei>]
allowed-tools: mcp__media-creation-tool__generate_speech, mcp__media-creation-tool__save_voice
---
Nutze das Tool `generate_speech` des MCP-Servers `media-creation-tool`. Lies diesen Text vor, unverändert: $ARGUMENTS

- Sprache selbst erkennen: de, en, fr, es, it, pt, ru, ja, ko oder zh.
- `--stimme <id>` setzt voice. Weibliche Stimmen: serena, vivian, ono_anna, sohee. Männliche: ryan, aiden, uncle_fu, eric, dylan. Schnell (nur de/en): thorsten. Gespeicherte Stimmen: `my:<Name>`.
  - „weiblich“ ohne Namen → serena.
  - „männlich“ ohne Namen → ryan.
- `--klonen <Pfad>` setzt ref_audio (absoluter Pfad). Ist der Wortlaut der Probe bekannt, setze ihn als ref_text.
- Soll eine Stimme dauerhaft gespeichert werden, nutze `save_voice`.
- Die Flags nicht mitlesen. Gib die Datei aus und nenne den Pfad.
