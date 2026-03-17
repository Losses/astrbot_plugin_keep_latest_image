# StripHistoryImages

An [AstrBot](https://github.com/AstrBotDevs/AstrBot) plugin that prevents tool-generated images (e.g. screenshots from MCP servers) from accumulating in the LLM context window across conversation turns.

## Problem

When AstrBot's agent loop invokes image-producing tools like `screenshot_window`, the resulting base64-encoded images are stored in conversation history. Over multiple turns these images accumulate, rapidly consuming the context window and degrading performance or causing request failures.

## How It Works

The plugin hooks into two points in AstrBot's pipeline:

- **`on_llm_request`**: Before the agent loop starts, strips all `image_url` entries from `req.contexts`. The agent loop begins with zero historical images. If it needs a screenshot, it captures a fresh one.
- **`on_llm_response`**: After the agent loop finishes, strips `image_url` entries from `conversation.history` and persists the change. This prevents stale images from being loaded on the next turn.

The net effect is that the context window contains **at most one image at a time** the one captured during the current agent loop iteration.

> **Note:** User-uploaded images are unaffected. AstrBot converts them into `<image_caption>` text descriptions before they reach the plugin's hooks, so they are never stored as `image_url` and will not be stripped.

## Requirements

- AstrBot ≥ v4.20.0

## Configuration

None required. The plugin works out of the box with no configuration.

## License

MIT