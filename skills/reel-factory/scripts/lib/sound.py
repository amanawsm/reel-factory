"""Voice, original music and mix. Everything runs on this Mac."""
import numpy as np, soundfile as sf
from math import gcd
from scipy.signal import butter, sosfilt, lfilter, fftconvolve, resample_poly
from common import SFX
SR = 48000
bp = lambda lo, hi: butter(2, [lo, hi], 'band', fs=SR, output='sos')
def load(p):
    a, r = sf.read(str(p)); a = a.mean(1) if a.ndim > 1 else a
    g = gcd(SR, r); return resample_poly(a, SR // g, r // g) if r != SR else a
MOODS = {  # bpm, chords (bass, notes), melody (beat, note, length), drums, melody level
 'pahadi': (104, [(50, [62, 66, 69]), (45, [61, 64, 69]), (47, [62, 66, 71]), (43, [62, 67, 71])], 1, .05),
 'drive': (116, [(47, [62, 66, 71]), (43, [62, 67, 71]), (50, [62, 66, 69]), (45, [61, 64, 69])], 1.35, .035),
 'calm': (82, [(50, [62, 66, 69]), (43, [62, 67, 71]), (47, [62, 66, 71]), (45, [61, 64, 69])], .35, .05),
 'mystery': (94, [(47, [62, 66, 71]), (47, [62, 66, 71]), (43, [62, 67, 71]), (40, [64, 67, 71])], .9, .03),
 'bhakti': (76, [(50, [62, 66, 69]), (50, [62, 67, 69]), (43, [62, 67, 71]), (50, [62, 66, 69])], .25, .06)}
def make(name):
    """Own version of a sound effect, used when no .wav file is there."""
    r = np.random.default_rng(len(name)); n = lambda d: np.arange(int(d * SR)) / SR; N = lambda t: r.normal(size=len(t))
    if 'whoosh' in name: t = n(.55 if 'fast' in name else .9); u = t / t[-1]; return sosfilt(bp(300, 1800 if 'deep' in name else 5000), N(t)) * np.sin(np.pi * u) ** 2
    if 'slam' in name or 'bass' in name: t = n(.7); return np.sin(2 * np.pi * (42 * t + 8 * (1 - np.exp(-t * 22)))) * np.exp(-t * 6) + sosfilt(bp(200, 3000), N(t)) * np.exp(-t * 28) * .4
    if 'riser' in name: t = n(1.2); return (sosfilt(bp(500, 6000), N(t)) * .5 + np.sin(2 * np.pi * (200 * t + 260 * t ** 2)) * .4) * (t / t[-1]) ** 2
    if 'ding' in name or 'bell' in name: t = n(1.1); return sum(np.sin(2 * np.pi * h * t) * np.exp(-t * k) for h, k in ((1320, 4), (2640, 6), (3960, 9)))
    if 'glitch' in name: t = n(.3); return np.sign(np.sin(2 * np.pi * 900 * t)) * (r.random(len(t) // 600 + 1) > .5).repeat(600)[:len(t)] * .5
    if 'click' in name or 'key' in name: t = n(.5 if 'burst' in name else .05); return N(t) * np.exp(-(t % .07) * 180)
    t = n(.12); return np.sin(2 * np.pi * (900 * t - 2200 * t ** 2)) * np.exp(-t * 30)
def effect(name): p = SFX / f'{name}.wav'; return load(p) if p.exists() else make(name)
def music(mood, seed, T, down, big):
    """T seconds, first downbeat at `down`, fuller from `big`."""
    bpm, CH, dr, ml = MOODS[mood]; rng = np.random.default_rng(seed); key = [0, 2, -2, 3, -3][seed % 5]
    N = int((T + .1) * SR); M = np.zeros((N, 2)); f = lambda m: 440 * 2 ** ((m + key - 69) / 12); B = 60 / bpm; BAR = 4 * B
    def put(x, t, g, pan=0):
        i = int(t * SR)
        if 0 <= i < N: n = min(len(x), N - i); M[i:i + n, 0] += x[:n] * g * np.sqrt((1 - pan) / 2); M[i:i + n, 1] += x[:n] * g * np.sqrt((1 + pan) / 2)
    tt = lambda d: np.arange(int(d * SR)) / SR
    def pluck(m, d=1.6):
        p = int(SR / f(m)); n = int(d * SR); e = np.zeros(n); e[:p] = rng.uniform(-1, 1, p); e = lfilter([.5, .5], 1, e)
        a = np.zeros(p + 2); a[0] = 1; a[p] = a[p + 1] = -.4985; return lfilter([1], a, e) * np.exp(-np.arange(n) / SR * 1.5)
    def flute(m, d):
        t = tt(d); ph = 2 * np.pi * f(m) * np.cumsum(1 + .006 * np.sin(2 * np.pi * 5.2 * t) * np.clip(t * 3 - .6, 0, 1)) / SR
        return (np.sin(ph) + .28 * np.sin(2 * ph) + .1 * np.sin(3 * ph) + sosfilt(bp(1500, 5000), rng.normal(size=len(t))) * .06) * np.clip(t / .07, 0, 1) * np.clip((d - t) / .12, 0, 1)
    def pad(ms, d):
        t = tt(d); x = sum(np.sin(2 * np.pi * f(m) * t * (1 + q)) + .3 * np.sin(4 * np.pi * f(m) * t * (1 - q)) for m in ms for q in (-.0015, .0015)); return x * np.clip(t / .5, 0, 1) * np.clip((d - t) / .5, 0, 1) / len(ms)
    t = tt(.32); kick = np.sin(2 * np.pi * (48 * t + 9 * (1 - np.exp(-t * 28)))) * np.exp(-t * 11)
    hit = lambda d, sos, k: sosfilt(sos, rng.normal(size=int(d * SR))) * np.exp(-tt(d) * k); hp = butter(2, 6000, 'high', fs=SR, output='sos')
    scale = [69, 71, 74, 76, 78, 81, 83]; pat = [1, 1, 1.5, .5, 2, 1, 1]   # major pentatonic, like raga Pahadi/Bhupali
    b, deg, t0 = 0, 2, down - BAR * int(np.ceil(down / BAR))
    while t0 + b * BAR < T - .5:
        S = t0 + b * BAR; r, c = CH[b % 4]; full, bg = S >= down - .05, S >= big - .6 * BAR; put(pad(c, BAR + .3), S, .05)
        for k, m in enumerate([c[0], c[1], c[2], c[1] + 12, c[2], c[1], c[0] + 12, c[2]]): put(pluck(m), S + k * B / 2, .2 if k % 4 == 0 else .14, -.35 if k % 2 else .35)
        if mood == 'bhakti' and b % 2 == 0: x = tt(2.5); put(sum(np.sin(2 * np.pi * h * x) * np.exp(-x * k) for h, k in ((1174, 1.6), (2360, 2.4), (3530, 4))), S, .05)
        if full:
            t = tt(B * 1.6)
            for q in (0, 2, 3.5): put((np.sin(2 * np.pi * f(r) * t) + .45 * np.sin(4 * np.pi * f(r) * t) + .2 * np.sin(6 * np.pi * f(r) * t)) * np.exp(-t * 2.6) * np.clip(t / .008, 0, 1), S + q * B, .13)
            if dr > .5:
                for q in (0, 2) + ((1.5,) if bg else ()): put(kick, S + q * B, .25 * dr)
                for q in (1, 3): put(hit(.2, bp(900, 4500), 24), S + q * B, (.09 if bg else .05) * dr)
            for q in range(8): put(hit(.07, hp, 55), S + q * B / 2, (.07 if q % 2 else .04) * dr, .3)
            q = 0.
            while q < 4:
                d = pat[rng.integers(len(pat))]; d = min(d, 4 - q); deg = int(np.clip(deg + rng.integers(-2, 3), 0, 6)); near = min(range(7), key=lambda k: abs(k - deg) + (0 if (scale[k] - c[0]) % 12 in [(n - c[0]) % 12 for n in c] else .6 if q % 2 == 0 else 0))
                if rng.random() > .12: put(flute(scale[near], d * B * .95), S + q * B, ml)
                deg = near; q += d
        b += 1
    ir = rng.normal(size=(int(1.1 * SR), 2)) * np.exp(-np.arange(int(1.1 * SR)) / SR * 5.5)[:, None]
    M += np.stack([fftconvolve(M[:, k], ir[:, k])[:N] for k in (0, 1)], 1) * .012; return M
def env(x, a, r):
    w = 240; e = np.abs(x[:len(x) // w * w]).reshape(-1, w).max(1); o = np.zeros(len(e)); c = 0
    for i, q in enumerate(e): c = q + (c - q) * np.exp(-w / SR / (a if q > c else r)); o[i] = c
    return np.interp(np.arange(len(x)), np.arange(len(e)) * w, o)
def rms_to(x, db):
    act = np.abs(x) > .01 if x.ndim == 1 else np.ones(len(x), bool)
    return x * 10 ** (db / 20) / (np.sqrt((x[act] ** 2).mean()) + 1e-9) if act.any() else x
def mix(T, voice, bed, fx, nat, rain, path):
    """voice: [(start, array)], bed: stereo or None, fx: [(file, time, dB, pan)], nat: [(start, array, dB)], rain: [(a, b)]"""
    N = int(T * SR); v = np.zeros(N)
    for s, a in voice: k = int(s * SR); n = min(len(a), N - k); v[k:k + n] += a[:n]
    if np.abs(v).max() > 0:
        v = sosfilt(butter(2, 85, 'high', fs=SR, output='sos'), v); v += .18 * sosfilt(butter(1, 3500, 'high', fs=SR, output='sos'), v)
        e = env(v, .004, .09); v = rms_to(v * np.where(e > .12, (np.maximum(e, 1e-6) / .12) ** -.6, 1), -17)
    O = np.repeat(v[:, None], 2, 1); d = np.clip(env(v, .03, .35) / .12, 0, 1)
    if bed is not None:
        m = np.zeros((N, 2)); n = min(N, len(bed)); m[:n] = bed[:n]; t = np.arange(N) / SR
        O += rms_to(m, -17) * 10 ** ((-3 - 9 * d) / 20)[:, None] * np.clip((T - t) / 1.2, 0, 1)[:, None]
    def put(a, s, g, pan=0):
        k = max(int(s * SR), 0); n = min(len(a), N - k)
        if n > 0: O[k:k + n, 0] += a[:n] * g * (1 - max(pan, 0)); O[k:k + n, 1] += a[:n] * g * (1 + min(pan, 0))
    for name, s, db, pan in fx: a = effect(name); put(a / np.abs(a).max(), s, 10 ** (db / 20), pan)
    for s, a, db in nat: n = len(a); w = np.clip(np.minimum(np.arange(n), n - np.arange(n)) / (.15 * SR), 0, 1); put(rms_to(a, -18) * w, s, 10 ** (db / 20))
    rng = np.random.default_rng(1)
    for a, b in rain:
        n = int((b - a) * SR); w = np.clip(np.minimum(np.arange(n), n - np.arange(n)) / (.4 * SR), 0, 1)
        for ch in (-1, 1): dr = np.zeros(n); dr[rng.integers(0, n, int(170 * (b - a)))] = rng.uniform(.2, 1, int(170 * (b - a))); put((sosfilt(bp(700, 9000), rng.normal(size=n)) * .022 + sosfilt(bp(1800, 6000), dr) * .5) * w, a, 1, ch)
    sf.write(str(path), O, SR, subtype='FLOAT')
