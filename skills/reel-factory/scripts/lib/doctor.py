"""Check everything reel-factory needs; with --install, install what is missing. Never touches what works."""
import json, os, shutil, subprocess, sys
from pathlib import Path
from common import *
SKILLS = ROOT / '.claude/skills' if (ROOT / '.claude/skills/reel-factory').exists() else Path.home() / '.claude/skills'
def run(cmd, **k): print('  $', ' '.join(map(str, cmd)), flush=True); return subprocess.run([str(c) for c in cmd], **k).returncode == 0
def has_skill(n): return any((b / n / 'SKILL.md').exists() for b in (SKILLS, Path.home() / '.claude/skills'))
def main(install=False, optional=False):
    Q = json.loads((SKILL / 'requirements.json').read_text()); py = AI / Q['python']['venv'] / 'bin/python'; rows = []; todo = []
    def item(name, ok, need, why, fix=None, manual=None): rows.append((ok, need, name, why, manual)); todo.append((name, need, fix, manual)) if not ok else None
    def skill(n, q):
        def fix():
            if q['from'] == 'bundled': SKILLS.mkdir(parents=True, exist_ok=True); (SKILLS / n).symlink_to(SKILL / 'bundled' / n); return True
            if q.get('to'): repo = Path(q['to']).expanduser()
            else: repo = Path.home() / '.claude/skill-repos' / Path(q['from']).stem
            if not repo.exists():
                repo.parent.mkdir(parents=True, exist_ok=True)
                if not run(['git', 'clone', '-q', q['from'], repo]): return False
                if q.get('commit') and not run(['git', '-C', repo, 'checkout', '-q', q['commit']]): return False
            if q.get('path'): (SKILLS / n).symlink_to(repo / q['path'])
            return run(['/bin/sh', '-c', q['setup']], cwd=repo) if q.get('setup') else True
        return fix
    for n, q in Q['skills'].items(): item(f'skill {n}', has_skill(n), q['need'], q['why'], skill(n, q))
    for n, q in Q['tools'].items():
        ok = bool(shutil.which(n)) or (n == 'agy' and Path(AGY).exists()); fix = None
        if 'brew' in q and shutil.which('brew'): fix = lambda q=q: run(['brew', 'install', q['brew']])
        if 'npm' in q and shutil.which('npm'): fix = lambda q=q: run(['npm', 'install', '-g', q['npm']])
        item(n, ok, q['need'], q['why'], fix, q.get('manual') or f"install {n}")
    item('Google Chrome', Path(CHROME).exists(), True, 'draws Hindi text correctly', None, 'google.com/chrome')
    font = any(Path('/').glob('System/Library/AssetsV2/com_apple_MobileAsset_Font*/*/AssetData/Baloo-Devanagari*')) or any((Path.home() / 'Library/Fonts').glob('Baloo2*'))
    item('font Baloo 2', font, False, 'title and caption font (else Kohinoor is used)', None, 'Font Book: download "Baloo 2"')
    def venv():
        base = shutil.which('python' + Q['python']['version']) or (shutil.which('brew') and run(['brew', 'install', 'python@' + Q['python']['version']]) and shutil.which('python' + Q['python']['version']))
        if not base: return False
        AI.mkdir(parents=True, exist_ok=True); return (py.exists() or run([base, '-m', 'venv', py.parents[1]])) and run([py, '-m', 'pip', 'install', '-q', *Q['python']['packages']])
    item('Python tools', py.exists() and subprocess.run([str(py), '-c', 'import importlib.util as u,sys; sys.exit(any(u.find_spec(m) is None for m in sys.argv[1:]))', *Q['python']['imports']]).returncode == 0, True, 'voice, word timing, drawing', venv)
    for n, q in Q['models'].items():
        p = AI / 'kokoro_models' / n
        def get(p=p, q=q):
            p.parent.mkdir(parents=True, exist_ok=True); t = p.with_suffix('.part')
            if not run(['curl', '-fL', '--retry', '3', '-o', t, q['url']]) or t.stat().st_size != q['bytes']: return False
            t.rename(p); return True
        item(f'model {n}', p.exists() and p.stat().st_size == q['bytes'], True, f"Kokoro voice, {q['bytes'] // 10**6} MB", get)
    item('Whisper model', (Path.home() / '.cache/whisper/large-v3-turbo.pt').exists(), True, 'word timing, 1.6 GB', lambda: run([py, '-c', "import whisper; whisper.load_model('turbo')"]))
    item('sound effects', len(list(SFX.glob('*.wav'))) >= 8, False, 'whooshes and pops (reels still work without)', None, f'put .wav files in {SFX}')
    for ok, need, n, why, _ in rows: print(('ok      ' if ok else 'MISSING ' if need else 'missing ') + f'{n}: {why}' + ('' if need else ' (optional)'))
    if not todo: return print('everything is in place')
    bad = []
    for n, need, fix, manual in todo:
        if not install: continue
        if not need and not optional: continue
        if not fix: bad.append(f'{n}: {manual}'); continue
        print('installing', n, flush=True)
        if not fix(): bad.append(f'{n}: install failed')
    if not install: return print('run: reel.py doctor --install' + (' --optional' if any(not t[1] for t in todo) else ''))
    if bad: sys.exit('do these by hand:\n- ' + '\n- '.join(bad))
    print('done; run doctor again to confirm')
