"""Image posts and carousels (1080x1350) from your own clips or photos. Text is drawn by Chrome, so Hindi is correct."""
import html, json, shutil, subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2, numpy as np
from common import *
CSS = '''*{margin:0;box-sizing:border-box}body{width:1080px;height:1350px;position:relative;overflow:hidden;background:#111;font-family:"Baloo 2","Kohinoor Devanagari",sans-serif;color:#fff}
.bg{position:absolute;inset:0;background-size:cover}.sh{position:absolute;left:0;right:0;bottom:0;height:46%;background:linear-gradient(transparent,rgba(0,0,0,.62) 62%,rgba(0,0,0,.72))}.st{position:absolute;left:0;right:0;top:0;height:13%;background:linear-gradient(rgba(0,0,0,.42),transparent)}
.br{position:absolute;top:44px;left:56px;font-weight:800;font-size:40px;text-shadow:0 2px 10px #000a}.n{position:absolute;top:44px;right:56px;font-size:32px;font-weight:700;background:#000a;padding:4px 24px;border-radius:40px}
.box{position:absolute;left:56px;right:56px;bottom:64px}.k{display:inline-block;background:#FFD21F;color:#1a1a1a;font-weight:800;font-size:40px;line-height:1.25;padding:8px 26px 4px;border-radius:14px;margin-bottom:18px}
h1{line-height:1.14;font-weight:800;text-shadow:0 4px 18px #000b}h1 i{font-style:normal;color:#FFD21F}p{font-size:43px;line-height:1.35;font-weight:600;margin-top:14px;text-shadow:0 2px 10px #000c}
.row{display:flex;gap:24px;align-items:center;font-size:48px;font-weight:700;margin-top:26px}.row span{background:#FFD21F;color:#1a1a1a;border-radius:14px;width:66px;height:66px;line-height:76px;text-align:center;flex:none}
.half{position:absolute;left:0;right:0;overflow:hidden}.opt{position:absolute;left:56px;display:flex;align-items:center;gap:26px;font-size:88px;font-weight:800;text-shadow:0 4px 18px #000c}.opt b{background:#FFD21F;color:#1a1a1a;width:112px;height:112px;border-radius:50%;text-align:center;line-height:126px;font-size:80px;text-shadow:none}
.mid{position:absolute;left:0;right:0;text-align:center;transform:translateY(-50%)}.mid span{display:inline-block;background:#1a1a1a;border:6px solid #FFD21F;border-radius:22px;font-size:60px;font-weight:800;padding:16px 42px 6px}'''
def text(t): return html.escape(t or '').replace('\n', '<br>').replace('[', '<i>').replace(']', '</i>')   # [words] are yellow
def photo(s, d, k):
    """One still from a clip ("clip" + "at") or a picture ("file"), with optional "blur" boxes [x, y, w, h] in 0 to 1."""
    out = d / f'{k}.jpg'
    if s.get('file'):
        f = Path(s['file']).expanduser(); m = cv2.imread(str(f if f.is_absolute() else ROOT / f))
    else:
        sh(['ffmpeg', '-y', '-v', 'error', '-ss', s.get('at', 1), '-i', clip(s['clip'])['path'], '-frames:v', '1', '-q:v', '2', out]); m = cv2.imread(str(out))
    if m is None: sys.exit(f'cannot read the picture for {s}')
    H, W = m.shape[:2]
    for x, y, w, h in s.get('blur', []):
        a = m[int(y * H):int((y + h) * H), int(x * W):int((x + w) * W)]
        if a.size: a[:] = cv2.GaussianBlur(cv2.resize(cv2.resize(a, (12, 5), interpolation=cv2.INTER_AREA), (a.shape[1], a.shape[0])), (0, 0), 9)
    g = cv2.cvtColor(m, cv2.COLOR_BGR2GRAY); light = s.get('light') or float(np.clip(1.25 - .45 * ((g > 235).mean() / .25), .85, 1.28))   # brighten, but not a white sky
    cv2.imwrite(str(out), m, [1, 93])
    return f'<div class=bg style="background-image:url({out.name});background-position:{s.get("x", .5) * 100:.0f}% {s.get("y", .5) * 100:.0f}%;filter:brightness({light:.2f}) saturate(1.28)"></div>'
def page(s, d, k, num=''):
    b = f'<div class=br>{html.escape(PROFILE["brand"])}</div>' + (f'<div class=n>{num}</div>' if num else ''); tag = f'<div class=k>{text(s["tag"])}</div>' if s.get('tag') else ''
    if s.get('options'):                              # 2 or 3 pictures to vote on
        n = len(s['options']); h = 1350 / n; o = ''
        for i, q in enumerate(s['options']): o += f'<div class=half style="top:{i * h:.0f}px;height:{h:.0f}px">{photo(q, d, f"{k}-{i}")}<div class=opt style="bottom:{70 if i < n - 1 else 50}px"><b>{i + 1}</b>{text(q["label"])}</div></div>'
        body = o + b + f'<div class=mid style="top:{h:.0f}px"><span>{text(s["title"])}</span></div>'
    elif s.get('list'):                               # a checklist people save
        rows = ''.join(f'<div class=row><span>✓</span>{text(x)}</div>' for x in s['list'])
        body = photo(s, d, k) + '<div style="position:absolute;inset:0;background:rgba(6,40,34,.55)"></div>' + b + f'<div style="position:absolute;left:56px;right:56px;top:128px"><h1 style="font-size:{s.get("size", 86)}px">{text(s["title"])}</h1>{rows}</div><div class=box style="bottom:44px">{tag}</div>'
    else: body = photo(s, d, k) + '<div class=sh></div><div class=st></div>' + b + f'<div class=box>{tag}<h1 style="font-size:{s.get("size", 92)}px">{text(s.get("title"))}</h1><p>{text(s.get("text"))}</p></div>'
    f = d / f'{k}.html'; f.write_text(f'<!doctype html><meta charset=utf8><style>{CSS}</style>{body}'); return f
def shoot(x):
    f, out, d = x; png = f.with_suffix('.png')
    subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--allow-file-access-from-files', f'--user-data-dir={d / ("chrome-" + f.stem)}', '--window-size=1080,1350', f'--screenshot={png}', f.resolve().as_uri()], capture_output=True, timeout=90)
    m = cv2.imread(str(png))
    if m is None: sys.exit(f'Chrome made no picture for {out.name}')
    cv2.imwrite(str(out), m, [1, 92]); return m
def main(spec):
    R = json.loads(spec.read_text()); to = OUT / 'Posts' / R['name']; to.mkdir(parents=True, exist_ok=True); caps = []; jobs = []; d = Path(tempfile.mkdtemp())
    try:
        for i, q in enumerate(R['posts'], 1):
            S = q.get('slides') or [q]
            if len(S) > 10: sys.exit(f"{q['name']}: at most 10 slides")
            for j, s in enumerate(S): jobs.append((page(s, d, f'{i}-{j}', f'{j}/{len(S) - 1}' if len(S) > 1 and j else ''), to / (f"{i} {q['name']}" + (f' {j + 1}' if len(S) > 1 else '') + '.jpg'), d))
            caps.append(f"{i} {q['name']}" + (f" | {q['when']}" if q.get('when') else '') + f"\n\n{q.get('caption', '')}")
            if not q.get('caption'): print(f"note: {q['name']} has no caption")
        with ThreadPoolExecutor(4) as e: M = list(e.map(shoot, jobs))
    finally: shutil.rmtree(d, ignore_errors=True)
    T = [cv2.resize(m, (324, 405)) for m in M]; T += [np.zeros((405, 324, 3), np.uint8)] * (-len(T) % min(6, max(len(T), 1))); w = min(6, len(M))
    cv2.imwrite(str(spec.parent / 'posts-check.jpg'), np.vstack([np.hstack(T[i:i + w]) for i in range(0, len(T), w)])); (to / 'captions.txt').write_text('\n\n----------\n\n'.join(caps))
    print(f'{len(M)} pictures in {os.path.relpath(to, ROOT)}; look at: {os.path.relpath(spec.parent / "posts-check.jpg", ROOT)}')
