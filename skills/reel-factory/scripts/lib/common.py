"""Shared paths and helpers. Override any path with an environment variable."""
import json, os, subprocess, sys
from pathlib import Path
SKILL = Path(__file__).resolve().parents[2]
def project():
    """The project folder: REEL_ROOT, or the nearest folder upwards that has a Library or a .claude folder, or this one."""
    if os.environ.get('REEL_ROOT'): return Path(os.environ['REEL_ROOT']).expanduser()
    here = Path.cwd().resolve(); up = [d for d in (here, *here.parents) if d != Path.home()]
    return next((d for d in up if (d / 'Library/footage.json').exists()), next((d for d in up if (d / '.claude').is_dir()), here))
ROOT = project()
LIB = ROOT / 'Library'
REELS = ROOT / 'Reels'
OUT = ROOT / 'Outputs'
os.environ.setdefault('PY_EDIT_ROOT', str(ROOT))                          # used by footage.py
AI = Path(os.environ.get('AI_EDIT', Path.home() / 'Movies/AI Edit'))  # Kokoro, sfx
SFX = AI / 'sfx'
FX = Path.home() / '.claude/skills/effects'
AGY = os.environ.get('AGY', str(Path.home() / '.gemini/bin/agy'))
CHROME = os.environ.get('CHROME', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
WHISPER = os.environ.get('WHISPER_MODEL', 'turbo')

PROFILE = {'brand': '', 'spoken': '', 'user': 'the user', 'dashboard': '', 'voice': 'kokoro'}   # yours: Library/profile.json
try: PROFILE.update(json.loads((LIB / 'profile.json').read_text()))
except FileNotFoundError: pass

def sh(cmd, **k):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **k)
    if r.returncode: sys.exit(f'FAILED {Path(str(cmd[0])).name}: ' + (r.stderr or r.stdout)[-600:])
    return r
def footage():
    d = json.load(open(LIB / 'footage.json')); c = d.get('clips', d)
    c = list(c.values()) if isinstance(c, dict) else c
    return {x['id']: x for x in c}
def clip(cid):
    f = footage(); m = [k for k in f if k.startswith(cid)]
    if len(m) != 1: sys.exit(f'clip id {cid!r}: {len(m)} matches. Run: reel.py find "<words>"')
    return f[m[0]]
def ask_ai(prompt, images=(), schema=None, timeout=150):
    """Text/vision helper that costs no Claude tokens. Default provider: Antigravity (Gemini).
    To switch (Muse, FreeLLMAPI, a local model), set REEL_AI_CMD to a command that reads
    {"prompt","images","schema"} as JSON on stdin and prints the answer."""
    alt = os.environ.get('REEL_AI_CMD')
    if alt:
        return sh(['/bin/sh', '-c', alt], input=json.dumps(dict(prompt=prompt, images=[str(i) for i in images], schema=schema)), timeout=timeout).stdout.strip()
    if images: prompt = 'Look at these image files: ' + ', '.join(map(str, images)) + '\n' + prompt
    prompt += '\nDo not create or edit any files. Reply with only the answer.'
    if schema: prompt += '\nReply with only JSON matching this schema: ' + json.dumps(schema)
    return sh([AGY, '-p', prompt, '--print-timeout', f'{timeout}s'], timeout=timeout + 30).stdout.strip()
def as_json(s):
    """First complete JSON value in an answer; text before or after it is ignored."""
    for i, ch in enumerate(s):
        if ch in '{[':
            try: return json.JSONDecoder().raw_decode(s[i:])[0]
            except ValueError: continue
    raise ValueError('no JSON in answer: ' + s[:200])
