"""Script first: hooks, beats and a score, before any clip is chosen."""
import json, re, datetime as dt
from common import *
import brain
SEND = ('भेज', 'शेयर', 'share', 'send', 'bhej'); GREET = ('नमस्कार', 'नमस्ते', 'दोस्तों', 'स्वागत है', 'hello', 'welcome', 'hi guys')
TURN = ('नहीं', 'पर ', 'लेकिन', 'फिर भी', 'सिर्फ़', 'सिर्फ', 'इकलौता', 'असली', 'क्यों', 'कहाँ', 'कैसे', 'not', 'never', 'only', 'why', 'where', 'but')
est = lambda t: len(t.split()) / 2.75
def score(S):
    """Mechanical checks from viral.md. Returns (points, what to fix)."""
    B = S['beats']; hook = B[0]['say']; fix = []; p = 100
    def need(ok, cost, msg):
        nonlocal p
        if not ok: p -= cost; fix.append(msg)
    T = sum(est(b['say']) + .3 for b in B); at = 0; starts = []
    for b in B: starts.append(at / max(T, 1)); at += est(b['say']) + .3
    low = hook.lower()
    need(not any(g in low for g in GREET), 25, 'hook opens with a greeting')
    need('?' in hook or any(t in low for t in TURN), 20, 'hook has no question or contradiction')
    need(len(hook.split()) <= 16, 10, f'hook is {len(hook.split())} words; aim for 16 or fewer')
    need(1 <= len(S.get('title', [])) <= 2 and sum(len(l.split()) for l in S.get('title', [])) <= 6, 10, 'title must be 1 or 2 lines, 6 words at most')
    need(S.get('place', '') and any(S['place'] in b['say'] for b in B[:3]), 8, 'place is not named in the first three lines')
    need(any('?' in b['say'] and .25 <= q <= .65 for b, q in zip(B[1:], starts[1:])), 12, 'no re-hook question between 25 and 65 percent')
    need(any(s in B[-1]['say'].lower() for s in SEND), 12, 'last line does not ask for a send')
    need(18 <= T <= 36, 10, f'about {T:.0f} s; aim for 18 to 36')
    need(all(len(b['say'].split()) <= 18 for b in B), 6, 'a line is longer than 18 words')
    need(all(b.get('show') for b in B), 5, 'a line has no picture idea')
    need(S.get('sources') or not any(re.search(r'\d{3,}|सौ|हज़ार|century|BCE', b['say']) for b in B), 10, 'dates or numbers without a source')
    return max(p, 0), fix, T
SHAPE = {'name': 'English reel name', 'place': 'place name as spoken', 'hooks': [{'pattern': '...', 'say': '...', 'title': ['...', '...'], 'why': '...'}], 'title': ['2 to 5 words', 'in 1 or 2 lines'], 'beats': [{'job': 'hook|proof|turn|rehook|answer|payoff|send', 'say': 'spoken line', 'show': 'what the picture shows, in English', 'vfx': 'effect that explains the line, or empty'}], 'sources': ['given facts used']}
def write(topic, facts, trip=None):
    have = '; '.join(sorted({m['see'] for c in brain.footage().values() if not trip or c['trip'].lower() == trip.lower() for m in brain.visual()['clips'].get(c['id'], {}).get('moments', []) if m['score'] >= 4 and m['people'] != 'child'}))[:5000]
    ask = (SKILL / 'viral.md').read_text() + f"\n\nWrite a reel script that follows these rules. Topic: {topic}. Facts you may use, and no others: {facts or 'only what the pictures show'}. Pictures available: {have}. Rules learned: " + '; '.join(l['rule'] for l in brain.rules(topic)) + \
        "\nFirst write 6 hooks with different patterns, then pick the strongest and write 6 to 9 beats. Spoken, simple Hindi in Devanagari, numbers spelled out, respectful towards every faith. Each line at most 16 words. JSON shaped like: " + json.dumps(SHAPE, ensure_ascii=False)
    S = as_json(ask_ai(ask, timeout=240)); p, fix, _ = score(S)
    if fix: S2 = as_json(ask_ai('Improve this reel script. Fix: ' + '; '.join(fix) + '. Keep the facts and the JSON shape.\n' + json.dumps(S, ensure_ascii=False), timeout=240)); S = S2 if S2.get('beats') and score(S2)[0] >= p else S
    return S
def save(S):
    slug = re.sub(r'[^a-z0-9]+', '-', S['name'].lower()).strip('-') or 'reel'; p = REELS / slug / 'script.json'; p.parent.mkdir(parents=True, exist_ok=True)
    S.setdefault('created', dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')); p.write_text(json.dumps(S, ensure_ascii=False, indent=1)); return p
def show(S):
    for h in S.get('hooks', []): print(f"  option [{h.get('pattern')}] {h['say']}  | title: {' / '.join(h.get('title', []))}")
    print('TITLE', ' / '.join(S['title']))
    for b in S['beats']: print(f"- [{b['job']}] {b['say']}  | show: {b.get('show')}" + (f" | vfx: {b['vfx']}" if b.get('vfx') else ''))
    p, fix, T = score(S); print(f'SCORE {p}/100, about {T:.0f} s' + ('\nfix: ' + '\nfix: '.join(fix) if fix else ''))
