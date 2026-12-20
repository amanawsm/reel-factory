"""Your recorded voiceover: write the script to read, then find every line in the recording, keep the last good take and cut the rest."""
import difflib, hashlib, json, re, subprocess
from pathlib import Path
from common import *
VOICE = ROOT / 'Voice'; KINDS = {'.m4a', '.wav', '.mp3', '.aac', '.caf', '.mov', '.mp4', '.aiff', '.flac', '.ogg', '.opus'}
letters = lambda w: re.sub(r'[^\wऀ-ॿ]', '', w).replace('़', '').lower()
folder = lambda R: VOICE / R['name']
files = lambda R: sorted(p for p in folder(R).glob('*') if p.suffix.lower() in KINDS) if folder(R).is_dir() else []
sections = lambda R: [R['hook'], *R['scenes'], *([R['end']] if R.get('end') else [])]
secs = lambda t: max(1.5, len(t.split()) * .42)

def write(R):
    """Voice/<reel name>/SCRIPT.md: what to say, how to say it, how long it takes."""
    L = [s for s in sections(R) if s.get('say') and not s.get('talk')]; d = folder(R); d.mkdir(parents=True, exist_ok=True); last = len(L) - 1
    how = lambda i, s: s.get('read') or ('Strong and curious. This line decides everything.' if i == 0 else 'Warm and friendly, like telling one person.' if i == last else 'Like asking a friend, then wait a moment.' if '?' in s['say'] else 'Calm and clear.')
    o = [f"# {R['name']}: voiceover script", '', f"About {sum(secs(s['say']) for s in L):.0f} seconds. Record it on your phone and put the file in this folder.", '', '| # | Say this | How |', '|---|---|---|']
    o += [f"| {i + 1} | **{s['say']}** | {how(i, s)} |" for i, s in enumerate(L)]
    o += ['', '## While recording', '', '- Quiet room, fan and AC off, phone about one hand away from your mouth.', '- Wait 1 second between lines.', '- Made a mistake? Pause and say the whole line again. The last good take is used.', '- One file for everything, or one file per line. Any name works.', '- Small word changes are fine, but tell me, so the captions match.', '']
    p = d / 'SCRIPT.md'; p.write_text('\n'.join(o)); return p, L

def pieces(wav):
    """Spoken parts of a recording, split at silences of 0.5 s or more."""
    import numpy as np, soundfile as sf
    x, r = sf.read(str(wav)); h = int(.02 * r); m = len(x) // h; e = 20 * np.log10(np.sqrt((x[:m * h].reshape(m, h) ** 2).mean(1)) + 1e-7)
    on = np.flatnonzero(e > max(np.percentile(e, 95) - 30, np.percentile(e, 5) + 6)) * .02; P = []
    for t in on:
        if P and t - P[-1][1] < .5: P[-1][1] = t
        else: P.append([t, t])
    return [(round(max(0, a - .2), 2), round(min(len(x) / r, b + .25), 2)) for a, b in P if b - a > .25]

def hear(R, work, model):
    """Every recognised word of the recordings as (letters, file, start, end); cached per file."""
    W = []
    for f in files(R):
        k = hashlib.sha1(f'{f.name}{f.stat().st_size}{f.stat().st_mtime}4'.encode()).hexdigest()[:12]; wav = work / f'rec_{k}.wav'; js = wav.with_suffix('.json')
        if not wav.exists(): sh(['ffmpeg', '-v', 'error', '-y', '-i', f, '-vn', '-ac', 1, '-ar', 48000, '-af', 'highpass=f=80,afftdn=nr=10:nf=-45,equalizer=f=3200:t=q:w=1:g=1.5', wav])
        if not js.exists():                             # piece by piece: in one go Whisper skips lines that are said twice
            T = []
            for a, b in pieces(wav):
                t = work / 'piece.wav'; sh(['ffmpeg', '-v', 'error', '-y', '-ss', a, '-to', b, '-i', wav, '-ar', 16000, t])
                r = model().transcribe(str(t), language='hi', word_timestamps=True, condition_on_previous_text=False, fp16=False)
                T += [[w['word'], a + float(w['start']), min(b, a + float(w['end']))] for g in r['segments'] for w in g['words']]; t.unlink()
            js.write_text(json.dumps(T, ensure_ascii=False))
        W += [(letters(w), wav, a, b) for w, a, b in json.loads(js.read_text()) if letters(w)]
    return W

def match(say, W):
    """(score, first word, last word) of the last take that is nearly as good as the best one."""
    A = ''.join(map(letters, say.split())); n = len(say.split()); C = []
    for i in range(len(W)):
        for j in range(i + max(1, int(n * .6)) - 1, min(len(W), i + int(n * 1.5) + 1)):
            if W[j][1] != W[i][1]: break
            m = difflib.SequenceMatcher(None, A, ''.join(w[0] for w in W[i:j + 1]), False)
            if m.real_quick_ratio() > .5 and m.quick_ratio() > .5: C.append((m.ratio(), i, j))
    if not C: return 0, 0, 0
    top = max(c[0] for c in C); late = max((c for c in C if c[0] >= top - .07), key=lambda c: c[1])
    q, i, j = max((c for c in C if c[1] <= late[2] and c[2] >= late[1] and c[0] >= top - .07), key=lambda c: c[0])
    touch = lambda a, b, k: W[k][0].isdigit() and W[a][1] == W[b][1] and W[b][2] - W[a][3] < .45      # "1876" does not look like the spelled-out number: keep it
    while i > 0 and touch(i - 1, i, i - 1): i -= 1
    while j + 1 < len(W) and touch(j, j + 1, j + 1): j += 1
    return q, i, j

def cut(W, i, j, out):
    """Save words i..j, with air at both ends and long pauses inside shortened."""
    import numpy as np, soundfile as sf
    f = W[i][1]; x, r = sf.read(str(f)); near = lambda k: W[k][1] == f if 0 <= k < len(W) else False
    a = max(0, W[i][2] - .15, (W[i - 1][3] + W[i][2]) / 2 if near(i - 1) else 0); b = min(len(x) / r, W[j][3] + .2, (W[j][3] + W[j + 1][2]) / 2 if near(j + 1) else 1e9)
    y = x[int(a * r):int(b * r)]; h = int(.02 * r); m = len(y) // h; e = 20 * np.log10(np.sqrt((y[:m * h].reshape(m, h) ** 2).mean(1)) + 1e-7); quiet = e < np.percentile(e, 90) - 26
    keep = np.ones(len(y), bool); k = 0; on = np.flatnonzero(~quiet)
    if len(on): keep[:max(0, on[0] - 3) * h] = False; keep[(on[-1] + 6) * h:] = False
    while k < m:                                        # a pause over 0.45 s becomes 0.28 s
        q = k
        while q < m and quiet[q]: q += 1
        if (q - k) * .02 > .45 and k > 0 and q < m: keep[(k + 7) * h:(q - 7) * h] = False
        k = max(q, k + 1)
    y = y[keep]; n = int(.015 * r); y[:n] *= np.linspace(0, 1, n); y[-n:] *= np.linspace(1, 0, n); sf.write(str(out), y, r)

def lines(R, S, work, model):
    """Cut the recording into one wav per section of S; returns the lines that were not found."""
    W = hear(R, work, model); miss = []
    for s in S:
        q, i, j = match(s['say'], W)
        if q < .6: miss.append(f"{s['say']} (best match {q:.0%})"); continue
        s['heard'] = q; cut(W, i, j, s['wav'])
    return miss
