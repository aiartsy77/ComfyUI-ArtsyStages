# Project skills

Cursor loads these Agent Skills from `.cursor/skills/`.

| Skill | Use |
| --- | --- |
| `minimax-h3-image-t2i` | Conversational helper that asks what kind of image to generate, then writes a MiniMax H3 Image text-to-image prompt for local ComfyUI |
| `minimax-h3-image-agent` | Write an H3 prompt and queue `gen_minimax_h3_image_manual` on local ComfyUI via `scripts/queue_gen_minimax_h3_image_manual.py` |
| `h3-image-prompt-writing` | MiniMax's official skill for H3 Image text-to-image and editing prompts, with optional MiniMax API rendering |

Invoke a skill with `/minimax-h3-image-t2i`, `/minimax-h3-image-agent`, or `/h3-image-prompt-writing`, or ask for MiniMax H3 Image prompt help and let the agent pick.

The paste-in LLM instruction for the conversational helper is `prompts/llm/minimax_h3_image_t2i.md`.
