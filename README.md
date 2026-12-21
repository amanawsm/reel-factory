<div align="center">

<img src="assets/banner.svg" alt="Reel Factory: your clips and one small JSON file become a finished vertical reel" width="100%"/>

# 🏔️ Reel Factory

**A skill that turns your raw clips into finished reels, Shorts and image posts. Script first, made on your Mac, and it remembers what you teach it.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-macOS-111827.svg)](#-install)
[![Voice](https://img.shields.io/badge/Voice-yours%20or%20Kokoro-FFD21F.svg)](#-what-it-can-do)
[![Works with](https://img.shields.io/badge/Works%20with-Claude%20Code%20%7C%20Antigravity%20%7C%20Codex%20%7C%20OpenCode-7C3AED.svg)](#-install)
[![Made for](https://img.shields.io/badge/Made%20for-Hindi%20travel%20reels-FF7A1A.svg)](#-who-made-this)

[See one](#-see-one) · [Install](#-install) · [Make a reel](#-make-your-first-reel) · [What it can do](#-what-it-can-do) · [What makes reels travel](skills/reel-factory/viral.md) · [Privacy](#-privacy-and-safety)

</div>

---

## 🎬 See one

<div align="center">
<img src="assets/sample-reel.jpg" alt="Eight moments from a finished 31 second reel: split hook, clock and route line, weather labels, Hindi captions, vote ending" width="100%"/>

*One 31-second reel: split-screen hook, rolling clock, travel line, word-by-word Hindi captions and a vote at the end.*<br>
**[▶ Watch it on Instagram](https://www.instagram.com/pahadyatrii/reel/DhKmUuXPFfW/)**
</div>

---

## Why?

Ask an AI agent for a reel and it usually starts with the clips, adds random zooms, breaks the Hindi letters and forgets everything by tomorrow. **Reel Factory** works the way an editor does:

- ✍️ **Script first.** Several hooks, one strange true fact, the answer held back. Every script is checked before a clip is chosen.
- 🎯 **Effects with a reason.** An arrow names the place, a counter shows the year, a map shows the way. No decoration.
- 🧠 **It remembers.** What every clip shows second by second, past hooks, and each correction you make.
- 🪶 **Light on tokens.** The agent writes one small JSON file. Scripts on your Mac do the rest.

| | Usual AI edit | With Reel Factory |
| :--- | :--- | :--- |
| **Start** | Picks clips, then finds words | Hook and script, then a clip for every line |
| **Hindi text** | Broken letters | Drawn by Chrome, so shapes are right |
| **Facts** | Made up | Only from your footage, notes and sources |
| **Check** | "Done!" | Loudness, peak, black or frozen frames, silence and caption overlap tested on the export |
| **Next time** | Same mistakes | The lesson is saved and used |

---

## 📦 Install

```bash
git clone https://github.com/amanawsm/reel-factory.git
cd reel-factory

./install.sh project ~/path/to/project   # one project  -> <project>/.claude/skills
./install.sh claude                      # all projects -> ~/.claude/skills
./install.sh antigravity                 # or codex / opencode
```

Then, from your project folder, see what is missing and install it:

```bash
python3 .claude/skills/reel-factory/scripts/reel.py doctor
python3 .claude/skills/reel-factory/scripts/reel.py doctor --install
```

**Needs:** a Mac, `python3`, Homebrew and Google Chrome. The doctor gets FFmpeg, Kokoro (voice) and Whisper (word timing), about 3 GB in total. [Antigravity](https://antigravity.google) is optional; it describes your clips for free.

---

## 🚀 Make your first reel

1. Put clips in `Raw/<Trip>/` inside your project.
2. Add your name in `Library/profile.json`:
   ```json
   {"brand": "MyChannel", "spoken": "माय चैनल", "user": "Your name"}
   ```
3. Tell your agent:
   > Learn my new footage, then make a viral reel about **the strangest true thing** at this temple. Show me the hooks first.

Or run the steps yourself:

```bash
R=".claude/skills/reel-factory/scripts/reel.py"
python3 $R scan && python3 $R look                      # learn the footage, once
python3 $R script "your topic" --facts "checked facts"  # hooks and a checked script
python3 $R draft --script Reels/<name>/script.json      # a clip and effect for every line
python3 $R build Reels/<name>/reel.json --sheet         # look at one picture first
python3 $R build Reels/<name>/reel.json                 # the finished video, in Outputs/
```

---

## 🧰 What it can do

| Part | What you get |
| :--- | :--- |
| ✍️ **Script** | Hook patterns, a script check, a re-hook in the middle and one clear request at the end |
| 🎙️ **Voice** | You read a ready script and drop the recording in a folder: it finds every line, keeps your last good take and cuts the pauses. Or use your talking clips, or a Kokoro Hindi voice. Captions timed word by word |
| ✨ **Effects** | Arrow, circle, counter, animated map, sun rays, glitch, shake, flash, punch-in, colour drain and bloom |
| 🗺️ **Graphics** | Split-screen hooks, rolling clock, travel line, weather, labels, vote endings |
| 🎵 **Sound** | Original music made on your Mac, ducked under the voice |
| 🖼️ **Image posts** | Votes, carousels and checklists at 1080x1350, with captions |
| 🌐 **Topics without footage** | Research a place or legend on the web, then mix your clips with free Pexels video and public-domain pictures. `reel.py web` turns each credited picture into a slow-moving 9:16 clip |
| 🔎 **Footage memory** | "Find mist in a tea garden" gives the clip and the second |

Every field is in [reference.md](skills/reel-factory/reference.md). The research behind the scripts, with its limits, is in [viral.md](skills/reel-factory/viral.md).

> [!NOTE]
> No skill can promise a viral reel. This one makes sure the known basics are never missed, and helps you learn from your own numbers.

---

## 🔁 It gets better with you

```mermaid
flowchart TD
    A[Recall rules, past reels, best clips] --> B[Write and check the script]
    B --> C[Pick clips and effects]
    C --> D[Look at one check picture]
    D --> E[Build and test the video]
    E --> F{Correction or problem?}
    F -- yes --> G[Save one lesson]
    G --> A
    F -- no --> H[Ready to post ✅]
```

Say "next time, keep the title off the face" and it becomes a rule. The same lesson again is counted, not repeated.

---

## 🔒 Privacy and safety

- **Your footage is never changed.** Your memory, reels and settings stay in your project folder, outside this repo.
- **Video stays on your Mac.** Only if you use the free describing step, still pictures and speech text go to Gemini.
- **It never posts by itself.** You decide what goes out.
- **AI voice is marked.** The skill reminds you to switch on the platform's AI label.
- **Children and companions are flagged**, so you can ask before using a shot.

---

## 🏔️ Who made this

Made by Aman Singh for **PahadYatri**: mountains, temples and road trips across India. Follow on [Instagram](https://www.instagram.com/pahadyatrii/) and [YouTube](https://www.youtube.com/@pahadyatri).

Editing inside Meta's Edits app instead? See [edits-reel-skills](https://github.com/amanawsm/edits-reel-skills).

Built on [Kokoro ONNX](https://github.com/thewh1teagle/kokoro-onnx), [Whisper](https://github.com/openai/whisper) and [FFmpeg](https://ffmpeg.org). Optional effects for talking clips: [claude-video-effects](https://github.com/Vibha-Ramprakash/claude-video-effects).

Ideas and fixes are welcome: open an issue, or send a pull request.

## License

[MIT](LICENSE)
