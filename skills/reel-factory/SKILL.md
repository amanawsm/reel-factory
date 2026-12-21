---
name: reel-factory
description: Make a finished vertical reel or short (viral script, cuts, colour, Hindi voice, captions, titles, video effects, music, SFX, checks, export) from one small JSON file with few tokens, plus image posts and carousels, and remember footage, images, past reels and lessons between chats. Default way to make any reel, Short, queued video or photo post. Use when the user asks for a reel, a short, a viral script or hook, "make a video from my clips", image posts for the week; gives feedback on a reel ("next time...", "remember this"); adds new footage or images to learn; or asks what the skill knows or needs installed. Not for edits the user wants inside the Edits app (reel-editing) or long 16:9 vlogs.
---

# Reel factory

You choose and judge; the scripts do the work and the remembering. Aim: at most 14 steps and 2 images per reel.

`R=".claude/skills/reel-factory/scripts/reel.py"` (run `python3 $R ...` from the project folder; `-h` lists all commands)

## Make a reel: script first, then clips, then effects

1. **Recall:** `python3 $R recall "<idea>" --trip <Trip>`. It prints the rules, similar past reels, images and the best clips. `@3.5 y0.4` means: best second, and where the subject is. `!` is a warning.
   If this chat is already long, say once that a new chat per reel is much cheaper. If something is missing, run `python3 $R doctor`.
2. **Script:** read [viral.md](viral.md) once, then `python3 $R script "<topic>" --facts "<facts checked in two sources>"`, or write `Reels/<slug>/script.json` yourself and score it with `script --check <file>`. Write 4 to 6 hooks with different patterns and keep the strongest true one. Aim for 90 or more of 100. The score checks structure only; it does not predict views.
3. **Clips and effects:** `python3 $R draft --script Reels/<slug>/script.json --trip <Trip> [--voice record|own|kokoro]` (default: `voice` in the profile). It picks clips for each line and turns effect ideas into `vfx`. Read `reel.json` once; fix facts, language, clip choice and where arrows point. Fields: [reference.md](reference.md).
4. **Check picture:** `python3 $R build Reels/<slug>/reel.json --sheet`, then Read `Reels/<slug>/check.jpg`. Check faces, text fit, clip choice and colour.
5. **Voice `record`** (the user speaks, you do the rest): add a short `read` hint to each line (how to say it), run `python3 $R voiceover Reels/<slug>/reel.json`, then `build`: without a recording it makes `Outputs/Drafts/<name> - no voice.mp4`, the finished edit with captions as a teleprompter. Show the numbered script in chat, send that cut and stop. The user puts the recording, any name, in `Voice/<Reel name>/`. Then run `build` again: it fits the edit to the recording. Two versions from one edit: `build --voice kokoro` makes `<name>.mp4`, the recording makes `<name> - own voice.mp4`. Never copy the user's voice. Every line is found in the recording, the last good take is kept, pauses are cut, and effects move with the voice. If the user changed words, change `say` to match.
6. **Export:** the same command without `--sheet`. It must end with `CHECKS: all passed`; read every `note:`.
7. **Dashboard**, if one is set: `python3 $R board Reels/<slug>/reel.json`. Never post or schedule unless the user asks for that item.
8. **Learn** (never skip): see below.
9. **Report:** file name, length, anything the user must confirm, and `python3 $R tokens --reel Reels/<slug>/reel.json`.

## A topic with no footage given: research it, gather it, make it

For places, fairs, legends or history the user names without giving clips. Same steps as above, with these before step 2:

1. **Research** the topic on the web. Every claim needs two sources; mark tradition and belief ("माना जाता है") apart from record. Write 2 reel ideas with different hook patterns from [viral.md](viral.md), and put the sources in `script.json`.
2. **Own footage first.** `recall`/`find`, and look on disk (`mdfind -name <topic>`) for folders not yet indexed; index them with `scan --source <folder>` then `look`. Real shots of the real place beat stock.
3. **Free-licence video** for what the user's clips can't show (an elephant, a river at dawn, a fair at night): Pexels or Pixabay, portrait first. In the browser open `pexels.com/search/videos/<words>/?orientation=portrait`, read the `/video/<slug>-<id>/` links, then in the page `fetch('/download/video/<id>/')` and take `response.url` (a `videos.pexels.com` file, which `curl` can download). Save to `Web/<Topic>/video/` and add one line per file to `Web/<Topic>/CREDITS.md`: file, licence, page URL.
4. **Free-licence pictures** for what no video shows (old photos, paintings of a legend, maps): Wikimedia Commons, public domain or CC0 (CC BY only with the credit in the caption). Save to `Web/<Topic>/` with a `CREDITS.md` line, and optionally `moves.json` (where each picture's slow move starts and ends). `python3 $R web "Web/<Topic>"` turns every credited picture into a moving 9:16 clip and indexes the folder as footage. Pictures without a credits line are skipped.
5. **Never use** YouTube or other creators' videos, Google Images results, watermarked or "editorial use only" files, even if they are already on disk.
6. **Voice:** without the user's recording the reel is `kokoro`, so it needs the AI label on Instagram and Facebook.

Effects (`vfx`) must explain the line they sit on: an arrow names the place, a circle shows the thing, a counter shows the year, a map shows the way, colour leaves when something is lost and blooms when it returns. One per line at most.

## Make image posts

`python3 $R posts Posts/<week>/posts.json` makes 1080x1350 pictures, carousels and `captions.txt` in `Outputs/Posts/<name>/`. Look at `posts-check.jpg` before showing them. Fields: [reference.md](reference.md#image-posts).

- A good week mixes: a vote, a place guide carousel, a "best views" carousel, hidden places, a greeting or quote, a checklist to save.
- Nothing over a face or a deity's head. Blur number plates. Keep photos bright.
- One question or one request per caption, about 5 hashtags, only confirmed facts. Don't promise future posts for the user.

## Posting rules

- Post or schedule only when the user asks for that item. Check the date, time and account on screen before the last click, and check the platform's scheduled list after.
- **In the browser** (works without any dashboard or API key). Browser upload tools take files under 10 MB, so first make a copy in the scratchpad: 2-pass x265, about 2 Mbit/s, `-tag:v hvc1`, AAC 128k, and compare one frame with the original.
  - Instagram: instagram.com > Create > Post. Crop: Original (9:16). Cover: "Select From Computer". Caption: type it, shift+Enter for new lines. AI label switch, then "Schedule content": fill the Hours and Minutes boxes one at a time (at least 20 minutes ahead). "Share to Facebook" follows the user's choice. Check `instagram.com/scheduled_content/`.
  - Facebook Page: facebook.com/reels/create as the Page (Business Suite has no AI label switch). Schedule, not Post; if a "Hosting an event?" box appears, choose "Publish Original Post". Check the Planner.
- AI voice: turn on the AI label on Instagram and Facebook, and "altered content" on YouTube. Own voice with normal edits: leave it off.
- A song from an app's library stays on that app's platforms. The music made here works everywhere.

## Learn from every reel

- Something went wrong, or a picture was not what the memory said: fix the script or the JSON, then
  `python3 $R learn "<what to do from now on>" --area <area> --why "<what happened>"`. Add `--fixed` when the script now prevents it.
- The user corrects or likes something: the same with `--user --reel "<Reel name>"`. Use `--area taste` for a lasting preference.
- You saw something in a clip that the memory doesn't say: `python3 $R note <clip id> "<seen>" --at <second>`.
- The same lesson again is merged and counted. One seen 3 times needs a script fix, not another note.
- Only record what was really seen or said. No guesses.

## New footage or images

1. `python3 $R scan [--source "<folder>"]` in the background (speech, length, loudness). Footage lives in `Raw/<Trip>/`.
2. `python3 $R look --trip <Trip>` in the background. Free Gemini notes every few seconds of each clip, and each photo, cover and thumbnail.

Both do only what is new, and both can be run again safely.

## Keep it cheap

- The memory files are big on purpose and stay on disk. Use `recall` and `find`; never open `Library/*.json`, `trips/*.md`, frames or engine code for a normal reel.
- Put several commands in one step. Don't repeat the JSON in chat.
- After the user approves a reel: `python3 $R clean Reels/<slug>/reel.json` frees about 400 MB and keeps the video, plan and memory.

## Good reels

- 18 to 35 s, shots of 1.5 to 2 s, no clip twice (the end may repeat the hook's).
- Simple spoken language. Only facts the notes, transcripts, sources or the user confirm; "it is believed" where historians say so.
- Voices: `record` (the user reads the script; sounds most genuine), `own` (talking clips lead), `kokoro` (AI voice, needs the AI label).
- At most 2 `fx`, only with a person clearly visible. `hf` only when it adds something.
- Ask the user before using clips marked child, companion or "ask before use".

## Rules

- Never change source footage.
- Only stills and transcripts go to Gemini, never whole videos. Other helpers (any model with a command line): `REEL_AI_CMD`, see `ask_ai` in `scripts/lib/common.py`; off unless the user asks.

## Your settings

`Library/profile.json` in the project folder: `{"brand": "MyChannel", "spoken": "माय चैनल", "user": "your name", "voice": "record", "dashboard": ""}`. The voice says `spoken`; captions show `brand`. `dashboard` is optional: an address that lists items with `video_path` and accepts `PATCH /<id>`.

## What it needs

`python3 $R doctor` checks everything; `--install` adds what is missing (ask the user first: up to 3 GB on a new Mac), `--optional` adds the extras too. The list is in [requirements.json](requirements.json).

## Files

| Path | Holds |
|---|---|
| `scripts/reel.py` | all commands |
| `scripts/lib/` | `writer` (script and score), `engine` (build), `vfx`, `posts`, `sound`, `sprites` (text), `brain` (memory), `doctor` (install) |
| `starter-lessons.json` | rules a new project starts with |
| `Library/` (project) | `footage.json`, `visual.json`, `reels.json`, `lessons.json`, `profile.json`: your memory; never part of this repo |
| `Reels/<slug>/` (project) | one reel's script, plan, check picture and working files |
