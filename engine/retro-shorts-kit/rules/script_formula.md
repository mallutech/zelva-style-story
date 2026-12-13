# Script formula — true-story Shorts (45–60 s)

The voice is flat, factual and calm. The horror comes from the facts, not the delivery.

## Shape

| Part | Length | Rule |
|---|---|---|
| **Cold open** | 1 sentence, ≤ 4 s | The single most shocking *true* line. No intro, no "Did you know", no "This is the story of". Start mid-fact. |
| **Beats** | 12–20 sentences | One beat per sentence. Short (4–10 words). Flat and factual. Chronological after the cold open. |
| **Turn** | 1–2 sentences | The moment it goes wrong or the villain shows who they are. |
| **Verdict** | 1 sentence | What happened to them / who paid. A judgement in plain words. **Then silence** (1–2 s, no SFX, no music). |

Target: 130–160 words for 60 s at a slow narrator pace (Piper `length_scale` 1.08–1.15).

## Sentence rules

1. One beat per sentence. If a sentence has "and", it is probably two beats.
2. Subject–verb–object. No sub-clauses, no adjectives you would not say in court.
3. Numbers are specific ("twenty-one people", "fifty feet") — they do the emotional work.
4. Name the villain early (by beat 3) and bring them back every 5–10 s of runtime.
5. No rhetorical questions, no "imagine", no "little did they know", no music-cue words.
6. Dialogue is rare (1–3 lines a video), short (≤ 5 words) and given to a character voice.
   Dialogue must dramatise a **documented** action or quote; never invent a fact. Mark it in script.md as *(dramatised)*.
7. The last line is the verdict, not a moral. "The court blamed the company." not "Greed never pays."
8. Write years and big numbers for the ear in script_by_character.md with `{display|spoken}`:
   `{1919|nineteen nineteen}`, `{$628,000|six hundred twenty-eight thousand dollars}`.

## True-story checklist (before you write)

- Two independent sources for every number and name (Wikipedia + a book/newspaper/court record). Put them in script.md.
- Nothing defamatory about living private people. Prefer historical cases (>50 years) or well-documented public cases.
- If a detail is disputed, leave it out instead of hedging on screen.

## Files

- `script.md` — the readable script: sources, cold open, numbered beats, verdict.
- `script_by_character.md` — the same words split per speaker, one spoken line per row:

```text
NARRATOR: In {1919|nineteen nineteen}, a wave of molasses killed twenty-one people in Boston.
NARRATOR: The man in charge was Arthur Jell. He could not read a blueprint.
JELL: Paint it brown.
NARRATOR: The court blamed the company.
```

Speakers are UPPERCASE names (NARRATOR, BULLY, GROCER…). `[stage directions]` are removed before TTS.
