# Checkpoint card templates

Empty schema for non-Illustrious checkpoint cards. These files are not generation data.

Copy `checkpoint_card.yaml` into `cards/krea2/checkpoints/` (or `cards/<family>/checkpoints/` for later models) and fill in the checkpoint path plus ideal sampler settings.

For **Krea 2**, set `loader: krea2` and list the DiT file in `checkpoint`. Point `text_encoder` and `vae` at ComfyUI’s shared Krea files, or rely on `checkpoint_defaults.krea_2` in `config.yaml`.
