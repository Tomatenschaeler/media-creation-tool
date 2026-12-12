# Media Creation Tool

[English](README.md) · **Deutsch**

Bilder, Videos, Musik, Sound-Effekte und Sprache komplett lokal auf dem eigenen Windows-PC erzeugen.
Du nutzt es als native Windows-App (WinUI 3) oder direkt im Chat von Claude, LM Studio und anderen MCP-Clients.
Keine Cloud, kein Konto, keine Telemetrie: Außer den Modell-Downloads, die du selbst startest, verlässt nichts deinen PC.

> **Haftungsausschluss:** Für alles, was du mit diesem Tool erstellst, bist allein du verantwortlich. Die Entwickler
> distanzieren sich ausdrücklich von allen von Nutzern erstellten Inhalten. Siehe [Nutzungsbedingungen](TERMS.md#deutsch).

**Die App:**
- **Assistent:** Schreib einfach, was du willst, z. B. „erstelle einen Gangster-Rap-Song“. Ein kleines lokales Sprachmodell wählt das passende Werkzeug und alle Einstellungen (Songtext, Stil, Länge, Prompt, Bildformat, Stimme) und erstellt es. Jede Karte zeigt die gewählten Einstellungen; „Im Formular anpassen“ übernimmt sie zum Feinschliff. Läuft eingebaut (llama.cpp, Qwen3 4B/8B) oder über LM Studio bzw. Ollama.
- **Erstellen:** Links beschreibst du, was entstehen soll, in der Mitte erscheint das Ergebnis. Bilder lassen sich zoomen, Videos und Audio laufen im eingebauten Player.
- **Verlauf:** Unten liegt ein Filmstreifen mit allem, was bisher entstanden ist.
- **Import und Export:** Eigene Bilder importierst du per Knopf oder Drag & Drop und bearbeitest sie; fertige Dateien exportierst du an einen beliebigen Ort.
- **Darstellung:** Hell, dunkel oder wie Windows. Oberfläche auf Deutsch oder Englisch (Einstellungen).

| Was | Modell | Slash-Befehl |
| --- | --- | --- |
| Bild | Qwen Image 2.1, Z-Image-Turbo; optional FLUX.2 klein 4B, Chroma1-HD, FLUX.1 schnell, Juggernaut XL, Illustrious XL | `/generate-image` |
| Bild bearbeiten | Qwen Image 2.1; optional FLUX.2 klein 4B, FLUX.1 Kontext dev | `/edit-image` |
| Video | Wan2.2 TI2V 5B; optional Wan2.1 1.3B | `/generate-video` |
| Musik | ACE-Step 1.5 | `/generate-music` |
| Sound-Effekt | Stable Audio 3 Small SFX | `/generate-sfx` |
| Assistent | Qwen3 4B Instruct; optional Qwen3 4B abliterated, Qwen3 8B; oder ein Modell aus LM Studio/Ollama | – |
| Stimme | Qwen3-TTS: 10 Sprachen, 4 weibliche + 5 männliche Stimmen, Stimme klonen aus 5–30 s Audio; Piper (schnell, de/en, optional 13 weitere Stimmen in 5 Sprachen) | `/generate-speech` |

**Modelle in der App:** Unter „Modelle“ installierst und entfernst du alle Modelle mit einem Klick, filterbar nach Bereich, Größe (bis 5/8/12 GB) und Inhaltsfilter (*ohne Inhaltsfilter*, *wenig gefiltert*, *gefiltert*). Gemeinsame Dateien (VAE, Text-Encoder) werden nur einmal geladen. Jede Karte zeigt die Lizenz des Modells, an die du dich halten musst.

**Stimme klonen:** Nimm in der App unter „Stimme › Stimme klonen“ eine Probe auf oder wähle eine Audiodatei und vergib einen Namen. Danach spricht die Stimme alle 10 Sprachen. **Klone nur Stimmen, deren Sprecher ausdrücklich eingewilligt hat.**

## Installation (Windows 10/11)

1. Zip aus [Releases](../../releases) laden – `…-de-…` für Deutsch, `…-en-…` für Englisch – und dorthin entpacken, wo es bleiben soll (z. B. `D:\media-creation-tool`).
2. `install.bat` doppelklicken, die Bedingungen annehmen und wählen:
   - **Als normale App:** Verknüpfungen auf Desktop und im Startmenü, Eintrag unter *Einstellungen › Apps* (dort deinstallieren); Claude Desktop, Claude Code und LM Studio werden verbunden.
   - **Nur dieser Ordner:** Außerhalb des Ordners wird nichts angelegt. Start mit `Media Creation Tool.bat`. Ordner löschen, und alles ist weg.

Der Installer lädt keine Modelle; die wählst du danach in der App unter „Modelle“ (je 0,3–11 GB; die als „Empfohlen“ markierten zusammen ca. 39 GB).
Alles landet in diesem einen Ordner: Python, Engines, Modelle und Ergebnisse (`out\`). Ein abgebrochener Download geht beim nächsten Klick weiter.
Andere MCP-Clients (und Claude im Ordner-Modus): `mcp-snippet.json` im Ordner. ChatGPT nimmt nur Remote-MCP-Server und geht deshalb nicht.
`install.bat` erneut starten wechselt die Art oder aktualisiert.

Entfernen: als App unter *Einstellungen › Apps › Media Creation Tool* oder mit `uninstall.bat`; es fragt, ob auch der Ordner mit Modellen und Ergebnissen gelöscht werden soll.

## Keine Last im Leerlauf

Jeder Auftrag startet seine Engine als eigenen Prozess, der sich danach beendet. GPU, VRAM und RAM sind sofort wieder frei.
Das Sprachmodell des Assistenten gibt die GPU frei, bevor ein Werkzeug läuft, und endet mit der App. Der kleine MCP-Prozess für die Chats
beendet sich nach 10 Minuten ohne Anfrage (`MCT_IDLE_MIN`, 0 = nie). Mehrere GPUs: `MCT_GPU=<Index>` setzt die Vulkan-Karte.

## Hardware

Empfohlen: GPU mit 16 GB VRAM (Vulkan: AMD, NVIDIA, Intel) und 32 GB RAM. Weniger geht langsamer,
weil Teile in den Arbeitsspeicher ausgelagert werden.

**Ohne Grafikkarte** (z. B. älterer Laptop mit 8 GB RAM): Musik, Sound-Effekte, Stimmen und der Assistent laufen auch auf dem
Prozessor. Schalte auf der Seite „Modelle“ den Filter „Ohne Grafikkarte“ ein (ist automatisch an, wenn keine Grafikkarte
erkannt wird) und installiere die dort gezeigten Modelle, z. B. ACE-Step 1.5 klein, Stable Audio 3 SFX, Qwen3-TTS 0.6B, die
Piper-Stimmen und Qwen3.5 2B oder LFM2.5 1.2B als Assistent. Rechne mit Minuten statt Sekunden; Bilder und Videos brauchen eine
Grafikkarte.

## Rechtliches

- **Lizenz:** Der Code dieses Projekts steht unter der [MIT-Lizenz](LICENSE), **ohne jede Gewährleistung**.
- **Nutzungsbedingungen:** [TERMS.md](TERMS.md#deutsch) – du bist für deine Inhalte verantwortlich und musst Gesetze und Modell-Lizenzen einhalten.
- **Fremdsoftware:** [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Modelle und die meisten Engines werden von ihren Originalquellen geladen und nicht von diesem Projekt verbreitet.
- **Datenschutz:** Das Tool erhebt keine Daten und sendet nichts. Downloads gehen direkt an Hugging Face, GitHub und PyPI.
- **Marken:** Alle Produktnamen gehören ihren Inhabern. Dieses Projekt steht in keiner Verbindung zu Anthropic, LM Studio, Ollama, Microsoft oder den Modellanbietern und wird von ihnen nicht unterstützt.
