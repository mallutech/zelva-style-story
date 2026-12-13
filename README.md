# Zelva-style story reel skill

An AI-agent skill that turns your own narration (mp3) and a shot list into a finished 1080x1920 vertical story reel:
2D ink-comic art, a moving multiplane "3D" camera, word-synced yellow captions, a procedural background score,
word-timed SFX, ambience, -14 LUFS loudness and true silence at the end.

## What's inside
| Path | What it is |
|---|---|
| `SKILL.md` | the agent instructions: steps, camera grammar, sound rules |
| `scripts/zelva.py` | one front door: `new, intake, images, lint, mix, stills, render, sheet, check` |
| `scripts/sound/` | example score + SFX generators and a low-memory chunked renderer |
| `references/` | camera grammar and a worked example shot list |
| `assets/look.json` | the style prompt blocks |
| `engine/retro-shorts-kit/` | the bundled renderer/mixer (faster-whisper timing, compositor, captions, audio mix) |

## Quick start
See `INSTALL.md`. Then, per reel: put your mp3 and shot list in front of your agent and say
"Use the zelva_style_story skill to make a reel from this voiceover and shot list."

## Credits
Look inspired by Zelva Studio's style; pinned-keyframe method shared by Samarth (@samarthg1911).
Caption font: Anton (SIL Open Font License, see `engine/retro-shorts-kit/assets/fonts/LICENSE-Anton.txt`).
Make original stories; don't re-upload someone else's video.
