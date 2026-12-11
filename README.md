# Media Creation Tool

Bilder, Videos, Musik, Sound-Effekte und Sprache komplett lokal auf dem eigenen Windows-PC erzeugen.
Du nutzt es als native Windows-App (WinUI 3) oder direkt im Chat von Claude, LM Studio und anderen MCP-Clients.
Es braucht keine Cloud und kein Konto, und das Tool selbst filtert keine Inhalte.

**Die App:**
- **Erstellen:** Links beschreibst du, was entstehen soll, in der Mitte erscheint das Ergebnis. Bilder lassen sich zoomen, Videos und Audio laufen im eingebauten Player.
- **Verlauf:** Unten liegt ein Filmstreifen mit allem, was bisher entstanden ist.
- **Import und Export:**
  - Eigene Bilder importierst du per Knopf oder Drag & Drop und bearbeitest sie dann.
  - Fertige Dateien exportierst du an einen beliebigen Ort.
- **Darstellung:** Hell, dunkel oder wie Windows eingestellt.

| Was | Modell | Slash-Befehl |
| --- | --- | --- |
| Bild | Qwen Image 2.1, Z-Image-Turbo; optional FLUX.2 klein 4B, Chroma1-HD, FLUX.1 schnell, Juggernaut XL, Illustrious XL | `/generate-image` |
| Bild bearbeiten | Qwen Image 2.1; optional FLUX.2 klein 4B, FLUX.1 Kontext dev | `/edit-image` |
| Video | Wan2.2 TI2V 5B; optional Wan2.1 1.3B | `/generate-video` |
| Musik | ACE-Step 1.5 | `/generate-music` |
| Sound-Effekt | Stable Audio 3 Small SFX | `/generate-sfx` |
| Stimme | Qwen3-TTS: 10 Sprachen, 4 weibliche + 5 männliche Stimmen, Stimme klonen aus 5–30 s Audio; Piper (schnell, de/en, optional 13 weitere Stimmen in 5 Sprachen) | `/generate-speech` |

**Modelle in der App:** Unter „Modelle“ installierst und entfernst du alle Modelle mit einem Klick, filterbar nach Bereich, Größe (bis 5/8/12 GB) und Inhaltsfilter: *ohne Inhaltsfilter* (z. B. Chroma1-HD, Illustrious XL), *wenig gefiltert* oder *gefiltert* (z. B. FLUX). Gemeinsame Dateien (VAE, Text-Encoder) werden nur einmal geladen.

**Stimme klonen:** Nimm in der App unter „Stimme › Stimme klonen“ eine Probe auf oder wähle eine Audiodatei und vergib einen Namen. Danach steht die Stimme bei den anderen Stimmen und spricht alle 10 Sprachen. Klone nur Stimmen, für die du die Erlaubnis hast.

## Installation (Windows 10/11)

1. Zip aus [Releases](../../releases) laden und dorthin entpacken, wo es bleiben soll (z. B. `D:\media-creation-tool`).
2. `install.bat` doppelklicken.

Der Installer lädt keine Modelle. Die wählst du danach in der App unter „Modelle“ (je 0,3–11 GB; die als „Empfohlen“ markierten zusammen ca. 39 GB).
Alles landet in diesem einen Ordner: Python, Engines, Modelle und Ergebnisse (`out\`). Ein abgebrochener Download geht beim nächsten Klick weiter.
Der Installer legt die Verknüpfung „Media Creation Tool“ auf Desktop und im Startmenü an und verbindet
Claude Desktop, Claude Code und LM Studio automatisch (danach neu starten). Andere MCP-Clients:
`mcp-snippet.json` im Ordner. ChatGPT nimmt nur Remote-MCP-Server und geht deshalb nicht.

Entfernen: `install.bat --uninstall`, danach den Ordner löschen.

## Keine Last im Leerlauf

Jeder Auftrag startet seine Engine als eigenen Prozess, der sich danach beendet. GPU, VRAM und RAM sind
sofort wieder frei. Der kleine MCP-Prozess für die Chats beendet sich nach 10 Minuten ohne Anfrage
(`MCT_IDLE_MIN`, 0 = nie). Mehrere GPUs: `MCT_GPU=<Index>` setzt die Vulkan-Karte.

## Hardware

Empfohlen: GPU mit 16 GB VRAM (Vulkan: AMD, NVIDIA, Intel) und 32 GB RAM. Weniger geht langsamer,
weil Teile in den Arbeitsspeicher ausgelagert werden.

## Lizenzen

Code: MIT. Modelle und Engines werden von ihren Originalquellen geladen; die Lizenz steht auf jeder Modellkarte in der App.
