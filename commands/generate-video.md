---
description: Generate a short video locally (Wan2.2 5B) and show a preview in the chat
argument-hint: <description> [--seconds N]
allowed-tools: mcp__local-media__generate_video
---
Create a video with the `generate_video` tool of the `local-media` MCP server for: $ARGUMENTS

- Rewrite the prompt in English with motion and camera details. Default 2 seconds, max about 5.
- Tell the user it takes several minutes. Show the preview frame and give the mp4 path.
