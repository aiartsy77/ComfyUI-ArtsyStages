# LLM system prompts

System prompts for language models that help with a specific task.

## Files

| File | Use |
| --- | --- |
| `minimax_h3_image_t2i.md` | Conversational assistant that writes MiniMax H3 Image text-to-image prompts |

Paste the whole instruction into the LLM as the system or first message. The assistant opens by asking what kind of image to generate, then writes a complete English prompt once the brief is clear.

In Cursor, the same helper is also available as the project skill `minimax-h3-image-t2i`. MiniMax's official prompt-writing skill is installed as `h3-image-prompt-writing`. Both live under `.cursor/skills/`.

MiniMax H3 video templates are in `../comfyui/minimax_h3/`.
