---
description: Edit an image locally (Qwen Image 2.1) and show the result in the chat
argument-hint: <image path> <change>
allowed-tools: mcp__local-media__edit_image
---
Edit an image with the `edit_image` tool of the `local-media` MCP server: $ARGUMENTS

- The first argument is the image path (make it absolute). The rest is the change, written briefly in English.
- If no path is given, use the newest image in the `out` folder of the local-media home (shown in earlier tool results).
- Show the result in the chat and give the saved path in one line.
