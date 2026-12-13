# Installing

1. Requirements: Python 3.10+, ffmpeg/ffprobe, and uv (`pip install uv`).
2. Copy this folder into your agent's skills directory as `skills/zelva_style_story/` (keep `engine/` inside it).
3. In SKILL.md, set `SKILL_DIR` to the folder's real path.
4. Smoke test: `$Z new smoketest` then `$Z lint smoketest` (lint errors about missing images/audio are expected on an empty project).
5. Image drawing (`scripts/zelva_images.py`, `draw()`) calls `surething image generate`. On another platform, rewrite only
   `draw()` for your image tool and keep passing each character's master sheet as a reference image.

Do not run `engine/retro-shorts-kit/scripts/setup_check.py` if you record your own voice: it downloads Piper TTS voices.
Full renders can run out of memory on small machines; use `scripts/sound/render_chunks.sh`.
