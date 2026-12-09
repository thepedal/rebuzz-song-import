"""Copy BTDSys PeerCtrl 'MixerCtrl' tracks 10-25 of a Buzz 1503 song into Pedal Peer Control 'PControl_main'
tracks 21-36 (lists 20-35, the window numbers tracks from 1) of its ReBuzz .bmxml.

Usage: python3 -I peerctrl_to_pcontrol.py source.bmx in.bmxml out.bmxml report.md config.json
Native PeerCtrl format: claude/ReBuzz_BMX_NativeToManaged_StateCrash_2026-11-05.md.
"""
import sys, re, struct, base64, math
import os as _os; sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import bmxfull, fv2hv_stage2 as fv2hv

BMX, IN, OUT, REP, CFG = sys.argv[1:6]
SRC_TRACKS = range(10, 26)
DST_FIRST = 20                       # list index of window track 21
PC = 'PControl_main'

# config: {"machines": {"native name": "new name", ...}, "labels": [16 strings]}; Funkyverb targets go through fv2hv
# (Damping -> Damping + Damp Freq, Reverb -> Wet Level, Dry -> Dry Level)
import json
_cfg = json.load(open(CFG))
MACH = {k.encode('latin1'): v for k, v in _cfg['machines'].items()}
LABELS = _cfg['labels']
assert len(LABELS) == 16

rep = []

# ------------------------------------------------------------ native MixerCtrl
s = bmxfull.Song(open(BMX, 'rb').read())
P = {m.name: p for m, p in zip(s.mach, s.para)}
M = {m.name: m for m in s.mach}
mc = M[b'MixerCtrl']
assert mc.dll == b'BTDSys PeerCtrl'
d = mc.data
assert d[0] == 2
o = 2
tracks = []
for t in range(255):
    na = struct.unpack_from('<i', d, o)[0]; o += 4
    asg = []
    for _ in range(na):
        flag, has = d[o], d[o + 1]; o += 2
        mn = pi = grp = None
        if has:
            mn, o = bmxfull.rz(d, o)
            pi, grp = struct.unpack_from('<ii', d, o); o += 8
        tt, npt = struct.unpack_from('<ii', d, o); o += 8
        pts = [struct.unpack_from('<ii', d, o + 8 * j) for j in range(npt)]; o += 8 * npt
        asg.append(dict(mn=mn, pi=pi, grp=grp, tt=tt, pts=pts))
    ch, cc = struct.unpack_from('<ii', d, o); o += 8
    fb, idc, wrap = d[o], d[o + 1], d[o + 2]; o += 3 + 4
    tracks.append(dict(asg=asg, ch=ch, cc=cc, fb=fb, idc=idc, wrap=wrap))
fv2_saved = list(M[b'Funkyverb2'].gv) if b'Funkyverb2' in M else None

# ------------------------------------------------------------ target song
raw = open(IN, 'rb').read()
bom = raw.startswith(b'\xef\xbb\xbf')
txt = (raw[3:] if bom else raw).decode('utf-8')
dec = lambda n: re.sub(r'_x([0-9A-F]{4})_', lambda m: chr(int(m.group(1), 16)), n)

def machine_block(name):
    m = re.search(r'^    <Machine>\r\n      <Library>[^<]*</Library>\r\n(?:(?!^    </Machine>).)*?^      <Name>%s</Name>.*?^    </Machine>\r\n'
                  % re.escape(name), txt, re.M | re.S)
    assert m, name
    return m

def flat_params(block):
    """GetAllParams(): every group but the first (Input), in order: (name, min, max)."""
    groups = re.findall(r'<ParameterGroup>(.*?)</ParameterGroup>', block, re.S)
    out = []
    for g in groups[1:]:
        for p in re.findall(r'<Parameter>(.*?)</Parameter>', g, re.S):
            f = lambda t: re.search(r'<%s>(.*?)</%s>' % (t, t), p, re.S).group(1)
            out.append((dec(f('Name')), int(f('MinValue')), int(f('MaxValue'))))
    return out

FP = {new: flat_params(machine_block(new).group(0)) for new in set(MACH.values())}

def global_count(block):
    groups = re.findall(r'<ParameterGroup>(.*?)</ParameterGroup>', block, re.S)
    return len(re.findall(r'<Parameter>', groups[1])) if len(groups) > 1 and '<Type>Global</Type>' in groups[1] else 0

GC = {new: global_count(machine_block(new).group(0)) for new in set(MACH.values())}

# ------------------------------------------------------------ curve conversion
def native_f(pts, x):
    """Native PeerCtrl curve at input x, as the 0..1 position in the parameter range (Y inverted)."""
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x <= x1 or (x1, y1) == pts[-1]:
            y = y0 if x1 == x0 else y0 + (x - x0) / (x1 - x0) * (y1 - y0)
            return 1 - y / 65535
    return 1 - pts[-1][1] / 65535

def rdp(pts, eps):
    if len(pts) < 3: return pts
    (x0, y0), (x1, y1) = pts[0], pts[-1]
    best, bi = -1, 0
    for i in range(1, len(pts) - 1):
        x, y = pts[i]
        yl = y0 + (x - x0) / (x1 - x0) * (y1 - y0)
        if abs(y - yl) > best: best, bi = abs(y - yl), i
    if best <= eps: return [pts[0], pts[-1]]
    return rdp(pts[:bi + 1], eps)[:-1] + rdp(pts[bi:], eps)

def resample(pts, old_lo, old_hi, conv, new_lo, new_hi, n=1025):
    """Curve for the analogue parameter: each input x gives the value conv(old value) on the new parameter.
    Y is the centre of that value's step in Pedal Peer Control's pval = f*(max+1-min)+min."""
    span = new_hi + 1 - new_lo
    out = []
    for k in range(n):
        x = round(k * 65535 / (n - 1))
        old = native_f(pts, x) * (old_hi - old_lo) + old_lo
        v = conv(old)
        out.append((x, max(0, min(65535, round((v - new_lo + 0.5) / span * 65535)))))
    return rdp(out, 0.25 * 65535 / span), out

def fv_cont(idx, val, key):
    """fv2hv.convert's Damping, Damp Freq and Wet Level formulas without the final rounding, with Funkyverb2's
    other saved values as context (the same context that gave Hverb_02b its saved values)."""
    lowcut, highcut, pre, room, diff, bass, decay, damp, dry, rev = [val if i == idx else v for i, v in enumerate(fv2_saved)]
    if key in ('Damping', 'Damp Freq'):
        assert damp < 201
        T = decay * 0.1
        lnG = math.log(10) * (-3 * 0.77765 * (room + 15) / 115 / T)
        fc = damp * 100.0
        lnH = math.log(1 / math.sqrt(1 + (16000 / fc) ** 2))
        m = max(0.20, lnG / (lnG + 2 * lnH))
        if key == 'Damping':
            return (1 - m) / 0.008
        t = 2 / (1 + 1 / m)
        lnHf = lnG * (1 - t) / (2 * t)
        f = fc * math.sqrt(max(math.exp(-2 * lnHf) - 1, 1e-30))
        return max(0.0, min(100.0, 100 * math.log(f / 1000) / math.log(12)))
    if key == 'Dry Level':                 # tormalescent CC 96: Funkyverb2 Dry
        if dry <= 0:
            return 0.0
        drydb = (dry - 361) * 0.1
        assert drydb <= 0.5001             # above that fv2hv would also lower Wet Level
        return min(100.0, 100 * 10 ** (min(drydb, 0.0) / 20))
    assert key == 'Wet Level'
    drydb = (dry - 361) * 0.1
    assert drydb <= 0.5001          # Funkyverb2: no extra dry gain, so wet is not lowered
    if rev <= 0:
        return 0.0
    return min(100.0, 100 * 10 ** ((rev - 361) * 0.1 / 20))

def fv(idx, val):
    v = list(fv2_saved); v[idx] = int(round(val)); return fv2hv.convert(v)

# ------------------------------------------------------------ build assignments
def asg_xml(machine, pidx, tt, tr, pts):
    pt = ''.join('            <EnvPoint>\n              <X>%d</X>\n              <Y>%d</Y>\n            </EnvPoint>\n' % (x, y) for x, y in pts)
    return ('      <TrackAssignment>\n'
            + ('        <MachineName>%s</MachineName>\n' % machine if machine else '        <MachineName />\n')
            + '        <ParamIndex>%d</ParamIndex>\n        <TargetTrack>%d</TargetTrack>\n' % (pidx, tt)
            + '        <MidiChannel>%d</MidiChannel>\n        <MidiController>%d</MidiController>\n' % (tr['ch'], tr['cc'])
            + '        <MidiFeedback>%s</MidiFeedback>\n        <MidiIncDec>%s</MidiIncDec>\n        <MidiIncDecWrap>%s</MidiIncDecWrap>\n'
              % tuple('true' if v else 'false' for v in (tr['fb'], tr['idc'], tr['wrap']))
            + '        <Mapping>\n' + ('          <Points>\n' + pt + '          </Points>\n' if pts else '          <Points />\n')
            + '        </Mapping>\n      </TrackAssignment>\n')

new_lists = []
for k, t in enumerate(SRC_TRACKS):
    tr = tracks[t]
    items = []
    rep.append('### Track %d (MixerCtrl track %d), ch %d CC %d, value %d' % (DST_FIRST + k + 1, t, tr['ch'], tr['cc'], mc.tv[t][1]))
    for a in tr['asg']:
        inv = [(x, 65535 - y) for x, y in a['pts']]
        if a['mn'] is None:
            items.append(asg_xml('', -1, -1, tr, inv))
            rep.append('- (no machine), curve kept: %s' % inv)
            continue
        assert a['grp'] in (1, 2)
        q = (P[a['mn']].g if a['grp'] == 1 else P[a['mn']].t)[a['pi']]
        new = MACH[a['mn']]
        if a['mn'] != b'Funkyverb2':
            # flat GetAllParams() index: globals, then track parameters; track targets keep their native track
            flat = a['pi'] + (len(P[a['mn']].g) if a['grp'] == 2 else 0)
            tt = a['tt'] if a['grp'] == 2 else -1
            nm, lo, hi = FP[new][flat]
            assert nm == q.name.decode() and (lo, hi) == (q.min, q.max), (new, nm, q.name, lo, hi, q.min, q.max)
            if a['grp'] == 2: assert 0 <= tt < len(M[a['mn']].tv), (new, tt)
            if a['grp'] == 2 and flat < GC[new]:
                # a native track parameter that is a global on the new machine (FSM Philta -> Pedal Bass Filterer,
                # one track): same flat index, no target track
                assert len(M[a['mn']].tv) == 1 and tt == 0, (new, tt)
                tt = -1
            items.append(asg_xml(new, flat, tt, tr, inv))
            rep.append('- %s / %s (%d%s) ← %s: curve %s' % (new, nm, flat, ', track %d' % tt if tt >= 0 else '', a['mn'].decode(), inv))
        elif q.name == b'Damping':
            for pname, key in (('Damping', 'Damping'), ('Damp Freq', 'Damp Freq')):
                pidx = [n for n, *_ in FP[new]].index(pname)
                _, lo, hi = FP[new][pidx]
                pts, full = resample(a['pts'], q.min, q.max, lambda old, key=key: fv_cont(7, old, key), lo, hi)
                items.append(asg_xml(new, pidx, -1, tr, pts))
                rep.append('- %s / %s (%d) ← Funkyverb2 Damping %d..%d, through fv2hv: curve %s' % (
                    new, pname, pidx, int(native_f(a['pts'], 0) * (q.max - q.min) + q.min),
                    int(native_f(a['pts'], 65535) * (q.max - q.min) + q.min), pts))
        elif q.name == b'Reverb':
            pidx = [n for n, *_ in FP[new]].index('Wet Level')
            _, lo, hi = FP[new][pidx]
            pts, full = resample(a['pts'], q.min, q.max, lambda old: fv_cont(9, old, 'Wet Level'), lo, hi)
            items.append(asg_xml(new, pidx, -1, tr, pts))
            rep.append('- %s / Wet Level (%d) ← Funkyverb2 Reverb, through fv2hv: curve %s' % (new, pidx, pts))
        elif q.name == b'Dry':
            pidx = [n for n, *_ in FP[new]].index('Dry Level')
            _, lo, hi = FP[new][pidx]
            pts, full = resample(a['pts'], q.min, q.max, lambda old: fv_cont(8, old, 'Dry Level'), lo, hi)
            items.append(asg_xml(new, pidx, -1, tr, pts))
            rep.append('- %s / Dry Level (%d) ← Funkyverb2 Dry, through fv2hv: curve %s' % (new, pidx, pts))
        else:
            raise SystemExit('no analogue for Funkyverb2 %s' % q.name)
    new_lists.append('    <ArrayOfTrackAssignment>\n' + ''.join(items) + '    </ArrayOfTrackAssignment>\n' if items
                     else '    <ArrayOfTrackAssignment />\n')

# ------------------------------------------------------------ write into PControl_main
mb = machine_block(PC)
blk = mb.group(0)
dm = re.search(r'(<Data>)([A-Za-z0-9+/=]+)(</Data>)', blk)
st = base64.b64decode(dm.group(2))
assert st[0] == 2 and struct.unpack_from('<I', st, 1)[0] == len(st) - 5
xb = st[5:]
xbom = xb.startswith(b'\xef\xbb\xbf')
x = (xb[3:] if xbom else xb).decode('utf-8')
crlf = '\r\n' in x
if crlf:
    assert x.count('\r\n') == x.count('\n') and x.count('\r') == x.count('\n')
    x = x.replace('\r\n', '\n')

a0 = x.index('  <TrackAssignments>\n') + len('  <TrackAssignments>\n'); a1 = x.index('  </TrackAssignments>\n')
lists = re.findall(r'    <ArrayOfTrackAssignment />\n|    <ArrayOfTrackAssignment>\n.*?    </ArrayOfTrackAssignment>\n', x[a0:a1], re.S)
assert ''.join(lists) == x[a0:a1] and len(lists) == 64
old = lists[DST_FIRST:DST_FIRST + 16]
rep.insert(0, '## Replaced in PControl_main (lists %d-%d)\n' % (DST_FIRST, DST_FIRST + 15) + '\n'.join(
    '- track %d: %s' % (DST_FIRST + i + 1, '; '.join('%s p%s CC%s' % mm for mm in re.findall(
        r'<MachineName>(.*?)</MachineName>\s*<ParamIndex>(\d+)</ParamIndex>.*?<MidiController>(-?\d+)</MidiController>', l, re.S)) or 'empty')
    for i, l in enumerate(old)) + '\n')
lists[DST_FIRST:DST_FIRST + 16] = new_lists
x = x[:a0] + ''.join(lists) + x[a1:]

def set_list(x, tag, idx_vals, fmt):
    a = x.index('  <%s>\n' % tag); b = x.index('  </%s>\n' % tag)
    body = x[a:b]
    items = re.findall(r'    <(?:int|string)[^\n]*\n', body)
    for i, v in idx_vals: items[i] = fmt(v)
    return x[:a] + '  <%s>\n' % tag + ''.join(items) + x[b:]

vals = [(DST_FIRST + k, mc.tv[t][1]) for k, t in enumerate(SRC_TRACKS)]
x = set_list(x, 'SavedTrackValues', vals, lambda v: '    <int>%d</int>\n' % v)
x = set_list(x, 'TrackLabels', [(DST_FIRST + k, l) for k, l in enumerate(LABELS)], lambda v: '    <string>%s</string>\n' % v)

if crlf:
    x = x.replace('\n', '\r\n')
nx = (b'\xef\xbb\xbf' if xbom else b'') + x.encode('utf-8')
nst = b'\x02' + struct.pack('<I', len(nx)) + nx
blk2 = blk[:dm.start(2)] + base64.b64encode(nst).decode() + blk[dm.end(2):]

# machine's own Track 'Value' parameter, tracks 20-35
g = re.search(r'<Name>Value</Name>', blk2)
vs = blk2.rindex('<Values>', 0, g.start()); ve = blk2.index('</Values>', vs)
seg = blk2[vs:ve]
for tk, v in vals:
    seg, n = re.subn(r'(<Track>%d</Track>\s*<Value>)\d+(</Value>)' % tk, r'\g<1>%d\2' % v, seg)
    assert n == 1, tk
blk2 = blk2[:vs] + seg + blk2[ve:]

txt = txt[:mb.start()] + blk2 + txt[mb.end():]
name = OUT.rsplit('/', 1)[-1].rsplit('.', 1)[0]
txt = re.sub(r'(<ReBuzzSong [^>]*? Name=")[^"]*(")', lambda m: m.group(1) + name + m.group(2), txt, count=1)
open(OUT, 'wb').write((b'\xef\xbb\xbf' if bom else b'') + txt.encode('utf-8'))
open(REP, 'w').write('\n'.join(rep) + '\n')
print('\n'.join(rep))
