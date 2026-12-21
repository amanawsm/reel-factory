#!/usr/bin/env python3
"""reel-factory: make a finished vertical reel from one small JSON file, and remember everything.

MAKE    recall "<idea>" [--trip T]             rules, past reels and best clips for this idea: run it first
        script "<topic>" --facts "..." [--trip T]  6 hooks, a scored script; --check script.json scores yours
        draft --script script.json [--trip T]   free Gemini picks clips and effects for every line
        find "words" [--trip T] [--talking] [--unused] [-n 10]     one line per clip
        say <clip id>                           timed speech of one clip (for "talk" ranges)
        voiceover <reel.json>                   the script to record, in Voice/<reel name>/; put the recording there
        build <reel.json> [--sheet] [--voice V] make everything (--sheet: check picture only; --voice: another voice, same edit)
        board <reel.json> [--voice V]                  copy caption and YouTube text to the dashboard (never posts)
        posts <posts.json>                      image posts and carousels from your clips or photos
        web "<Web/Topic>"                       free-licence pictures -> moving 9:16 clips, then indexed as footage
LEARN   scan [--source DIR]                     index new clips and transcribe speech (run in the background)
        look [--trip T] [ids]                   new clips and images: free Gemini describes them, second by second
        note <clip id> "<seen>" [--at 3.5]      save something you saw yourself
        learn "<rule>" --area A [--why W] [--reel NAME] [--user] [--fixed]
KEEP    status | clean <reel.json> | tokens [--reel reel.json | --since ISO] | doctor [--install] [--optional]
"""
import argparse, datetime as dt, json, re, subprocess, sys, time, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / 'lib'))
from common import *
import brain, record, writer

def line(c, w=()):
    v = brain.visual()['clips'].get(c['id'], {}); b = brain.best(v, set(w)); kid = any(m['people'] == 'child' for m in v.get('moments', []))
    best = f" @{b[2]['t']} y{b[2]['y']}" + (f" x{b[2].get('x', .5)}" if c.get('aspect') == '16:9' else '') + f": {b[2]['see']}" if b else f" best@{c['best_sec']}" if c.get('best_sec') is not None else ''; notes = '; '.join(n['see'] for n in v.get('notes', [])[-2:])
    used = f" used{len(c['used_in'])}" if c.get('used_in') else ''
    talk = c.get('speech', {}).get('talking_sec', 0); q = c.get('quality') or ''
    return f"{c['id']} {c['duration']:.0f}s r{c.get('rating', '-')}{best}{used}{' talk' if talk >= 2 else ''} | {(c.get('summary') or '')[:60 if b else 95]}" + (f" | ! {q[:60]}" if q else '') + (' | ! child visible in parts' if kid else '') + (f' | note: {notes[:120]}' if notes else '')

def find(query='', trip=None, talking=False, unused=False, n=10):
    words = brain.words(query); hits = []; V = brain.visual()['clips']
    for c in footage().values():
        if c.get('missing') or (trip and c['trip'].lower() != trip.lower()) or (unused and c.get('used_in')): continue
        if talking and c.get('speech', {}).get('talking_sec', 0) < 2: continue
        own = brain.words(' '.join(map(str, [c.get('summary'), c.get('location'), ' '.join(c.get('tags') or []), c.get('shot'), c.get('mood'), c.get('uses')]))); v = V.get(c['id'], {}); b = brain.best(v, words)
        s = len(words & own) + (1.5 * b[0] + .3 * b[1] if b and b[0] else 0) + len(words & brain.words(' '.join(n['see'] for n in v.get('notes', []))))
        if words and not s: continue
        hits.append((s * 2 + (c.get('rating') or 0) - .7 * len(c.get('used_in') or []), c))
    return [c for _, c in sorted(hits, key=lambda h: -h[0])[:n]]

def cmd_find(a):
    r = find(a.query, a.trip, a.talking, a.unused, a.n); w = brain.words(a.query); print('\n'.join(line(c, w) for c in r) or 'no match; try other English words')

def cmd_say(a):
    c = clip(a.id); print(line(c))
    for s in c.get('speech', {}).get('segments', []): print(f"{s['start']:.1f}-{s['end']:.1f} {s['text'].strip()}")

def cmd_script(a):
    if a.check: S = json.loads(Path(a.check).read_text()); writer.show(S); return
    S = writer.write(a.topic, a.facts, a.trip); print(writer.save(S)); writer.show(S)

def cmd_draft(a):
    S = json.loads(Path(a.script).read_text()) if a.script else None
    if S: a.idea = S['name'] + ' ' + ' '.join(b.get('show', '') for b in S['beats']); a.n = max(a.n, 20)
    elif not a.idea: sys.exit('give an idea or --script')
    cs = find(a.idea, a.trip, n=a.n)
    if S:                                             # the best clips for every line of the script
        for b in S['beats']: cs += [c for c in find(b.get('show', ''), a.trip, n=4) if c not in cs]
    if len(cs) < 6: cs += [c for c in find('', a.trip, n=a.n) if c not in cs][:a.n - len(cs)]
    seen = brain.visual()['clips']; facts = '\n'.join(f"{line(c, brain.words(a.idea))} | place: {c.get('location')} | shot at {c.get('created', '')[:16]}" + (f" | speech: {json.dumps([[s['start'], s['end'], s['text']] for s in c['speech']['segments']][:8], ensure_ascii=False)}" if a.voice == 'own' and c.get('speech', {}).get('segments') else '') + ' | seen: ' + '; '.join(f"{m['t']}s {m['see']} (x {m.get('x', .5)}, y {m['y']}, {m['people']}, {m['score']}/5)" for m in seen.get(c['id'], {}).get('moments', [])) for c in cs)
    past = '; '.join(' / '.join(map(str, x['hook'])) for x in brain.read(brain.DONE, {}).values())
    ans = ask_ai((SKILL / 'reference.md').read_text() + f"\n\nWrite one reel.json. Idea: {a.idea}. voice: {a.voice}. Total 22-32 s. Use ONLY clip ids below and only facts shown in them or here: {a.facts or 'no extra facts'}. Don't name places that neither names. "
        "Do not use clips whose notes mention a child, a companion or asking before use. Natural spoken Hindi in Devanagari, simple words, no exaggeration. Pick each at from the seconds where the wanted thing is really seen, and y from the notes.\nRULES LEARNED:\n" + '\n'.join('- ' + l['rule'] for l in brain.rules(a.idea)) + ("\nSCRIPT (the first beat is the hook, the last is the end; keep every say and the title word for word; choose clips that show each line; turn each vfx idea into a vfx entry; hook style full): " + json.dumps({k: S[k] for k in ('name', 'title', 'beats')}, ensure_ascii=False) if S else '') + f"\nHooks already used, don't repeat: {past}\nCLIPS:\n" + facts, timeout=240)
    d = as_json(ans); d['name'] = S['name'] if S else d['name']; d['created'] = dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
    slug = re.sub(r'[^a-z0-9]+', '-', d['name'].lower()).strip('-') or 'reel'; p = REELS / slug / 'reel.json'
    p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(d, ensure_ascii=False, indent=1)); print(p)
    for s in [d.get('hook', {})] + d.get('scenes', []) + [d.get('end', {})]: print('-', s.get('say') or s.get('lines'), [(c['id'][:6], c.get('at')) for c in s.get('clips', [])])

def cmd_voiceover(a):
    p, L = record.write(json.loads(Path(a.file).read_text())); print(p); print('\n'.join(f"{i + 1}. {s['say']}" for i, s in enumerate(L)))

def cmd_build(a):
    py = AI / 'kokoro_env/bin/python'
    r = subprocess.run([str(py), str(Path(__file__).parent / 'lib/engine.py'), str(Path(a.file).resolve())] + (['--sheet'] if a.sheet else []) + (['--voice', a.voice] if a.voice else [])); sys.exit(r.returncode)

def cmd_board(a):
    d = json.loads(Path(a.file).read_text()); p = d.get('post') or sys.exit('reel.json has no "post" block'); V = a.voice or d.get('voice') or PROFILE['voice']; v = str(OUT / (d['name'] + (' - own voice' if V == 'record' else '') + '.mp4'))
    u = PROFILE['dashboard'] or sys.exit('no dashboard set in Library/profile.json: caption and YouTube text stay in reel.json')
    for _ in range(16):                                   # the board picks up new exports within a minute
        it = [c for c in json.load(urllib.request.urlopen(u, timeout=8)) if c.get('video_path') == v]
        if it or not Path(v).exists(): break
        time.sleep(5)
    if not it: sys.exit('not on the board: is the dashboard running, and is the reel exported?')
    b = {k: ', '.join(p[k]) if isinstance(p[k], list) else p[k] for k in ('caption', 'yt_title', 'yt_description', 'yt_tags') if k in p}
    if (Path(v).parent / 'covers' / (d['name'] + ' - cover.jpg')).exists(): b['thumb_path'] = str(Path(v).parent / 'covers' / (d['name'] + ' - cover.jpg'))
    b['notes'] = '' if V in ('own', 'record') else 'AI voice: turn on the AI-generated / altered content label when posting.'
    urllib.request.urlopen(urllib.request.Request(f"{u}/{it[0]['id']}", json.dumps(b).encode(), {'Content-Type': 'application/json'}, method='PATCH')); print('dashboard item', it[0]['id'], 'updated; not scheduled, not posted')

def env_py(a):
    """Image work needs the Python that has OpenCV."""
    py = AI / 'kokoro_env/bin/python'
    if Path(sys.prefix).resolve() != (AI / 'kokoro_env').resolve(): sys.exit(subprocess.run([str(py), __file__, *sys.argv[1:]]).returncode)
def cmd_look(a): env_py(a); brain.look(a.trip, a.limit, a.ids or None); brain.images()
def cmd_posts(a): env_py(a); import posts; posts.main(Path(a.file).resolve())
def cmd_web(a):
    env_py(a); import web; f = web.stills(a.folder)
    if not a.no_scan: cmd_scan(argparse.Namespace(source=str(f.parent)))
def cmd_scan(a): sys.exit(subprocess.run([str(AI / 'kokoro_env/bin/python'), str(SKILL / 'bundled/footage-library/scripts/footage.py'), 'scan'] + (['--source', a.source] if a.source else [])).returncode)
def cmd_note(a): brain.note(a.id, a.text, a.at); print('noted')
def cmd_recall(a): brain.recall(a.idea); print('CLIPS'); cmd_find(argparse.Namespace(query=a.idea, trip=a.trip, talking=False, unused=False, n=a.n))
def cmd_learn(a): print(brain.learn(a.rule, a.area, a.why, 'user' if a.user or a.area == 'taste' else 'agent', a.reel, a.fixed))
def cmd_status(a): brain.status()
def cmd_clean(a):
    import shutil
    w = Path(a.file).resolve().parent / 'work'
    if REELS.resolve() not in w.parents or not w.is_dir(): sys.exit('nothing to clean')
    n = sum(p.stat().st_size for p in w.rglob('*') if p.is_file()); shutil.rmtree(w); print(f'freed {n / 1e6:.0f} MB; the video, reel.json and memory stay')
def cmd_doctor(a): import doctor; doctor.main(a.install, a.optional)

def cmd_tokens(a):
    base = Path.home() / '.claude/projects' / re.sub(r'[^A-Za-z0-9]', '-', str(ROOT))
    f = max(base.glob('*.jsonl'), key=lambda p: p.stat().st_mtime); since = a.since or (json.loads(Path(a.reel).read_text()).get('created', '') if a.reel else '')
    t0 = dt.datetime.fromisoformat(since.replace('Z', '+00:00')) if since else None; m = {}
    if t0 and t0.tzinfo is None: t0 = t0.astimezone()
    for l in open(f):
        try: x = json.loads(l)
        except ValueError: continue
        if x.get('type') != 'assistant' or (t0 and dt.datetime.fromisoformat(x['timestamp'].replace('Z', '+00:00')) < t0): continue
        m[x['message']['id']] = x['message'].get('usage', {})
    g = lambda k: sum(u.get(k) or 0 for u in m.values())
    r, w, i, o = g('cache_read_input_tokens'), g('cache_creation_input_tokens'), g('input_tokens'), g('output_tokens')
    print(f'{len(m)} steps, {r + w + i + o:,} tokens: {r:,} re-read, {w + i:,} new input, {o:,} written')

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest='c', required=True)
q = s.add_parser('find'); q.add_argument('query', nargs='?', default=''); q.add_argument('--trip'); q.add_argument('--talking', action='store_true'); q.add_argument('--unused', action='store_true'); q.add_argument('-n', type=int, default=10); q.set_defaults(f=cmd_find)
q = s.add_parser('say'); q.add_argument('id'); q.set_defaults(f=cmd_say)
q = s.add_parser('draft'); q.add_argument('idea', nargs='?', default=''); q.add_argument('--script'); q.add_argument('--trip'); q.add_argument('--voice', default=PROFILE['voice'], choices=['record', 'own', 'kokoro']); q.add_argument('--facts', default='', help='facts the user confirmed'); q.add_argument('-n', type=int, default=16); q.set_defaults(f=cmd_draft)
q = s.add_parser('script'); q.add_argument('topic', nargs='?', default=''); q.add_argument('--trip'); q.add_argument('--facts', default=''); q.add_argument('--check'); q.set_defaults(f=cmd_script)
q = s.add_parser('voiceover'); q.add_argument('file'); q.set_defaults(f=cmd_voiceover)
q = s.add_parser('build'); q.add_argument('file'); q.add_argument('--sheet', action='store_true'); q.add_argument('--voice', choices=['record', 'own', 'kokoro']); q.set_defaults(f=cmd_build)
q = s.add_parser('board'); q.add_argument('file'); q.add_argument('--voice', choices=['record', 'own', 'kokoro']); q.set_defaults(f=cmd_board)
q = s.add_parser('tokens'); q.add_argument('--since'); q.add_argument('--reel'); q.set_defaults(f=cmd_tokens)
q = s.add_parser('recall'); q.add_argument('idea'); q.add_argument('--trip'); q.add_argument('-n', type=int, default=8); q.set_defaults(f=cmd_recall)
q = s.add_parser('look'); q.add_argument('ids', nargs='*'); q.add_argument('--trip'); q.add_argument('--limit', type=int, default=200); q.set_defaults(f=cmd_look)
q = s.add_parser('note'); q.add_argument('id'); q.add_argument('text'); q.add_argument('--at', type=float); q.set_defaults(f=cmd_note)
q = s.add_parser('learn'); q.add_argument('rule'); q.add_argument('--area', default='workflow', choices=brain.AREAS); q.add_argument('--why', default=''); q.add_argument('--reel'); q.add_argument('--user', action='store_true'); q.add_argument('--fixed', action='store_true'); q.set_defaults(f=cmd_learn)
q = s.add_parser('posts'); q.add_argument('file'); q.set_defaults(f=cmd_posts)
q = s.add_parser('web'); q.add_argument('folder'); q.add_argument('--no-scan', action='store_true'); q.set_defaults(f=cmd_web)
q = s.add_parser('scan'); q.add_argument('--source'); q.set_defaults(f=cmd_scan)
q = s.add_parser('status'); q.set_defaults(f=cmd_status)
q = s.add_parser('clean'); q.add_argument('file'); q.set_defaults(f=cmd_clean)
q = s.add_parser('doctor'); q.add_argument('--install', action='store_true'); q.add_argument('--optional', action='store_true'); q.set_defaults(f=cmd_doctor)
a = p.parse_args(); a.f(a)
