"""Independent check of sg2dg.py output.
usage: python3 -I verify_sg2dg.py in.bmxml out.bmxml drums_singer_ref.bmxml config.json"""
import sys, re, json, base64, struct, copy
import os as _os; sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import mpe
import xml.etree.ElementTree as ET
from lib import machines, conns, params
IN, OUT, REF, CFG = sys.argv[1:5]
MAP = json.load(open(CFG))['machines']
a = ET.parse(IN).getroot(); b = ET.parse(OUT).getroot(); r = ET.parse(REF).getroot()
A = {m['name']: m for m in machines(a)}; B = {m['name']: m for m in machines(b)}
R = [m for m in machines(r) if m['lib'] == 'Pedal DrumGrid'][0]
RN = lambda n: MAP.get(n, n)
def nt(e):
    c = copy.deepcopy(e); c.tail = None; return ET.tostring(c)
errs = []
# 1. everything outside the converted machines and their editors unchanged
eds = {A[s]['ed'] for s in MAP}
assert [RN(m['name']) for m in machines(a)] == [m['name'] for m in machines(b)]
for m in machines(a):
    if m['name'] in MAP or m['name'] in eds: continue
    if nt(m['el']) != nt(B[m['name']]['el']): errs.append('changed: ' + m['name'])
ca = [(RN(c['src']), RN(c['dst']), c['amp'], c['pan'], c['sc'], c['dc']) for c in conns(a)]
cb = [(c['src'], c['dst'], c['amp'], c['pan'], c['sc'], c['dc']) for c in conns(b)]
if ca != cb: errs.append('connections differ beyond the rename')
sa = [(RN(s.findtext('Machine')), [nt(e) for e in s.find('Events')]) for s in a.find('Sequences')]
sb = [(s.findtext('Machine'), [nt(e) for e in s.find('Events')]) for s in b.find('Sequences')]
if sa != sb: errs.append('sequences differ beyond the rename')
for t in ('Waves', 'SubSenctions', 'LoopStart', 'LoopEnd', 'SongEnd', 'InfoText'):
    if nt(a.find(t)) != nt(b.find(t)): errs.append('changed: ' + t)
print('outside the converted machines:', errs or 'unchanged')
# 2. reference editor codec sanity
refpats = mpe.decode(base64.b64decode([m for m in machines(r) if m['name'] == R['ed']][0]['el'].findtext('Data')))
order = [(x['ci'], x['tr']) for x in refpats[0]['recs']]
RG = [(g.findtext('Type'), [p.findtext('Name') for p in g.find('Parameters')]) for g in R['el'].find('ParameterGroups')]
waves = {int(w.findtext('Index')): w.findtext('Name') for w in b.find('Waves')}
for sg, dg in MAP.items():
    sm, dm = A[sg], B[dg]
    e2 = []
    # block: same element list and parameter layout as the reference, values within range
    if [c.tag for c in dm['el']] != [c.tag for c in R['el']]: e2.append('element order')
    if [(g.findtext('Type'), [p.findtext('Name') for p in g.find('Parameters')]) for g in dm['el'].find('ParameterGroups')] != RG: e2.append('parameter layout')
    for g in dm['el'].find('ParameterGroups'):
        for p in g.find('Parameters'):
            lo, hi = int(p.findtext('MinValue')), int(p.findtext('MaxValue'))
            for v in p.find('Values'):
                if not lo <= int(v.findtext('Value')) <= hi: e2.append('value out of range ' + p.findtext('Name'))
    for f in ('X', 'Y', 'EditorMachine'):
        if dm['el'].findtext(f) != sm['el'].findtext(f): e2.append(f)
    # state
    st = base64.b64decode(dm['el'].findtext('Data'))
    assert st[0] == 2 and struct.unpack_from('<i', st, 1)[0] == len(st) - 5
    x = ET.fromstring(st[5:].decode('utf-8-sig')); sb_ = base64.b64decode(x.text)
    o = 0; magic, ver = struct.unpack_from('<IB', sb_, o); o += 5
    pl = struct.unpack_from('<H', sb_, o)[0]; o += 2 + pl; flags, form, n = sb_[o], sb_[o + 1], sb_[o + 2]; o += 3
    assert magic == 0x44475250 and ver == 8 and flags == 0 and form == 0 and n == 16
    lanes = []
    for t in range(16):
        kind = sb_[o]; ln = struct.unpack_from('<H', sb_, o + 1)[0]; nm = sb_[o + 3:o + 3 + ln].decode(); o += 3 + ln
        choke = struct.unpack_from('<i', sb_, o)[0]; o += 4; wi = None
        if kind == 1: wi = struct.unpack_from('<i', sb_, o)[0]; o += 4
        lanes.append((kind, nm, choke, wi))
    outs = list(sb_[o:o + 16]); o += 16
    assert o == len(sb_)
    sd, _ = params(sm['el'])
    fw = int(sd[('Global', 'First_x0020_Wave', '0')])
    for t, (kind, nm, choke, wi) in enumerate(lanes):
        grp = int(sd[('Track', 'Group', str(t))])
        if kind == 1:
            if wi != fw + t or waves.get(wi - 1) != nm: e2.append('lane %d wave' % t)
        if 1 <= grp <= 8 and outs[t] != grp: e2.append('lane %d bus' % t)
        if choke: e2.append('choke')
    # patterns
    sp = mpe.decode(base64.b64decode(A[sm['ed']]['el'].findtext('Data')))
    dp = mpe.decode(base64.b64decode(B[dm['ed']]['el'].findtext('Data')))
    if [(p['name'], p['beats'], p['rpb']) for p in sp] != [(p['name'], p['beats'], p['rpb']) for p in dp]: e2.append('pattern list')
    if [(p.findtext('Name'), p.findtext('Length')) for p in sm['el'].find('Patterns')] != [(p.findtext('Name'), p.findtext('Length')) for p in dm['el'].find('Patterns')]: e2.append('PatternCore list')
    sgnames = [p.findtext('Name') for g in list(sm['el'].find('ParameterGroups'))[1:] for p in g.find('Parameters')]
    ng = len(list(sm['el'].find('ParameterGroups'))[1].find('Parameters'))
    added = 0; hits = 0
    for P, Q in zip(sp, dp):
        if [(x['ci'], x['tr']) for x in Q['recs']] != order: e2.append('record order ' + P['name'].decode())
        if any(x['m'] != dg.encode() or x['tail'] != [Q['rpb']] * Q['beats'] for x in Q['recs']): e2.append('record fields')
        rows = Q['beats'] * Q['rpb']
        sgh = set()
        for x in P['recs']:
            nm = sgnames[x['ci']]
            if x['ci'] < 16 and nm.startswith('Trigger'):
                sgh |= {(pos // 240, x['ci']) for pos, v in x['ev'] if v == 1}
        dgh = set()
        for x in Q['recs']:
            if x['ci'] < 16: dgh |= {(pos // 240, x['ci']) for pos, v in x['ev']}
            for pos, v in x['ev']:
                if pos % 240 or not 0 <= pos // 240 < rows: e2.append('event position')
        if not sgh <= dgh: e2.append('missing hits in ' + P['name'].decode())
        hits += len(sgh); added += len(dgh - sgh)
        # every lane with a sample has a Velocity at row 0
        for t in range(16):
            if lanes[t][0] == 1:
                vr = [x for x in Q['recs'] if x['ci'] == 29 and x['tr'] == t][0]
                if not vr['ev'] or vr['ev'][0][0] != 0: e2.append('no row-0 velocity lane %d' % t)
        # every added hit is a roll hit: lane has an 02 at an earlier row in this pattern (SG side)
        for (row, t) in dgh - sgh:
            c = [x for x in P['recs'] if x['ci'] >= ng and sgnames[x['ci']] == 'Command_x0020_1' and x['tr'] == t]
            if not c or not any(pos // 240 < row and v == 2 for pos, v in c[0]['ev']): e2.append('unexplained hit')
    print('%s -> %s: %d SG hits all present, %d roll hits added, %s' % (sg, dg, hits, added, e2 or 'OK'))
    errs += e2
print('RESULT:', 'OK' if not errs else errs)
