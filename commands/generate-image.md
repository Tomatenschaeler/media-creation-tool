---
description: Generate an image locally (Qwen Image 2.1) and show it in the chat
argument-hint: <description> [--fast] [--wide|--tall]
allowed-tools: mcp__local-media__generate_image
---
Create an image with the `generate_image` tool of the `local-media` MCP server for: $ARGUMENTS

- Rewrite the prompt in English, concise but faithful to what the user wants.
- `--fast` -> quality="fast" (Z-Image-Turbo, seconds). Otherwise quality="best".
- `--wide` -> 1344x768, `--tall` -> 768x1344, default 1024x1024.
- Show the image in the chat and give the saved path in one line.
