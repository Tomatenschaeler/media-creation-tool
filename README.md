# audiogen

Local music, speech and sound-effect generation for Claude, LM Studio and other MCP clients.
Everything runs on your machine (GPU via Vulkan/Metal). Nothing is resident between requests.

| What | Model | Engine |
|---|---|---|
| `/generate-sfx` | Stable Audio 3 Small SFX | sa3.cpp |
| `/generate-music` | ACE-Step 1.5 turbo | acestep.cpp |
| `/generate-speech` | Piper (German Thorsten, English Ryan) | piper-tts |

## Install

Download the zip for your OS from [Releases](../../releases), unzip, then:

```powershell
.\install.ps1            # Windows
```
```sh
./install.sh             # macOS (Apple silicon) / Linux x64
```

Options: `--skip music` (saves 7.7 GB), `--accept-licenses`. Needs about 9 GB of disk and a Vulkan-capable GPU (Metal on Mac).
The installer downloads models from their original Hugging Face repos, verifies the sa3.cpp archives by SHA-256,
adds the `audiogen` launcher, the Claude slash commands, and registers the MCP server in
Claude Desktop, Claude Code and LM Studio (existing configs are backed up as `*.audiogen.bak`).
Restart those apps afterwards. `python setup.py --uninstall` reverses it (models stay).

## Use

In Claude Code: `/generate-sfx door slam in a big hall`, `/generate-music lofi piano --sek 60`,
`/generate-speech Hallo Welt`. In any MCP client just ask in chat; the tools are `generate_sfx`, `generate_music`, `generate_speech`.

Not resident: slash commands run `audiogen ...`, one process that exits when the file is written. The MCP server
spawns the same one-shot engines and exits itself after 10 idle minutes (`AUDIOGEN_IDLE_MIN`, `0` = never);
reconnect the server in your client afterwards. ChatGPT only accepts remote MCP servers, so it cannot use this stdio server.

## Status

Tested on Windows 11 (RX 9070, Vulkan). The macOS and Linux packages are built by CI and smoke-tested only for startup;
inference there is untested. Linux arm64 and Intel Mac are not packaged.

## Licenses

MIT for this repo. Models and engines keep their own licenses, listed by the installer
(Stable Audio Community License, Gemma Terms, ACE-Step MIT, Piper voices, piper-tts GPL-3).
