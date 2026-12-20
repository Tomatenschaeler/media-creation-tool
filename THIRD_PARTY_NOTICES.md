# Third-party notices

The release zip **bundles** the following third-party software. Their license texts are included next to the binaries
(`ace\LICENSE`, `tts\LICENSE`) or are available at the linked sources.

| Component | Where | License |
| --- | --- | --- |
| [acestep.cpp](https://github.com/ServeurpersoCom/acestep.cpp) incl. [ggml](https://github.com/ggml-org/ggml) | `ace\` | MIT |
| [qwentts.cpp](https://github.com/ServeurpersoCom/qwentts.cpp) incl. ggml | `tts\` | MIT |
| [.NET runtime](https://github.com/dotnet/runtime) | `gui\` | MIT |
| [Windows App SDK / WinUI 3](https://github.com/microsoft/WindowsAppSDK) | `gui\` | MIT |
| [&lt;model-viewer&gt;](https://github.com/google/model-viewer) 4.4.0 (3D view) incl. [three.js](https://github.com/mrdoob/three.js) and [Lit](https://github.com/lit/lit) | `mct\web\model-viewer.min.js` | Apache-2.0, MIT, BSD-3-Clause |

The following are **downloaded by the user** from their original sources during installation or from the app, and are
**not distributed** by this project:

| Component | Source | License |
| --- | --- | --- |
| [uv](https://github.com/astral-sh/uv), Python | GitHub / python-build-standalone | MIT/Apache-2.0, PSF |
| [piper-tts](https://github.com/OHF-Voice/piper1-gpl) | PyPI | GPL-3.0 |
| [FFmpeg](https://ffmpeg.org) | [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds) | GPL-3.0 |
| [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp) | GitHub releases | MIT |
| [sa3.cpp](https://github.com/betweentwomidnights/sa3.cpp) | GitHub releases | MIT |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | GitHub releases | MIT |
| [trellis.cpp](https://github.com/pwilkin/trellis.cpp) (3D objects) | GitHub releases | MIT |
| [trimesh](https://github.com/mikedh/trimesh), NumPy, Pillow (3D export) | PyPI | MIT, BSD-3-Clause, MIT-CMU |
| AI models (Qwen, FLUX, Chroma, SDXL, Wan, ACE-Step, Stable Audio, Qwen3-TTS, Piper voices, TRELLIS.2 with DINOv3 and BiRefNet) | Hugging Face | See each model card in the app and on Hugging Face |

Model licenses differ. TRELLIS.2 is MIT; the DINOv3 image encoder it uses is under Meta's DINOv3 License. Some restrict commercial use (e.g. FLUX.1 dev: non-commercial; Stability Community: free up to
USD 1M annual revenue) or require attribution. You are responsible for complying with them.
