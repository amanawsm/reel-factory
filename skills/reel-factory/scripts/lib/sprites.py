"""Text and icons as transparent images, drawn by Chrome so Hindi shapes correctly."""
import html, json, subprocess
from pathlib import Path
import cv2, numpy as np
from common import CHROME
I = {'fog': '<path d="M12 34h52M4 48h60M16 62h52"/><path d="M20 22a15 15 0 0 1 29-3 11 11 0 0 1 10 5"/>',
 'rain': '<path d="M20 46a14 14 0 0 1 2-28 18 18 0 0 1 34 4 12 12 0 0 1 2 24z"/><path stroke="#4FC3FF" d="M26 56l-5 13M41 56l-5 13M56 56l-5 13"/>',
 'cloud': '<path fill="#fff" d="M20 58a15 15 0 0 1 2-30 20 20 0 0 1 37 5 13 13 0 0 1 1 25z"/>',
 'sun': '<circle cx="40" cy="40" r="14" fill="#FFD21F" stroke="#FFD21F"/><path stroke="#FFD21F" d="M40 8v9M40 63v9M8 40h9M63 40h9M17 17l7 7M56 56l7 7M63 17l-7 7M24 56l-7 7"/>',
 'snow': '<path d="M40 8v64M12 24l56 32M68 24L12 56"/>', 'night': '<path fill="#FFD21F" stroke="#FFD21F" d="M52 12a30 30 0 1 0 14 40 24 24 0 0 1-14-40z"/>',
 'pin': '<path fill="#FFD21F" stroke="#FFD21F" d="M40 72S16 46 16 30a24 24 0 0 1 48 0c0 16-24 42-24 42z"/><circle cx="40" cy="30" r="7" fill="#111" stroke="#111"/>',
 'car': '<path d="M8 50V38l10-4 8-14h26l10 14 10 4v12z"/><circle cx="24" cy="54" r="7" fill="#111"/><circle cx="56" cy="54" r="7" fill="#111"/>',
 'hill': '<path d="M6 64l24-42 14 22 8-12 22 32z"/>', 'temple': '<path d="M40 6v8M28 34l12-20 12 20M20 50h40L54 34H26zM24 50v18h32V50M36 68V56h8v12"/>'}
CSS = '''*{margin:0}body{width:1080px;background:transparent;font-family:"Baloo 2","Kohinoor Devanagari"}div{height:260px;width:1080px;display:flex;align-items:center;padding-left:20px;box-sizing:border-box;overflow:hidden;white-space:nowrap}
.cap{color:#fff;font-size:104px;font-weight:800;-webkit-text-stroke:16px #111;paint-order:stroke fill;filter:drop-shadow(0 6px 8px #0008)}
.dig{font:700 92px "Avenir Next";color:#fff}.am{font:700 40px "Avenir Next";color:#FFD21F}.place{font-size:62px;font-weight:700;color:#fff}
.ch{font-size:84px;font-weight:800;color:#1a1a1a;background:#FFD21F;border-radius:26px;padding:6px 34px 0;line-height:1.35}
.band{font-size:100px;font-weight:800;color:#fff;-webkit-text-stroke:12px #111;paint-order:stroke fill}.band b{display:inline-block;-webkit-text-stroke:0;background:#FFD21F;color:#1a1a1a;border-radius:24px;width:120px;height:130px;line-height:142px;text-align:center;margin-right:26px}
.h1{font-size:168px;font-weight:800;color:#fff;-webkit-text-stroke:24px #111;paint-order:stroke fill;line-height:1.3}.yel{color:#FFD21F}
.vt{font-size:84px;font-weight:800;color:#fff;-webkit-text-stroke:14px #111;paint-order:stroke fill}
.fol{font-size:70px;font-weight:800;color:#fff;background:#111;border-radius:30px;padding:10px 40px 2px;line-height:1.45}.pl{font-size:40px;font-weight:700;color:#fff;-webkit-text-stroke:8px #111c;paint-order:stroke fill}'''
def cells(P):
    C = {}; e = html.escape; s = lambda c, t: f'<span class="{c}">{t}</span>'
    for c in P['caps']:
        for w in c['words']: C['n:' + w] = s('cap', e(w)); C['y:' + w] = s('cap yel', e(w))
    for d in '0123456789:': C['d:' + d] = s('dig', d)
    C['AM'], C['PM'] = s('am', 'AM'), s('am', 'PM')
    for x in P['sections']:
        if x.get('icon') in I: C['i:' + x['icon']] = f'<svg width="150" height="150" viewBox="0 0 80 80" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round" stroke-linejoin="round">{I[x["icon"]]}</svg>'
        if x.get('label'): C['ch:' + x['label']] = s('ch', e(x['label']))
        if x.get('place'): C['pc:' + x['place']] = s('place', e(x['place']))
        for k, l in enumerate(x.get('lines') or []): C[f'h:{l}'] = s('h1 yel' if k else 'h1', e(l))
        for k, l in enumerate(x.get('labels') or []): C[f'b:{k}'] = s('band', f'<b>{k + 1}</b>{e(l)}')
        for v in x.get('vfx') or []:
            for k in ('text', 'atext', 'btext'):
                if v.get(k): C['v:' + v[k]] = s('vt', e(v[k]))
        if x.get('follow'): C['fol'] = s('fol', e(x['follow']))
    for k, l in enumerate(P.get('route') or []): C[f'p{k}'] = s('pl', e(l))
    return C
def make(P, d):
    C = cells(P); ks = list(C); S = {}
    for g in range(0, len(ks), 110):
        K = ks[g:g + 110]; h, png = d / f's{g}.html', d / f's{g}.png'
        h.write_text(f'<meta charset=utf8><style>{CSS}</style>' + ''.join(f'<div>{C[k]}</div>' for k in K))
        r = subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--default-background-color=00000000', f'--window-size=1080,{260 * len(K)}', f'--screenshot={png}', h.resolve().as_uri()], capture_output=True, text=True)
        im = cv2.imread(str(png), -1)
        if im is None: raise SystemExit('text rendering failed: ' + r.stderr[-300:])
        im = im.astype(np.float32)
        for i, k in enumerate(K):
            c = im[i * 260:i * 260 + 260]; x = np.where(c[..., 3].max(0) > 3)[0]
            if not len(x): raise SystemExit(f'text rendered empty: {k}')
            c = c[:, x[0]:x[-1] + 1]
            if k[:2] not in ('n:', 'y:', 'd:'): y = np.where(c[..., 3].max(1) > 3)[0]; c = c[y[0]:y[-1] + 1]
            S[k] = c
    return S
