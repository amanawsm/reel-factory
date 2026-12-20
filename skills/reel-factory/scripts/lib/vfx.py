"""Effects that explain a line. Each takes its scene time, so every frame is repeatable."""
import cv2, numpy as np
W, H = 1080, 1920
eo = lambda x: 1 - (1 - min(max(x, 0), 1)) ** 3
KINDS = 'drain bloom glitch shake flash punch arrow circle count map rays'.split()
SOUND = {'drain': ('whoosh_deep', -12), 'bloom': ('riser_tension', -15), 'glitch': ('glitch_digital', -13), 'shake': ('slam_impact', -9), 'flash': ('camera_click', -12), 'punch': ('whoosh_fast', -13), 'arrow': ('pop_bubble', -11), 'circle': ('whoosh_fast', -15), 'count': ('keyboard_burst', -15), 'map': ('whoosh_deep', -11), 'rays': ('ding_chime', -17)}
LAND = [(60, 25.3), (66.5, 25.2), (67.5, 23.9), (68.8, 23.2), (70.3, 22.9), (69, 22.3), (70, 21.1), (71, 20.7), (72.2, 21.2), (72.6, 22.2), (72.8, 21.1), (72.8, 19), (73.3, 17), (74.1, 14.8), (74.8, 12.9), (75.8, 11.2), (76.3, 9.9), (76.9, 8.6), (77.5, 8.08), (78.2, 8.8), (79, 9.3), (79.3, 10.3), (79.85, 10.3), (79.8, 11.8), (80.3, 13.1), (80.1, 15), (80.8, 15.8), (81.8, 16.3), (82.3, 16.9), (83.3, 17.7), (84.8, 19.2), (86, 19.9), (87, 20.7), (87, 21.5), (88.2, 21.6), (89.5, 21.8), (90.5, 22.3), (91.8, 22.4), (92.3, 20.8), (94, 18.5), (94.4, 16), (97, 16), (110, 16), (110, 45), (60, 45)]
LANKA = [(79.9, 9.75), (80.2, 9.8), (81, 8.9), (81.3, 8.4), (81.85, 7.3), (81.6, 6.5), (80.6, 5.95), (80.1, 6.2), (79.85, 7.2), (79.8, 8.2), (80, 9.2)]
def zoom(f, z, dx=0, dy=0): return cv2.warpAffine(f, np.float32([[z, 0, W / 2 * (1 - z) + dx], [0, z, H / 2 * (1 - z) + dy]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
def grey(f): g = f @ np.array([.114, .587, .299], np.float32); return np.repeat((g * .8)[..., None], 3, 2).astype(np.float32)
def picture(f, L, t, left):
    """Effects on the picture itself."""
    for v in L:
        q = t - v.get('at', 0); k = v['type']; d = v.get('dur', {'drain': .7, 'bloom': .9, 'glitch': .35, 'shake': .45, 'flash': .25, 'punch': .25}.get(k, 1))
        if q < 0: 
            if k == 'bloom': f = grey(f)
            continue
        if k == 'drain': p = eo(q / d); f = f * (1 - p) + grey(f) * p
        elif k == 'bloom' and q < d:
            y = int(H * (1 - eo(q / d))); g = grey(f); g[y:] = f[y:]; f = g; a, b = max(y - 26, 0), min(y + 26, H)
            if b > a: w = np.exp(-((np.arange(a, b) - y) / 9.) ** 2)[:, None, None].astype(np.float32); f[a:b] = f[a:b] * (1 - w) + np.array([120, 235, 255], np.float32) * w
        elif k == 'glitch' and q < d:
            r = np.random.default_rng(int(q * 30) + 7); o = f.copy(); s = int(22 * (1 - q / d)) + 4; o[:, s:, 2] = f[:, :-s, 2]; o[:, :-s, 0] = f[:, s:, 0]
            for _ in range(9): y, h = int(r.integers(0, H - 130)), int(r.integers(20, 120)); o[y:y + h] = np.roll(o[y:y + h], int(r.integers(-90, 90)), 1)
            f = o
        elif k == 'shake' and q < d: a = 26 * (1 - q / d); f = zoom(f, 1.06, a * np.sin(q * 71), a * np.cos(q * 57))
        elif k == 'flash' and q < d: f = f + (255 - f) * (1 - q / d) * .85
        elif k == 'punch': f = zoom(f, 1 + (v.get('zoom', 1.22) - 1) * eo(q / d))
        elif k == 'rays':
            yy, xx = np.mgrid[0:H:8, 0:W:8].astype(np.float32); an = np.arctan2(yy + 60, xx - W * v.get('x', .7)); m = np.clip(np.sin(an * 22 + t * .7) * .5 + np.sin(an * 9 - t * .4) * .5, 0, 1) * np.clip(1 - yy / H * 1.1, 0, 1); m = cv2.resize(m, (W, H))[..., None] * .34 * eo(q / .5); f = f + (np.array([190, 235, 255], np.float32) - f) * m
    return f
def line(f, P, p, col, w):
    """Draw the first part p of a path, with a dark edge so it reads on any picture."""
    n = max(2, int(len(P) * p)); Q = np.int32(P[:n]).reshape(-1, 1, 2); cv2.polylines(f, [Q], False, (20, 20, 20), w + 10, cv2.LINE_AA); cv2.polylines(f, [Q], False, col, w, cv2.LINE_AA); return P[n - 1]
def marks(f, L, t, sp, blit):
    """Arrows, circles, counters and the map, drawn over the picture."""
    Y = (31, 210, 255)
    for v in L:
        q = t - v.get('at', 0); k = v['type']
        if q < 0 or q > v.get('dur', 99): continue
        x, y = W * v.get('x', .5), H * v.get('y', .5); g = sp.get('v:' + str(v.get('text')))
        if k == 'arrow':
            s = -1 if x > W / 2 else 1; u = np.linspace(0, 1, 40)[:, None]; A, C, B = np.array([x + s * 330, y + 330]), np.array([x + s * 330, y + 60]), np.array([x + s * 30, y + 14]); P = (1 - u) ** 2 * A + 2 * u * (1 - u) * C + u ** 2 * B; p = eo(q / .35); e = line(f, P, p, Y, 14)
            if p > .97:
                d = (P[-1] - P[-6]) / np.linalg.norm(P[-1] - P[-6]); n = np.array([-d[1], d[0]])
                for z in (1, -1): line(f, np.linspace(B, B - d * 58 + n * 44 * z, 12), 1, Y, 14)
            if g is not None: blit(f, g, np.clip(A[0], g.shape[1] / 2 + 30, W - g.shape[1] / 2 - 30), A[1] + 70, min(1, 900 / g.shape[1]) * min(1, .3 + eo(q / .25)))
        elif k == 'circle': a = np.linspace(-.4, 6.25, 90); r = v.get('r', .2) * W; line(f, np.stack([x + np.cos(a) * r * (1 + .03 * np.sin(a * 2)), y + np.sin(a) * r * .8], 1), eo(q / .45), Y, 13); g is not None and blit(f, g, x, y + r * .8 + 80, min(1, 900 / g.shape[1]))
        elif k == 'count':
            n = int(round(v.get('from', 0) + (v['to'] - v.get('from', 0)) * eo(q / v.get('run', .8)))); c = [sp['d:' + z] for z in str(n)]; w = 150; z = 2.7 * (1 + .12 * max(0, 1 - abs(q - v.get('run', .8)) / .12))
            for i, s in enumerate(c): blit(f, s, x + (i - (len(c) - 1) / 2) * w, y, z)
            if g is not None: blit(f, g, x, y + 150, min(1, 900 / g.shape[1]))
        elif k == 'map':
            z = v.get('scale', 40); lon, lat = v.get('centre', [83, 16.5]); T = lambda o, a: (W / 2 + (o - lon) * z, H * .42 - (a - lat) * z * 1.04); f[:] = np.array([92, 58, 24], np.float32)
            for S in (LAND, LANKA): Q = np.int32([T(*c) for c in S]).reshape(-1, 1, 2); cv2.fillPoly(f, [Q], (120, 190, 150), cv2.LINE_AA); cv2.polylines(f, [Q], True, (235, 245, 240), 5, cv2.LINE_AA)
            a, b = (np.array(T(*v[i])) for i in ('a', 'b')); u = np.linspace(0, 1, 70)[:, None]; m = (a + b) / 2 + np.array([v.get('bend', 190), 0]); P = (1 - u) ** 2 * a + 2 * u * (1 - u) * m + u ** 2 * b; P = P[::-1] if v.get('back') else P
            e = line(f, P, eo(max(q - .25, 0) / v.get('run', 1.3)), Y, 13)
            for n, c in (('atext', a), ('btext', b)):
                s = sp.get('v:' + str(v.get(n))); cv2.circle(f, (int(c[0]), int(c[1])), 24, (20, 20, 20), -1, cv2.LINE_AA); cv2.circle(f, (int(c[0]), int(c[1])), 16, (40, 60, 235), -1, cv2.LINE_AA)
                if s is not None: blit(f, s, np.clip(c[0], s.shape[1] / 2 + 24, W - s.shape[1] / 2 - 24), c[1] + (-85 if n == 'atext' else 78), .9)
            cv2.circle(f, (int(e[0]), int(e[1])), 22 + int(5 * np.sin(t * 9)), (255, 255, 255), -1, cv2.LINE_AA); cv2.circle(f, (int(e[0]), int(e[1])), 13, (60, 150, 40), -1, cv2.LINE_AA)
    return f
