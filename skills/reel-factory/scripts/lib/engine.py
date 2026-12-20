"""Build one reel from reel.json: voice, cuts, colour, graphics, music, export, checks."""
import concurrent.futures as cf, difflib, hashlib, json, os, re, shutil, subprocess, sys, time
from pathlib import Path
import cv2, numpy as np, soundfile as sf
sys.path.insert(0, str(Path(__file__).parent))
from common import *
import brain, record, sound, sprites, vfx
W, H, FPS = 1080, 1920, 30
T0 = time.time(); WARN = []
warn = lambda m: WARN.append(m)
key = lambda *a: hashlib.sha1(json.dumps(a, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()[:12]
eo = lambda x: 1 - (1 - min(max(x, 0), 1)) ** 3
def back(x): x = min(max(x, 0), 1); return 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2
letters = lambda w: re.sub(r'[^\wऀ-ॿ]', '', w).replace('़', '').lower()

# ---------- 1. read and check the plan ----------
SPEC = Path(sys.argv[1]); SHEET = '--sheet' in sys.argv; R = json.loads(SPEC.read_text()); WORK = SPEC.parent / 'work'; WORK.mkdir(exist_ok=True)
VOICE = sys.argv[sys.argv.index('--voice') + 1] if '--voice' in sys.argv else R.get('voice') or PROFILE['voice']; OWN = VOICE == 'own'; REC = VOICE == 'record'; GUIDE = REC and not record.files(R)   # GUIDE: no recording yet
if VOICE not in ('kokoro', 'own', 'record'): sys.exit(f'unknown voice {VOICE}: use record, own or kokoro')
SEC = [dict(R['hook'], kind='hook')] + [dict(s, kind='scene') for s in R['scenes']] + ([dict(R['end'], kind='end')] if R.get('end') else [])
FT = footage()
def validate():
    bad = []
    for i, s in enumerate(SEC):
        n = f"{s['kind']} {i}"
        if not s.get('clips') and not s.get('talk'): bad.append(f'{n}: no clips')
        if not s.get('say') and not s.get('dur') and not s.get('talk'): bad.append(f'{n}: needs "say" or "dur"')
        if s.get('icon') and s['icon'] not in sprites.I: bad.append(f"{n}: unknown icon {s['icon']}")
        if s.get('weather') not in (None, 'fog', 'rain', 'sun'): bad.append(f"{n}: unknown weather {s['weather']}")
        if s.get('clock') and not re.fullmatch(r'([01]?\d|2[0-3]):[0-5]\d', s['clock']): bad.append(f"{n}: clock must be 24 h H:MM")
        for v in s.get('vfx') or []:
            if v.get('type') not in vfx.KINDS: bad.append(f"{n}: unknown vfx {v.get('type')}; use {', '.join(vfx.KINDS)}")
            if v.get('type') == 'map' and not (v.get('a') and v.get('b')): bad.append(f'{n}: map needs a and b as [longitude, latitude]')
            if v.get('type') == 'count' and 'to' not in v: bad.append(f'{n}: count needs "to"')
        for l in s.get('lines') or []:
            if len(l) > 16: warn(f'hook line long, will be shrunk: {l}')
        for c in (s.get('clips') or []) + ([s['talk']] if s.get('talk') else []):
            m = [k for k in FT if k.startswith(c['id'])]
            if len(m) != 1: bad.append(f"{n}: clip {c['id']} has {len(m)} matches"); continue
            c['id'] = m[0]; f = FT[m[0]]
            if not Path(f['path']).exists(): bad.append(f"{n}: source file missing {f['path']}")
            if c.get('at', 0) >= f['duration'] - .3: bad.append(f"{n}: clip {m[0]} is only {f['duration']} s, at={c['at']}")
            if re.search(r'child|ask before|private', str(f.get('quality', '')), re.I): warn(f"{m[0]} note: {f['quality']}")
        if s['kind'] == 'hook' and s.get('style', 'split') == 'split' and not 2 <= len(s['clips']) <= 4: bad.append(f'{n}: split needs 2 to 4 clips')
        if s['kind'] == 'end' and s.get('style') == 'vote' and len(s.get('labels') or []) != len(s['clips']): bad.append(f'{n}: vote needs one label per clip')
    if len(R.get('route') or []) == 1 or len(R.get('route') or []) > 4: bad.append('route needs 2 to 4 stops')
    st = [(s['stop'], FT[s['clips'][0]['id']].get('created', '')) for s in SEC if s.get('stop') is not None and s.get('clips') and s['clips'][0]['id'] in FT]
    if R.get('route') and [x[1] for x in st] != sorted(x[1] for x in st): warn('route order is not the order the clips were shot in: remove "route" unless it is the real way')
    for s in SEC:                                      # the clock must be the time the shown clip was filmed
        c = (s.get('clips') or [s.get('talk') or {}])[0]; m = re.search(r'T(\d\d):(\d\d)', FT.get(c.get('id'), {}).get('created', ''))
        if s.get('clock') and m:
            h, q = s['clock'].split(':'); real = int(m[1]) * 60 + int(m[2]) + c.get('at', 0) / 60
            if abs(int(h) * 60 + int(q) - real) > 3: warn(f"clock {s['clock']} but {c['id']} was filmed at {int(real) // 60}:{int(real) % 60:02d}")
    seen = {}
    for s in SEC[:-1]:
        for c in s.get('clips') or []: seen.setdefault(c['id'], []).append(s['kind'])
    for k, v in seen.items():
        if v.count('scene') > 1: warn(f'{k} is used {v.count("scene")} times in the scenes')
    if (R.get('music') or {}).get('mood', 'pahadi') not in (*sound.MOODS, 'none'): bad.append('unknown music mood')
    if bad: sys.exit('reel.json problems:\n- ' + '\n- '.join(bad))

# ---------- 2. voice and word timings (cached) ----------
def voices():
    tts = {'voice': 'hm_psi', 'speed': 1.08, **R.get('tts', {})}; need = []; w = []
    def model():
        if not w: import whisper; w.append(whisper.load_model(WHISPER))
        return w[0]
    for s in SEC:
        s['wav'] = None
        if s.get('talk'):
            t = s['talk']; s['wav'] = WORK / f"v_{key(t['id'], t['ranges'], 2)}.wav"
            if not s['wav'].exists():
                src = FT[t['id']]['path']; inc = [x for a, b in t['ranges'] for x in ('-ss', a, '-to', b, '-i', src)]
                g = ''.join(f"[{i}:a]afade=d=0.02,areverse,afade=d=0.02,areverse[a{i}];" for i in range(len(t['ranges']))) + ''.join(f'[a{i}]' for i in range(len(t['ranges'])))
                sh(['ffmpeg', '-v', 'error', '-y', *inc, '-filter_complex', g + f"concat=n={len(t['ranges'])}:v=0:a=1,highpass=f=150,afftdn=nr=14:nf=-38,equalizer=f=300:t=q:w=1:g=-2,equalizer=f=3200:t=q:w=1:g=3,aresample=48000", '-ac', 1, s['wav']])
        elif s.get('say') and OWN and s['kind'] != 'end': s['wav'] = None; warn(f"{s['kind']}: 'say' without 'talk' in an own-voice reel, shown as silent captions")
        elif s.get('say') and REC and not GUIDE: s['wav'] = WORK / f"v_{key(s['say'], [(f.name, f.stat().st_size, f.stat().st_mtime) for f in record.files(R)], 2)}.wav"
        elif s.get('say') and not OWN: s['wav'] = WORK / f"v_{key(s['say'], tts)}.wav"
        if s['wav'] and not (s['wav'].exists() and s['wav'].with_suffix('.json').exists()): need.append(s)
    if REC and not GUIDE and (todo := [s for s in need if not s['wav'].exists()]):
        if miss := record.lines(R, todo, WORK, model): sys.exit('not found in the recording, please record again:\n- ' + '\n- '.join(miss))
    if any(not s['wav'].exists() for s in need):
        from kokoro_onnx import Kokoro
        k = Kokoro(str(AI / 'kokoro_models/kokoro-v1.0.onnx'), str(AI / 'kokoro_models/voices-v1.0.bin'))
        for s in need:
            if not s['wav'].exists(): a, r = k.create(s['say'], voice=tts['voice'], speed=tts['speed'], lang='hi'); sf.write(str(s['wav']), a, r)
    if need:
        m = model()
        for s in need:
            r = m.transcribe(str(s['wav']), language='hi', word_timestamps=True, initial_prompt=s.get('say'), fp16=False)
            s['wav'].with_suffix('.json').write_text(json.dumps([[w['word'], float(w['start']), float(w['end'])] for g in r['segments'] for w in g['words']], ensure_ascii=False))
def word_times(s):
    """Start time of every script word, by matching its letters to what Whisper heard."""
    ws = s['say'].split(); D = s['len']
    if not s['wav']: return [.15 + (D - .5) * i / len(ws) for i in range(len(ws))]
    A = ''.join(map(letters, ws)); B = ''; bt = []
    for w, a, b in json.loads(s['wav'].with_suffix('.json').read_text()):
        c = letters(w); B += c; bt += [a + (b - a) * k / max(len(c), 1) for k in range(len(c))]
    m = {a + k: bt[b + k] for a, b, n in difflib.SequenceMatcher(None, A, B, False).get_matching_blocks() for k in range(n)}
    s['match'] = len(m) / max(len(A), 1)
    if s['match'] < .6: warn(f"voice check: only {s['match']:.0%} of the words were recognised in: {s['say'][:40]}")
    ks = sorted(m); xs = [-1] + ks + [len(A)]; ys = [0] + [m[k] for k in ks] + [D]; p = 0; out = []
    for w in ws: out.append(float(np.interp(p, xs, ys))); p += len(letters(w))
    return list(np.maximum.accumulate(out))
def captions(s, i):
    ws, ts = s['say'].split(), word_times(s); W_, T_ = [], []; k = 0; B = PROFILE['spoken'].split() if PROFILE['brand'] else []
    while k < len(ws):
        if B and len(ws) >= k + len(B) and all(letters(ws[k + j]) == letters(b) for j, b in enumerate(B[:-1])) and letters(ws[k + len(B) - 1]).startswith(letters(B[-1])):   # show the brand as it is written
            W_.append(PROFILE['brand'] + re.sub(r'[^,.!?।]', '', ws[k + len(B) - 1])); T_.append(ts[k]); k += len(B); continue
        W_.append(ws[k]); T_.append(ts[k]); k += 1
    s['words'] = list(zip(W_, T_)); phrases = [[]]
    for w, t in s['words']:
        phrases[-1].append((w, t))
        if re.search(r'[,.!?।…]$', w): phrases.append([])
    out = []
    for p in filter(None, phrases):
        n = max(int(np.ceil(len(p) / 3)), int(np.ceil(sum(len(w) + 1 for w, _ in p) / 18))); n = min(n, len(p)); L = [len(w) + 1 for w, _ in p]; c = np.cumsum(L); cut = [0]
        for q in range(1, n): cut.append(max(cut[-1] + 1, min(int(np.argmin(np.abs(c - c[-1] * q / n))) + 1, len(p) - (n - q))))
        cut.append(len(p)); out += [p[a:b] for a, b in zip(cut, cut[1:])]
    caps = [dict(sec=i, words=[re.sub(r'[,.।…]+$', '', w) for w, _ in c], t=[s['start'] + t for _, t in c]) for c in out]
    for a, b in zip(caps, caps[1:]): a['end'] = b['t'][0]
    caps[-1]['end'] = s['start'] + s['len'] + .12; return caps

# ---------- 3. timeline ----------
def timeline():
    t = .25; caps = []; cuts = []
    for s in SEC:
        s['len'] = sf.info(str(s['wav'])).duration if s['wav'] else float(s.get('dur') or max(1.6, .34 * len(s['say'].split()) + .5)); s['start'] = t; t += s['len'] + (.15 if OWN else .3)
    g = WORK / 'guide.json'                          # effects were timed on the guide voice: move them with yours
    if REC and not GUIDE and g.exists():
        G = json.loads(g.read_text())
        for s in SEC:
            if s.get('vfx') and G.get(s.get('say')): k = s['len'] / G[s['say']]; s['vfx'] = [dict(v, at=round(v.get('at', 0) * k, 2)) for v in s['vfx']]
    elif not OWN: g.write_text(json.dumps({s['say']: s['len'] for s in SEC if s.get('say')}, ensure_ascii=False))
    end = round(SEC[-1]['start'] + SEC[-1]['len'] + .9, 2)
    for i, s in enumerate(SEC):
        s['a'] = 0 if i == 0 else s['start'] - .17; s['b'] = SEC[i + 1]['start'] - .17 if i + 1 < len(SEC) else end
        if s.get('say') and not (s['kind'] == 'hook' and s.get('lines') and s.get('style', 'split') == 'split'): caps += captions(s, i)
        elif s.get('say'): s['words'] = list(zip(s['say'].split(), word_times(s)))
        split = s['kind'] == 'hook' and s.get('style', 'split') == 'split' or s['kind'] == 'end' and s.get('style') == 'vote'; s['split'] = split
        if split:
            for c in s['clips']: cuts.append(dict(c, a=s['a'], b=s['b'], sec=i, split=True, rate=.8))
            continue
        L = []; a = s['a']
        if s.get('talk'):
            tk = s['talk']; x = s['start']
            for q, (u, v) in enumerate(tk['ranges']): e = s['b'] if q + 1 == len(tk['ranges']) else x + v - u; L.append(dict(tk, at=max(u - (x - a), 0), a=a, b=e, sec=i, talk=True)); a = e; x += v - u
            if s.get('clips'):
                show = s['a'] + float(tk.get('show', 1.5)); cuts += [dict(c, b=min(c['b'], show)) for c in L if c['a'] < show]; a = show; L = []
        if s.get('clips') and not L:
            tot = sum(c.get('w', 1) for c in s['clips'])
            for c in s['clips']: d = (s['b'] - a) * c.get('w', 1) / tot; L.append(dict(c, a=a, b=a + d, sec=i)); a += d if c is not s['clips'][-1] else 0
        cuts += L
    for c in cuts:
        f = FT[c['id']]; d = (c['b'] - c['a']) * c.get('rate', 1) + .1; c['d'] = d; at = float(c.get('at', 0))
        if at + d > f['duration']:
            c['at'] = max(0, f['duration'] - d - .05)
            if d > f['duration']: warn(f"{c['id']} is shorter ({f['duration']} s) than its slot ({d:.1f} s): last frame holds")
            elif at - c['at'] > .5: warn(f"{c['id']}: start moved from {at} to {c['at']:.1f} s so it fits")
        if c['b'] - c['a'] < .5 and not c.get('split'): warn(f"{c['id']}: shot is only {c['b'] - c['a']:.2f} s")
    return end, caps, cuts

# ---------- 4. cut and colour each shot (cached) ----------
crop_x = lambda s: min(max((s * 3.1605 - .5) / 2.1605, 0), 1)        # subject centre in a 16:9 frame -> crop position
def cut_shot(c):
    f = FT[c['id']]; src = f['path']; out = WORK / f"c_{key(c['id'], round(c['at'], 2), round(c['d'], 2), c.get('zoom'), c.get('x'), c.get('y') if not c.get('split') else 0, c.get('fx'), c.get('fit'), 5)}.mp4"; c['file'] = out
    if out.exists(): return
    wide = f.get('aspect') == '16:9'
    if wide and 'x' not in c:                       # crop a horizontal clip around its subject
        M = brain.visual()['clips'].get(c['id'], {}).get('moments') or []; c['x'] = crop_x(min(M, key=lambda m: abs(m['t'] - c['at'] - c['d'] / 2)).get('x', .5)) if M else .5
    z = max(1, float(c.get('zoom', 1.1 if 'x' in c and not wide else 1))); x = float(c.get('x', .5)); y = .5 if c.get('split') else float(c.get('y', .5))
    geo = f"fps={FPS},scale={round(W * z / 2) * 2}:{round(H * z / 2) * 2}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H}:(iw-ow)*{x}:(ih-oh)*{y},setsar=1"
    if c.get('fit'): geo = f"fps={FPS},split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},gblur=sigma=40,eq=brightness=-0.08[bg];[b]scale={W}:-2:flags=lanczos[fg];[bg][fg]overlay=0:(H-h)/2,setsar=1"
    g = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(c['at'] + c['d'] / 2), '-i', src, '-frames:v', '1', '-vf', 'scale=54:96,format=gray', '-f', 'rawvideo', '-'], capture_output=True).stdout
    m = np.frombuffer(g, np.uint8).mean() / 255 if g else .45
    gam = float(np.clip(np.log(max(m, .05)) / np.log(.5), 1, 1.45))          # lift dark shots towards mid grey, never darken
    col = f"eq=gamma={gam:.2f}:saturation=1.24,curves=all='0/0 0.25/0.27 0.5/0.545 0.75/0.80 1/1',vibrance=intensity=0.18"   # bright and vivid, no warm cast
    fx = c.get('fx'); dst = out.with_name('raw_' + out.name) if fx else out.with_name('tmp_' + out.name)
    sh(['ffmpeg', '-v', 'error', '-y', '-ss', c['at'], '-t', c['d'], '-i', src, '-an', '-vf', geo + ',' + col + ',format=yuv420p', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', 14, dst])
    if fx:
        py = FX / '.venv/bin/python'; e = {'start': 0, 'end': round(c['d'] - .1, 2), **fx}; p = out.with_suffix('.json'); p.write_text(json.dumps({'effects': [e]}, ensure_ascii=False)); t = out.with_name('tmp_' + out.name)
        r = subprocess.run([str(py), str(FX / 'scripts/fx.py'), '--plan', str(p), str(dst), str(t)], capture_output=True, text=True)
        if r.returncode or not t.exists(): warn(f"effect {fx.get('fx')} failed, shot used without it: {(r.stderr or r.stdout).strip()[-160:]}"); shutil.copy(dst, t)
        dst.unlink(); dst = t
    dst.rename(out)
def hf_block(s):
    """Render a HyperFrames block once to transparent frames."""
    h = s['hf']; d = WORK / f"hf_{key(h['block'], h.get('text'), h.get('avatar'), 2)}"; s['hfdir'] = d / 'out'
    if any(s['hfdir'].glob('*.png')) if s['hfdir'].exists() else False: return
    shutil.rmtree(d, ignore_errors=True); env = {**os.environ, 'HYPERFRAMES_TELEMETRY': '0', 'HYPERFRAMES_SKIP_SKILLS': '1'}
    run = lambda a, cwd: subprocess.run(['hyperframes', *a], cwd=cwd, env=env, capture_output=True, text=True, timeout=180, stdin=subprocess.DEVNULL)
    try:
        run(['init', d.name, '--non-interactive', '--skip-skills', '--resolution', 'portrait'], WORK); r = run(['add', h['block']], d); p = d / 'compositions' / f"{h['block']}.html"; t = p.read_text()
        for a, b in (h.get('text') or {}).items():
            if a not in t: warn(f"HyperFrames {h['block']}: text not found: {a}")
            t = t.replace(a, b)
        t = t.replace('</style>', '.verified-badge{display:none!important}</style>', 1)          # never claim a verified tick
        av = d / 'assets/avatar.jpg'
        if av.exists() and h.get('avatar'): a = cv2.imread(str(ROOT / h['avatar'])); cv2.imwrite(str(av), a) if a is not None else warn(f"avatar not readable: {h['avatar']}")
        elif av.exists(): t = t.replace('</style>', '.avatar{visibility:hidden!important}</style>', 1); warn(f"HyperFrames {h['block']}: no avatar given, sample logo hidden")
        p.write_text(t); r = run(['render', '-c', f"compositions/{h['block']}.html", '--format', 'png-sequence', '-o', 'out', '--fps', str(FPS)], d)
        if not any(s['hfdir'].glob('*.png')): raise RuntimeError((r.stderr or r.stdout)[-200:])
    except Exception as e: warn(f"HyperFrames block {h['block']} skipped: {str(e)[-200:]}"); s['hfdir'] = None

# ---------- 5. draw ----------
def blit(f, s, cx, cy, sc=1, al=1):
    if al <= 0 or sc <= .02: return
    if abs(sc - 1) > .004: s = cv2.resize(s, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA if sc < 1 else cv2.INTER_LINEAR)
    h, w = s.shape[:2]; x, y = int(round(cx - w / 2)), int(round(cy - h / 2)); x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, f.shape[0])
    if x1 <= x0 or y1 <= y0: return
    q = s[y0 - y:y1 - y, x0 - x:x1 - x]; a = q[..., 3:] / 255 * al; r = f[y0:y1, x0:x1]; r[:] = r * (1 - a) + q[..., :3] * a
def rrect(w, h, r, col, al):
    m = np.zeros((h * 2, w * 2), np.uint8); q = r * 2; cv2.rectangle(m, (q, 0), (w * 2 - q, h * 2), 255, -1); cv2.rectangle(m, (0, q), (w * 2, h * 2 - q), 255, -1)
    for c in ((q, q), (w * 2 - q, q), (q, h * 2 - q), (w * 2 - q, h * 2 - q)): cv2.circle(m, c, q, 255, -1)
    s = np.zeros((h, w, 4), np.float32); s[..., :3] = col; s[..., 3] = cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA) * al; return s
class Film:
    def __init__(F, end, caps, cuts, sp):
        F.end, F.caps, F.cuts, F.sp, F.cache = end, caps, cuts, sp, {}; F.main = [c for c in cuts if not c.get('split')]; F.maxcap = 0
        F.clock = [(i, s) for i, s in enumerate(SEC) if s['kind'] == 'scene' and s.get('clock')]; F.route = R.get('route') or []; F.stops = [(s['a'], float(s['stop'])) for s in SEC if s.get('stop') is not None]
        r = np.random.default_rng(3); o = np.zeros((H, W * 2), np.float32)
        for s, g in ((4, 1), (8, .5), (16, .25)): q = r.random((s * 2, s)).astype(np.float32); o += cv2.resize(np.concatenate([q, q], 1), (W * 2, H), interpolation=cv2.INTER_CUBIC) * g
        F.mist = (o - o.min()) / (o.max() - o.min()); F.r1, F.r2 = F.rain(95, 110, 1), F.rain(190, 55, 2); yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); F.yy = yy / H
        F.sun = np.clip(1 - np.hypot(xx - W * .92, yy - H * .02) / 1250, 0, 1) ** 2.2; g = np.clip((np.abs(np.linspace(0, 1, H) - .5) - .22) / .28, 0, 1) ** 1.4; F.shade = (1 - .15 * g)[:, None, None].astype(np.float32); F.card = rrect(560, 150, 44, (22, 18, 16), .72)
    @staticmethod
    def rain(n, ln, seed):
        r = np.random.default_rng(seed); m = np.zeros((H * 2, W), np.float32)
        for _ in range(n):
            x, y = r.integers(0, W), r.integers(0, H)
            for o in (0, H): cv2.line(m, (int(x), int(y + o)), (int(x - ln * .12), int(y + o + ln)), float(r.uniform(.25, .8)), 2 if ln > 60 else 1, cv2.LINE_AA)
        m[:ln] = np.maximum(m[:ln], m[H:H + ln]); return cv2.GaussianBlur(m, (3, 3), 0)
    def shot(F, c, t, z=1.0):
        p = str(c['file'])
        if p not in F.cache:
            L = []; v = cv2.VideoCapture(p)
            while True:
                ok, f = v.read()
                if not ok: break
                L.append(cv2.imencode('.jpg', f, [1, 95])[1])
            if not L: sys.exit(f'empty shot {p}')
            F.cache[p] = L
        L = F.cache[p]; f = cv2.imdecode(L[min(max(int(t * FPS + 1e-6), 0), len(L) - 1)], 1)
        if z <= 1.002: return f
        cw, ch = W / z, H / z; return cv2.warpAffine(f, np.float32([[1 / z, 0, (W - cw) / 2], [0, 1 / z, (H - ch) / 2]]), (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
    def bands(F, i, t, t0, dt):
        cs = [c for c in F.cuts if c.get('split') and c['sec'] == i]; n = len(cs); f = np.full((H, W, 3), 18, np.float32)
        for k, c in enumerate(cs):
            p = eo((t - t0 - k * dt) / .28); y, y1 = H * k // n, H * (k + 1) // n; bh = y1 - y
            if p <= 0: continue
            g = F.shot(c, (t - c['a']) * .8, 1 + .05 * min((t - c['a']) / 3, 1)); cy = int(np.clip(H * float(c.get('y', .5)), bh / 2, H - bh / 2)); b = g[cy - bh // 2:cy - bh // 2 + bh].astype(np.float32)
            x = int((1 - p) * W) * (1 if k % 2 else -1); M = np.float32([[1, 0, x], [0, 1, 0]]); v = cv2.warpAffine(b, M, (W, bh)); m = cv2.warpAffine(np.ones((bh, W), np.float32), M, (W, bh))[..., None]
            f[y:y1] = f[y:y1] * (1 - m) + v * m
            if k: f[y - 4:y + 4] = f[y - 4:y + 4] * (1 - p) + 255 * p
        return f
    def top(F, f, t, i, s):
        q = t - s['a']; sp = F.sp
        if any(v['type'] == 'map' and v.get('at', 0) <= q <= v.get('dur', 99) for v in s.get('vfx') or []): return      # the map has its own labels
        first = next(x['a'] for x in SEC if x['kind'] == 'scene')
        if s.get('clock'):
            mins = lambda x: int(x['clock'].split(':')[0]) * 60 + int(x['clock'].split(':')[1]); k = [a for a, _ in F.clock].index(i); to = mins(s); fr = mins(F.clock[k - 1][1]) if k else to - 12; v = int(round(fr + (to - fr) * eo(q / .75))) % 1440
            cy = 205 - (1 - min(back((t - F.clock[0][1]['a']) / .4), 1)) * 260; h12 = v // 60 % 12 or 12; txt = f'{h12}:{v % 60:02d}'; w = sum(26 + 4 if c == ':' else 58 for c in txt); tot = 150 * bool(s.get('icon')) + w + 90; x = W / 2 - tot / 2; blit(f, F.card, W / 2, cy)
            if s.get('icon'): blit(f, sp['i:' + s['icon']], x + 62, cy, max(back(q / .4), .03) * .82); x += 150
            for c in txt: cw = 26 if c == ':' else 54; blit(f, sp['d:' + c], x + cw / 2, cy + 2, 1.05); x += cw + 4
            blit(f, sp['AM' if v < 720 else 'PM'], x + 46, cy + 12)
        elif s.get('place'):
            g = sp['pc:' + s['place']]; ic = 'i:' + s.get('icon', ''); z = min(1, 640 / g.shape[1]); tot = g.shape[1] * z + (130 if ic in sp else 0); e = eo(q / .35); cy = 205 - (1 - e) * 200; blit(f, rrect(int(tot + 90), 130, 44, (22, 18, 16), .72), W / 2, cy); x = W / 2 - tot / 2
            if ic in sp: blit(f, sp[ic], x + 50, cy, .7); x += 130
            blit(f, g, x + g.shape[1] * z / 2, cy, z)
        if len(F.route) > 1 and F.stops:
            y = 325; X = np.linspace(190, 890, len(F.route)); ap = min(max((t - first) / .4, 0), 1); kt, kv = [], []
            for k, (a, v) in enumerate(F.stops): kt += [a, a + 1.0]; kv += [F.stops[k - 1][1] if k else v, v]
            pos = float(np.interp(np.interp(t, kt, kv), range(len(X)), X)); o = f[y - 30:y + 31].copy(); cv2.line(f, (int(X[0]), y), (int(X[-1]), y), (235, 235, 235), 8, cv2.LINE_AA); cv2.line(f, (int(X[0]), y), (int(pos), y), (31, 210, 255), 8, cv2.LINE_AA)
            for xp in X: cv2.circle(f, (int(xp), y), 15, (26, 26, 26), -1, cv2.LINE_AA); cv2.circle(f, (int(xp), y), 10, (31, 210, 255) if pos >= xp - 1 else (235, 235, 235), -1, cv2.LINE_AA)
            for r_, c in ((22, (26, 26, 26)), (16, (255, 255, 255)), (8, (31, 120, 255))): cv2.circle(f, (int(pos), y), r_, c, -1, cv2.LINE_AA)
            f[y - 30:y + 31] = o * (1 - ap) + f[y - 30:y + 31] * ap
            for k, xp in enumerate(X): g = sp[f'p{k}']; blit(f, g, np.clip(xp, g.shape[1] / 2 + 24, W - g.shape[1] / 2 - 24), y + 52, min(1, (700 / (len(X) - 1) - 16) / g.shape[1]), ap)
        if s.get('label') and q < 1.9: g = sp['ch:' + s['label']]; blit(f, g, W / 2, 500, max(back(q / .35), .03) * min(1.25, 940 / g.shape[1]), min(1, (1.9 - q) / .2))
    def cap(F, f, t, y=1345):
        on = [c for c in F.caps if c['t'][0] - .03 <= t < c['end'] - .03 - 1e-6]; F.maxcap = max(F.maxcap, len(on))
        for c in on[:1]:
            w = [F.sp['n:' + x].shape[1] for x in c['words']]; tot = sum(w) + 22 * (len(w) - 1); s = min(1.12, 960 / tot); pop = .86 + .14 * min(back((t - c['t'][0] + .03) / .16), 1.1); x = W / 2 - tot * s / 2
            for k, wd in enumerate(c['words']): o = c['t'][k] <= t < (c['t'][k + 1] if k + 1 < len(w) else 1e9); blit(f, F.sp[('y:' if o else 'n:') + wd], x + w[k] * s / 2, y, s * pop * (1.05 if o else 1)); x += (w[k] + 22) * s
    def shots(F, t):
        L = F.main; j = max([k for k in range(len(L)) if t >= L[k]['a'] - 1e-6] or [0]); c = L[j]; d, e = t - c['a'], c['b'] - t; u = d / max(c['b'] - c['a'], .01); starts = [s['a'] for s in SEC[1:]]; ch = any(abs(c['a'] - x) < .01 for x in starts); nx = any(abs(c['b'] - x) < .01 for x in starts)
        z = 1 + .07 * u if j % 2 == 0 else 1.07 - .07 * u; z *= 1 + (.30 if ch else .06 if c.get('talk') else .10) * (1 - eo(d / (.3 if ch else .2)))
        if nx and e < .13: z *= 1 + .25 * (1 - e / .13)
        g = F.shot(c, d, 1.0 if c.get('fx') and not ch else z); bl = max(0, 1 - d / .16) if ch else (max(0, 1 - e / .13) if nx else 0)
        if bl > .05:
            acc = g.astype(np.float32)
            for k in range(1, 6): acc += cv2.warpAffine(g, cv2.getRotationMatrix2D((W / 2, H / 2), 0, 1 + .035 * k * bl), (W, H))
            return acc / 6
        return g.astype(np.float32)
    def lines(F, f, t, s):
        L = s.get('lines') or []; full = not s['split']; off = max(s.get('line_t', [0])[-1] + 1.6, 2.4) if full and s.get('talk') else 1e9; mid = 330 if full else H / 2; al = min(1, (off - t) / .2)
        for k, l in enumerate(L):
            at = s['line_t'][k]; g = F.sp['h:' + l]; z = min(1.15 if k == 0 else 1.3, 1000 / g.shape[1])
            if full: z *= .78
            if t >= at or (k == 0): blit(f, g, W / 2, mid + (0 if len(L) == 1 else (-112 if k == 0 else 118) * (.8 if full else 1)), z * ((1 + .1 * max(0, 1 - t / .25)) if k == 0 else max(back((t - at) / .3), .02)), al)
    def frame(F, t):
        i = max(k for k, s in enumerate(SEC) if t >= s['a'] - 1e-6); s = SEC[i]
        if s['kind'] == 'hook':
            f = F.bands(i, t, -1.2, .2) if s['split'] else F.shots(t); f = vfx.picture(f, s.get('vfx') or [], t - s['a'], s['b'] - t); vfx.marks(f, s.get('vfx') or [], t - s['a'], F.sp, blit); F.lines(f, t, s)
            if not s['split'] or not s.get('lines'): F.cap(f, t)
            if s['split'] and t > s['b'] - .12: f = f + (255 - f) * ((t - s['b'] + .12) / .12) * .5
            return f
        if s['kind'] == 'end':
            if s['split']:
                n = len(s['clips']); f = F.bands(i, t, s['a'] - .2, .05)
                for k in range(n): g = F.sp[f'b:{k}']; z = max(back((t - s['a'] - .3 - k * .28) / .3), .02) * min(.92, 900 / g.shape[1]); z *= 1 + .05 * max(0, np.sin(t * 4 - k * .9)) * (t - s['a'] > 2.4); blit(f, g, 60 + g.shape[1] * z / 2, H * k // n + 118, z)
            else: f = vfx.picture(F.shots(t) * F.shade, s.get('vfx') or [], t - s['a'], s['b'] - t); vfx.marks(f, s.get('vfx') or [], t - s['a'], F.sp, blit)
            n = len(s['clips']) if s['split'] else 0; F.cap(f, t, H * (n - 1) // n - 80 if n > 2 else H - 590)     # between two labels, never on one
            if s.get('follow') and t > s['fol_t']: blit(f, F.sp['fol'], W / 2, (990 if n == 3 else H / 2 - 100) if s['split'] else 560, max(back((t - s['fol_t']) / .35), .02) * min(1.05, 960 / F.sp['fol'].shape[1]))
            if t - s['a'] < .12: f = f + (255 - f) * (1 - (t - s['a']) / .12) * .5
            return f
        f = F.shots(t); q = min((t - s['a']) / .5, 1, max((s['b'] - t) / .2, 0)); w = s.get('weather')
        if w == 'fog': o = int(t * 70) % W; m = (F.mist[:, o:o + W] ** 1.6 * .34 * q * (1 - .3 * F.yy))[..., None]; f = f * (1 - m) + 238 * m
        if w == 'rain': a, b = H - int(t * 2300) % H, H - int(t * 1500) % H; m = (F.r1[a:a + H] * .5 + F.r2[b:b + H] * .3)[..., None] * q; f = f + (245 - f) * np.clip(m, 0, .6)
        if w == 'sun': f = f + (np.array([215, 240, 255], np.float32) - f) * (F.sun * (.42 + .05 * np.sin(t * 2)))[..., None] * q
        f *= F.shade; f = vfx.picture(f, s.get('vfx') or [], t - s['a'], s['b'] - t); vfx.marks(f, s.get('vfx') or [], t - s['a'], F.sp, blit); F.top(f, t, i, s)
        if s.get('hfdir'):
            h = s['hf']; k = int((t - s['a'] - h.get('at', .4)) * FPS); L = s.setdefault('hfl', sorted(s['hfdir'].glob('*.png'))); dur = h.get('dur', len(L) / FPS)
            if 0 <= k < min(len(L), int(dur * FPS)):
                g = cv2.imread(str(L[k]), -1)
                if g is not None and g.ndim == 3 and g.shape[2] == 4: blit(f, g.astype(np.float32), W / 2, H * h.get('y', .5), W / g.shape[1])
        F.cap(f, t); return f
def picture(F, t): return np.clip(F.frame(t), 0, 255).astype(np.uint8)
def sheet(F, path):
    ts = [.12, .75 * SEC[0]['b']]
    for s in SEC[1:-1]: ts += [s['a'] + .7, s['a'] + .8 * (s['b'] - s['a'])]
    ts += [SEC[-1]['a'] + .45 * (F.end - SEC[-1]['a']), F.end - .5]
    n = len(ts); cols = min(n, 6 if n <= 12 else 8); S = np.zeros((((n - 1) // cols + 1) * 420, cols * 236, 3), np.uint8)
    for k, t in enumerate(ts): x = cv2.resize(picture(F, t), (236, 420), interpolation=cv2.INTER_AREA); cv2.putText(x, f'{t:.1f}s', (6, 414), 0, .5, (0, 0, 0), 3); cv2.putText(x, f'{t:.1f}s', (6, 414), 0, .5, (255, 255, 255), 1); S[k // cols * 420:k // cols * 420 + 420, k % cols * 236:k % cols * 236 + 236] = x
    cv2.imwrite(str(path), S, [1, 84])

# ---------- 6. sound ----------
def soundtrack(end):
    m = {'mood': 'pahadi', 'seed': 1, **(R.get('music') or {})}; first = SEC[1]['a']; big = SEC[len(SEC) // 2 + 1]['a']; bed = None
    if m.get('file'):
        a, sr = sf.read(str(Path(m['file']).expanduser()), always_2d=True); a = np.repeat(a, 2, 1)[:, :2]; bed = sound.resample_poly(a, sound.SR, sr, axis=0) if sr != sound.SR else a; warn('own music file: check you have the rights for every platform')
    elif m['mood'] != 'none': bed = sound.music(m['mood'], m['seed'], end, first, big)
    fx = [('whoosh_fast', .02, -14, 0)]; nat = []; rain = []
    for k, s in enumerate(SEC):
        if s['kind'] == 'hook': fx += [('slam_impact', t, -11, 0) for t in s.get('line_t', [])[1:]]
        else: fx.append(('whoosh_deep' if k % 2 else 'whoosh_fast', s['a'] - .16, -13, (-.3, .3)[k % 2]))
        if s.get('label') or s.get('place'): fx.append(('pop_bubble', s['a'] + .12, -13, 0))
        if s['kind'] == 'end' and s['split']: fx += [('pop_bubble', s['a'] + .34 + j * .28, -14, 0) for j in range(len(s['clips']))]
        if s.get('fol_t'): fx.append(('ding_chime', s['fol_t'], -15, 0))
        fx += [(vfx.SOUND[v['type']][0], s['a'] + v.get('at', 0), vfx.SOUND[v['type']][1], 0) for v in s.get('vfx') or []]
        if s.get('weather') == 'rain': rain.append((s['a'], s['b']))
        fx += [(x[0], s['a'] + x[1], x[2] if len(x) > 2 else -13, 0) for x in s.get('sfx', [])]
    for c in CUTS:
        if c.get('sound') is not None and FT[c['id']].get('has_audio', True):
            p = WORK / f"n_{key(c['id'], c['at'], c['b'] - c['a'])}.wav"; sh(['ffmpeg', '-v', 'error', '-y', '-ss', c['at'], '-t', c['b'] - c['a'], '-i', FT[c['id']]['path'], '-vn', '-ac', 1, '-ar', 48000, '-af', 'highpass=f=120', p]); nat.append((c['a'], sound.load(p), float(c['sound'])))
    sound.mix(end, [(s['start'], sound.load(s['wav'])) for s in SEC if s['wav'] and not GUIDE], bed, fx, nat, rain, WORK / 'raw.wav')
    pre = f'alimiter=limit=0.7:attack=3:release=60:level=false,loudnorm=I={-25 if GUIDE else -14.5}:TP={-9 if GUIDE else -1.5}:LRA=9'; o = sh(['ffmpeg', '-nostats', '-i', WORK / 'raw.wav', '-af', pre + ':print_format=json', '-f', 'null', '-']).stderr; j = json.loads(o[o.rindex('{'):o.rindex('}') + 1])
    sh(['ffmpeg', '-v', 'error', '-y', '-i', WORK / 'raw.wav', '-af', pre + f":measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true,aresample=192000,alimiter=limit=0.79:attack=2:release=50:level=false", '-ar', 48000, WORK / 'mix.wav'])

# ---------- 7. export and check ----------
def export(F):
    v = WORK / 'video.mp4'; n = int(F.end * FPS)
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', str(v)], stdin=subprocess.PIPE)
    with cf.ThreadPoolExecutor(4) as ex:
        for a in range(0, n, 32):
            for x in ex.map(lambda k: picture(F, k / FPS), range(a, min(a + 32, n))): p.stdin.write(x.tobytes())
    p.stdin.close()
    if p.wait(): sys.exit('video encode failed')
    o = OUT / 'Drafts' / (R['name'] + ' - no voice.mp4') if GUIDE else OUT / (R['name'] + (' - own voice' if REC else '') + '.mp4'); o.parent.mkdir(parents=True, exist_ok=True); tmp = WORK / 'final.mp4'
    sh(['ffmpeg', '-v', 'error', '-y', '-i', v, '-i', WORK / 'mix.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-shortest', '-movflags', '+faststart', tmp])
    if GUIDE: shutil.move(tmp, o); return o
    mark = SPEC.parent / '.built'
    if o.exists() and not (mark.exists() and o.name in mark.read_text().splitlines()): sys.exit(f'{o.name} already exists in Outputs and was not made by this reel.json. Change "name".')
    shutil.move(tmp, o); mark.write_text('\n'.join(sorted({o.name, *(mark.read_text().splitlines() if mark.exists() else [])}))); return o
def check(o, end):
    e = sh(['ffmpeg', '-nostats', '-i', o, '-vf', 'blackdetect=d=0.03:pic_th=0.6:pix_th=0.03,freezedetect=n=0.0003:d=1', '-af', 'ebur128=peak=true,silencedetect=n=-45dB:d=0.7', '-f', 'null', '-']).stderr
    S = e[e.rindex('Summary:'):]; lu = float(re.search(r'I:\s+(-?[\d.]+)', S)[1]); pk = float(re.search(r'Peak:\s+(-?[\d.]+)', S)[1]); bad = []
    d = float(sh(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', o]).stdout)
    if not GUIDE and not -16.5 <= lu <= -13: bad.append(f'loudness {lu}')
    if pk > -.9: bad.append(f'peak {pk} dB')
    for n in ('black_start', 'freeze_start', 'silence_start'):
        h = [float(x) for x in re.findall(n + r'[:=]\s*(-?[\d.]+)', e) if float(x) < end - 1]
        if h: bad.append(f"{n.split('_')[0]} at {h[:4]} s")
    if abs(d - end) > .2: bad.append(f'length {d} instead of {end}')
    if not 12 <= d <= 60: bad.append(f'length {d:.0f} s is unusual for a reel')
    return d, lu, pk, bad

validate(); voices(); END, CAPS, CUTS = timeline()
for s in SEC:
    if s.get('lines'):
        q = [t for w, t in s.get('words', [])]; n = len(s['lines']); L = [s['a']]
        for k in range(1, n):
            f = letters(s['lines'][k].split()[0]); m = [t for w, t in s.get('words', []) if letters(w) == f]; L.append(s['start'] + (m[-1] if m else s['len'] * k / n) - .05)
        s['line_t'] = [0] + [min(x, .3 * k) for k, x in enumerate(L[1:], 1)] if s.get('style') == 'full' and not s.get('talk') else L   # whole title readable at once
    if s.get('follow'): m = [t for w, t in s.get('words', []) if PROFILE['brand'] and PROFILE['brand'].lower() in w.lower()]; s['fol_t'] = s['start'] + (m[0] if m else s['len'] * .6)
with cf.ThreadPoolExecutor(3) as ex: list(ex.map(cut_shot, {(c['id'], c['at'], c['d'], c.get('zoom'), c.get('x'), str(c.get('fx'))): c for c in CUTS}.values()))
for c in CUTS:
    if 'file' not in c: cut_shot(c)
for s in SEC:
    if s.get('hf'): hf_block(s)
SP = sprites.make(dict(caps=CAPS, sections=SEC, route=R.get('route')), WORK); F = Film(END, CAPS, CUTS, SP)
for c in CUTS: F.shot(c, 0)
SEEN = brain.visual()['clips']
for c in CUTS:
    for m in SEEN.get(c['id'], {}).get('moments', []):
        if c['at'] - .6 <= m['t'] <= c['at'] + c['d'] + .6:
            if m['people'] == 'child': warn(f"{c['id']} at {m['t']} s: a child is visible, ask {PROFILE['user']}")
            if m['score'] <= 1: warn(f"{c['id']} at {m['t']} s is a weak shot: {m['see']}")
sheet(F, SPEC.parent / 'check.jpg')
print(f"{R['name']}: {END:.1f} s, {len(SEC)} parts, {len(CUTS)} shots, {len(CAPS)} captions")
print('parts: ' + ', '.join(f"{s['a']:.1f}-{s['b']:.1f}" for s in SEC)); print('look at:', os.path.relpath(SPEC.parent / 'check.jpg', ROOT))
if not SHEET:
    soundtrack(END); o = export(F); d, lu, pk, bad = check(o, END)
    if F.maxcap > 1: bad.append('two captions at the same time')
    if not GUIDE: (OUT / 'covers').mkdir(exist_ok=True); cv2.imwrite(str(OUT / 'covers' / f"{R['name']} - cover.jpg"), picture(F, SEC[0]['b'] - .3), [1, 93])
    if not GUIDE: brain.reel_done(R, CUTS, d, lu, pk, bad, WARN)
    for cid in [] if GUIDE else sorted({c['id'] for c in CUTS}): sh([sys.executable, SKILL / 'bundled/footage-library/scripts/footage.py', 'used', cid, R['name']])
    print(f"exported: {o.relative_to(ROOT)} ({d:.1f} s, {lu} LUFS, peak {pk} dB)"); print('CHECKS: ' + ('all passed' if not bad else 'PROBLEMS: ' + '; '.join(bad)))
if GUIDE: warn(f"no recording in Voice/{R['name']}/ yet: timed on a guide voice, and an export is the voice-free cut to record over")
for w in dict.fromkeys(WARN): print('note:', w)
print(f'built in {time.time() - T0:.0f} s')
