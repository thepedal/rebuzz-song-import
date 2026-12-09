"""Re-run the pipeline on the songs converted so far and compare md5s with tests/expected.json.

usage: python3 -I tests/regress.py <dir with the input files> [song ...]
Inputs are matched by md5, so any file names work (the song files are too big for the repo; keep a copy).
Exit status 1 if anything differs. A difference after an intended script change is fine: update expected.json.
"""
import sys, os, json, hashlib, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E = json.load(open(os.path.join(ROOT, 'tests', 'expected.json')))
md5 = lambda p: hashlib.md5(open(p, 'rb').read()).hexdigest()

src = sys.argv[1]; only = set(sys.argv[2:])
by = {}
for dp, _, fs in os.walk(src):
    for f in fs:
        if f.endswith(('.bmx', '.bmxml')):
            p = os.path.join(dp, f); by.setdefault(md5(p), p)
tmp = tempfile.mkdtemp(prefix='rsi_regress_')
bad = 0


def song_py(*a):
    p = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'song.py'), *a], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


sys.path.insert(0, os.path.join(ROOT, 'stage1_bmx_swap'))
import bmx
for s, e in E.get('importer', {}).items():
    if s.startswith('_') or (only and s not in only): continue
    if e['original'] not in by or e['buzz_importer'] not in by: print('import %-10s skipped (inputs not found)' % s); continue
    d = os.path.join(tmp, 'imp_' + s)
    rc, log = song_py('importer', by[e['original']], s, d)
    outs = [f for f in os.listdir(d) if f.endswith('_importer.bmx')] if os.path.isdir(d) else []
    if rc or not outs:
        bad += 1; print('import %-10s FAILED\n%s' % (s, log)); continue
    A = bmx.load(os.path.join(d, outs[0])); B = bmx.load(by[e['buzz_importer']])
    diff = [k for k in e['same'] if A.sec[k] != B.sec[k]]
    mach = [m.name for m in A.mach] == [m.name for m in B.mach]
    ok = not diff and mach; bad += not ok
    print('import %-10s %s' % (s, 'OK (sections match Buzz)' if ok else 'DIFFERS: %s machines-same=%s' % (diff, mach)))

for s, e in E['stage1'].items():
    if only and s not in only: continue
    if e['importer'] not in by: print('stage1 %-10s skipped (importer not found)' % s); continue
    d = os.path.join(tmp, 's1_' + s)
    rc, log = song_py('swap', by[e['importer']], d)
    outs = [f for f in os.listdir(d) if f.endswith('_pedal.bmx')] if os.path.isdir(d) else []
    got = md5(os.path.join(d, outs[0])) if rc == 0 and outs else None
    ok = got == e['out']; bad += not ok
    print('stage1 %-10s %s' % (s, 'OK' if ok else 'DIFFERS (%s)\n%s' % (got, log)))

for s, e in E['finish'].items():
    if only and s not in only: continue
    if e['saved'] not in by or e['original'] not in by: print('finish %-10s skipped (inputs not found)' % s); continue
    out = os.path.join(tmp, e['name'] + '.bmxml')
    rc, log = song_py('finish', s, by[e['saved']], by[e['original']], out, '--steps', os.path.join(tmp, 'steps_' + s))
    got = md5(out) if rc == 0 else None
    ok = got == e['out']; bad += not ok
    print('finish %-10s %s' % (s, 'OK' if ok else 'DIFFERS (%s)\n%s' % (got, log[-3000:])))

for s, e in E.get('patch', {}).items():
    if only and s not in only: continue
    if e['in'] not in by: print('patch  %-10s skipped (input not found)' % s); continue
    out = os.path.join(tmp, e['name'] + '.bmxml')
    p = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'stage2_import', 'pc_patch.py'), by[e['in']], out,
                        os.path.join(ROOT, e['cfg'])], capture_output=True, text=True)
    got = md5(out) if p.returncode == 0 else None
    ok = got == e['out']; bad += not ok
    print('patch  %-10s %s' % (s, 'OK' if ok else 'DIFFERS (%s)\n%s' % (got, p.stdout + p.stderr)))

print('scratch:', tmp)
raise SystemExit(1 if bad else 0)
