---
name: footage-library
description: Footage knowledge base. Index raw clips once (what is in each shot, who talks and what they say, audio, quality, best moment) so any reel or post can pull footage from any clip or trip without re-watching. Use whenever the user adds videos or folders to Raw, asks what footage exists, or before editing any reel, short, post or thumbnail that needs that footage.
---

# Footage library

All raw footage is in `Raw/<Trip>/`. One folder per trip (Darjeeling, Japla, ...).
The knowledge base is in `Library/`:

| File | What it holds |
|---|---|
| `footage.json` | Everything about every clip (the source of truth) |
| `README.md` | One-line summary per trip |
| `trips/<Trip>.md` | Every clip of a trip in shot order: description, speech transcript, best moment, tags, where it was used |
| `frames/<id>_0..3.jpg` | 4 stills per clip (at 12%, 37%, 62%, 87% of its length) |
| `sheets/` | Contact sheets for describing clips (temporary) |

**Read `Library/README.md` and the trip's `trips/<Trip>.md` before planning any edit.** Don't re-watch clips that are already described.

Script: `PY="$HOME/Movies/AI Edit/kokoro_env/bin/python"; F=".claude/skills/footage-library/scripts/footage.py"`

## When new footage arrives

1. `$PY $F scan` (run in the background; Whisper takes about 1 minute per 3 minutes of audio).
   - Only new files are processed. Exact copies (e.g. `dji_mimo_*` exports of `DJI_*` camera files) are stored as `duplicates` of one clip, never twice.
   - It records duration, real orientation, fps, camera, LOG or not, loudness, 4 stills and a Hindi/English transcript of any talking.
   - Another folder outside Raw: `$PY $F scan --source "/path"`.
2. `$PY $F sheets` → look at each sheet image with Read (6 clips per sheet, 4 stills each, labelled with id, trip, length and seconds of talking).
3. Describe every clip. Write a JSON list and run `$PY $F bulk file.json`. Fields:
   - `summary`: one plain sentence of what is seen (and said, if talking), e.g. "Toy train crosses Batasia Loop, tea slopes behind, misty morning".
   - `shot`: wide / medium / close / selfie-talk / pov-drive / pan / walking / timelapse / drone.
   - `location`: as specific as the footage proves (sign boards, transcript). Don't guess names.
   - `mood`: calm / epic / funny / devotional / busy / rainy ...
   - `quality`: shaky, dark, overexposed, wind noise, blocked view. Empty if clean.
   - `uses`: hook / b-roll / talking point / transition / ending / thumbnail frame.
   - `best_sec`: the strongest second in the clip (use the stills' times).
   - `rating`: 1–5, how strong it is for a reel (5 = hook material).
   - `tags`: short lower-case words: place, objects, weather, time of day, people, car.
   For a closer look at one clip, extract more frames with ffmpeg into the scratchpad. Never write into Raw.
4. Check `Library/trips/<Trip>.md` reads well, and delete `Library/sheets/*.jpg`.

## Finding footage for an edit

- `$PY $F search "tea garden mist" [--trip Darjeeling] [--talking]`: ranked by matches and rating, shows path.
- `$PY $F show <id>` for everything about one clip, including the timed transcript segments (use them to cut talking parts exactly).
- A reel can mix clips from any trip when the theme fits (e.g. "3 hill stations in 30 seconds"). Prefer clips not yet used.
- After exporting, record usage: `$PY $F used <id> "<Reel name>"` for every clip in it.

## Rules

- Source footage is read-only: never move, rename, re-encode or delete anything in Raw. Copy clips to `~/Movies/Edits Import/<trip>/` for Edits (see CLAUDE.md).
- Facts in captions and voiceovers come only from what the footage, transcripts or the user confirm.
- Transcripts are Whisper output: check names and numbers by listening before quoting them on screen.
