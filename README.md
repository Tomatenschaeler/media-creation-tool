# Media Creation Tool

**English** · [Deutsch](README.de.md)

Create images, videos, music, sound effects and speech fully locally on your own PC (Windows, Linux, macOS).
Use it as a native Windows app (WinUI 3), in the browser on any device in your network (WebUI) or directly in the chat of
Claude, LM Studio and other MCP clients.
No cloud, no account, no telemetry: nothing leaves your PC except the model downloads you start yourself and, only if you
switch it on, the assistant's web research.

> **Disclaimer:** You alone are responsible for everything you create with this tool. The developers expressly
> disassociate themselves from all user-generated content. See [Terms of use](TERMS.md).

**The app:**
- **Assistant:** Just type what you want, e.g. "create a gangster rap song". A small local language model picks the right tool and all settings (lyrics, style, length, prompt, image format, voice) and creates it. Each card shows the chosen settings; "Adjust in form" takes them over for fine-tuning. Runs built in (llama.cpp, Qwen3/Qwen3.5 up to 27B) or through LM Studio or Ollama.
- **Web research (optional):** The "Web research" switch above the chat lets the assistant search the internet and read web pages before it answers or creates something, e.g. current facts as a basis for lyrics. Off by default; it also applies to the WebUI.
- **Create:** Describe on the left what you want, the result appears in the middle. Images can be zoomed, videos and audio play in the built-in player.
- **History:** A filmstrip at the bottom holds everything created so far.
- **Import and export:** Import your own images by button or drag & drop and edit them; export finished files anywhere.
- **Appearance:** Light, dark or like Windows. Interface in English or German (Settings).
- **WebUI in the network:** Turn it on under Settings. Phones, tablets and other PCs in the same network then use the same
  tools in the browser. Access needs the 8-digit access code shown there; wrong codes are slowed down to one try per second.
  Only use it in networks you trust (home network): the connection is plain HTTP.

| What | Model | Slash command |
| --- | --- | --- |
| Image | Qwen Image 2.1, Z-Image-Turbo; optional Qwen Image 2.1 HQ (16 GB), FLUX.2 dev (32 GB), FLUX.2 klein 4B, Chroma1-HD, FLUX.1 schnell, Juggernaut XL, Illustrious XL | `/generate-image` |
| Edit image | Qwen Image 2.1; optional Qwen Image 2.1 HQ, FLUX.2 dev, FLUX.2 klein 4B, FLUX.1 Kontext dev | `/edit-image` |
| Video | Wan2.2 TI2V 5B; optional Wan2.1 1.3B | `/generate-video` |
| Music | ACE-Step 1.5; optional ACE-Step 1.5 XL (16 GB), XL Studio (32 GB) | `/generate-music` |
| 3D object | TRELLIS.2 (Q8, 16 GB); optional TRELLIS.2 small (8 GB), Studio (32 GB). From a description or a picture; export GLB, OBJ, PLY, STL, 3MF | `/generate-3d` |
| Edit song | Same music models: new lyrics or style for an imported song, or remake just one part | `/edit-song` |
| Sound effect | Stable Audio 3 Small SFX; optional Stable Audio 3 Medium (16 GB), Medium Studio (32 GB), up to 120 s | `/generate-sfx` |
| Assistant | Qwen3 4B Instruct; optional Qwen3 4B abliterated, Qwen3 8B, Qwen3.5 27B (16 GB / 32 GB); or a model from LM Studio/Ollama | – |
| Voice | Qwen3-TTS: 10 languages, 4 female + 5 male voices, voice cloning from 5–30 s of audio; Piper (fast, de/en, optional 13 more voices in 5 languages) | `/generate-speech` |

**Models in the app:** Under "Models" you install and remove every model with one click, filterable by area, size (up to 5/8/12 GB) and content filter (*no content filter*, *lightly filtered*, *filtered*). Shared files (VAE, text encoders) are downloaded only once. Each card shows the model's license, which you must follow.

**Voice cloning:** In the app under "Voice › Clone voice", record a sample or choose an audio file and give it a name. The voice then speaks all 10 languages. **Only clone voices you have the explicit consent of the speaker for.**

## Installation (Windows 10/11)

1. Download the zip from [Releases](../../releases) – `…-en-…` for English, `…-de-…` for German – and unzip it where it should stay (e.g. `D:\media-creation-tool`).
2. Double-click `install.bat`, accept the terms and choose:
   - **As a normal app:** installed to `%LOCALAPPDATA%\Programs\Media Creation Tool`; the downloaded folder can be deleted afterwards (models and results from an earlier install in it are moved along). Shortcuts on the desktop and in the Start menu, an entry under *Settings › Apps* (uninstall there); Claude Desktop, Claude Code and LM Studio are connected.
   - **This folder only:** nothing is created outside the folder. Start with `Media Creation Tool.bat`. Delete the folder and everything is gone.

The installer downloads no models; you choose them afterwards in the app under "Models" (0.3–11 GB each; the ones marked "Recommended" total about 39 GB).
Everything stays in this one folder: Python, engines, models and results (`out\`). An interrupted download resumes on the next click.
Other MCP clients (and Claude in folder mode): `mcp-snippet.json` in the folder. ChatGPT only accepts remote MCP servers and therefore does not work.
Running `install.bat` again switches the mode or updates.

Remove: as an app under *Settings › Apps › Media Creation Tool* or with `uninstall.bat`; it asks whether to also delete the folder with models and results.

## Installation (Linux x64, macOS Apple Silicon)

New releases are currently published for Windows only; the last Linux/macOS packages are those of v2.5.0.

On Linux and macOS the interface is the WebUI (the Windows app does not exist there).

1. Download `…-linux-x64.tar.gz` or `…-macos-arm64.tar.gz` from [Releases](../../releases) and unpack it.
2. Run `./install.sh` in a terminal. On macOS, install FFmpeg first with `brew install ffmpeg`; the installer also removes
   the download quarantine from the folder so macOS lets the unsigned engines run.
3. Start with `./start-webui.sh --open` (Linux: also from the menu entry). It shows the address and access code for other devices.

Linux needs a Vulkan driver for the GPU (Mesa or NVIDIA); without one everything runs on the CPU. Built on Ubuntu 24.04
(glibc 2.39). Remove with `./uninstall.sh`.

## No load when idle

Each job starts its engine as a separate process that exits afterwards, so GPU, VRAM and RAM are free again immediately.
The assistant's language model releases the GPU before a tool runs, stops after 10 minutes without a chat message and ends with the app.
The small MCP process for the chats also exits after 10 minutes without a request (both: `MCT_IDLE_MIN`, 0 = never). Multiple GPUs: `MCT_GPU=<index>` sets the Vulkan device.

## Hardware

Recommended: GPU with 16 GB VRAM (Vulkan: AMD, NVIDIA, Intel) and 32 GB RAM. Less works more slowly,
because parts are offloaded to system memory.

**3D objects:** On the "3D object" page, describe an object (e.g. "a ceramic coffee mug with a handle") or take a
picture, e.g. a photo of a cup. From a description, the image model first paints the object on a plain background, then
TRELLIS.2 turns the picture into a textured 3D model (a few minutes). Rotate and zoom it right in the app; "Shape only" shows
it without colors. "Export" saves it as GLB (Blender, Windows 3D Viewer), OBJ with texture (Blender, Maya, 3ds Max), PLY, or
for 3D printing as STL or 3MF, scaled to the size you enter in millimetres and standing on the build plate. "Open with …"
opens it directly in Blender or another installed program. Needs a graphics card with at least 8 GB. Check printed parts
yourself before relying on them; generated shapes are not engineered for strength or safety.

**Edit song:** Import a song (WAV, MP3, FLAC, OGG, M4A) on the "Edit song" page. "Read lyrics and style" fills in the
song's own lyrics and style, so you only change what should be different. "Whole song" sings it again with the new lyrics or
style; the "Closeness to the original" slider says how much of the melody and arrangement stays. "Only a part" remakes just
the seconds you choose and leaves the rest untouched. Only edit songs you have the rights to.

**Large models:** For image, music, sound effects and the assistant there is one model each for 16 GB and for 32 GB of graphics memory
(Qwen Image 2.1 HQ / FLUX.2 dev, ACE-Step 1.5 XL / XL Studio, Stable Audio 3 Medium / Medium Studio, Qwen3.5 27B in two sizes). The card shows the memory needed.

**Without a graphics card** (e.g. an older laptop with 8 GB RAM): music, sound effects, voices and the assistant also run on
the CPU. On the models page, turn on the "No graphics card" filter (it is on automatically when no GPU is found) and install
the models shown there, e.g. ACE-Step 1.5 small, Stable Audio 3 SFX, Qwen3-TTS 0.6B, the Piper voices and Qwen3.5 2B as
the assistant. Expect minutes instead of seconds; images and video need a graphics card.

## Legal

- **License:** The code of this project is released under the [MIT License](LICENSE), **without any warranty**.
- **Terms of use:** [TERMS.md](TERMS.md) – you are responsible for your content and must follow the law and the model licenses.
- **Third-party software:** [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Models and most engines are downloaded from their original sources and are not distributed by this project.
- **Privacy:** The tool collects no data and sends nothing anywhere. Downloads go directly to Hugging Face, GitHub and PyPI.
  With web research switched on, the assistant's search queries go to DuckDuckGo (fallback: Wikipedia) and the pages it
  reads are fetched from their sites, like a browser would. Addresses in your local network are never fetched.
- **Trademarks:** All product names belong to their owners. This project is not affiliated with or endorsed by Anthropic, LM Studio, Ollama, Microsoft or any model provider.
