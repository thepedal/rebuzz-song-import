"""End-to-end check of a full-treatment output against the user's input and the Buzz original.
Usage: python3 -I verify_full.py input.bmxml output.bmxml map.json original.bmx"""
import sys, re, base64, struct, copy, json
import os as _os; sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import xml.etree.ElementTree as ET, bmxfull, fv2hv_stage2 as fv2hv, peerctl_native
from lib import machines, conns, params
IN, OUT, MAP, BMX = sys.argv[1:5]
dec = lambda n: re.sub(r'_x([0-9A-F]{4})_', lambda m: chr(int(m.group(1), 16)), n)
def nt(e):
    c = copy.deepcopy(e); c.tail = None; return ET.tostring(c)
orig = ET.parse(IN).getroot(); out = ET.parse(OUT).getroot()
REN = json.load(open(MAP))['renames']; R = lambda n: REN.get(n, n)
om = machines(out); N = {m['name'] for m in om}; errs = []
for m in om:
    if m['ed'] and m['ed'] not in N: errs.append('editor ' + m['name'])
for c in conns(out):
    if c['src'] not in N or c['dst'] not in N: errs.append('conn %s->%s' % (c['src'], c['dst']))
if len({(c['src'], c['dst']) for c in conns(out)}) != len(conns(out)): errs.append('dup pair')
for s in out.find('Sequences'):
    if s.findtext('Machine') not in N: errs.append('seq')
for m in om:
    for pc in m['el'].iter('PatternColumn'):
        if pc.findtext('Machine') != m['name']: errs.append('patcol ' + m['name']); break
b = base64.b64decode([x for x in out.find('SubSenctions') if x.findtext('Name') == 'ModernSequenceEditor'][0].findtext('Data'))
n = struct.unpack_from('<i', b, 20)[0]
if not (n == len(out.find('Sequences')) and len(b) == 24 + 8 * n): errs.append('MSE')
print('reference errors:', errs)
OM = {R(m['name']): m for m in machines(orig)}; XM = {m['name']: m for m in om}
inv = {dec(v).encode(): dec(k).encode() for k, v in REN.items()}
odst = {R(c['dst']) for c in conns(orig)}
newdst = {c['dst'] for c in conns(out)} - odst
changed = []
for nme, m in OM.items():
    y = XM[nme]['el']
    for cx in m['el']:
        cy = y.find(cx.tag)
        if cx.tag == 'Name': continue
        if cx.tag == 'Data':
            if cx.text != cy.text:
                bx, by = base64.b64decode(cx.text), base64.b64decode(cy.text)
                back = re.sub(rb'(?<=[\x00\xff])(' + b'|'.join(map(re.escape, inv)) + rb')(?=\x00)', lambda q: inv[q.group(1)], by)
                if back[:2] == b'\xff\x01': back = back[:2] + struct.pack('<I', len(back)) + back[6:]
                if back != bx: changed.append((nme, 'Data'))
            continue
        a_, b_ = nt(cx), nt(cy)
        if cx.tag == 'Patterns': a_ = re.sub(rb'<Machine>([^<]*)</Machine>', lambda q: b'<Machine>' + R(q.group(1).decode()).encode() + b'</Machine>', a_)
        if cx.tag == 'EditorMachine': a_ = re.sub(rb'>([^<]*)<', lambda q: b'>' + R(q.group(1).decode()).encode() + b'<', a_)
        if cx.tag == 'ParameterGroups' and nme in newdst:
            a_ = re.sub(rb'<ParameterGroup>.*?</ParameterGroup>', b'', a_, count=1, flags=re.S)
            b_ = re.sub(rb'<ParameterGroup>.*?</ParameterGroup>', b'', b_, count=1, flags=re.S)
        if a_ != b_: changed.append((nme, cx.tag))
print('original machines changed beyond rename / new input rows:', changed)
oc = [(R(c['src']), R(c['dst']), c['amp'], c['pan'], c['dc']) for c in conns(orig)]
xc = [(c['src'], c['dst'], c['amp'], c['pan'], c['dc']) for c in conns(out)]
print('original connections kept in order:', xc[:len(oc)] == oc, '| added:', len(xc) - len(oc))
nts = len(out.find('Sequences')) - len(orig.find('Sequences'))
print('original sequences kept:', [(R(s.findtext('Machine')), [nt(e) for e in s.find('Events')]) for s in orig.find('Sequences')] ==
      [(s.findtext('Machine'), [nt(e) for e in s.find('Events')]) for s in out.find('Sequences')][nts:])
for t in ['LoopStart', 'LoopEnd', 'SongEnd', 'InfoText']: assert orig.findtext(t) == out.findtext(t), t
print('waves identical:', nt(orig.find('Waves')) == nt(out.find('Waves')), '| root', out.attrib['Name'])
s = bmxfull.Song(open(BMX, 'rb').read())
P = {m.name: p for m, p in zip(s.mach, s.para)}; M = {m.name: m for m in s.mach}
fvs = list(M[b'Funkyverb2'].gv) if b'Funkyverb2' in M else None
T = peerctl_native.decode(M[b'MixerCtrl'].data); pb, _ = params(XM['PControl_main']['el'])
st = base64.b64decode(XM['PControl_main']['el'].findtext('Data')); X = ET.fromstring(st[5:].decode('utf-8-sig'))
def ev(pts, pos):
    if len(pts) < 2: return pos
    p = 0
    while p < len(pts) - 2 and pts[p + 1][0] <= pos: p += 1
    (x0, y0), (x1, y1) = pts[p], pts[p + 1]
    return y0 if x1 == x0 else y0 + (pos - x0) / (x1 - x0) * (y1 - y0)
def native(pts, x, lo, hi):
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x <= x1 or (x1, y1) == pts[-1]:
            y = y0 if x1 == x0 else y0 + (x - x0) / (x1 - x0) * (y1 - y0); return (1 - y / 65535) * (hi - lo) + lo
HV = {2: 'Damping', 14: 'Damp Freq', 9: 'Wet Level', 10: 'Dry Level'}; worst = {}
for k, t in enumerate(range(10, 26)):
    tr = T[t]; newas = list(X.find('TrackAssignments')[20 + k]); ni = 0
    assert int([i.text for i in X.find('SavedTrackValues')][20 + k]) == M[b'MixerCtrl'].tv[t][1] == int(pb[('Track', 'Value', str(20 + k))])
    for a_ in tr['asg']:
        if a_['mn'] == b'Funkyverb2':
            q = P[b'Funkyverb2'].g[a_['pi']]
            for pidx in {b'Damping': [2, 14], b'Reverb': [9], b'Dry': [10]}[q.name]:
                na = newas[ni]; ni += 1; pts = [(int(e.findtext('X')), int(e.findtext('Y'))) for e in na.find('Mapping').find('Points')]
                for cc in range(128):
                    v01 = cc / 127; old = native(a_['pts'], v01 * 65535, q.min, q.max); fvv = list(fvs); fvv[a_['pi']] = int(old)
                    w = fv2hv.convert(fvv)[HV[pidx]]; g = max(0, min(100, int(ev(pts, v01 * 65535) / 65535 * 101)))
                    worst[(t, HV[pidx])] = max(worst.get((t, HV[pidx]), 0), abs(g - w))
        else:
            na = newas[ni]; ni += 1
            assert (int(na.findtext('MidiChannel')), int(na.findtext('MidiController'))) == (tr['ch'], tr['cc'])
            if a_['mn'] is None: continue
            q = (P[a_['mn']].g if a_['grp'] == 1 else P[a_['mn']].t)[a_['pi']]; pts = [(int(e.findtext('X')), int(e.findtext('Y'))) for e in na.find('Mapping').find('Points')]
            flat = a_['pi'] + (len(P[a_['mn']].g) if a_['grp'] == 2 else 0)
            # a native track parameter that is a global on the new machine (Philta -> Bass Filterer): no target track
            want_tt = -1 if a_['grp'] == 1 or M[a_['mn']].dll in (b'FSM Philta (Stereo)', b'FSM Philta') else a_['tt']
            assert int(na.findtext('ParamIndex')) == flat and int(na.findtext('TargetTrack')) == want_tt
            for cc in range(128):
                v01 = cc / 127; w = int(native(a_['pts'], v01 * 65535, q.min, q.max))
                g = max(q.min, min(q.max, int(ev(pts, v01 * 65535) / 65535 * (q.max + 1 - q.min) + q.min)))
                worst[(t, q.name.decode())] = max(worst.get((t, q.name.decode()), 0), abs(g - w))
    assert ni == len(newas)
dfw = [v for k_, v in worst.items() if k_[1] == 'Damp Freq']
print('CC sim: %d assignments, max diff %d%s' % (len(worst), max(v for k_, v in worst.items() if k_[1] != 'Damp Freq'),
      (' (Damp Freq %d)' % max(dfw)) if dfw else ''))
