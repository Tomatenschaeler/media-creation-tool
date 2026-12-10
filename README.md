# Media Creation Tool

Bilder, Videos, Musik, Sound-Effekte und Sprache komplett lokal auf dem eigenen Windows-PC erzeugen.
Als native Desktop-App (mit Viewer für Bilder, Videos und Audio, Darkmode, Export und Bild-Import zum Bearbeiten) und direkt im Chat von Claude, LM Studio oder anderen MCP-Clients.
Keine Cloud, kein Konto, keine Inhaltsfilter des Tools.

| Was | Modell | Slash-Befehl |
| --- | --- | --- |
| Bild | Qwen Image 2.1 (beste Qualität), Z-Image-Turbo (schnell) | `/generate-image` |
| Bild bearbeiten | Qwen Image 2.1 | `/edit-image` |
| Video | Wan2.2 TI2V 5B | `/generate-video` |
| Musik | ACE-Step 1.5 | `/generate-music` |
| Sound-Effekt | Stable Audio 3 Small SFX | `/generate-sfx` |
| Sprache | Piper (Deutsch, Englisch) | `/generate-speech` |

## Installation (Windows 10/11)

1. Zip aus [Releases](../../releases) laden und dorthin entpacken, wo es bleiben soll (z. B. `D:\media-creation-tool`).
2. `install.bat` doppelklicken.

Alles landet in diesem einen Ordner: Python, Engines, Modelle (insgesamt ca. 34 GB) und Ergebnisse (`out\`).
Teile weglassen: `install.bat --skip video music`. Ein abgebrochener Download geht beim nächsten Start weiter.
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

Code: MIT. Modelle und Engines lädt der Installer von ihren Originalquellen; ihre Lizenzen zeigt er vor dem Download an.
