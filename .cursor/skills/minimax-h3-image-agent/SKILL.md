---
name: minimax-h3-image-agent
description: Write a MiniMax H3 Image prompt and queue local ComfyUI gen_minimax_h3_image_manual. Use when the user wants you to generate an H3 image end-to-end (prompt plus ComfyUI run), or after they approve a prompt from minimax-h3-image-t2i.
---

# MiniMax H3 Image — prompt and ComfyUI queue

Two steps: write a complete English H3 Image prompt, then queue `workflows/image/generate/gen_minimax_h3_image_manual.json` on the user's local ComfyUI.

For prompt-writing rules, follow the project skill **minimax-h3-image-t2i** (or `prompts/llm/minimax_h3_image_t2i.md`). This skill adds the ComfyUI trigger.

## Prerequisites

- ComfyUI is running and reachable at `COMFYUI_URL`, or `http://127.0.0.1:8188`.
- MiniMax H3 Image weights and **ComfyUI-ArtsyStages** nodes match the workflow (see `workflows/image/generate/gen_minimax_h3_image_manual.md`).

## Agent workflow

1. Gather or confirm what image to make (use **minimax-h3-image-t2i** if the brief is still thin).
2. Deliver the prompt in a fenced text block and state the recommended **ratio** (e.g. `3:4`, `16:9`).
3. Ask whether to queue the job, unless the user already asked you to run it.
4. Queue with the shell from the repo root. Prefer a prompt file when the text is long:

```bash
# Write the prompt to a temp file, then:
python scripts/queue_gen_minimax_h3_image_manual.py --prompt-file path/to/prompt.txt --ratio 3:4 --megapixels 4 --wait
```

Or inline (escape carefully on Windows PowerShell; prompt files are safer):

```bash
python scripts/queue_gen_minimax_h3_image_manual.py --prompt "..." --ratio 1:1 --wait
```

5. Report `prompt_id`, `seed`, and any output paths from `--wait`. If ComfyUI is down, say so and leave the prompt for manual paste.

## Parameters

| Flag | Use |
|------|-----|
| `--prompt` / `--prompt-file` | Required H3 conditioning text |
| `--ratio` | Set output aspect on node **Output size** (match the ratio you recommended) |
| `--megapixels` | Default follows the saved workflow; `4` is a safe T2I default, up to `16` if VRAM allows |
| `--seed` | Optional; script picks one if omitted |
| `--text-only` | Default **on** — no reference images (pure T2I) |
| `--reference-image` | ComfyUI `input/` filename(s) for Picture 1–4; turns off text-only |
| `--comfy-url` | Override server URL |
| `--wait` | Poll until finished and print saved paths |
| `--dry-run` | Emit API JSON without queueing |

Stable node ids and manifest: `workflows/image/generate/gen_minimax_h3_image_manual.agent.json`.

## References

- Workflow notes: `workflows/image/generate/gen_minimax_h3_image_manual.md`
- Converter: `scripts/comfy_workflow_api.py`