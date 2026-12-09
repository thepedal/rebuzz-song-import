#!/usr/bin/env python3
"""Buzz 1503 song -> ReBuzz song with Pedal machines, the control template, the naming scheme and PControl_main CCs.

Two steps, with the user in between (ReBuzz has to open the swapped .bmx and save it as .bmxml):

  python3 -I song.py importer <original.bmx> <song> <out_dir>
      Stage 0 (when the user has not made the importer in Buzz): delete the machines in songs/<song>/delete.json
      (the ones the user circles: master section, mixers, MixerCtrl, ...) with their editors, as Buzz does
      (stage1_bmx_swap/make_importer.py). Writes <out_dir>/<original stem>_importer.bmx and importer_report.txt.

  python3 -I song.py swap   <name>_importer.bmx  <out_dir>
      Stage 1. Machine swaps inside the .bmx (stage1_bmx_swap/convert.py), then verify.py.
      Writes <out_dir>/<importer stem>_pedal.bmx and swap_report.txt. -> user opens it in ReBuzz, saves .bmxml.

  python3 -I song.py finish <song> <saved.bmxml> <original.bmx> <out.bmxml> [--steps DIR]
      Stages 2-5 with songs/<song>/*.json:
        sg.json       (optional) SampleGrid 3 -> Pedal DrumGrid (sg2dg.py + verify_sg2dg.py)
        wire.json     control template import + wiring (build_import.py)
        map.json      renames to the naming scheme (rename.py)
        pc.json       MixerCtrl tracks 10-25 of the original -> PControl_main tracks 21-36 (peerctrl_to_pcontrol.py)
        pcpatch.json  (optional) extra PControl_main track edits, e.g. an analogue for an empty CC (pc_patch.py)
      then verify_full.py. A rename whose old name is still referenced by the template's PControl_main (a stale
      assignment on tracks 21-36, e.g. HDist) is done after the CC step, which replaces those tracks.

  python3 -I song.py layout <song> <saved.bmxml> [--write]
      Import the template into a scratch copy and list template machines that land on the song's own machines,
      with the nearest clear spot. --write puts those spots into songs/<song>/wire.json 'positions'.

  python3 -I song.py graph <file.bmxml>      machine graph (tools/graph.py): start every new song with this.

The output's song Name is the out file's stem. Nothing here edits an input file.
"""
import sys, os, json, re, base64, subprocess, tempfile, shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
S1 = os.path.join(ROOT, 'stage1_bmx_swap')
S2 = os.path.join(ROOT, 'stage2_import')
REF = os.path.join(ROOT, 'reference')
TEMPLATE = os.path.join(REF, 'buzz_new_control_template_20261204_043.bmxml')
LAYOUT = os.path.join(REF, 'template_layout.json')
DRUMREF = os.path.join(REF, 'drums_singer_ref.bmxml')


def run(script, *args, quiet=False):
    cmd = [sys.executable, '-I', script, *map(str, args)]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        sys.stderr.write(p.stdout + p.stderr)
        raise SystemExit('failed: %s' % ' '.join(os.path.basename(c) for c in cmd[2:3]))
    if not quiet and p.stdout.strip():
        print('\n'.join('  ' + l for l in p.stdout.rstrip().splitlines()))
    return p.stdout


def song_cfg(song, name):
    p = os.path.join(ROOT, 'songs', song, name)
    return p if os.path.exists(p) else None


def template_pc_names():
    """Machine names referenced by assignments inside the template's PControl_main state."""
    t = open(TEMPLATE, 'rb').read().decode('utf-8-sig')
    m = re.search(r'^      <Library>Pedal Peer Control</Library>\r\n      <Data>([A-Za-z0-9+/=]+)</Data>(?:(?!^    </Machine>).)*?'
                  r'^      <Name>PControl_main</Name>', t, re.M | re.S)
    x = base64.b64decode(m.group(1))[5:].decode('utf-8-sig', 'replace')
    return set(re.findall(r'<MachineName>([^<]+)</MachineName>', x))


def cmd_swap(importer, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(importer))[0]
    out = os.path.join(out_dir, stem + '_pedal.bmx')
    run(os.path.join(S1, 'convert.py'), importer, out, os.path.join(out_dir, 'swap_report.txt'), quiet=True)
    print(run(os.path.join(S1, 'verify.py'), importer, out, quiet=True).strip().splitlines()[-1])
    print(out)


def cmd_importer(original, song, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(original))[0]
    out = os.path.join(out_dir, stem + '_importer.bmx')
    run(os.path.join(S1, 'make_importer.py'), original, out, song_cfg(song, 'delete.json'),
        os.path.join(out_dir, 'importer_report.txt'))
    print(out)


def cmd_finish(song, saved, original, out, steps=None):
    wire, mapf, pc = (song_cfg(song, n) for n in ('wire.json', 'map.json', 'pc.json'))
    sg, patch = song_cfg(song, 'sg.json'), song_cfg(song, 'pcpatch.json')
    assert wire and mapf and pc, 'songs/%s needs wire.json, map.json and pc.json' % song
    work = steps or tempfile.mkdtemp(prefix='rsi_')
    os.makedirs(work, exist_ok=True)
    P = lambda n: os.path.join(work, n)

    # renames that must wait for the CC step
    full = json.load(open(mapf))
    stale = template_pc_names()
    late = {k: v for k, v in full['renames'].items() if re.sub(r'_x0033_', '3', k) in stale or k in stale}
    plan = []
    if sg: plan.append('sg')
    plan += ['import', 'rename', 'cc']
    if late: plan.append('rename_late')
    if patch: plan.append('patch')
    last = plan[-1]
    o = lambda step, n: out if step == last else P(n)

    cur = saved
    if sg:
        print('[sg2dg]')
        run(os.path.join(S2, 'sg2dg.py'), cur, DRUMREF, o('sg', 'step_sg.bmxml'), sg, P('sg2dg_report.txt'))
        run(os.path.join(S2, 'verify_sg2dg.py'), cur, o('sg', 'step_sg.bmxml'), DRUMREF, sg)
        cur = o('sg', 'step_sg.bmxml')
    base = cur
    print('[import]')
    run(os.path.join(S2, 'build_import.py'), cur, TEMPLATE, LAYOUT, P('step_import.bmxml'), wire)
    cur = P('step_import.bmxml')
    print('[rename]')
    m1 = mapf
    if late:
        m1 = P('map_early.json')
        json.dump({'renames': {k: v for k, v in full['renames'].items() if k not in late},
                   'side': {k: v for k, v in full.get('side', {}).items() if k not in late}}, open(m1, 'w'), indent=1)
        print('  deferred until after the CC step (template PControl_main names them):', late)
    run(os.path.join(S2, 'rename.py'), cur, P('step_rename.bmxml'), m1)
    cur = P('step_rename.bmxml')
    print('[cc]')
    run(os.path.join(S2, 'peerctrl_to_pcontrol.py'), original, cur, o('cc', 'step_cc.bmxml'), P('report_cc.md'), pc, quiet=True)
    cur = o('cc', 'step_cc.bmxml')
    if late:
        print('[rename late]')
        m2 = P('map_late.json')
        json.dump({'renames': late, 'side': {k: v for k, v in full.get('side', {}).items() if k in late}}, open(m2, 'w'), indent=1)
        run(os.path.join(S2, 'rename.py'), cur, o('rename_late', 'step_late.bmxml'), m2)
        cur = o('rename_late', 'step_late.bmxml')
    print('[verify]')
    run(os.path.join(S2, 'verify_full.py'), base, cur, mapf, original)
    if patch:
        print('[pc patch]')
        run(os.path.join(S2, 'pc_patch.py'), cur, out, patch)
    print('CC report: %s' % P('report_cc.md'))
    print(out)


def cmd_layout(song, saved, write=False):
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    import overlap
    wire = song_cfg(song, 'wire.json')
    w = json.load(open(wire))
    work = tempfile.mkdtemp(prefix='rsi_layout_')
    w0 = dict(w, positions={})
    json.dump(w0, open(os.path.join(work, 'wire0.json'), 'w'))
    src = saved
    sg = song_cfg(song, 'sg.json')
    if sg:
        src = os.path.join(work, 'sg.bmxml')
        run(os.path.join(S2, 'sg2dg.py'), saved, DRUMREF, src, sg, os.path.join(work, 'sg.txt'), quiet=True)
    imp = os.path.join(work, 'imp.bmxml')
    run(os.path.join(S2, 'build_import.py'), src, TEMPLATE, LAYOUT, imp, os.path.join(work, 'wire0.json'), quiet=True)
    bad, moves = overlap.find_moves(src, imp)
    print('overlapping the song:', bad)
    print('moves:', moves)
    if write:
        w['positions'] = moves
        json.dump(w, open(wire, 'w'), indent=1)
        print('written to', wire)
    shutil.rmtree(work)


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a or a[0] in ('-h', '--help'):
        print(__doc__); raise SystemExit
    if a[0] == 'importer':
        cmd_importer(a[1], a[2], a[3])
    elif a[0] == 'swap':
        cmd_swap(a[1], a[2])
    elif a[0] == 'finish':
        steps = a[a.index('--steps') + 1] if '--steps' in a else None
        cmd_finish(a[1], a[2], a[3], a[4], steps)
    elif a[0] == 'layout':
        cmd_layout(a[1], a[2], '--write' in a)
    elif a[0] == 'graph':
        subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'tools', 'graph.py'), a[1]])
    else:
        raise SystemExit(__doc__)
