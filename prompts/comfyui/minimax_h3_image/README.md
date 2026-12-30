# MiniMax H3 Image prompts

Use these with `workflows/image/generate/gen_minimax_h3_manual.json` or the character-sheet workflow.

## Character sheet

The dedicated graph is `workflows/image/generate/gen_minimax_h3_manual_character_sheet.json`. Prefer **Character Sheet Prompt** there: fill appearance, clothing, footwear, expressions, unseen parts, and overrides.

Picture 1–4 accept any reference image. Set `reference_mode` to how many loaders are filled, and use `reference_notes` if a picture’s role is not obvious.

If you paste a prompt by hand, keep the same six-panel square layout and describe footwear even when the reference crop does not show shoes. When a picture is loaded, name it `<Picture 1>` and say what to copy, what not to copy, and any overrides.
