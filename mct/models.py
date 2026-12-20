"""Model catalog plus install/remove. Single source for the installer, the app and the generators.

Each entry: kinds (what it can make), size/vram in GB, content filter of the weights
('offen' = trained without content filtering, 'wenig' = little filtering, 'gefiltert' = filtered data
and/or safety tuning, None = not applicable), the files it needs and whether install.bat takes it by default.
Files with the same name are shared between models (VAEs, text encoders) and only deleted with the last user."""
import hashlib, json, os, shutil, subprocess, sys, tarfile, urllib.error, urllib.request, zipfile
from pathlib import Path

HOME = Path(os.environ.get("MCT_HOME") or Path(__file__).resolve().parent.parent)
_LANG = HOME / "lang.txt"  # "en" in the English release, else German
EN = _LANG.is_file() and _LANG.read_text(encoding="utf-8-sig").strip() == "en"


def t(de: str, en: str) -> str:
    return en if EN else de


HF = "https://huggingface.co/"
WIN, MAC = sys.platform == "win32", sys.platform == "darwin"  # else Linux (x64); macOS means Apple Silicon
PLAT = "win" if WIN else "mac" if MAC else "linux"


def exe(name: str) -> str:
    """Engine file name on this platform: sd-cli.exe on Windows, sd-cli elsewhere."""
    return name if WIN else name.removesuffix(".exe")
SA3_TAG = "v0.2.7"
SA3_URL = f"https://github.com/betweentwomidnights/sa3.cpp/releases/download/{SA3_TAG}/"
SA3_ARCHIVES = {"win": [f"sa3-{SA3_TAG}-windows-x64-core.zip", f"sa3-{SA3_TAG}-windows-x64-vulkan.zip"],
                "linux": [f"sa3-{SA3_TAG}-linux-x64-core.zip", f"sa3-{SA3_TAG}-linux-x64-vulkan.zip"],
                "mac": [f"sa3-{SA3_TAG}-macos-universal.zip"]}[PLAT]
SA3_SUMS = {"win": "SHA256SUMS", "linux": "SHA256SUMS-linux-x64", "mac": "SHA256SUMS-macos"}[PLAT]
LLAMA_TAG = "b13171"  # pinned: "releases/latest" of llama.cpp does not point at the b-builds
LLAMA_URL = f"https://github.com/ggml-org/llama.cpp/releases/download/{LLAMA_TAG}/llama-{LLAMA_TAG}-bin-" + \
    {"win": "win-vulkan-x64.zip", "linux": "ubuntu-vulkan-x64.tar.gz", "mac": "macos-arm64.tar.gz"}[PLAT]
TRELLIS_TAG = "v0.8.1"  # trellis.cpp: TRELLIS.2 image -> 3D in C++/GGML (Vulkan)
TRELLIS_URL = f"https://github.com/pwilkin/trellis.cpp/releases/download/{TRELLIS_TAG}/trellis-vulkan-" + \
    {"win": "windows-x64.zip", "linux": "linux-x64.tar.gz", "mac": ""}[PLAT]
SD_ASSET = {"win": "win-vulkan-x64.zip", "linux": "x86_64-vulkan.zip", "mac": "arm64.zip"}[PLAT]  # end of the release file name

SD, SFX, TTS, ACE, LLM = "models/sd", "models/sfx", "models/tts", "models/ace", "models/llm"
AE = ("Comfy-Org/z_image_turbo/resolve/main/split_files/vae/ae.safetensors", SD)  # FLUX.1 VAE, also used by Z-Image
T5 = ("city96/t5-v1_1-xxl-encoder-gguf/resolve/main/t5-v1_1-xxl-encoder-Q4_K_M.gguf", SD)
CLIP_L = ("comfyanonymous/flux_text_encoders/resolve/main/clip_l.safetensors", SD)
SDXL_VAE = ("madebyollin/sdxl-vae-fp16-fix/resolve/main/sdxl.vae.safetensors", SD)
UMT5 = ("city96/umt5-xxl-encoder-gguf/resolve/main/umt5-xxl-encoder-Q4_K_M.gguf", SD)
FLUX2_VAE = ("Comfy-Org/flux2-klein-4B/resolve/main/split_files/vae/flux2-vae.safetensors", SD)
QWEN_IMAGE_VAE = ("Comfy-Org/Qwen-Image-2.1/resolve/main/vae/qwen_image_2.1_vae_bf16.safetensors", SD)
ACE_HF = "Serveurperso/ACE-Step-1.5-GGUF/resolve/main/"
SA3M = "thepatch/stable-audio-3-medium-GGUF/resolve/main/"
T5G = "thepatch/t5gemma-b-b-ul2-GGUF/resolve/main/"
PIPER = "rhasspy/piper-voices/resolve/main/"
TRELLIS_FILES = ("birefnet", "dinov3", "ss_flow", "ss_dec", "shape_flow_512", "shape_flow_1024", "shape_dec",
                 "tex_flow_512", "tex_flow_1024", "tex_dec")


def _trellis(sub):
    """One complete TRELLIS.2 weight set; each precision lives in its own folder because the file names are the same."""
    return [(f"ilintar/trellis2-gguf/resolve/main/{sub}{f}.gguf", f"models/3d/{sub or 'full/'}".rstrip("/"))
            for f in TRELLIS_FILES]


def _piper(*paths):
    return [(f"{PIPER}{p}{ext}", TTS) for p in paths for ext in (".onnx", ".onnx.json")]


# Fast Piper voices: file prefix -> (name, gender, language)
PIPER_VOICES = {"de_DE-thorsten": ("Thorsten", "m", "de"), "en_US-ryan": ("Ryan (Piper)", "m", "en"),
                "de_DE-kerstin": ("Kerstin", "f", "de"), "de_DE-ramona": ("Ramona", "f", "de"),
                "de_DE-eva_k": ("Eva", "f", "de"), "de_DE-karlsson": ("Karlsson", "m", "de"),
                "en_US-amy": ("Amy", "f", "en"), "en_US-lessac": ("Lessac", "f", "en"), "en_GB-alba": ("Alba", "f", "en"),
                "fr_FR-siwis": ("Siwis", "f", "fr"), "fr_FR-tom": ("Tom", "m", "fr"),
                "es_ES-davefx": ("Dave", "m", "es"), "es_MX-claude": ("Claude", "m", "es"),
                "it_IT-paola": ("Paola", "f", "it"), "it_IT-riccardo": ("Riccardo", "m", "it")}

CATALOG = [
    # ---- images ----
    {"id": "qwen-image", "kinds": ["image", "edit"], "name": "Qwen Image 2.1", "family": "qwen", "default": True,
     "desc": "Beste Qualität und sehr gute Schrift im Bild. Kann auch Bilder bearbeiten. 2–3 Minuten pro Bild.",
     "size": 10.5, "vram": 12, "license": "Apache-2.0", "filter": "wenig",
     "files": [("leejet/Qwen-Image-2.1-GGUF/resolve/main/qwen_image_2.1-Q4_K.gguf", SD),
               QWEN_IMAGE_VAE,
               ("Qwen/Qwen3-VL-8B-Instruct-GGUF/resolve/main/Qwen3VL-8B-Instruct-Q4_K_M.gguf", SD),
               ("Qwen/Qwen3-VL-8B-Instruct-GGUF/resolve/main/mmproj-Qwen3VL-8B-Instruct-F16.gguf", SD)]},
    {"id": "z-image-turbo", "kinds": ["image"], "name": "Z-Image-Turbo", "family": "zimage", "default": True,
     "desc": "Sehr schnell (unter einer Minute), fotorealistisch, gute Schrift.",
     "size": 6.4, "vram": 8, "license": "Apache-2.0", "filter": "wenig",
     "files": [("leejet/Z-Image-Turbo-GGUF/resolve/main/z_image_turbo-Q4_K.gguf", SD),
               AE, ("unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf", SD)]},
    {"id": "flux2-klein-4b", "kinds": ["image", "edit"], "name": "FLUX.2 klein 4B", "family": "flux2klein",
     "desc": "Neuestes FLUX, klein und schnell (4 Schritte). Erstellt und bearbeitet Bilder.",
     "size": 6.7, "vram": 8, "license": "Apache-2.0", "filter": "gefiltert",
     "files": [("leejet/FLUX.2-klein-4B-GGUF/resolve/main/flux-2-klein-4b-Q8_0.gguf", SD),
               FLUX2_VAE,
               ("unsloth/Qwen3-4B-GGUF/resolve/main/Qwen3-4B-Q4_K_M.gguf", SD)]},
    # ---- large: the best that fits 16 GB / 32 GB of graphics memory ----
    {"id": "qwen-image-q8", "kinds": ["image", "edit"], "name": "Qwen Image 2.1 HQ", "family": "qwen", "vram": 16,
     "desc": "Für Grafikkarten mit 16 GB: dasselbe Spitzenmodell in fast voller Genauigkeit (Q8). Feinere Details und "
             "Schrift als die Standardfassung, erstellt und bearbeitet Bilder.",
     "size": 17.8, "license": "Apache-2.0", "filter": "wenig",
     "files": [("leejet/Qwen-Image-2.1-GGUF/resolve/main/qwen_image_2.1-Q8_0.gguf", SD), QWEN_IMAGE_VAE,
               ("Qwen/Qwen3-VL-8B-Instruct-GGUF/resolve/main/Qwen3VL-8B-Instruct-Q8_0.gguf", SD),
               ("Qwen/Qwen3-VL-8B-Instruct-GGUF/resolve/main/mmproj-Qwen3VL-8B-Instruct-F16.gguf", SD)]},
    {"id": "flux2-dev", "kinds": ["image", "edit"], "name": "FLUX.2 dev", "family": "flux2dev", "vram": 32,
     "desc": "Für Grafikkarten mit 32 GB: das große FLUX.2 (32 Mrd. Parameter) mit Mistral Small 3.2 als Textverständnis. "
             "Höchste Detailtreue, erstellt und bearbeitet Bilder. Langsam; 64 GB Arbeitsspeicher empfohlen.",
     "size": 38.7, "license": "FLUX.2 dev (nicht kommerziell)", "filter": "gefiltert",
     "files": [("city96/FLUX.2-dev-gguf/resolve/main/flux2-dev-Q5_K_M.gguf", SD), FLUX2_VAE,
               ("unsloth/Mistral-Small-3.2-24B-Instruct-2506-GGUF/resolve/main/Mistral-Small-3.2-24B-Instruct-2506-Q4_K_M.gguf", SD)]},
    {"id": "chroma1-hd", "kinds": ["image"], "name": "Chroma1-HD", "family": "chroma",
     "desc": "Offenes FLUX-Modell ohne Inhaltsfilter im Training. Vielseitig, Kunst bis Foto.",
     "size": 8.2, "vram": 8, "license": "Apache-2.0", "filter": "offen",
     "files": [("silveroxides/Chroma1-HD-GGUF/resolve/main/Chroma1-HD-Q4_K_M.gguf", SD), T5, AE]},
    {"id": "flux1-schnell", "kinds": ["image"], "name": "FLUX.1 schnell", "family": "flux1",
     "desc": "Bewährter Klassiker, 4 Schritte, gute Komposition.",
     "size": 9.6, "vram": 10, "license": "Apache-2.0", "filter": "gefiltert",
     "files": [("city96/FLUX.1-schnell-gguf/resolve/main/flux1-schnell-Q4_K_S.gguf", SD), CLIP_L, T5, AE]},
    {"id": "juggernaut-xl", "kinds": ["image"], "name": "Juggernaut XL v9", "family": "sdxl",
     "desc": "Beliebtes SDXL-Fotomodell: Porträts, Menschen, Realismus.",
     "size": 6.9, "vram": 8, "license": "OpenRAIL++-M", "filter": "wenig",
     "files": [("RunDiffusion/Juggernaut-XL-v9/resolve/main/Juggernaut-XL_v9_RunDiffusionPhoto_v2.safetensors", SD), SDXL_VAE]},
    {"id": "illustrious-xl", "kinds": ["image"], "name": "Illustrious XL 2.0", "family": "sdxl-anime",
     "desc": "Anime und Illustration auf SDXL-Basis, ohne Inhaltsfilter. Versteht Danbooru-Tags.",
     "size": 6.8, "vram": 8, "license": "Illustrious (frei, Namensnennung)", "filter": "offen",
     "files": [("OnomaAIResearch/Illustrious-XL-v2.0/resolve/main/Illustrious-XL-v2.0.safetensors", SD), SDXL_VAE]},
    {"id": "flux1-kontext", "kinds": ["edit"], "name": "FLUX.1 Kontext dev", "family": "kontext",
     "desc": "Bearbeitet Bilder per Anweisung und behält Personen und Stil sehr gut bei.",
     "size": 9.6, "vram": 10, "license": "FLUX.1 dev (nicht kommerziell)", "filter": "gefiltert",
     "files": [("QuantStack/FLUX.1-Kontext-dev-GGUF/resolve/main/flux1-kontext-dev-Q4_K_S.gguf", SD), CLIP_L, T5, AE]},
    # ---- video ----
    {"id": "wan22-5b", "kinds": ["video"], "name": "Wan2.2 5B", "family": "wan22", "default": True,
     "desc": "Beste Videoqualität in dieser Größe, 832×480. Etwa 5 Minuten für 2 Sekunden.",
     "size": 8.2, "vram": 12, "license": "Apache-2.0", "filter": "wenig",
     "files": [("QuantStack/Wan2.2-TI2V-5B-GGUF/resolve/main/Wan2.2-TI2V-5B-Q4_K_M.gguf", SD),
               ("Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files/vae/wan2.2_vae.safetensors", SD), UMT5]},
    {"id": "wan21-1.3b", "kinds": ["video"], "name": "Wan2.1 1.3B", "family": "wan21",
     "desc": "Kleines, schnelles Videomodell für Entwürfe. Läuft auch mit wenig VRAM.",
     "size": 5.0, "vram": 6, "license": "Apache-2.0", "filter": "wenig",
     "files": [("samuelchristlie/Wan2.1-T2V-1.3B-GGUF/resolve/main/Wan2.1-T2V-1.3B-Q6_K.gguf", SD),
               ("Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/vae/wan_2.1_vae.safetensors", SD), UMT5]},
    # ---- chat assistant (picks the tool and its settings) ----
    {"id": "qwen3-4b-chat", "kinds": ["chat"], "name": "Qwen3 4B Instruct", "family": "llm", "default": True, "engine": "llama", "cpu": True, "ram": 6,
     "desc": "Kleiner, schneller Assistent für den Chat. Schreibt Songtexte und Prompts und ruft die Werkzeuge auf. "
             "Dieselbe Datei wie bei Z-Image-Turbo, ist das installiert, lädt nichts nach.",
     "size": 2.5, "vram": 4, "license": "Apache-2.0", "filter": "gefiltert",
     "files": [("unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf", SD)]},
    {"id": "qwen3-4b-chat-abliterated", "kinds": ["chat"], "name": "Qwen3 4B Instruct (abliterated)", "family": "llm",
     "engine": "llama",
     "desc": "Derselbe Assistent mit entfernten Ablehnungen, schreibt auch Texte, die das Original verweigert.",
     "size": 2.5, "vram": 4, "license": "Apache-2.0", "filter": "offen",
     "files": [("mradermacher/Huihui-Qwen3-4B-Instruct-2507-abliterated-GGUF/resolve/main/"
                "Huihui-Qwen3-4B-Instruct-2507-abliterated.Q4_K_M.gguf", LLM)]},
    {"id": "qwen3-8b-chat", "kinds": ["chat"], "name": "Qwen3 8B", "family": "llm", "engine": "llama",
     "desc": "Größerer Assistent: bessere Songtexte und Ideen, etwas langsamer.",
     "size": 4.7, "vram": 7, "license": "Apache-2.0", "filter": "gefiltert",
     "files": [("unsloth/Qwen3-8B-GGUF/resolve/main/Qwen3-8B-Q4_K_M.gguf", LLM)]},
    {"id": "qwen35-2b-chat", "kinds": ["chat"], "name": "Qwen3.5 2B", "family": "llm", "engine": "llama", "cpu": True, "ram": 4,
     "desc": "Kleiner Assistent für PCs ohne Grafikkarte und mit 8 GB RAM. Ruft die Werkzeuge zuverlässig auf.",
     "size": 1.2, "vram": 2, "license": "Apache-2.0", "filter": "gefiltert",
     "files": [("unsloth/Qwen3.5-2B-GGUF/resolve/main/Qwen3.5-2B-Q4_K_M.gguf", LLM)]},
    {"id": "qwen35-27b-chat-16gb", "kinds": ["chat"], "name": "Qwen3.5 27B (16 GB)", "family": "llm", "engine": "llama", "vram": 16,
     "desc": "Großer Assistent für Grafikkarten mit 16 GB: deutlich klügere Antworten, Songtexte und Recherchen. "
             "Stark komprimiert (IQ3), damit er ganz in 16 GB passt.",
     "size": 11.5, "license": "Apache-2.0", "filter": "gefiltert",
     "files": [("unsloth/Qwen3.5-27B-GGUF/resolve/main/Qwen3.5-27B-UD-IQ3_XXS.gguf", LLM)]},
    {"id": "qwen35-27b-chat-32gb", "kinds": ["chat"], "name": "Qwen3.5 27B (32 GB)", "family": "llm", "engine": "llama", "vram": 32,
     "desc": "Derselbe große Assistent in fast voller Genauigkeit (Q6) für Grafikkarten mit 32 GB: die beste Qualität im Chat.",
     "size": 22.5, "license": "Apache-2.0", "filter": "gefiltert",
     "files": [("unsloth/Qwen3.5-27B-GGUF/resolve/main/Qwen3.5-27B-Q6_K.gguf", LLM)]},
    # ---- audio ----
    {"id": "ace-step-1.5", "kinds": ["music"], "name": "ACE-Step 1.5", "family": "ace", "default": True, "engine": "ace",
     "desc": "Songs mit Gesang in vielen Sprachen oder instrumental, bis 3 Minuten.",
     "size": 7.7, "vram": 8, "license": "MIT", "filter": None,
     "files": [(f"Serveurperso/ACE-Step-1.5-GGUF/resolve/main/{f}", ACE) for f in
               ("acestep-5Hz-lm-4B-Q8_0.gguf", "Qwen3-Embedding-0.6B-Q8_0.gguf", "acestep-v15-turbo-Q8_0.gguf", "vae-BF16.gguf")]},
    {"id": "ace-step-1.5-xl", "kinds": ["music"], "name": "ACE-Step 1.5 XL", "family": "ace", "engine": "ace", "vram": 16,
     "desc": "Für Grafikkarten mit 16 GB: das doppelt so große XL-Modell (4 Mrd. Parameter). Sauberer Klang, besserer Gesang, "
             "trotzdem schnell (8 Schritte).",
     "size": 10.9, "license": "MIT", "filter": None,
     "files": [(ACE_HF + f, ACE) for f in
               ("acestep-5Hz-lm-4B-Q8_0.gguf", "Qwen3-Embedding-0.6B-Q8_0.gguf", "acestep-v15-xl-turbo-Q8_0.gguf", "vae-BF16.gguf")]},
    {"id": "ace-step-1.5-xl-studio", "kinds": ["music"], "name": "ACE-Step 1.5 XL Studio", "family": "ace", "engine": "ace", "vram": 32,
     "desc": "Für Grafikkarten mit 32 GB: XL-Modell in voller Genauigkeit mit der hochwertigen SFT-Fassung (50 Schritte). "
             "Beste Musikqualität, dauert dafür einige Minuten pro Song.",
     "size": 19.5, "license": "MIT", "filter": None, "ace": {"inference_steps": 50, "guidance_scale": 1.0, "shift": 1.0},
     "files": [(ACE_HF + f, ACE) for f in
               ("acestep-5Hz-lm-4B-BF16.gguf", "Qwen3-Embedding-0.6B-Q8_0.gguf", "acestep-v15-xl-sft-BF16.gguf", "vae-BF16.gguf")]},
    {"id": "ace-step-1.5-small", "kinds": ["music"], "name": "ACE-Step 1.5 klein", "family": "ace", "engine": "ace", "cpu": True, "ram": 6,
     "desc": "Kleine Fassung für PCs ohne Grafikkarte: Songs mit Gesang oder instrumental. Ohne Grafikkarte dauert ein Song "
             "viele Minuten.",
     "size": 3.2, "vram": 4, "license": "MIT", "filter": None,
     "files": [(f"Serveurperso/ACE-Step-1.5-GGUF/resolve/main/{f}", ACE) for f in
               ("acestep-5Hz-lm-0.6B-Q8_0.gguf", "Qwen3-Embedding-0.6B-Q8_0.gguf", "acestep-v15-turbo-Q4_K_M.gguf", "vae-BF16.gguf")]},
    {"id": "stable-audio-3-sfx", "kinds": ["sfx"], "name": "Stable Audio 3 Small SFX", "family": "sa3", "default": True, "engine": "sa3", "cpu": True, "ram": 3,
     "desc": "Geräusche und Sound-Effekte bis 30 Sekunden.",
     "size": 1.0, "vram": 4, "license": "Stability Community (frei bis 1 Mio. USD Umsatz)", "filter": None,
     "files": [(f"thepatch/stable-audio-3-small-sfx-GGUF/resolve/main/{f}", SFX) for f in
               ("stable-audio-3-small-sfx-dit-0.5B-v1.0-Q8_0.gguf", "stable-audio-3-small-sfx-same-s-v1.0-Q8_0.gguf",
                "stable-audio-3-small-sfx-conditioner-v1.0-F32.gguf")]
              + [(f"thepatch/t5gemma-b-b-ul2-GGUF/resolve/main/{f}", SFX) for f in
                 ("t5gemma-b-b-ul2-encoder-0.3B-v1.0-Q8_0.gguf", "t5gemma-b-b-ul2-v1.0-vocab.gguf")]},
    {"id": "stable-audio-3-medium", "kinds": ["sfx"], "name": "Stable Audio 3 Medium", "family": "sa3", "engine": "sa3", "vram": 8,
     "max_seconds": 120,
     "desc": "Großes Modell (1,5 Mrd. Parameter, dreimal so groß wie Small SFX) in voller F16-Qualität, empfohlen für 16 GB: "
             "detailreichere, natürlichere Geräusche und Atmosphären bis 2 Minuten. Kann auch kurze Musik-Loops.",
     "size": 4.9, "license": "Stability Community (frei bis 1 Mio. USD Umsatz)", "filter": None,
     "files": [(SA3M + f, SFX) for f in ("stable-audio-3-medium-dit-1.5B-v1.0-F16.gguf", "stable-audio-3-medium-same-l-v1.0-F16.gguf",
                                          "stable-audio-3-medium-conditioner-v1.0-F32.gguf")]
              + [(T5G + f, SFX) for f in ("t5gemma-b-b-ul2-encoder-0.3B-v1.0-Q8_0.gguf", "t5gemma-b-b-ul2-v1.0-vocab.gguf")]},
    {"id": "stable-audio-3-medium-studio", "kinds": ["sfx"], "name": "Stable Audio 3 Medium Studio", "family": "sa3", "engine": "sa3",
     "vram": 12, "max_seconds": 120,
     "desc": "Dasselbe große Modell ohne jede Komprimierung (F32, auch der Textversteher), für 32 GB: maximale Klangtreue, "
             "bis 2 Minuten. Etwas langsamer als die F16-Fassung.",
     "size": 10.1, "license": "Stability Community (frei bis 1 Mio. USD Umsatz)", "filter": None,
     "files": [(SA3M + f, SFX) for f in ("stable-audio-3-medium-dit-1.5B-v1.0-F32.gguf", "stable-audio-3-medium-same-l-v1.0-F32.gguf",
                                          "stable-audio-3-medium-conditioner-v1.0-F32.gguf")]
              + [(T5G + f, SFX) for f in ("t5gemma-b-b-ul2-encoder-0.3B-v1.0-F32.gguf", "t5gemma-b-b-ul2-v1.0-vocab.gguf")]},
    # ---- 3D objects ----
    {"id": "trellis2", "kinds": ["3d"], "name": "TRELLIS.2", "family": "trellis", "default": True, "engine": "trellis",
     "res": 1024,
     "desc": "3D-Objekte aus einem Bild oder einer Beschreibung, mit Farben und Material (Microsoft TRELLIS.2, 4 Mrd. "
             "Parameter, Q8). Empfohlen für 16 GB, ein Objekt dauert einige Minuten.",
     "size": 10.0, "vram": 12, "license": "MIT; DINOv3-Lizenz (Meta)", "filter": None, "files": _trellis("q8/")},
    {"id": "trellis2-small", "kinds": ["3d"], "name": t("TRELLIS.2 klein", "TRELLIS.2 small"), "family": "trellis", "engine": "trellis",
     "res": 512,
     "desc": "Stärker komprimiert (Q4) und mit geringerer Auflösung für Grafikkarten mit 8 GB: gröbere Form, deutlich schneller.",
     "size": 6.5, "vram": 8, "license": "MIT; DINOv3-Lizenz (Meta)", "filter": None, "files": _trellis("q4/")},
    {"id": "trellis2-studio", "kinds": ["3d"], "name": "TRELLIS.2 Studio", "family": "trellis", "engine": "trellis",
     "res": 1536,
     "desc": "Volle Genauigkeit (BF16) und höchste Auflösung (1536) für Grafikkarten mit 32 GB: feinste Details, dauert am längsten.",
     "size": 16.5, "vram": 32, "license": "MIT; DINOv3-Lizenz (Meta)", "filter": None, "files": _trellis("")},
    {"id": "qwen3-tts", "kinds": ["voice"], "name": "Qwen3-TTS 1.7B", "family": "qwentts", "default": True, "engine": "tts",
     "desc": "9 natürliche Stimmen in 10 Sprachen und Stimmen-Klonen aus einer kurzen Aufnahme.",
     "size": 4.4, "vram": 6, "license": "Apache-2.0", "filter": None,
     "files": [(f"Serveurperso/Qwen3-TTS-GGUF/resolve/main/{f}", TTS) for f in
               ("qwen-talker-1.7b-customvoice-Q8_0.gguf", "qwen-talker-1.7b-base-Q8_0.gguf", "qwen-tokenizer-12hz-Q8_0.gguf")]},
    {"id": "qwen3-tts-0.6b", "kinds": ["voice"], "name": "Qwen3-TTS 0.6B", "family": "qwentts", "engine": "tts", "cpu": True, "ram": 4,
     "desc": "Kleine Fassung für PCs ohne Grafikkarte: dieselben 9 Stimmen und Stimmen-Klonen, etwas weniger natürlich.",
     "size": 2.1, "vram": 3, "license": "Apache-2.0", "filter": None,
     "files": [(f"Serveurperso/Qwen3-TTS-GGUF/resolve/main/{f}", TTS) for f in
               ("qwen-talker-0.6b-customvoice-Q8_0.gguf", "qwen-talker-0.6b-base-Q8_0.gguf", "qwen-tokenizer-12hz-Q8_0.gguf")]},
    {"id": "piper-basic", "kinds": ["voice"], "name": "Piper Thorsten + Ryan", "family": "piper", "default": True, "cpu": True, "ram": 1,
     "desc": "Schnelle Stimmen in Sekunden: Thorsten (Deutsch) und Ryan (Englisch).",
     "size": 0.25, "vram": 0, "license": "MIT / CC (siehe Stimmen)", "filter": None,
     "files": _piper("de/de_DE/thorsten/high/de_DE-thorsten-high", "en/en_US/ryan/high/en_US-ryan-high")},
    {"id": "piper-more", "kinds": ["voice"], "name": "Piper Stimmen-Paket", "family": "piper", "cpu": True, "ram": 1,
     "desc": "13 weitere schnelle Stimmen: Deutsch, Englisch, Französisch, Spanisch, Italienisch, weiblich und männlich.",
     "size": 0.75, "vram": 0, "license": "MIT / CC (siehe Stimmen)", "filter": None,
     "files": _piper("de/de_DE/kerstin/low/de_DE-kerstin-low", "de/de_DE/ramona/low/de_DE-ramona-low",
                     "de/de_DE/eva_k/x_low/de_DE-eva_k-x_low", "de/de_DE/karlsson/low/de_DE-karlsson-low",
                     "en/en_US/amy/medium/en_US-amy-medium", "en/en_US/lessac/high/en_US-lessac-high",
                     "en/en_GB/alba/medium/en_GB-alba-medium", "fr/fr_FR/siwis/medium/fr_FR-siwis-medium",
                     "fr/fr_FR/tom/medium/fr_FR-tom-medium", "es/es_ES/davefx/medium/es_ES-davefx-medium",
                     "es/es_MX/claude/high/es_MX-claude-high", "it/it_IT/paola/medium/it_IT-paola-medium",
                     "it/it_IT/riccardo/x_low/it_IT-riccardo-x_low")},
]
BY_ID = {m["id"]: m for m in CATALOG}
DESC_EN = {
    "trellis2": "3D objects from a picture or a description, with colors and materials (Microsoft TRELLIS.2, 4B parameters, "
                "Q8). Recommended for 16 GB; one object takes a few minutes.",
    "trellis2-small": "More compressed (Q4) and at a lower resolution for 8 GB graphics cards: rougher shape, much faster.",
    "trellis2-studio": "Full precision (BF16) and the highest resolution (1536) for 32 GB graphics cards: finest details, "
                       "takes the longest.",
    "qwen-image": "Best quality and very good text in images. Can also edit images. 2–3 minutes per image.",
    "z-image-turbo": "Very fast (under a minute), photorealistic, good text.",
    "flux2-klein-4b": "Newest FLUX, small and fast (4 steps). Creates and edits images.",
    "chroma1-hd": "Open FLUX model without a content filter in training. Versatile, art to photo.",
    "flux1-schnell": "Proven classic, 4 steps, good composition.",
    "juggernaut-xl": "Popular SDXL photo model: portraits, people, realism.",
    "illustrious-xl": "Anime and illustration based on SDXL, without a content filter. Understands Danbooru tags.",
    "flux1-kontext": "Edits images by instruction and keeps people and style very well.",
    "wan22-5b": "Best video quality at this size, 832×480. About 5 minutes for 2 seconds.",
    "wan21-1.3b": "Small, fast video model for drafts. Also runs with little VRAM.",
    "qwen3-4b-chat": "Small, fast assistant for the chat. Writes lyrics and prompts and calls the tools. "
                     "Same file as Z-Image-Turbo; if that is installed, nothing is downloaded.",
    "qwen3-4b-chat-abliterated": "The same assistant with refusals removed; also writes texts the original declines.",
    "qwen3-8b-chat": "Larger assistant: better lyrics and ideas, a bit slower.",
    "qwen35-2b-chat": "Small assistant for PCs without a graphics card and with 8 GB RAM. Calls the tools reliably.",
    "ace-step-1.5-small": "Small version for PCs without a graphics card: songs with vocals or instrumental. "
                          "Without a graphics card a song takes many minutes.",
    "qwen-image-q8": "For graphics cards with 16 GB: the same top model at almost full precision (Q8). Finer details and "
                     "text than the standard version; creates and edits images.",
    "flux2-dev": "For graphics cards with 32 GB: the large FLUX.2 (32 billion parameters) with Mistral Small 3.2 for "
                 "understanding the prompt. Highest detail; creates and edits images. Slow; 64 GB RAM recommended.",
    "qwen35-27b-chat-16gb": "Large assistant for graphics cards with 16 GB: much smarter answers, lyrics and research. "
                            "Strongly compressed (IQ3) so it fits entirely into 16 GB.",
    "qwen35-27b-chat-32gb": "The same large assistant at almost full precision (Q6) for graphics cards with 32 GB: the best chat quality.",
    "ace-step-1.5-xl": "For graphics cards with 16 GB: the twice as large XL model (4 billion parameters). Cleaner sound, "
                       "better vocals, still fast (8 steps).",
    "ace-step-1.5-xl-studio": "For graphics cards with 32 GB: the XL model at full precision with the high-quality SFT "
                              "version (50 steps). Best music quality; takes a few minutes per song.",
    "stable-audio-3-medium": "Large model (1.5 billion parameters, three times the size of Small SFX) in full F16 quality, "
                             "recommended for 16 GB: more detailed, more natural sounds and ambiences up to 2 minutes. "
                             "Can also make short music loops.",
    "stable-audio-3-medium-studio": "The same large model without any compression (F32, including the text encoder), for 32 GB: "
                                    "maximum fidelity, up to 2 minutes. Somewhat slower than the F16 version.",
    "qwen3-tts-0.6b": "Small version for PCs without a graphics card: the same 9 voices and voice cloning, a little less natural.",
    "ace-step-1.5": "Songs with vocals in many languages or instrumental, up to 3 minutes.",
    "stable-audio-3-sfx": "Sounds and sound effects up to 30 seconds.",
    "qwen3-tts": "9 natural voices in 10 languages and voice cloning from a short recording.",
    "piper-basic": "Fast voices in seconds: Thorsten (German) and Ryan (English).",
    "piper-more": "13 more fast voices: German, English, French, Spanish, Italian, female and male.",
}
LICENSE_EN = {"Illustrious (frei, Namensnennung)": "Illustrious (free, attribution)",
              "FLUX.1 dev (nicht kommerziell)": "FLUX.1 dev (non-commercial)",
              "Stability Community (frei bis 1 Mio. USD Umsatz)": "Stability Community (free up to USD 1M revenue)",
              "MIT / CC (siehe Stimmen)": "MIT / CC (see voices)", "MIT; DINOv3-Lizenz (Meta)": "MIT; DINOv3 License (Meta)"}


def path(src_dir) -> Path:
    src, d = src_dir
    return HOME / d / src.rsplit("/", 1)[-1]


def file(model_id: str, index: int) -> Path:
    return path(BY_ID[model_id]["files"][index])


def is_installed(model_id: str) -> bool:
    return all(path(f).is_file() for f in BY_ID[model_id]["files"]) and _engine_ok(BY_ID[model_id])


def installed(kind: str) -> list:
    return [m["id"] for m in CATALOG if kind in m["kinds"] and is_installed(m["id"])]


ENGINES = {"sd": ("sd", "sd-cli.exe"), "sa3": ("sa3", "sa3-generate.exe"), "ace": ("ace", "ace-synth.exe"),
           "tts": ("tts", "qwen-tts.exe"), "llama": ("llama", "llama-server.exe"), "trellis": ("trellis", "trellis-cli.exe")}


def _engine_ok(m) -> bool:
    e = ENGINES.get(engine_of(m))
    return e is None or any((HOME / e[0]).rglob(exe(e[1])))


def engine_of(m) -> str:
    return m.get("engine") or ("piper" if m["family"] == "piper" else "sd")


def has_gpu() -> bool:
    """shortcut: a Vulkan loader means a GPU driver is installed; a PC whose GPU driver lacks Vulkan counts as CPU-only.
    Macs always have Metal."""
    if MAC:
        return True
    if not WIN:
        import ctypes.util
        return ctypes.util.find_library("vulkan") is not None
    return (Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "vulkan-1.dll").is_file()


def catalog() -> list:
    """For UIs: catalog entries without download paths, plus installed state and downloaded bytes."""
    out = []
    for m in CATALOG:
        out.append({k: v for k, v in m.items() if k != "files"} | {"installed": is_installed(m["id"])}
                   | ({"desc": DESC_EN[m["id"]], "license": LICENSE_EN.get(m["license"], m["license"])} if EN else {}))
    return out


# ---------- downloads ----------

try:
    import ssl  # noqa: F401  without it urllib has no https
    SSL_ERROR = None
except ImportError as e:  # seen on some PCs (broken/blocked OpenSSL DLL): fall back to Windows' curl.exe
    SSL_ERROR = e


def _curl(*args) -> bytes:
    p = subprocess.run(["curl.exe" if WIN else "curl", "-fL", "--retry", "3", "-A", "media-creation-tool", *args], stdout=subprocess.PIPE)
    if p.returncode:
        raise RuntimeError(t(f"Download fehlgeschlagen (curl {p.returncode}): {args[-1]}", f"Download failed (curl {p.returncode}): {args[-1]}"))
    return p.stdout


def get_json(url: str):
    return json.loads(_curl("-sS", url)) if SSL_ERROR else json.load(urllib.request.urlopen(url, timeout=60))


def download(url: str, dest: Path, report=None):
    """Resumable via <file>.part; a complete file is skipped."""
    if dest.is_file():
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    if SSL_ERROR:
        _curl("-C", "-", "-o", str(part), url)  # curl shows its own progress; -C - resumes the .part
        part.replace(dest)
        return
    have = part.stat().st_size if part.exists() else 0
    req = urllib.request.Request(url, headers={"User-Agent": "media-creation-tool", **({"Range": f"bytes={have}-"} if have else {})})
    try:
        r = urllib.request.urlopen(req, timeout=60)
    except urllib.error.HTTPError as e:
        if e.code != 416:  # 416: the .part is already complete
            raise
        part.replace(dest)
        return
    if have and r.status != 206:  # server ignored the range: start over
        have = 0
    total, done, last = have + int(r.headers.get("Content-Length") or 0), have, 0
    need_space(dest, total - have)
    with open(part, "ab" if have else "wb") as f:
        while chunk := r.read(1 << 20):
            try:
                f.write(chunk)
            except OSError as e:
                if e.errno == 28:  # disk full: say so in plain words; the .part stays and resumes later
                    need_space(dest, total - done)
                raise
            done += len(chunk)
            if report and done - last > 16 << 20:
                last = done
                report(dest.name, done, total)
    part.replace(dest)
    if report:
        report(dest.name, done, total)


def need_space(dest: Path, nbytes: int):
    """Clear message instead of "[Errno 28] No space left on device"."""
    free = shutil.disk_usage(dest.parent).free
    if nbytes > free - (200 << 20):
        raise RuntimeError(t(f"Zu wenig Speicherplatz auf Laufwerk {dest.anchor}: {dest.name} braucht {nbytes / 1e9:.1f} GB, ", f"Not enough space on drive {dest.anchor}: {dest.name} needs {nbytes / 1e9:.1f} GB, ") + 
                           f"frei sind {free / 1e9:.1f} GB. Bitte Platz schaffen und erneut starten, der Download macht "
                           f"dann weiter.")


def unpack(archive: Path, dest: Path):
    """zip or tar.gz; zip keeps no Unix permissions, so engines get their exec bit back."""
    if archive.name.endswith((".tar.gz", ".tgz")):
        with tarfile.open(archive) as f:
            f.extractall(dest, filter="tar")
    else:
        with zipfile.ZipFile(archive) as f:
            f.extractall(dest)
        if not WIN:
            for p in dest.rglob("*"):
                if p.is_file() and (not p.suffix or p.suffix in (".so", ".dylib") or ".so." in p.name):
                    p.chmod(0o755)


def install_sd(report=None):
    if next((HOME / "sd").rglob(exe("sd-cli.exe")), None):
        return
    rel = get_json("https://api.github.com/repos/leejet/stable-diffusion.cpp/releases/latest")
    asset = next(a for a in rel["assets"] if a["name"].endswith(SD_ASSET) and "rocm" not in a["name"])
    z = HOME / "sd" / asset["name"]
    download(asset["browser_download_url"], z, report)
    unpack(z, HOME / "sd")
    z.unlink()


def install_llama(report=None):
    if next((HOME / "llama").rglob(exe("llama-server.exe")), None):
        return
    z = HOME / "llama" / LLAMA_URL.rsplit("/", 1)[-1]
    download(LLAMA_URL, z, report)
    unpack(z, HOME / "llama")
    z.unlink()


def install_trellis(report=None):
    if next((HOME / "trellis").rglob(exe("trellis-cli.exe")), None):
        return
    if MAC:
        raise RuntimeError(t("3D-Objekte gibt es auf dem Mac noch nicht.", "3D objects are not available on the Mac yet."))
    z = HOME / "trellis" / TRELLIS_URL.rsplit("/", 1)[-1]
    download(TRELLIS_URL, z, report)
    unpack(z, HOME / "trellis")
    z.unlink()


def install_sa3(report=None):
    if next((HOME / "sa3").rglob(exe("sa3-generate.exe")), None):
        return
    dl = HOME / "sa3" / "dl"
    download(SA3_URL + SA3_SUMS, dl / SA3_SUMS)
    sums = {l.split()[1].lstrip("*"): l.split()[0] for l in (dl / SA3_SUMS).read_text().splitlines() if len(l.split()) == 2}
    for name in SA3_ARCHIVES:
        download(SA3_URL + name, dl / name, report)
        if hashlib.sha256((dl / name).read_bytes()).hexdigest() != sums.get(name):
            raise RuntimeError(f"SHA256 mismatch for {name}")
        unpack(dl / name, HOME / "sa3")
    shutil.rmtree(dl, ignore_errors=True)


def install_ffmpeg(report=None):
    """ffmpeg into tools/ (video posters, voice samples in any format). macOS: uses an installed ffmpeg (brew)."""
    out = HOME / "tools" / exe("ffmpeg.exe")
    if out.exists() or (not WIN and shutil.which("ffmpeg")):
        return
    if MAC:
        raise RuntimeError(t("FFmpeg fehlt: bitte 'brew install ffmpeg' ausführen.", "FFmpeg is missing: please run 'brew install ffmpeg'."))
    base = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-"
    z = HOME / "tools" / ("ffmpeg.zip" if WIN else "ffmpeg.tar.xz")
    download(base + ("win64-gpl.zip" if WIN else "linux64-gpl.tar.xz"), z, report)
    if WIN:
        with zipfile.ZipFile(z) as f:
            out.write_bytes(f.read(next(n for n in f.namelist() if n.endswith("bin/ffmpeg.exe"))))
    else:
        with tarfile.open(z) as f:
            out.write_bytes(f.extractfile(next(m for m in f.getmembers() if m.name.endswith("bin/ffmpeg"))).read())
        out.chmod(0o755)
    z.unlink()


def install(model_id: str, report=None):
    m = BY_ID[model_id]
    eng = engine_of(m)
    if eng == "sd":
        install_sd(report)
    elif eng == "sa3":
        install_sa3(report)
    elif eng == "llama":
        install_llama(report)
    elif eng == "trellis":
        install_trellis(report)
    elif eng in ("ace", "tts") and not _engine_ok(m):
        raise RuntimeError(t(f"Die Engine für {m['name']} fehlt in diesem Paket. Bitte das Release-Zip neu entpacken.", f"The engine for {m['name']} is missing from this package. Please unzip the release zip again."))
    for src, d in m["files"]:
        download(HF + src, HOME / d / src.rsplit("/", 1)[-1], report)


def remove(model_id: str):
    """Delete the model's files that no other installed model uses."""
    keep = {path(f) for m in CATALOG if m["id"] != model_id and is_installed(m["id"]) for f in m["files"]}
    for f in BY_ID[model_id]["files"]:
        p = path(f)
        if p not in keep:
            p.unlink(missing_ok=True)
            p.with_name(p.name + ".part").unlink(missing_ok=True)


if __name__ == "__main__":  # self-check: ids unique, every kind has a default, removal keeps shared files
    assert len(BY_ID) == len(CATALOG)
    for kind in ("image", "edit", "video", "music", "sfx", "voice", "chat", "3d"):
        assert any(kind in m["kinds"] and m.get("default") for m in CATALOG), kind
    assert {m["filter"] for m in CATALOG} <= {"offen", "wenig", "gefiltert", None}
    print("ok", len(CATALOG), "models")
