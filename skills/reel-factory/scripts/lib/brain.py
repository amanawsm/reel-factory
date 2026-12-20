"""Memory: what every clip shows second by second, images, finished reels, and lessons.

Library/visual.json   moments per clip, images, notes made while looking
Library/reels.json    every reel made: clips, hook, script, checks, feedback
Library/lessons.json  rules learned (LESSONS.md beside it is the readable copy); starts from the skill's starter-lessons.json
"""
import concurrent.futures as cf, datetime as dt, difflib, fcntl, hashlib, json, math, os, re, subprocess, sys, tempfile
from contextlib import contextmanager
from pathlib import Path
from common import *
VIS, DONE, LES = LIB / 'visual.json', LIB / 'reels.json', LIB / 'lessons.json'
today = lambda: dt.date.today().isoformat()
STOP = set('the and with for from that this into over out our are was you your what when not but one two see shot clip video reel travel make new'.split())
def words(s): return {w[:-1] if len(w) > 4 and w.endswith('s') and not w.endswith('ss') else w for w in re.findall(r'[\wऀ-ॿ]+', str(s).lower()) if len(w) > 2 and w not in STOP}
def read(p, d):
    try: return json.loads(p.read_text())
    except FileNotFoundError: return d
def write(p, d):
    t = p.with_name(p.name + '.tmp'); t.write_text(json.dumps(d, ensure_ascii=False, indent=1)); os.replace(t, p)
@contextmanager
def edit(p, d):
    """Read, change, save, with a lock so two runs never overwrite each other."""
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p.with_name('.' + p.name + '.lock'), 'w') as l:
        fcntl.flock(l, fcntl.LOCK_EX); x = read(p, d); yield x; write(p, x)
visual = lambda: read(VIS, {'clips': {}, 'images': {}})

# ---------- looking at footage ----------
MOM = {'type': 'object', 'properties': {'clips': {'type': 'array', 'items': {'type': 'object', 'properties': {'id': {'type': 'string'}, 'moments': {'type': 'array', 'items': {'type': 'object', 'properties': {
    't': {'type': 'number'}, 'see': {'type': 'string'}, 'people': {'type': 'string', 'enum': ['none', 'adult', 'child', 'group', 'crowd']}, 'x': {'type': 'number'}, 'y': {'type': 'number'}, 'score': {'type': 'integer'}}, 'required': ['t', 'see', 'people', 'x', 'y', 'score']}},
    'summary': {'type': 'string'}, 'shot': {'type': 'string'}, 'quality': {'type': 'string'}, 'uses': {'type': 'string'}, 'tags': {'type': 'array', 'items': {'type': 'string'}}, 'rating': {'type': 'integer'}}, 'required': ['id', 'moments', 'summary', 'tags', 'rating']}}}, 'required': ['clips']}
def times(d): n = min(12, max(3, math.ceil(d / 2.5))); return [round(d * (i + .5) / n, 1) for i in range(n)]
def contact(c, out):
    import cv2, numpy as np
    W, H = (216, 384) if c.get('aspect') != '16:9' else (384, 216); T = []
    for t in times(c['duration']):
        r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(t), '-i', c['path'], '-frames:v', '1', '-vf', f'scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2', '-pix_fmt', 'bgr24', '-f', 'rawvideo', '-'], capture_output=True).stdout
        f = np.frombuffer(r, np.uint8).reshape(H, W, 3).copy() if len(r) == W * H * 3 else np.zeros((H, W, 3), np.uint8)
        cv2.rectangle(f, (0, 0), (84, 28), (0, 0, 0), -1); cv2.putText(f, f'{t}s', (5, 21), 0, .65, (0, 255, 255), 2); T.append(f)
    k = min(6, len(T)); T += [np.zeros_like(T[0])] * (-len(T) % k); cv2.imwrite(str(out), np.vstack([np.hstack(T[i:i + k]) for i in range(0, len(T), k)]), [1, 82])
def look(trip=None, limit=200, ids=None, jobs=3):
    v = visual()['clips']; todo = [c for c in footage().values() if not c.get('missing') and (c['id'] in ids if ids else not v.get(c['id'], {}).get('moments') and (not trip or c['trip'].lower() == trip.lower()))][:limit]
    if not todo: return print('every clip is already looked at')
    ok, bad = 0, []
    with tempfile.TemporaryDirectory(dir=LIB) as td:
        def run(g):
            for c in g: contact(c, Path(td) / f"{c['id']}.jpg")
            a = as_json(ask_ai(f"Each image is a contact sheet of one travel clip. The clip id is the file name. Every still has its second in the top left corner. Clip ids: {', '.join(c['id'] for c in g)}. "
                "For every still return one moment. t: that second. see: at most 14 English words on what fills the picture, most visible thing first, only what is really visible, no guessed place names and no guesses about who a person is; say so if it is mostly car interior, a hand, blurred, dark or blocked. "
                "people: who is clearly visible (child wins). x and y: centre of the main subject, or of the face; x 0 left to 1 right, y 0 top to 1 bottom. score: 1 to 5 as a reel shot. "
                "Per clip also: summary (one factual sentence), shot (wide, medium, close, selfie-talk, pov, pan, walking), quality (problems only, else empty), uses (hook, b-roll, talking point, transition, ending), tags (short lower-case words), rating (1 to 5, 5 is rare). "
                "Speech heard, may be wrong: " + '; '.join(f"{c['id']}: {(c.get('speech', {}).get('text') or 'none')[:200]}" for c in g), [Path(td) / f"{c['id']}.jpg" for c in g], MOM, 240))
            r = {x['id']: x.pop('moments') for x in a['clips']}; about = {x['id']: x for x in a['clips']}; out = {}
            for c in g:
                ts = times(c['duration']); M = [dict(m, t=min(ts, key=lambda q: abs(q - m['t'])), x=round(min(max(m['x'], 0), 1), 2), y=round(min(max(m['y'], 0), 1), 2)) for m in r.get(c['id'], [])]
                if len({m['t'] for m in M}) >= len(ts) * .7: out[c['id']] = {'moments': M, 'about': about[c['id']], 'seen': today()}
            return out
        G = [todo[i:i + 3] for i in range(0, len(todo), 3)]
        with cf.ThreadPoolExecutor(jobs) as ex:
            F = {ex.submit(run, g): g for g in G}
            for f in cf.as_completed(F):
                try: r = f.result()
                except (Exception, SystemExit) as e: r = {}; print('failed:', str(e)[-140:], flush=True)
                bad += [c['id'] for c in F[f] if c['id'] not in r]
                if r:
                    with edit(VIS, {'clips': {}, 'images': {}}) as d:
                        for k, m in r.items(): d['clips'].setdefault(k, {}).update(m)
                    ok += len(r); print(f'{ok}/{len(todo)}', flush=True)
    describe_new(); print(f'looked at {ok} clips' + (f"; run again for: {' '.join(bad)}" if bad else ''))
def describe_new():
    """Give clips without a description the one Gemini wrote while looking."""
    v = visual()['clips']; N = []
    for k, c in footage().items():
        a = v.get(k, {}).get('about')
        if a and not c.get('described'): N.append({**a, 'id': k, 'best_sec': max(v[k]['moments'], key=lambda m: m['score'])['t']})
    if N:
        f = LIB / '.describe_tmp.json'; f.write_text(json.dumps(N, ensure_ascii=False)); sh([sys.executable, ROOT / '.claude/skills/footage-library/scripts/footage.py', 'bulk', f]); f.unlink(); print(f'{len(N)} new clips described')
IMG = {'type': 'object', 'properties': {'summary': {'type': 'string'}, 'tags': {'type': 'array', 'items': {'type': 'string'}}, 'text': {'type': 'string'}, 'people': {'type': 'string'}, 'rating': {'type': 'integer'}}, 'required': ['summary', 'tags', 'rating']}
def images():
    """Index photos in Raw and finished covers and thumbnails in Outputs and Library/images."""
    F = [p for b in (ROOT / 'Raw', OUT, LIB / 'images') if b.exists() for p in b.rglob('*') if p.suffix.lower() in ('.jpg', '.jpeg', '.png', '.heic', '.webp') and not p.name.startswith('.')]
    old = visual()['images']; new = 0; live = set()
    for p in F:
        k = hashlib.sha1(p.read_bytes()).hexdigest()[:10]; live.add(k); q = str(p.relative_to(ROOT))
        if k in old and old[k]['path'] == q: continue
        if k in old: x = {**old[k], 'path': q}
        else:
            with tempfile.TemporaryDirectory(dir=LIB) as td:
                j = Path(td) / 'image.jpg'; sh(['sips', '-s', 'format', 'jpeg', '-Z', '1200', p, '--out', j])
                try: x = as_json(ask_ai('Describe this travel image for a search index. summary: one factual sentence, no guessed place names or identities. text: any text in the image. people: none, adult, child, group or crowd. rating 1-5 as a thumbnail.', [j], IMG))
                except (Exception, SystemExit) as e: print('failed', q, str(e)[-100:]); continue
            x.update(path=q, kind='cover' if 'cover' in q or 'thumb' in q.lower() else 'photo'); new += 1
        with edit(VIS, {'clips': {}, 'images': {}}) as d: d['images'][k] = x
    with edit(VIS, {'clips': {}, 'images': {}}) as d:
        for k in [k for k in d['images'] if k not in live]: del d['images'][k]
        n = len(d['images'])
    print(f'{n} images known, {new} new')
def note(cid, text, at=None):
    with edit(VIS, {'clips': {}, 'images': {}}) as d: d['clips'].setdefault(clip(cid)['id'], {}).setdefault('notes', []).append({'t': at, 'see': text, 'on': today()})
def best(v, w):
    """The moment of a clip that shows most of the words."""
    M = [(len(w & words(m['see'])), m['score'], m) for m in v.get('moments', [])]; return max(M, key=lambda x: x[:2]) if M else None

# ---------- finished reels ----------
def reel_done(R, cuts, length, lu, pk, problems, notes):
    with edit(DONE, {}) as d:
        o = d.get(R['name'], {}); d[R['name']] = {'on': today(), 'voice': R.get('voice') or PROFILE['voice'], 'hook': (R['hook'].get('lines') or [R['hook'].get('say')]), 'script': ' '.join(s.get('say', '') for s in [R['hook'], *R['scenes'], R.get('end') or {}]).strip(),
            'clips': list(dict.fromkeys(c['id'] for c in cuts)), 'music': R.get('music') or {}, 'length': round(length, 1), 'lufs': lu, 'peak': pk, 'builds': o.get('builds', 0) + 1, 'problems': problems, 'notes': notes, 'feedback': o.get('feedback', [])}

# ---------- lessons ----------
AREAS = 'taste hook clips script voice captions titles colour music sfx graphics export tools workflow'.split()
starter = lambda: read(SKILL / 'starter-lessons.json', [])
def learn(rule, area='workflow', why='', by='agent', reel=None, fixed=False):
    """Save one rule. The same rule again only raises its count, so memory stays small."""
    if area not in AREAS: sys.exit('area must be one of: ' + ', '.join(AREAS))
    rule = re.sub(r'\s+', ' ', rule).strip(); a = words(rule)
    with edit(LES, starter()) as L:
        same = [l for l in L if difflib.SequenceMatcher(None, l['rule'].lower(), rule.lower()).ratio() > .82 or (l['area'] == area and a and len(a & words(l['rule'])) / len(a | words(l['rule'])) > .6)]
        if same: l = same[0]; l['hits'] += 1; l['last'] = today(); l['rule'] = rule; l['why'] = why or l.get('why', ''); l['fixed'] = fixed; l['by'] = 'user' if 'user' in (by, l['by']) else by; msg = f"known lesson, now seen {l['hits']} times"
        else: L.append(dict(area=area, rule=rule, why=why, by=by, hits=1, on=today(), last=today(), fixed=fixed)); msg = 'new lesson saved'
        show(L)
    if reel:
        with edit(DONE, {}) as d:
            if reel in d: d[reel].setdefault('feedback', []).append(rule)
            else: msg += f' (no reel called {reel!r} in the record)'
    return msg
def show(L):
    o = ['# Lessons', '', 'Made by `reel.py learn` from `lessons.json`; don\'t edit by hand. "Fixed" means the scripts now prevent it.', '']
    for a in AREAS:
        S = sorted([l for l in L if l['area'] == a], key=lambda l: (l['fixed'], -l['hits']))
        if S: o += [f'## {a}', ''] + [f"- {l['rule']}" + (f" *Why:* {l['why']}" if l.get('why') else '') + (f" (seen {l['hits']} times)" if l['hits'] > 1 else '') + (' (user)' if l['by'] == 'user' else '') + (' (fixed)' if l['fixed'] else '') for l in S] + ['']
    (LIB / 'LESSONS.md').write_text('\n'.join(o))
def rules(idea='', n=8):
    """The user's taste always, then the lessons that matter most for this idea. Fixed ones stay out."""
    L = [l for l in read(LES, starter()) if not l['fixed']]; w = words(idea); T = [l for l in L if l['area'] == 'taste']
    return T + sorted([l for l in L if l['area'] != 'taste'], key=lambda l: (-(l['by'] == 'user'), -len(w & words(l['rule'] + ' ' + l['area'])), -l['hits'], l['last']))[:n]
def recall(idea, trip=None):
    """Everything worth knowing before a reel, in about 1,500 tokens."""
    print('RULES'); [print(f"- [{l['area']}] {l['rule']}" + (f" (x{l['hits']})" if l['hits'] > 1 else '')) for l in rules(idea)]
    D = read(DONE, {}); w = words(idea); S = sorted(D.items(), key=lambda x: (-len(w & words(x[0] + ' ' + x[1]['script'] + ' ' + str(x[1].get('about', '')))), x[1]['on']))[:3]
    if S: print('PAST REELS (don\'t repeat hook or clips)'); [print(f"- {k} ({x['on']}, {x['length']} s): hook {' / '.join(map(str, x['hook']))}; clips {' '.join(c[:6] for c in x['clips'][:10])}" + (f"; feedback: {'; '.join(x['feedback'][-2:])}" if x.get('feedback') else '')) for k, x in S]
    P = {}
    for x in D.values():
        for q in x.get('problems', []): t = re.sub(r'[-\d.\[\], ]+', ' ', q).strip(); P[t] = P.get(t, 0) + 1
    P = [f'{k} (x{n})' for k, n in P.items() if n > 1]
    if P: print('KEEPS HAPPENING:', '; '.join(P))
    I = sorted([(len(w & words(x['summary'] + ' ' + ' '.join(x['tags']))), x) for x in visual()['images'].values()], key=lambda x: (-x[0], -x[1]['rating']))
    I = [x for s, x in I if s][:2]
    if I: print('IMAGES'); [print(f"- {x['path']} | {x['summary'][:80]}") for x in I]
def status():
    f = {k: c for k, c in footage().items() if not c.get('missing')}; v = visual(); s = sum(1 for k in f if v['clips'].get(k, {}).get('moments')); L = read(LES, starter()); kb = lambda p: f'{p.stat().st_size // 1024} KB' if p.exists() else '0 KB'
    print(f"clips: {len(f)}, looked at second by second: {s}, notes: {sum(len(x.get('notes', [])) for x in v['clips'].values())}\nimages: {len(v['images'])}\nreels: {len(read(DONE, {}))}\nlessons: {len(L)} ({sum(l['fixed'] for l in L)} fixed in the scripts)\nsize on disk: {kb(VIS)} seen, {kb(DONE)} reels, {kb(LES)} lessons; read only through find and recall")
    w = [(sum(q.stat().st_size for q in p.rglob('*') if q.is_file()), p) for p in REELS.glob('*/work')]
    if w: print(f'working files: {sum(x for x, _ in w) / 1e6:.0f} MB in {len(w)} reels (reel.py clean <reel.json> after the user approves)')
