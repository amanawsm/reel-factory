# reel.json reference

```json
{"name": "Reel Name", "voice": "kokoro", "tts": {"voice": "hm_psi", "speed": 1.08},
 "music": {"mood": "pahadi", "seed": 1},
 "route": ["दार्जिलिंग", "चाय बागान", "तीस्ता पुल"],
 "hook": {"style": "split", "say": "एक ही सुबह, और चार मौसम!", "lines": ["एक ही सुबह", "4 मौसम!"],
          "clips": [{"id": "1e871bea87", "at": 2.5, "y": 0.42}, {"id": "2234f44e39", "at": 6, "y": 0.5}]},
 "scenes": [{"say": "सुबह साढ़े सात बजे, सामने सिर्फ़ धुंध।", "label": "धुंध", "icon": "fog", "clock": "7:37",
             "stop": 0, "weather": "fog", "clips": [{"id": "1e871bea87", "at": 1.7}, {"id": "cf43782a91", "at": 9.4}]}],
 "end": {"style": "vote", "say": "आपको कौन सा मौसम पसंद आया? कमेंट में बताइए।", "labels": ["धुंध", "बादल"],
         "follow": "MyChannel को Follow करें", "clips": [{"id": "1e871bea87", "at": 2.5, "y": 0.42}, {"id": "2234f44e39", "at": 6, "y": 0.5}]},
 "post": {"caption": "...", "yt_title": "... | MyChannel #shorts", "yt_description": "...", "yt_tags": "a, b"}}
```

| Field | Meaning |
|---|---|
| `say` | Exact spoken words in Devanagari, numbers spelled out, full stop or comma for pauses. Captions are made from it. The channel name is spoken as `spoken` and shown as `brand`, both from `Library/profile.json`. |
| `voice` | `record`: the user's recording in `Voice/<name>/` (`reel.py voiceover` writes the script). `own`: talking clips, see `talk`. `kokoro`: AI voice. Without it, `voice` from the profile. |
| `read` | With `record`: how to say this line, for the script. Never shown in the video. |
| `lines` | Hook title, 1 or 2 lines, at most 13 characters each. |
| `hook.style` | `split` (2 to 4 bands; each clip needs `y`, 0 top to 1 bottom, where the subject is; for a person, their face) or `full` (quick cuts). Without `say`, give `dur`. |
| `clips[]` | `id` (full or unique start), `at` = start second in the source, optional `w` = share of scene time, `sound` = original sound in dB (e.g. -20), `zoom`, `x` (0 to 1) to crop someone out. About one clip per 1.5 to 2 s. |
| `label` | 1 or 2 words in a yellow pill. `icon`: fog, rain, cloud, sun, snow, night, pin, car, hill, temple. |
| `clock` / `place` | Top card: a rolling 24 h time from the footage date (`"10:41"`), or a short place name. Use one, or neither. |
| `route`, `stop` | Travel line with 2 to 4 short names (at most 12 letters), and the position on it (0, 1, 1.5 ...). Only for a real journey in the order it happened; otherwise leave both out. |
| `weather` | Overlay: fog, rain or sun. Only when the footage really shows it. |
| `talk` | Own voice: `{"id": "...", "ranges": [[1.9, 8.3]]}`. The clip's picture and cleaned sound are used; `say` = what is really said. Add `clips` to cover it with B-roll; `"show": 1.5` keeps the face for the first 1.5 s. |
| `fx` (on a clip) | One effect from the effects pack, e.g. `{"fx": "backdrop-word", "text": "DARJEELING", "start": 0, "end": 1.8}`. Seconds are inside the clip. Needs a visible person. At most 2 per reel. |
| `vfx` (hook, scene or end) | List of effects that explain the line. `at` = seconds inside the part. `{"type": "drain", "at": 1}` colour leaves; `bloom` colour returns from below; `glitch`, `shake`, `flash`; `punch` (`zoom`); `rays` (`x`); `arrow` and `circle` (`text`, `x`, `y` on the subject, circle `r`); `count` (`from`, `to`, `text`, `y`); `map` (`a`, `b` as [longitude, latitude], `atext`, `btext`, `back`: true for the way back; covers the whole picture, use `dur` to end it). |
| `hf` (on a scene) | HyperFrames graphic: `{"block": "instagram-follow", "at": 0.5, "dur": 3, "text": {"HeyGen": "MyChannel"}, "y": 0.5}`. `avatar`: path of a profile picture. Replace every sample name and number; never invent follower counts. |
| `end.style` | `vote` (bands with numbers and `labels`) or `follow` (one clip full screen). |
| `music.mood` | pahadi, calm, drive, mystery, bhakti or none. Change `seed` for a new tune and key. `file` uses your own track. |

# Image posts

```json
{"name": "Week 52", "posts": [
 {"name": "Vote", "when": "Mon 12:30", "title": "अगला सफ़र कहाँ का?", "caption": "...",
  "options": [{"clip": "949317a715", "at": 2, "label": "पहाड़"}, {"file": "Photos/temple.jpg", "y": 0.2, "label": "मंदिर"}]},
 {"name": "Guide", "caption": "...", "slides": [
  {"clip": "66b02eaeb0", "at": 1.1, "tag": "📍 बोधगया", "title": "बोधगया में\n[क्या देखें?]", "text": "स्वाइप करें →"},
  {"file": "Photos/tower.jpg", "tag": "महाबोधि मंदिर", "title": "यहीं सिद्धार्थ\nबुद्ध बने", "text": "..."}]},
 {"name": "Checklist", "file": "Photos/road.jpg", "title": "सफ़र से पहले [ये 5 चीज़ें]", "list": ["गाड़ी चेक", "ऑफ़लाइन मैप"], "tag": "सेव कर लें 📌", "caption": "..."}]}
```

| Field | Meaning |
|---|---|
| `clip` + `at`, or `file` | Where the picture comes from. `x`, `y` (0 to 1): which part stays in view. |
| `title` | `\n` starts a new line, `[words]` are yellow. `size` in pixels if it doesn't fit. |
| `options` | 2 or 3 pictures to vote on, instead of one. |
| `list` | Up to 8 short lines with ticks. |
| `slides` | 2 to 10 pictures for a carousel; each has the same fields. |
| `blur` | Boxes `[x, y, width, height]` (0 to 1) to hide number plates or papers. |
| `light` | Brightness. Left out, it is chosen so that a white sky doesn't burn out. |
