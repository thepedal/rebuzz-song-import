"""Qsamo, ld gate, Funkyverb, Doof, Enceladus, dt_blockfx, Hyperion, Joachims Compressor, Intoxicat Genre, FSM Philta -> Pedal machines, inside the .bmx.
usage: convert.py in.bmx out.bmx report.txt"""
import sys, struct, re, math
import os as _os; sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
PEDAL_SRC = _os.environ.get('PEDAL_SRC', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'reference', 'pedal_src'))
import bmx, fv2hv, jz2pc, patt
from bmx import Param

SRC, DST, REP = sys.argv[1:4]
s = bmx.load(SRC)
assert s.build() == s.raw
up = fv2hv.up


def decls(path):
    """ParameterDecl list of a managed machine source, in declaration order."""
    t = open(path, encoding='utf-8-sig').read()
    out = []
    for m in re.finditer(r'\[ParameterDecl\((.*?)\)\]\s*public', t, re.S):
        a = m.group(1)
        g = lambda k: int(re.search(r'\b%s\s*=\s*(-?\d+)' % k, a).group(1))
        name = re.search(r'\bName\s*=\s*"([^"]*)"', a).group(1)
        out.append((name, g('MinValue'), g('MaxValue'), g('DefValue')))
    return out


def mkparams(lst):
    ps = []
    for name, mn, mx, df in lst:
        if mx <= 254:
            ps.append(Param(2, name.encode(), mn, mx, 255, 2, df))
        else:
            ps.append(Param(3, name.encode(), mn, mx, 65535, 2, df))
    return ps


GATE = decls(_os.path.join(PEDAL_SRC, 'PedalGate.cs'))
HALL = decls(_os.path.join(PEDAL_SRC, 'PedalHallverb.cs'))
assert [d[0] for d in GATE] == ['Threshold', 'Hysteresis', 'Attack ms', 'Hold ms', 'Release ms', 'Range dB',
                                'Detection', 'Lookahead ms', 'Bypass'], GATE
assert len(HALL) == 20, HALL
BAND30 = decls(_os.path.join(PEDAL_SRC, 'Pedal30Band.cs'))
assert len(BAND30) == 34, BAND30
COMP = decls(_os.path.join(PEDAL_SRC, 'PedalComp.cs'))
assert [d[0] for d in COMP] == ['Threshold', 'Ratio', 'Knee', 'Attack', 'Release', 'Makeup Gain', 'Auto Makeup',
                                'Wet/Dry', 'Lookahead', 'Detection'], COMP


def f32s(v):
    for p in range(1, 10):
        t = '%.*g' % (p, v)
        if struct.unpack('<f', struct.pack('<f', float(t)))[0] == v:
            break
    if 'e' in t:
        t = repr(float(t))
    if t.endswith('.0'):
        t = t[:-2]
    return t


def kstate(data, attrs):
    o = 0
    ver, n = struct.unpack_from('<ii', data, o); o += 8
    assert ver == 2 and n == 6
    envs = []
    for _ in range(6):
        cnt = struct.unpack_from('<i', data, o)[0]; o += 4
        runs = []; tot = 0
        while tot < cnt:
            ln, v = struct.unpack_from('<if', data, o); o += 8
            tot += ln
            if ln:
                runs.append((ln, v))
        assert tot == cnt == 1536, (tot, cnt)
        envs.append(None if all(v == 0 for ln, v in runs) else ';'.join('%d:%s' % (ln, f32s(v)) for ln, v in runs))
    mat = list(struct.unpack_from('<24i', data, o)); o += 96
    assert o == len(data) and len(attrs) == 31
    L = ['<?xml version="1.0" encoding="utf-8"?>',
         '<KsamoidState xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:xsd="http://www.w3.org/2001/XMLSchema">',
         '  <Matrix>']
    L += ['    <int>%d</int>' % v for v in mat] + ['  </Matrix>', '  <Envelopes>']
    L += ['    <string xsi:nil="true" />' if e is None else '    <string>%s</string>' % e for e in envs]
    L += ['  </Envelopes>', '  <Attributes>']
    L += ['    <int>%d</int>' % v for a, v in attrs] + ['  </Attributes>', '</KsamoidState>']
    x = b'\xef\xbb\xbf' + '\r\n'.join(L).encode()
    return b'\x02' + struct.pack('<i', len(x)) + x, envs, mat


KATTR = [b'Polyphony', b'Linear Velocity', b'Pitch Wheel Range Up', b'Pitch Wheel Range Down', b'Enable Filter']
KDEF = [16, 0, 2, 2, 1, 0, 1, 1, 5, 0, 0, 1, 0, 1, 1, 1, 0, 0, 0] + [12000] * 12

FILTERER = [(b'Cutoff', 0, 240, 120), (b'Resonance', 0, 240, 120), (b'Filter', 0, 7, 6), (b'LFO rate', 0, 254, 30),
            (b'LFO mod', 0, 240, 60), (b'LFO Shape', 0, 16, 0), (b'Inertia', 0, 60, 10), (b'Set phase', 0, 127, 0),
            (b'Thev factor', 0, 20, 0), (b'Channels', 0, 1, 0)]
patt_tracks0 = []
C = patt.conns(s)
MCOLS = patt.master_cols(s)
PW, pend, plen = patt.walk(s, MCOLS)
OFFS0 = patt.offsets(s, MCOLS)          # header offsets in the original PATT
ENC_EMPTY = {}                            # machine index -> original globals, for patterns rewritten in the new layout
PHIL_EMPTY = {}                           # machine index -> (original globals, tracks): Philta with empty patterns
assert pend == plen
ren = {}
rep = []
conn_changes = []

for i, (m, p) in enumerate(zip(s.mach, s.para)):
    old = m.name
    if m.dll == b'Jeskola Qsamo':
        assert [q.name for q in p.t] == [b'Note', b'Velocity'] and len(p.g) == 51
        assert max(m.gv[3:6]) < 8, 'wavetable waveform'
        assert [a for a, v in m.attrs[:5]] == KATTR
        nd = [(a.decode(), v) for (a, v), d in zip(m.attrs, KDEF) if v != d]
        m.data, envs, mat = kstate(m.data, m.attrs)
        m.attrs = []
        m.dll = p.long = b'Pedal K-samoid'
        new = old.replace(b'Qsamo', b'K-samoid')
        rep.append('K | %s | tracks %d | patterns %d | %s | env %s | matrix %s' % (
            new.decode(), len(m.tv), PW[i][0], nd, envs, [mat[k:k + 3] for k in range(0, 24, 3) if any(mat[k:k + 3])]))
    elif m.dll == b'kibibu doof 1.5':
        assert dict(m.attrs) == {b'Note Off Behaviour': 3, b'Update Freq (samples)': 32}
        assert not p.g and len(p.t) == 20 and p.t[0].name == b'Note' and p.t[2].name == b'StAmp'
        m.data = b''; m.attrs = []
        m.dll = p.long = b'Pedal MegaKick'
        new = old.replace(b'Doof 1.5', b'MegaKick')
        rep.append('M | %s | %s' % (new.decode(), m.tv))
    elif m.dll == b'ld gate':
        assert [q.name for q in p.g] == [b'Bypass', b'Threshold', b'Look-ahead', b'Attack', b'Hold', b'Release', b'Invert']
        assert PW[i][0] == 0
        byp, thr, la, att, hold, rel, inv = m.gv
        a = dict(m.attrs)
        assert inv == 0 and a[b'Separate stereo'] == 0 and m.data == bytes.fromhex('0201ffffffff')
        db = (thr - 200) * 0.25
        t = max(0, min(120, up((db + 60) * 2)))
        gv = [t, 0, up(att * 0.5), hold, rel, max(0, min(90, 90 - a[b'Quiet level (-dB)'])), 0, min(25, up(la * 0.1)), byp]
        rep.append('G | %s | thr %.2f -> %.1f | attack %.1f -> %d | hold %d | release %d | lookahead %.1f -> %d | quiet %d range %d | bypass %d' % (
            old.decode(), db, t / 2 - 60, att * 0.5, gv[2], hold, rel, la * 0.1, gv[7], a[b'Quiet level (-dB)'], gv[5], byp))
        m.gv = gv; p.g = mkparams(GATE); m.data = b''; m.attrs = []
        m.dll = p.long = b'Pedal Gate'
        new = old
    elif m.dll == b'LarsHa Funkyverb':
        assert [q.name for q in p.g] == [b'LowCut', b'HighCut', b'Predelay', b'RoomSize', b'Diffusion', b'BassColor',
                                         b'DecayTime', b'Damping', b'Dry', b'Reverb']
        assert PW[i][0] == 0 and not m.attrs
        fv = list(m.gv)
        o = fv2hv.convert(fv)
        new = old.replace(b'Funkyverb', b'Hallverb').replace(b'Fverb_', b'Hverb_')
        if o['extra_db']:
            gain = 10 ** (o['extra_db'] / 20)
            outs = [c for c in C if c[0] == i]
            ins = [c for c in C if c[1] == i]
            if outs and all(up(c[2] * gain) <= 65534 for c in outs):
                side, lst = 'output', outs
            else:
                assert ins and all(up(c[2] * gain) <= 65534 for c in ins), 'no room for dry gain'
                side, lst = 'input', ins
            for c in lst:
                was = c[2]; c[2] = up(c[2] * gain)
                conn_changes.append((c[0], c[1], was, c[2]))
                o['notes'].append('dry +%.1f dB -> %s connection %s -> %s Amp %d -> %d, Dry 100, Wet lowered %.1f dB' % (
                    o['extra_db'], side, s.mach[c[0]].name.decode(), s.mach[c[1]].name.decode(), was, c[2], o['extra_db']))
        ps = mkparams(HALL)
        gv = []
        for q in ps:
            v = o[q.name.decode()]
            assert q.min <= v <= q.max, (q.name, v)
            gv.append(v)
        rep.append('H | %s | %s | %s | wet %s dB | %s' % (new.decode(), ' '.join(map(str, fv)), fv2hv.row(o),
                                                          'off' if o['wetdb'] is None else '%.1f' % o['wetdb'], '; '.join(o['notes'])))
        m.gv = gv; p.g = ps; m.data = b''; m.attrs = []
        m.dll = p.long = b'Pedal Hallverb'
    elif m.dll == b'Joachims Enceladus Tube EQ v1':
        assert len(p.g) == 15 and not p.t
        if PW[i][0]:
            # patterns allowed only if every row is a no-value row: they are rewritten in the new layout
            assert patt.empty_rows(s, i, OFFS0[i], C), (old, 'Enceladus pattern with data')
            ENC_EMPTY[i] = list(p.g)
        assert [a for a, v in m.attrs] == [b'Inertia']
        inertia = m.attrs[0][1]
        assert 0 <= inertia <= 10
        ng = []
        for q in p.g:
            if q.max <= 254:
                ng.append(Param(2, q.name, q.min, q.max, 255, 2, q.dflt))
            else:
                ng.append(Param(3, q.name, q.min, q.max, 65535, 2, q.dflt))
        ng.append(Param(2, b'Inertia', 0, 10, 255, 2, 2))
        p.g = ng
        m.gv = list(m.gv) + [inertia]
        m.data = b''; m.attrs = []
        m.dll = p.long = b'Pedal 3Band'
        new = old.replace(b'Enceladus', b'3Band')
        v = m.gv
        rep.append('3 | %s | %s | %s | %s | inertia %d%s' % (new.decode(), v[0:5], v[5:10], v[10:15], v[15],
                   ' | %d empty pattern(s) rewritten in the 3Band layout' % PW[i][0] if i in ENC_EMPTY else ''))
    elif m.dll == b'dt_blockfx':
        assert [q.name for q in p.g] == [b'BlkSync', b'InterpMode', b'MixBack', b'OutAmp', b'TickDelay', b'BlockLen', b'Overlap']
        assert [q.name for q in p.t] == [b'FreqA', b'FreqB', b'Amp', b'Effect', b'Value']
        assert PW[i][0] == 0 and not m.attrs and not m.data
        # appended globals of thepedal/pedal-blockfx 7345712 (v2.2), set to the original's behaviour
        p.g = p.g + [Param(2, b'Stereo', 0, 2, 255, 2, 1), Param(1, b'KeepDC', 0, 1, 255, 2, 1),
                     Param(2, b'Window', 0, 1, 255, 2, 1), Param(1, b'LevelMatch', 0, 1, 255, 2, 1)]
        m.gv = list(m.gv) + [0, 0, 0, 1]
        m.dll = p.long = b'Pedal BlockFX'
        new = old.replace(b'DT BlkFx', b'BlockFX')
        assert new != old
        rep.append('B | %s | globals %s | sets %s' % (new.decode(), m.gv, m.tv))
    elif m.dll == b'Joachims Hyperion':
        # thepedal/pedal-30band 90c330a (v1.0.0): same 34 names, order, ranges and defaults; band parameters
        # (maximum 255) are words there, so the values are re-packed, not changed
        ps = mkparams(BAND30)
        assert [(q.name, q.min, q.max, q.dflt) for q in ps] == [(q.name, q.min, q.max, q.dflt) for q in p.g]
        assert not p.t and not m.attrs
        if PW[i][0]:
            # empty patterns only: rewritten with 30-band's parameter sizes (same columns, so PAT2 stays)
            assert patt.empty_rows(s, i, OFFS0[i], C), (old, 'Hyperion pattern with data')
            ENC_EMPTY[i] = list(p.g)
        p.g = ps
        m.data = b''
        m.dll = p.long = b'Pedal 30-band'
        new = old.replace(b'Hyperion', b'30-band')
        if new == old:          # tranquiphenia: k_Hyper_01a, amen_hyper_01a
            new = old.replace(b'Hyper', b'30-band').replace(b'hyper', b'30-band')
        assert new != old
        v = m.gv
        rep.append('E | %s | enable %d gain %d highpass %d bandwidth %d | %s%s' % (
            new.decode(), v[0], v[1], v[32], v[33],
            ', '.join('%s %+.1f' % (q.name.decode().strip(), (x - 128) * 18 / 127) for q, x in zip(ps[2:32], v[2:32]) if x != 128) or 'flat',
            ' | %d empty pattern(s) rewritten in the 30-band layout' % PW[i][0] if i in ENC_EMPTY else ''))
    elif m.dll == b'Joachims Compressor - Zephod remix':
        assert [q.name for q in p.g] == [b'Threshold', b'Ratio', b'Attack', b'Release', b'Output'] and not p.t
        assert PW[i][0] == 0 and m.attrs == [(b'Stereolink', 1)]
        o = jz2pc.convert(list(m.gv))
        new = old.replace(b'jzComp', b'PComp')
        assert new != old
        if o['in_gain'] != 1.0:
            ins = [c for c in C if c[1] == i]
            assert ins and all(1 <= up(c[2] * o['in_gain']) <= 65534 for c in ins), 'no room for output gain'
            for c in ins:
                was = c[2]; c[2] = up(c[2] * o['in_gain'])
                conn_changes.append((c[0], c[1], was, c[2]))
                o['notes'].append('output %+.2f dB -> input connection %s -> %s Amp %d -> %d, threshold moved with it' % (
                    o['out_db'], s.mach[c[0]].name.decode(), s.mach[c[1]].name.decode(), was, c[2]))
        ps = mkparams(COMP)
        gv = []
        for q in ps:
            v = o[q.name.decode()]
            assert q.min <= v <= q.max, (q.name, v)
            gv.append(v)
        rep.append('P | %s | %s | thr %.2f dB, out %+.2f dB, attack %.2f ms, release to 0 dB from -6 dB %.2f s, mix %.3f | %s | %s' % (
            new.decode(), ' '.join(map(str, m.gv)), o['thr_db'], o['out_db'], o['att_ms'], o['t6'], o['mix'],
            ' '.join('%s %d' % (q.name.decode(), x) for q, x in zip(ps, gv)), '; '.join(o['notes'])))
        m.gv = gv; p.g = ps; m.data = b''; m.attrs = []
        m.dll = p.long = b'Pedal Comp'
    elif m.dll == b'Intoxicat Genre':
        assert [(q.type, q.name, q.min, q.max, q.dflt) for q in p.g] == [
            (2, b'ReTrigLength', 0, 254, 32), (1, b'Trigger', 0, 1, 0), (2, b'Retrigger Vol', 0, 254, 128),
            (1, b'BufferMode', 0, 1, 0), (2, b'Effect Command', 0, 254, 254), (2, b'Argument', 0, 254, 0),
            (2, b'Attack', 0, 254, 0), (2, b'Decay', 0, 254, 0), (2, b'Dry Volume', 0, 200, 0)] and not p.t
        assert not m.attrs and len(m.data) <= 1
        m.data = b''
        m.dll = p.long = b'Pedal ReTrig'
        new = old.replace(b'genre', b'retrig').replace(b'Genre', b'ReTrig')
        if new == old:
            new = b'retrig_' + old
        rep.append('T | %s | values %s | patterns %d' % (new.decode(), m.gv, PW[i][0]))
    elif m.dll in (b'FSM Philta (Stereo)', b'FSM Philta'):
        # thepedal/pedal-bass-filterer d0a0fb4 (v1.0.0): the original's eight track parameters as globals, same names,
        # ranges and defaults, then Thev factor (the Theviderness attribute) and Channels (0 Mono, 1 Stereo)
        assert [(q.type, q.name, q.min, q.max, q.dflt) for q in p.t] == [(2, n, a, b, d) for n, a, b, d in FILTERER[:8]]
        assert not p.g and len(m.tv) == 1 and [a for a, v in m.attrs] == [b'Theviderness factor']
        if PW[i][0]:
            # patterns allowed only if every row is a no-value row: rewritten with no tracks, globals all no-values,
            # and their PAT2 column records moved from track group 2 to global group 1 (same index, track 0)
            assert patt.empty_rows(s, i, OFFS0[i], C), (old, 'Philta pattern with data')
            PHIL_EMPTY[i] = (list(p.g), list(p.t))
        thev = m.attrs[0][1]
        assert 0 <= thev <= 20
        ch = 1 if m.dll == b'FSM Philta (Stereo)' else 0
        p.g = [Param(2, n, a, b, 255, 2, d) for n, a, b, d in FILTERER]
        p.t = []
        m.gv = list(m.tv[0]) + [thev, ch]
        m.tv = []
        m.data = b''; m.attrs = []
        m.dll = p.long = b'Pedal Bass Filterer'
        new = old.replace(b'Philta', b'Filterer')
        if new == old:
            new = b'Filterer_' + old
        if i not in PHIL_EMPTY:
            patt_tracks0.append(i)
        rep.append('F | %s | %s | thev %d | channels %s%s' % (new.decode(), m.gv[:8], thev, 'Stereo' if ch else 'Mono',
                   ' | %d empty pattern(s) rewritten in the Bass Filterer layout' % PW[i][0] if i in PHIL_EMPTY else ''))
    else:
        continue
    if new != old:
        ren[old] = new
    m.name = p.name = new

names = [m.name for m in s.mach]
assert len(set(names)) == len(names), 'name collision'

# names inside other machines' data (Pattern XP column records, PeerChord targets)
nrep = {}
for m in s.mach:
    if m.dll in (b'Jeskola Pattern XP', b'BTDSys PeerChord'):
        d = m.data
        for old, new in ren.items():
            pat = re.compile(b'(?<=[\\x00\\xff])' + re.escape(old) + b'\\x00')
            d, k = pat.subn(lambda _: new + b'\0', d)
            if k:
                nrep[(m.name, old)] = k
        m.data = d
for (mn, old), k in sorted(nrep.items()):
    rep.append('R | %s | %s -> %s | %d' % (mn.decode('latin1').replace('\x01', '^A'), old.decode(), ren[old].decode(), k))

# BTDSys Peer LFO targets: 0xFF, machine name, i32 parameter index in group, i32 group (1 global, 2 track), as in
# PeerCtrl (claude/ReBuzz_BMX_NativeToManaged_StateCrash_2026-11-05.md). Funkyverb global indices move to
# Hallverb's; any other swapped machine whose layout changed stops the script.
FV2HV_IDX = {0: 6, 1: 16, 2: 0, 3: 3, 4: 17, 5: 12, 6: 1, 7: 2, 8: 10, 9: 9}
SAME_LAYOUT = (b'Pedal K-samoid', b'Pedal MegaKick', b'Pedal 3Band', b'Pedal 30-band', b'Pedal BlockFX', b'Pedal ReTrig')
byname = {m.name: m for m in s.mach}
for m in s.mach:
    if m.dll != b'BTDSys Peer LFO':
        continue
    def fix(mo):
        nm, idx, grp = mo.group(1), struct.unpack('<i', mo.group(2))[0], struct.unpack('<i', mo.group(3))[0]
        if nm not in ren:
            return mo.group(0)
        new = ren[nm]; t = byname[new]
        if t.dll == b'Pedal Hallverb':
            assert grp == 1
            nidx = FV2HV_IDX[idx]
        else:
            assert t.dll in SAME_LAYOUT, (m.name, nm, t.dll)
            nidx = idx
        rep.append('L | %s | %s param %d (group %d) -> %s param %d (%s)' % (
            m.name.decode(), nm.decode(), idx, grp, new.decode(), nidx,
            s.para[s.mach.index(t)].g[nidx].name.decode() if grp == 1 else 'track'))
        return b'\xff' + new + b'\0' + struct.pack('<ii', nidx, grp)
    m.data = re.sub(b'\\xff([^\\x00\\xff]+)\\x00(.{4})(.{4})', fix, m.data, flags=re.S)

# MACX
b = s.sec['MACX']
n = struct.unpack_from('<H', b, 0)[0]
o = 2
out = [b[:2]]
k = 0
for _ in range(n):
    nm, o2 = bmx.rz(b, o)
    cnt = struct.unpack_from('<I', b, o2)[0]
    e = o2 + 4
    for _ in range(cnt):
        key, e = bmx.rz(b, e)
        sz = struct.unpack_from('<I', b, e)[0]
        e += 4 + sz
    if nm in ren:
        k += 1
    out.append(ren.get(nm, nm) + b'\0' + b[o2:e])
    o = e
assert o == len(b), (o, len(b))
assert k == len(ren)
s.sec['MACX'] = b''.join(out)

# PATT: a Philta had one track and no patterns; Bass Filterer has no track parameters, so its track count goes to 0
if patt_tracks0 or ENC_EMPTY or PHIL_EMPTY:
    b = bytearray(s.sec['PATT'])
    for i, off in enumerate(OFFS0):
        if i in patt_tracks0:
            npat, ntr = struct.unpack_from('<HH', b, off)
            assert npat == 0 and ntr == 1
            struct.pack_into('<HH', b, off, 0, 0)
    ends = OFFS0[1:] + [len(b)]
    for i in sorted(set(ENC_EMPTY) | set(PHIL_EMPTY), reverse=True):
        nin = sum(1 for c in C if c[1] == i)
        if i in ENC_EMPTY:
            b[OFFS0[i]:ends[i]] = patt.rewrite_empty(bytes(b[OFFS0[i]:ends[i]]), nin, ENC_EMPTY[i], s.para[i].g)
        else:
            og, ot = PHIL_EMPTY[i]
            b[OFFS0[i]:ends[i]] = patt.rewrite_empty_tracks(bytes(b[OFFS0[i]:ends[i]]), nin, og, ot, s.para[i].g)
    s.sec['PATT'] = bytes(b)

# PAT2: a Philta's pattern columns (group 2 = track, index 0-7, track 0) become Bass Filterer globals (group 1)
if PHIL_EMPTY:
    b = bytearray(s.sec['PAT2']); assert b[0] == 2; o = 1
    for i in range(len(s.mach)):
        n = struct.unpack_from('<H', b, o)[0]; o += 2
        for k in range(n):
            nm, o = bmx.rz(b, o); nc = struct.unpack_from('<I', b, o)[0]; o += 4
            for j in range(nc):
                mi, g, ix, tr = struct.unpack_from('<HIII', b, o)
                assert mi == i
                if i in PHIL_EMPTY:
                    assert g == 2 and ix < 8 and tr == 0, ('Philta PAT2 column', g, ix, tr)
                    struct.pack_into('<I', b, o + 2, 1)
                o += 22
    assert o == len(b)
    s.sec['PAT2'] = bytes(b)

# CONN
s.sec['CONN'] = struct.pack('<H', len(C)) + b''.join(struct.pack('<HHHH', *c) for c in C)
for a, d, was, now in conn_changes:
    rep.append('C | %s -> %s | %d -> %d' % (s.mach[a].name.decode(), s.mach[d].name.decode(), was, now))

open(DST, 'wb').write(s.build())
open(REP, 'w').write('\n'.join(rep) + '\n')
print('\n'.join(rep))
print(len(ren), 'renamed')
