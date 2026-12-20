# Media Creation Tool

[English](README.md) · **Deutsch**

Bilder, Videos, Musik, Sound-Effekte und Sprache komplett lokal auf dem eigenen PC erzeugen (Windows, Linux, macOS).
Du nutzt es als native Windows-App (WinUI 3), im Browser auf jedem Gerät in deinem Netzwerk (WebUI) oder direkt im Chat
von Claude, LM Studio und anderen MCP-Clients.
Keine Cloud, kein Konto, keine Telemetrie: Außer den Modell-Downloads, die du selbst startest, und nur wenn du sie
einschaltest der Internet-Recherche des Assistenten, verlässt nichts deinen PC.

> **Haftungsausschluss:** Für alles, was du mit diesem Tool erstellst, bist allein du verantwortlich. Die Entwickler
> distanzieren sich ausdrücklich von allen von Nutzern erstellten Inhalten. Siehe [Nutzungsbedingungen](TERMS.md#deutsch).

**Die App:**
- **Assistent:** Schreib einfach, was du willst, z. B. „erstelle einen Gangster-Rap-Song“. Ein kleines lokales Sprachmodell wählt das passende Werkzeug und alle Einstellungen (Songtext, Stil, Länge, Prompt, Bildformat, Stimme) und erstellt es. Jede Karte zeigt die gewählten Einstellungen; „Im Formular anpassen“ übernimmt sie zum Feinschliff. Läuft eingebaut (llama.cpp, Qwen3/Qwen3.5 bis 27B) oder über LM Studio bzw. Ollama.
- **Internet-Recherche (optional):** Mit dem Schalter "Internet-Recherche" über dem Chat darf der Assistent im Internet suchen und Webseiten lesen, bevor er antwortet oder etwas erstellt, z. B. aktuelle Fakten als Grundlage für Songtexte. Standardmäßig aus; gilt auch für die WebUI.
- **Erstellen:** Links beschreibst du, was entstehen soll, in der Mitte erscheint das Ergebnis. Bilder lassen sich zoomen, Videos und Audio laufen im eingebauten Player.
- **Verlauf:** Unten liegt ein Filmstreifen mit allem, was bisher entstanden ist.
- **Import und Export:** Eigene Bilder importierst du per Knopf oder Drag & Drop und bearbeitest sie; fertige Dateien exportierst du an einen beliebigen Ort.
- **Darstellung:** Hell, dunkel oder wie Windows. Oberfläche auf Deutsch oder Englisch (Einstellungen).
- **WebUI im Netzwerk:** In den Einstellungen einschalten. Handys, Tablets und andere PCs im selben Netzwerk nutzen dann
  dieselben Werkzeuge im Browser. Zugang nur mit dem dort angezeigten 8-stelligen Zugangscode; falsche Codes werden auf einen
  Versuch pro Sekunde gebremst. Nur in vertrauenswürdigen Netzen (Heimnetz) nutzen: Die Verbindung ist unverschlüsseltes HTTP.

| Was | Modell | Slash-Befehl |
| --- | --- | --- |
| Bild | Qwen Image 2.1, Z-Image-Turbo; optional Qwen Image 2.1 HQ (16 GB), FLUX.2 dev (32 GB), FLUX.2 klein 4B, Chroma1-HD, FLUX.1 schnell, Juggernaut XL, Illustrious XL | `/generate-image` |
| Bild bearbeiten | Qwen Image 2.1; optional Qwen Image 2.1 HQ, FLUX.2 dev, FLUX.2 klein 4B, FLUX.1 Kontext dev | `/edit-image` |
| Video | Wan2.2 TI2V 5B; optional Wan2.1 1.3B | `/generate-video` |
| Musik | ACE-Step 1.5; optional ACE-Step 1.5 XL (16 GB), XL Studio (32 GB) | `/generate-music` |
| 3D-Objekt | TRELLIS.2 (Q8, 16 GB); optional TRELLIS.2 klein (8 GB), Studio (32 GB). Aus einer Beschreibung oder einem Bild; Export als GLB, OBJ, PLY, STL, 3MF | `/generate-3d` |
| Song bearbeiten | Dieselben Musikmodelle: neuer Text oder Stil für einen importierten Song, oder nur einen Teil neu machen | `/edit-song` |
| Sound-Effekt | Stable Audio 3 Small SFX; optional Stable Audio 3 Medium (16 GB), Medium Studio (32 GB), bis 120 s | `/generate-sfx` |
| Assistent | Qwen3 4B Instruct; optional Qwen3 4B abliterated, Qwen3 8B, Qwen3.5 27B (16 GB / 32 GB); oder ein Modell aus LM Studio/Ollama | – |
| Stimme | Qwen3-TTS: 10 Sprachen, 4 weibliche + 5 männliche Stimmen, Stimme klonen aus 5–30 s Audio; Piper (schnell, de/en, optional 13 weitere Stimmen in 5 Sprachen) | `/generate-speech` |

**Modelle in der App:** Unter „Modelle“ installierst und entfernst du alle Modelle mit einem Klick, filterbar nach Bereich, Größe (bis 5/8/12 GB) und Inhaltsfilter (*ohne Inhaltsfilter*, *wenig gefiltert*, *gefiltert*). Gemeinsame Dateien (VAE, Text-Encoder) werden nur einmal geladen. Jede Karte zeigt die Lizenz des Modells, an die du dich halten musst.

**Stimme klonen:** Nimm in der App unter „Stimme › Stimme klonen“ eine Probe auf oder wähle eine Audiodatei und vergib einen Namen. Danach spricht die Stimme alle 10 Sprachen. **Klone nur Stimmen, deren Sprecher ausdrücklich eingewilligt hat.**

## Installation (Windows 10/11)

1. Zip aus [Releases](../../releases) laden – `…-de-…` für Deutsch, `…-en-…` für Englisch – und dorthin entpacken, wo es bleiben soll (z. B. `D:\media-creation-tool`).
2. `install.bat` doppelklicken, die Bedingungen annehmen und wählen:
   - **Als normale App:** wird nach `%LOCALAPPDATA%\Programs\Media Creation Tool` installiert; der heruntergeladene Ordner kann danach gelöscht werden (Modelle und Ergebnisse einer früheren Installation darin werden mitgenommen). Verknüpfungen auf Desktop und im Startmenü, Eintrag unter *Einstellungen › Apps* (dort deinstallieren); Claude Desktop, Claude Code und LM Studio werden verbunden.
   - **Nur dieser Ordner:** Außerhalb des Ordners wird nichts angelegt. Start mit `Media Creation Tool.bat`. Ordner löschen, und alles ist weg.

Der Installer lädt keine Modelle; die wählst du danach in der App unter „Modelle“ (je 0,3–11 GB; die als „Empfohlen“ markierten zusammen ca. 39 GB).
Alles landet in diesem einen Ordner: Python, Engines, Modelle und Ergebnisse (`out\`). Ein abgebrochener Download geht beim nächsten Klick weiter.
Andere MCP-Clients (und Claude im Ordner-Modus): `mcp-snippet.json` im Ordner. ChatGPT nimmt nur Remote-MCP-Server und geht deshalb nicht.
`install.bat` erneut starten wechselt die Art oder aktualisiert.

Entfernen: als App unter *Einstellungen › Apps › Media Creation Tool* oder mit `uninstall.bat`; es fragt, ob auch der Ordner mit Modellen und Ergebnissen gelöscht werden soll.

## Installation (Linux x64, macOS Apple Silicon)

Neue Versionen erscheinen derzeit nur für Windows; die letzten Linux/macOS-Pakete sind die von v2.5.0.

Unter Linux und macOS ist die WebUI die Oberfläche (die Windows-App gibt es dort nicht).

1. `…-linux-x64.tar.gz` oder `…-macos-arm64.tar.gz` aus [Releases](../../releases) laden und entpacken.
2. Im Terminal `./install.sh` ausführen. Unter macOS vorher FFmpeg mit `brew install ffmpeg` installieren; der Installer
   entfernt außerdem die Download-Quarantäne vom Ordner, damit macOS die unsignierten Engines startet.
3. Start mit `./start-webui.sh --open` (Linux: auch über den Menüeintrag). Es zeigt Adresse und Zugangscode für andere Geräte.

Linux braucht einen Vulkan-Treiber für die Grafikkarte (Mesa oder NVIDIA); ohne läuft alles auf dem Prozessor. Gebaut auf
Ubuntu 24.04 (glibc 2.39). Entfernen mit `./uninstall.sh`.

## Keine Last im Leerlauf

Jeder Auftrag startet seine Engine als eigenen Prozess, der sich danach beendet. GPU, VRAM und RAM sind sofort wieder frei.
Das Sprachmodell des Assistenten gibt die GPU frei, bevor ein Werkzeug läuft, beendet sich nach 10 Minuten ohne Chat-Nachricht und endet mit der App.
Auch der kleine MCP-Prozess für die Chats beendet sich nach 10 Minuten ohne Anfrage (beides: `MCT_IDLE_MIN`, 0 = nie). Mehrere GPUs: `MCT_GPU=<Index>` setzt die Vulkan-Karte.

## Hardware

Empfohlen: GPU mit 16 GB VRAM (Vulkan: AMD, NVIDIA, Intel) und 32 GB RAM. Weniger geht langsamer,
weil Teile in den Arbeitsspeicher ausgelagert werden.

**3D-Objekte:** Beschreibe auf der Seite „3D-Objekt“ ein Objekt (z. B. „a ceramic coffee mug with a handle“) oder nimm
ein Bild, etwa das Foto einer Tasse. Aus einer Beschreibung malt das Bildmodell zuerst das Objekt auf schlichtem Hintergrund,
dann macht TRELLIS.2 daraus ein texturiertes 3D-Modell (einige Minuten). Du drehst und zoomst es direkt in der App; „Nur Form“
zeigt es ohne Farben. „Exportieren“ speichert es als GLB (Blender, Windows 3D-Viewer), OBJ mit Textur (Blender, Maya,
3ds Max), PLY oder für den 3D-Druck als STL oder 3MF, auf deine Größe in Millimetern skaliert und auf der Druckplatte stehend.
„Öffnen mit …“ öffnet es direkt in Blender oder einem anderen installierten Programm. Braucht eine Grafikkarte mit mindestens
8 GB. Prüfe gedruckte Teile selbst, bevor du dich auf sie verlässt; erzeugte Formen sind nicht auf Stabilität oder
Sicherheit ausgelegt.

**Song bearbeiten:** Importiere auf der Seite „Song bearbeiten“ einen Song (WAV, MP3, FLAC, OGG, M4A). „Text und Stil
auslesen“ trägt Songtext und Stil des Songs ein, dann änderst du nur, was anders werden soll. „Ganzer Song“ singt ihn mit dem
neuen Text oder Stil neu; der Regler „Nähe zum Original“ bestimmt, wie viel von Melodie und Arrangement bleibt. „Nur ein Teil“
macht nur die gewählten Sekunden neu und lässt den Rest unverändert. Bearbeite nur Songs, an denen du die Rechte hast.

**Große Modelle:** Für Bild, Musik, Sound-Effekte und Assistent gibt es je ein Modell für 16 GB und für 32 GB Grafikspeicher
(Qwen Image 2.1 HQ / FLUX.2 dev, ACE-Step 1.5 XL / XL Studio, Stable Audio 3 Medium / Medium Studio, Qwen3.5 27B in zwei Größen). Die Karte zeigt den nötigen Speicher.

**Ohne Grafikkarte** (z. B. älterer Laptop mit 8 GB RAM): Musik, Sound-Effekte, Stimmen und der Assistent laufen auch auf dem
Prozessor. Schalte auf der Seite „Modelle“ den Filter „Ohne Grafikkarte“ ein (ist automatisch an, wenn keine Grafikkarte
erkannt wird) und installiere die dort gezeigten Modelle, z. B. ACE-Step 1.5 klein, Stable Audio 3 SFX, Qwen3-TTS 0.6B, die
Piper-Stimmen und Qwen3.5 2B als Assistent. Rechne mit Minuten statt Sekunden; Bilder und Videos brauchen eine
Grafikkarte.

## Rechtliches

- **Lizenz:** Der Code dieses Projekts steht unter der [MIT-Lizenz](LICENSE), **ohne jede Gewährleistung**.
- **Nutzungsbedingungen:** [TERMS.md](TERMS.md#deutsch) – du bist für deine Inhalte verantwortlich und musst Gesetze und Modell-Lizenzen einhalten.
- **Fremdsoftware:** [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Modelle und die meisten Engines werden von ihren Originalquellen geladen und nicht von diesem Projekt verbreitet.
- **Datenschutz:** Das Tool erhebt keine Daten und sendet nichts. Downloads gehen direkt an Hugging Face, GitHub und PyPI.
  Mit eingeschalteter Internet-Recherche gehen die Suchanfragen des Assistenten an DuckDuckGo (Ausweich: Wikipedia), und
  gelesene Seiten werden wie im Browser von ihren Servern geladen. Adressen im eigenen Netzwerk werden nie abgerufen.
- **Marken:** Alle Produktnamen gehören ihren Inhabern. Dieses Projekt steht in keiner Verbindung zu Anthropic, LM Studio, Ollama, Microsoft oder den Modellanbietern und wird von ihnen nicht unterstützt.
