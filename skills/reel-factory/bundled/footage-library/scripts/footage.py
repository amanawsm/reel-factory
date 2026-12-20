#!/usr/bin/env python3
"""Footage library: index every raw clip once, remember it forever.

Run with the kokoro_env Python (it has Whisper, PIL and numpy):
    PY="$HOME/Movies/AI Edit/kokoro_env/bin/python"
    $PY footage.py scan                 # index new clips (probe, dedupe, frames, audio, speech)
    $PY footage.py sheets [--trip T]    # contact sheets of clips that still need a description
    $PY footage.py describe ID --summary ... [--tags a,b] [--shot ...] [--best 3.5] [--quality ...] [--uses ...]
    $PY footage.py search "tea garden drone"   # find clips by words in description/transcript/tags
    $PY footage.py show ID              # everything known about one clip
    $PY footage.py used ID "Reel name"  # remember a clip was used, so it isn't repeated
    $PY footage.py report               # rebuild the Markdown overview files

Source footage is only ever read, never changed or moved.
"""
import argparse, datetime as dt, hashlib, json, os, re, subprocess, sys
from pathlib import Path

ROOT = Path(os.environ.get("PY_EDIT_ROOT") or Path.cwd())
LIB = ROOT / "Library"
DB = LIB / "footage.json"
FRAMES = LIB / "frames"
SHEETS = LIB / "sheets"
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mts", ".mkv"}


# ---------- storage ----------
def load():
    if DB.exists():
        return json.loads(DB.read_text())
    return {"sources": [str(ROOT / "Raw")], "clips": {}}


def save(d):
    LIB.mkdir(parents=True, exist_ok=True)
    tmp = DB.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1))
    tmp.replace(DB)


# ---------- probing ----------
def fingerprint(p: Path) -> str:
    size = p.stat().st_size
    h = hashlib.sha1(str(size).encode())
    with p.open("rb") as f:
        h.update(f.read(1 << 20))
        f.seek(max(0, size - (1 << 20)))
        h.update(f.read(1 << 20))
    return h.hexdigest()[:10]


def probe(p: Path) -> dict:
    j = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(p)],
        capture_output=True, text=True).stdout or "{}")
    fmt = j.get("format", {})
    vs = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"
               and s.get("codec_name") != "mjpeg"), {})
    has_audio = any(s.get("codec_type") == "audio" for s in j.get("streams", []))
    rot = 0
    for sd in vs.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(sd["rotation"])
    w, h = vs.get("width", 0), vs.get("height", 0)
    if abs(rot) in (90, 270):
        w, h = h, w
    num, _, den = (vs.get("r_frame_rate") or "0/1").partition("/")
    fps = round(float(num) / float(den or 1), 2) if float(den or 1) else 0
    tags = fmt.get("tags", {})
    trc = vs.get("color_transfer") or ""
    log = "log" if any(k in (trc + str(vs.get("tags", {}))).lower() for k in ("log", "arib")) else ""
    return {
        "duration": round(float(fmt.get("duration", 0)), 2),
        "width": w, "height": h,
        "aspect": "9:16" if h > w else ("16:9" if w > h else "1:1"),
        "fps": fps, "codec": vs.get("codec_name"), "color": trc or "unknown", "log": bool(log),
        "camera": tags.get("encoder") or tags.get("com.apple.quicktime.model") or "",
        "created": shot_time(p, tags.get("creation_time")),
        "has_audio": has_audio,
        "size_mb": round(p.stat().st_size / 1e6, 1),
    }


def shot_time(p: Path, tag):
    m = re.search(r"(20\d{6})_?(\d{6})", p.name)
    if m:
        d, t = m.groups()
        return f"{d[:4]}-{d[4:6]}-{d[6:]}T{t[:2]}:{t[2:4]}:{t[4:]}"
    return (tag or "")[:19]


def loudness(p: Path) -> dict:
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(p), "-vn", "-af", "volumedetect",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    mean = re.search(r"mean_volume: (-?[\d.]+)", out)
    peak = re.search(r"max_volume: (-?[\d.]+)", out)
    return {"mean_db": float(mean.group(1)) if mean else None, "peak_db": float(peak.group(1)) if peak else None}


def frames(p: Path, cid: str, dur: float, n=4):
    FRAMES.mkdir(parents=True, exist_ok=True)
    outs = []
    for i in range(n):
        t = max(0.0, dur * (i + 0.5) / n)
        out = FRAMES / f"{cid}_{i}.jpg"
        if not out.exists():
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(p), "-frames:v", "1",
                            "-vf", "scale=-2:480", "-q:v", "4", str(out)], capture_output=True)
        if out.exists():
            outs.append({"t": round(t, 1), "file": str(out.relative_to(LIB))})
    return outs


_model = None


def transcribe(p: Path):
    """Whisper turbo. Returns speech info; empty text when the clip has no talking."""
    global _model
    import whisper, torch  # noqa
    if _model is None:
        dev = "cpu"  # turbo on MPS is unreliable with openai-whisper; CPU is fine for short clips
        _model = whisper.load_model("turbo", device=dev)
    audio = whisper.load_audio(str(p))
    mel = whisper.log_mel_spectrogram(whisper.pad_or_trim(audio), n_mels=_model.dims.n_mels).to(_model.device)
    _, probs = _model.detect_language(mel)
    lang = max(probs, key=probs.get)
    if lang in ("ur", "hi", "pa", "ne", "mr", "bn") or lang not in ("en",):
        lang = "hi"
    r = _model.transcribe(audio, language=lang, fp16=False, condition_on_previous_text=False,
                          no_speech_threshold=0.6, logprob_threshold=-1.0)
    segs = [{"start": round(s["start"], 1), "end": round(s["end"], 1), "text": s["text"].strip()}
            for s in r["segments"]
            if s["no_speech_prob"] < 0.6 and s["avg_logprob"] > -1.0 and len(s["text"].strip()) > 1]
    # Whisper hallucinates stock phrases on music/wind; drop the usual suspects.
    junk = re.compile(r"(subscribe|thanks for watching|thank you|सब्सक्राइब|धन्यवाद|♪|music)", re.I)
    segs = [s for s in segs if not (junk.search(s["text"]) and len(s["text"]) < 40)]
    talk = sum(s["end"] - s["start"] for s in segs)
    return {"language": lang, "segments": segs, "text": " ".join(s["text"] for s in segs),
            "talking_sec": round(talk, 1)}


# ---------- commands ----------
def cmd_scan(a):
    d = load()
    if a.source:
        for s in a.source:
            if s not in d["sources"]:
                d["sources"].append(str(Path(s).expanduser()))
    known_paths = {pp: cid for cid, c in d["clips"].items() for pp in [c["path"]] + c.get("duplicates", [])}
    files = []
    for src in d["sources"]:
        for p in sorted(Path(src).rglob("*")):
            if p.suffix.lower() in VIDEO_EXT and not p.name.startswith("."):
                files.append((Path(src), p))
    new = [(s, p) for s, p in files if str(p) not in known_paths]
    print(f"{len(files)} files in sources, {len(new)} not indexed yet")
    for i, (src, p) in enumerate(new, 1):
        cid = fingerprint(p)
        if cid in d["clips"]:
            c = d["clips"][cid]
            # keep the camera original as the main path, copies as duplicates
            if p.name.startswith("DJI_") and not Path(c["path"]).name.startswith("DJI_"):
                c.setdefault("duplicates", []).append(c["path"]); c["path"] = str(p)
            else:
                c.setdefault("duplicates", []).append(str(p))
            print(f"[{i}/{len(new)}] duplicate of {cid}: {p.name}")
            save(d); continue
        rel = p.relative_to(src)
        trip = rel.parts[0] if len(rel.parts) > 1 else src.name
        info = probe(p)
        c = {"id": cid, "path": str(p), "file": p.name, "trip": trip, **info}
        c["audio"] = loudness(p) if info["has_audio"] else {}
        c["frames"] = frames(p, cid, info["duration"])
        if info["has_audio"] and not a.no_speech:
            try:
                c["speech"] = transcribe(p)
            except Exception as e:  # keep going; one bad clip shouldn't stop the batch
                c["speech"] = {"error": str(e)[:200]}
        c.update({"described": False, "used_in": [], "indexed_at": dt.datetime.now().isoformat(timespec="seconds")})
        d["clips"][cid] = c
        save(d)
        sp = c.get("speech", {})
        print(f"[{i}/{len(new)}] {trip}/{p.name} {info['duration']}s talk={sp.get('talking_sec', 0)}s "
              f"{(sp.get('text') or '')[:60]}")
    # forget clips whose files are gone
    gone = [cid for cid, c in d["clips"].items() if not Path(c["path"]).exists()]
    for cid in gone:
        c = d["clips"][cid]
        alive = [x for x in c.get("duplicates", []) if Path(x).exists()]
        if alive:
            c["path"] = alive[0]; c["duplicates"] = alive[1:]
        else:
            c["missing"] = True
    save(d)
    write_report(d)
    print("done:", len(d["clips"]), "unique clips;", sum(not c.get("described") for c in d["clips"].values()),
          "need a description (run sheets)")


def cmd_sheets(a):
    from PIL import Image, ImageDraw, ImageFont
    d = load()
    todo = [c for c in d["clips"].values() if (a.all or not c.get("described")) and not c.get("missing")
            and (not a.trip or c["trip"] == a.trip)]
    todo.sort(key=lambda c: (c["trip"], c.get("created", "")))
    SHEETS.mkdir(parents=True, exist_ok=True)
    for f in SHEETS.glob("*.jpg"):
        f.unlink()
    per, tw, th = a.per, 150, 266
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 18)
    except Exception:
        font = ImageFont.load_default()
    paths = []
    for k in range(0, len(todo), per):
        group = todo[k:k + per]
        sheet = Image.new("RGB", (tw * 4 + 10, (th + 30) * len(group)), (20, 20, 20))
        dr = ImageDraw.Draw(sheet)
        for r, c in enumerate(group):
            y = r * (th + 30)
            talk = c.get("speech", {}).get("talking_sec", 0)
            dr.text((6, y + 5), f"{c['id']}  {c['trip']}  {c['duration']:.0f}s  talk {talk:.0f}s",
                    fill=(255, 210, 60), font=font)
            for i, fr in enumerate(c.get("frames", [])[:4]):
                try:
                    im = Image.open(LIB / fr["file"]).convert("RGB")
                    im.thumbnail((tw, th))
                    sheet.paste(im, (i * tw + 5, y + 28))
                except Exception:
                    pass
        out = SHEETS / f"sheet_{k // per + 1:02d}.jpg"
        sheet.save(out, quality=82)
        paths.append(out)
    print(f"{len(todo)} clips on {len(paths)} sheets:")
    for p in paths:
        print(p)


def cmd_describe(a):
    d = load()
    c = d["clips"].get(a.id)
    if not c:
        sys.exit(f"no clip {a.id}")
    for k in ("summary", "shot", "location", "mood", "quality", "uses"):
        v = getattr(a, k)
        if v is not None:
            c[k] = v
    if a.tags is not None:
        c["tags"] = [t.strip().lower() for t in a.tags.split(",") if t.strip()]
    if a.best is not None:
        c["best_sec"] = a.best
    if a.rating is not None:
        c["rating"] = a.rating
    c["described"] = bool(c.get("summary"))
    save(d)
    if not a.quiet:
        write_report(d)
    print("saved", a.id)


def cmd_bulk(a):
    """Describe many clips from a JSON file: [{"id":..., "summary":..., "tags":[...], ...}]"""
    d = load()
    items = json.loads(Path(a.file).read_text())
    for it in items:
        c = d["clips"].get(it["id"])
        if not c:
            print("skip unknown", it["id"]); continue
        for k, v in it.items():
            if k == "id":
                continue
            c[k] = [t.lower() for t in v] if k == "tags" else v
        c["described"] = bool(c.get("summary"))
    save(d)
    write_report(d)
    print("saved", len(items))


def text_of(c):
    return " ".join(str(x) for x in [c.get("summary"), c.get("shot"), c.get("location"), c.get("mood"),
                                     c.get("uses"), " ".join(c.get("tags", [])), c["trip"],
                                     c.get("speech", {}).get("text", "")]).lower()


def cmd_search(a):
    d = load()
    words = a.query.lower().split()
    hits = []
    for c in d["clips"].values():
        if c.get("missing") or (a.trip and c["trip"] != a.trip):
            continue
        if a.talking and c.get("speech", {}).get("talking_sec", 0) < 2:
            continue
        t = text_of(c)
        score = sum(t.count(w) for w in words)
        if score:
            hits.append((score + c.get("rating", 0) * 0.5, c))
    hits.sort(key=lambda x: -x[0])
    for s, c in hits[: a.limit]:
        used = f" used:{len(c['used_in'])}" if c.get("used_in") else ""
        print(f"{c['id']} {c['trip']:<12} {c['duration']:>5.1f}s r{c.get('rating', '-')}{used}  "
              f"{(c.get('summary') or c.get('speech', {}).get('text', ''))[:110]}")
        print(f"   {c['path']}")


def cmd_show(a):
    c = load()["clips"].get(a.id)
    print(json.dumps(c, ensure_ascii=False, indent=1) if c else f"no clip {a.id}")


def cmd_used(a):
    d = load()
    c = d["clips"][a.id]
    if a.where not in c["used_in"]:
        c["used_in"].append(a.where)
    save(d); write_report(d); print("ok")


def cmd_report(a):
    write_report(load())


def write_report(d):
    trips = {}
    for c in d["clips"].values():
        if not c.get("missing"):
            trips.setdefault(c["trip"], []).append(c)
    (LIB / "trips").mkdir(parents=True, exist_ok=True)
    lines = ["# Footage library", "",
             "Generated by `footage.py report`. Details per trip are in `trips/`. Data: `footage.json`.", "",
             "| Trip | Clips | Minutes | With talking | Described | Used |", "|---|---|---|---|---|---|"]
    for t, cs in sorted(trips.items()):
        talk = sum(1 for c in cs if c.get("speech", {}).get("talking_sec", 0) >= 2)
        lines.append(f"| [{t}](trips/{t}.md) | {len(cs)} | {sum(c['duration'] for c in cs) / 60:.1f} | {talk} | "
                     f"{sum(1 for c in cs if c.get('described'))} | {sum(1 for c in cs if c.get('used_in'))} |")
        tl = [f"# {t}", "", f"{len(cs)} clips, {sum(c['duration'] for c in cs) / 60:.1f} min. "
              "Sorted by time shot.", ""]
        for c in sorted(cs, key=lambda c: c.get("created", "")):
            sp = c.get("speech", {})
            tl.append(f"## `{c['id']}` · {c.get('created', '')[:16].replace('T', ' ')} · {c['duration']:.1f}s"
                      f"{' · ⭐' * 0}{' · rating ' + str(c['rating']) if c.get('rating') else ''}")
            tl.append(f"- **File:** `{c['path']}`")
            tl.append(f"- **Tech:** {c['width']}x{c['height']} {c['aspect']} {c['fps']}fps {c['codec']} "
                      f"{c['camera']}{' LOG' if c.get('log') else ''}; audio mean {c.get('audio', {}).get('mean_db')} dB")
            if c.get("summary"):
                tl.append(f"- **What:** {c['summary']}")
            for k, label in (("shot", "Shot"), ("location", "Place"), ("mood", "Mood"), ("quality", "Quality"),
                             ("uses", "Good for")):
                if c.get(k):
                    tl.append(f"- **{label}:** {c[k]}")
            if c.get("best_sec") is not None:
                tl.append(f"- **Best moment:** {c['best_sec']}s")
            if c.get("tags"):
                tl.append(f"- **Tags:** {', '.join(c['tags'])}")
            if sp.get("text"):
                tl.append(f"- **Speech ({sp.get('talking_sec')}s, {sp.get('language')}):** {sp['text'][:600]}")
            if c.get("used_in"):
                tl.append(f"- **Used in:** {', '.join(c['used_in'])}")
            tl.append("")
        (LIB / "trips" / f"{t}.md").write_text("\n".join(tl))
    (LIB / "README.md").write_text("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan"); s.add_argument("--source", action="append"); s.add_argument("--no-speech", action="store_true")
    s.set_defaults(f=cmd_scan)
    s = sub.add_parser("sheets"); s.add_argument("--trip"); s.add_argument("--all", action="store_true")
    s.add_argument("--per", type=int, default=6); s.set_defaults(f=cmd_sheets)
    s = sub.add_parser("describe"); s.add_argument("id")
    for k in ("summary", "shot", "location", "mood", "quality", "uses", "tags"):
        s.add_argument(f"--{k}")
    s.add_argument("--best", type=float); s.add_argument("--rating", type=int, help="1-5 how strong for reels")
    s.add_argument("--quiet", action="store_true"); s.set_defaults(f=cmd_describe)
    s = sub.add_parser("bulk"); s.add_argument("file"); s.set_defaults(f=cmd_bulk)
    s = sub.add_parser("search"); s.add_argument("query"); s.add_argument("--trip"); s.add_argument("--talking", action="store_true")
    s.add_argument("--limit", type=int, default=15); s.set_defaults(f=cmd_search)
    s = sub.add_parser("show"); s.add_argument("id"); s.set_defaults(f=cmd_show)
    s = sub.add_parser("used"); s.add_argument("id"); s.add_argument("where"); s.set_defaults(f=cmd_used)
    s = sub.add_parser("report"); s.set_defaults(f=cmd_report)
    a = ap.parse_args(); a.f(a)


if __name__ == "__main__":
    main()
