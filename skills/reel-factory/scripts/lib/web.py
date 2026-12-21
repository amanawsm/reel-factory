"""Web pictures -> moving 9:16 clips the engine can cut like footage.

Folder layout (one per topic): Web/<Topic>/
    picture files (jpg, png, webp)  downloaded from free-licence libraries
    CREDITS.md                      one line per file: name, licence, author, page URL (required)
    moves.json                      optional: {"file.jpg": {"from": [x, y, h], "to": [x, y, h], "dur": 6}}
                                    x, y = centre of the 9:16 window (0..1 of the picture), h = window height
                                    as a share of the picture height (1 = full height). Default: slow push in.
    clips/<name>.mp4                written here, 1080x1920, 30 fps, then indexed with `scan --source Web`
"""
import json, subprocess, sys
from pathlib import Path
from PIL import Image

W, H, FPS = 1080, 1920, 30
EXT = {'.jpg', '.jpeg', '.png', '.webp'}

def ease(t): return t * t * (3 - 2 * t)

def window(img, x, y, h):
    iw, ih = img.size; wh = h * ih; ww = wh * W / H
    if ww > iw: ww = iw; wh = ww * H / W           # tall window wider than the picture: fit width
    cx = min(max(x * iw, ww / 2), iw - ww / 2); cy = min(max(y * ih, wh / 2), ih - wh / 2)
    return (cx - ww / 2, cy - wh / 2, cx + ww / 2, cy + wh / 2)

def render(src, out, a, b, dur):
    img = Image.open(src).convert('RGB'); n = int(dur * FPS)
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(out)], stdin=subprocess.PIPE)
    for i in range(n):
        t = ease(i / max(n - 1, 1)); x, y, h = (a[k] + (b[k] - a[k]) * t for k in range(3))
        box = window(img, x, y, h)                    # float box: sub-pixel smooth, no jitter
        ff.stdin.write(img.transform((W, H), Image.EXTENT, box, Image.BICUBIC).tobytes())
    ff.stdin.close(); ff.wait()
    if ff.returncode: sys.exit(f'ffmpeg failed on {src}')

def stills(folder):
    folder = Path(folder).expanduser().resolve(); credits = (folder / 'CREDITS.md').read_text() if (folder / 'CREDITS.md').exists() else ''
    moves = json.loads((folder / 'moves.json').read_text()) if (folder / 'moves.json').exists() else {}
    (folder / 'clips').mkdir(exist_ok=True); made, skipped = [], []
    for p in sorted(folder.iterdir()):
        if p.suffix.lower() not in EXT: continue
        if p.name not in credits: skipped.append(p.name); continue   # no licence line, no use
        m = moves.get(p.name, {}); out = folder / 'clips' / f'{p.stem}.mp4'
        a, b, dur = m.get('from', [.5, .5, 1]), m.get('to', [.5, .5, .82]), float(m.get('dur', 6))
        stamp = json.dumps([a, b, dur])
        if out.exists() and out.with_suffix('.move').exists() and out.with_suffix('.move').read_text() == stamp: continue
        render(p, out, a, b, dur); out.with_suffix('.move').write_text(stamp); made.append(out.name)
    for s in skipped: print(f'! {s}: not in CREDITS.md, so not used (add name, licence, author, page URL)')
    print(f'{len(made)} clips made in {folder / "clips"}' + (': ' + ', '.join(made) if made else ''))
    return folder
