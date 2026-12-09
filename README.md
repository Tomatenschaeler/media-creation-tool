# local-media

Local, on-demand image and video generation for Claude, LM Studio and any other MCP client.
Say what you want in the chat; the result appears right there. Runs fully offline on your GPU
(Vulkan on Windows/Linux, Metal on Apple Silicon) via [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp).

| Command | What it does | Model |
| --- | --- | --- |
| `/generate-image <text>` | text to image (`--fast` for seconds-fast drafts) | Qwen Image 2.1 / Z-Image-Turbo |
| `/edit-image <path> <change>` | edit an image | Qwen Image 2.1 |
| `/generate-video <text>` | short video (needs `--video` at install) | Wan2.2 TI2V 5B |

Without slash commands you can also just ask ("make me a poster of ...").

## Install

Download the zip for your OS from [Releases](../../releases), unzip, run:

- **Windows:** `install.bat` (add `--video` for video, `--no-fast` to skip the fast model)
- **macOS / Linux:** `./install.sh` (same options)

Needs Python 3.8+. The installer downloads the backend and the models (about 10 GB for images, 6 GB more
for the fast model, 8 GB more for video), copies the server and connects every installed client
(Claude Code, Claude Desktop, LM Studio) automatically. Other MCP clients: the installer prints the
stdio snippet. Uninstall: `python installer/install.py --uninstall`.

## No background load

The server only waits on stdin (0 % CPU). Every job starts its own `sd-cli` process that exits when
the job is done, so GPU, VRAM and RAM are free again immediately. Set `LOCAL_MEDIA_EXIT_AFTER_IDLE=1`
to make the wrapper itself quit after 10 minutes without a request (clients then show it as disconnected).

## Notes

- Hardware: 16 GB VRAM recommended (it offloads to RAM if needed, 32 GB RAM recommended). Several GPUs: set `LOCAL_MEDIA_GPU=<index>`.
- Linux builds come from the Ubuntu Vulkan release of stable-diffusion.cpp; Intel Macs are not supported.
- Models are downloaded from Hugging Face under their own licenses.
- Output files: `<home>/out` (Windows `%LOCALAPPDATA%\local-media`, otherwise `~/.local/share/local-media`).
