"""BTDSys PeerChord + Matilde Tracker drum kits -> Pedal DrumGrid (v1.8.x) inside a ReBuzz .bmxml.

usage: python3 -I pc2dg.py in.bmxml drums_singer_ref.bmxml out.bmxml config.json report.txt
config: {"kits": {"DrumGrid name": "PeerChord name", ...}}

Each PeerChord drives one single-track Matilde Tracker per PeerChord track (its target list, note param 0,
velocity param 2); the trackers' own patterns only change Wave. The PeerChord is simulated tick by tick from the
song start along the sequences (rules read from BTDSys PeerChord.x64.dll v1.1b, see NOTES), the resulting hits are
written into one DrumGrid that replaces the PeerChord (same editor, patterns, sequence, position) and the trackers.

PeerChord rules used (x64 v1.1b disassembly):
- Tick reads the 26-byte track block; Work runs per track: a Root note-on starts the arp (Arp Mode != 0) or plays
  the chord (Arp Mode 0); then a running arp steps.
- Note i of a chord / arp position goes to target track (First Track + i): the targets have one track, so only
  chord note 0 sounds. Arp position p: q, r = divmod(p, notes); r != 0 is silent; note = root + offset[r] and
  q * span octaves (chord table in the dll: type 0 one note, 1-6 three, 7-13 four).
- Step Len 80-FF: whole ticks (v - 127); the step fires at the note-on tick and every Step Len ticks after.
  Arp Reset 1 restarts the arp on each note-on; Up / Down / Up-Down / Down-Up walks as in the dll.
- Shuffle: per fired step a counter; when it reaches ArpShuf Step the step is delayed by ArpShuf Len (tick/128)
  and the counter resets; ArpShuf Reset 1 zeroes it. Only arp steps shuffle.
- Chord mode note 0: Delay Mode 1 = Delay Len, 3 (strum down) = 0, 4 (strum up) = (notes - 1) x Delay Len.
- Note Cut != 0: note-off after the cut (01-7F tick/128, 80-FE = 1-127 ticks). Root FF: note-off.
- Velocity: target Volume = int(254 x Vel / 65534) (Velocity Compensation 0, Rand Vel ignored).
Matilde: monophonic track, wave held, Volume 0x80 = unity; wave root C-4 -> DrumGrid 05 Pitch = note - C-4.
DrumGrid: one lane per (role, wave), lane bus = the role's bus (k 1, s 2, h 3, t 4, c 5), choke group per role
(a new hit on a tracker cut the old one). Delays -> 01 Delay in 1/12 tick (rounded); note-offs -> 06 Cut when
within 254 subticks of the hit. Velocity = round(127 g / (MG/100)), g = Volume / 128, MG = Master Gain.
"""
import sys, re, json, base64, struct, math
import os as _os; sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import mpe

IN, REF, OUT, CFG, REP = sys.argv[1:6]
KITS = json.load(open(CFG))['kits']
NL = '\r\n'
SUB = 12
rep = []

def read(p):
    b = open(p, 'rb').read(); bom = b.startswith(b'\xef\xbb\xbf')
    return (b[3:] if bom else b).decode('utf-8'), bom
txt, bom = read(IN)
ref, _ = read(REF)
if '\r\n' not in ref: ref = ref.replace('\n', '\r\n')

def blocks(t):
    return list(re.finditer(r'^    <Machine>\r\n.*?^    </Machine>\r\n', t, re.M | re.S))
def field(b, n):
    m = re.search(r'^      <%s>(.*?)</%s>' % (n, n), b, re.M); return m.group(1) if m else None
def setfield(b, n, v):
    new, k = re.subn(r'^(      <%s>).*?(</%s>)' % (n, n), lambda m: m.group(1) + v + m.group(2), b, count=1, flags=re.M)
    assert k == 1, n; return new
dec = lambda n: re.sub(r'_x([0-9A-F]{4})_', lambda m: chr(int(m.group(1), 16)), n)

def groups(b):
    out = []
    for g in re.findall(r'<ParameterGroup>(.*?)</ParameterGroup>', b, re.S):
        ps = []
        for p in re.findall(r'<Parameter>(.*?)</Parameter>', g, re.S):
            f = lambda t: re.search(r'<%s>(.*?)</%s>' % (t, t), p, re.S).group(1)
            vals = {int(t): int(v) for t, v in re.findall(r'<Track>(\d+)</Track>\s*<Value>(-?\d+)</Value>', p)}
            ps.append((dec(f('Name')), int(f('MinValue')), int(f('MaxValue')), int(f('NoValue')), vals))
        out.append((re.search(r'<Type>(\w+)</Type>', g).group(1), ps))
    return out

REFB = [m.group(0) for m in blocks(ref) if field(m.group(0), 'Library') == 'Pedal DrumGrid']
assert len(REFB) == 1; REFB = REFB[0]
RG = groups(REFB)
DG_G = [p[0] for p in RG[1][1]]; DG_T = [p[0] for p in RG[2][1]]
assert DG_G[:16] == ['Trig %d' % i for i in range(1, 17)] and 'Master Gain' in DG_G
assert DG_T == ['Velocity', 'Humanize Vel', 'Command 1', 'Argument 1', 'Command 2', 'Argument 2']
NGD = len(DG_G)

B = {field(m.group(0), 'Name'): m.group(0) for m in blocks(txt)}
waves = {int(i) + 1: dec(n) for n, i in re.findall(r'^    <Wave>\r\n      <Name>(.*?)</Name>\r\n      <Index>(\d+)</Index>', txt, re.M)}
wroot = {}
for w in re.findall(r'^    <Wave>\r\n.*?^    </Wave>\r\n', txt, re.M | re.S):
    i = int(re.search(r'<Index>(\d+)</Index>', w).group(1)) + 1
    r = set(re.findall(r'<RootNote>(\d+)</RootNote>', w)); assert len(r) == 1, i
    wroot[i] = int(r.pop())
SONG_END = int(re.findall(r'<SongEnd>(\d+)</SongEnd>', txt)[-1])
SEQS = re.findall(r'^    <Sequence>\r\n.*?^    </Sequence>\r\n', txt, re.M | re.S)
def seq_of(name):
    s = [x for x in SEQS if re.search(r'<Machine>%s</Machine>' % re.escape(name), x)]
    assert len(s) == 1, name
    ev = re.findall(r'<Time>(\d+)</Time>\s*<Type>(\w+)</Type>\s*<Span>(\d+)</Span>\s*(?:<Pattern>(.*?)</Pattern>)?', s[0], re.S)
    assert all(t == 'PlayPattern' for _, t, _, _ in ev), name
    return s[0], [(int(a), p) for a, _, _, p in ev]
def editor_pats(name):
    ed = field(B[name], 'EditorMachine')
    return ed, mpe.decode(base64.b64decode(field(B[ed], 'Data')))
def pat_lengths(b):
    return {n: int(L) for n, L in re.findall(r'<Pattern>\s*<Name>(.*?)</Name>\s*<Length>(\d+)</Length>', b)}
def song_events(name, own_only=True):
    """{tick: {(col, track): value}} for a machine along its sequence (pattern cut by the next entry)."""
    _, sq = seq_of(name)
    ed, pats = editor_pats(name)
    L = pat_lengths(B[name])
    P = {p['name'].decode('latin1'): p for p in pats}
    out = {}
    for k, (t0, pn) in enumerate(sq):
        end = min(t0 + L[pn], sq[k + 1][0] if k + 1 < len(sq) else 10 ** 9)
        for r in P[pn]['recs']:
            assert r['m'].decode('latin1') == name, (name, r['m'])
            for pos, v in r['ev']:
                assert pos % 240 == 0, (name, 'off-row event')
                t = t0 + pos // 240
                if t < end: out.setdefault(t, {})[(r['ci'], r['tr'])] = v
    return out, sq, L

# PeerChord chord table (dll .data 0x180010000: span, notes, offsets base 1)
CHORDS = {0: (1, 1, [1]), 1: (1, 3, [1, 5, 8]), 2: (1, 3, [1, 4, 8]), 3: (1, 3, [1, 6, 8]), 4: (1, 3, [1, 3, 8]),
          5: (1, 3, [1, 5, 9]), 6: (1, 3, [1, 4, 7]), 7: (1, 4, [1, 4, 7, 10]), 8: (1, 4, [1, 5, 8, 10]),
          9: (1, 4, [1, 4, 8, 10]), 10: (1, 4, [1, 5, 8, 11]), 11: (1, 4, [1, 4, 8, 11]), 12: (1, 4, [1, 5, 8, 12]),
          13: (1, 4, [1, 4, 8, 12])}
ROLE_BUS = {'k': 1, 's': 2, 'h': 3, 't': 4, 'c': 5}
C4 = 4 * 12 + 1

class Track:
    def __init__(s):
        s.root = 0; s.chord = 0; s.velf = 0.0; s.delmode = 0; s.dellen = 0; s.cut = -1
        s.octs = [0] * 6; s.shufon = False; s.shufstep = 0; s.shuflen = 0; s.shufcnt = 0; s.hold = 0
        s.enabled = False; s.running = False; s.mode = 0; s.dir = 0; s.pos = 0; s.steps = 0
        s.tickmode = False; s.steplen = 0; s.counter = 0; s.reset = False; s.ft = 0; s.velflag = False
        s.note = 0; s.oct = 0
    def tick(s, v):          # v: {col: value} for this tick (track block columns)
        s.root = v.get(0, 0); s.velflag = False
        if 18 in v: s.ft = v[18]
        if 2 in v: s.velflag = True; s.velf = v[2] / 65534.0
        if 5 in v: s.dellen = v[5]
        if 4 in v: s.delmode = v[4]
        if 6 in v:
            c = v[6]; s.cut = -1 if c == 0 else (c if c < 0x80 else (c - 127) << 7)
        for k in range(19, 24): assert k not in v or v[k] == 48 or s.chord < 14, 'custom chord notes'
        for j, col in enumerate((15, 16, 17)):
            if col in v: s.octs[2 * j] = (v[col] >> 4) - 8; s.octs[2 * j + 1] = (v[col] & 15) - 8
        if v.get(14) == 1: s.shufcnt = 0
        if 13 in v: s.shuflen = v[13]
        if 12 in v:
            if v[12] == 0: s.shufon = False
            else: s.shufon = True; s.shufstep = v[12]
        if 11 in v: s.hold = v[11]
        if 7 in v:
            m = v[7]
            if m:
                s.mode = m; s.enabled = True
                s.dir = {1: 1, 2: -1, 3: 1, 4: -1, 5: 0, 6: 0}[m]
            else:
                s.enabled = False; s.running = False
        if 8 in v: s.steps = v[8]
        if 9 in v and v[9]:
            x = v[9]
            if x < 0x80: s.tickmode = False; s.steplen = x
            else:
                if not s.tickmode: s.counter = 0
                s.tickmode = True; s.steplen = x - 127
        if 10 in v: s.reset = v[10] == 1
        if 1 in v: s.chord = v[1]

def simulate(pc, ntr, end_tick, tcount):
    """Per PeerChord track: list of events (time in tick/128, kind, payload)."""
    ev_by_t, sq, L = song_events(pc)
    g = groups(B[pc]); tg = g[2][1]
    tracks = [Track() for _ in range(ntr)]
    saved = {ci: p[4] for ci, p in enumerate(tg)}
    for t in range(ntr):                       # load: saved state values through one Tick (no note)
        v = {ci: saved[ci][t] for ci in saved if ci != 0 and saved[ci].get(t) is not None and saved[ci][t] != tg[ci][3]}
        tracks[t].tick(v); tracks[t].root = 0
    out = [[] for _ in range(ntr)]
    stats = {'arp_steps': 0, 'silent_chord_notes': 0, 'vel_only': 0}
    for T in range(end_tick):
        rowv = ev_by_t.get(T, {})
        for t, S in enumerate(tracks):
            S.tick({ci: val for (ci, tr), val in rowv.items() if tr == t})
            now = T * 128
            fired = [False]
            def hit(note, delay, idx, velnow=True):
                fired[0] = True
                tt = (S.ft + idx) % 16
                if tt >= tcount[t]:
                    stats['silent_chord_notes'] += 1; return
                vol = int(254 * S.velf)
                out[t].append((now + delay, 'on', tt, (note, vol)))
                if S.cut != -1: out[t].append((now + delay + S.cut, 'off', tt, None))
            def offs(first):
                for i in range(first, 6):
                    tt = (S.ft + i) % 16
                    if tt < tcount[t]: out[t].append((now, 'off', tt, None))
            if S.root:
                if S.enabled:
                    if S.root == 255:
                        S.running = False; offs(0)
                    else:
                        S.note, S.oct = S.root & 15, S.root >> 4
                        if not S.running or S.reset:
                            S.running = True; S.counter = 0; S.hold = 0
                            if S.mode in (1, 3): S.dir = 1; S.pos = 0
                            elif S.mode in (2, 4): S.dir = -1; S.pos = S.steps - 1
                            else: S.pos = 0; S.dir = 0
                else:
                    if S.root == 255: offs(0)
                    else:
                        span, n, ofs = CHORDS[S.chord]
                        if n < 6: offs(n)
                        note, oct_ = S.root & 15, S.root >> 4
                        for i in range(n):
                            o = oct_ + S.octs[i]; s_ = note - 1 + ofs[i]
                            if s_ > 12: k = (s_ - 13) // 12 + 1; o += k; s_ -= 12 * k
                            d = {0: 0, 1: S.dellen, 3: i * S.dellen, 4: (n - 1 - i) * S.dellen}.get(S.delmode)
                            assert d is not None, ('Delay Mode', S.delmode)
                            hit((o << 4) + s_, d, i)
                        S.velflag = True
            if S.running:
                assert S.tickmode, 'sub-tick Step Len not handled'
                assert S.mode in (1, 2, 3, 4), ('Arp Mode', S.mode)
                S.counter -= 1
                if S.counter <= 0:
                    S.counter = S.steplen; S.velflag = True; stats['arp_steps'] += 1
                    span, n, offs = CHORDS[S.chord]
                    q, r = divmod(S.pos, n)
                    o = S.octs[r] + q * span + S.oct; s_ = S.note - 1 + offs[r]
                    if s_ > 12: k = (s_ - 13) // 12 + 1; o += k; s_ -= 12 * k
                    delay = 0
                    if S.shufon:
                        S.shufcnt += 1
                        if S.shufcnt >= S.shufstep: S.shufcnt = 0; delay = S.shuflen
                    if S.hold != 2: hit((o << 4) + s_, delay, r)
                    if S.hold == 0:
                        S.pos += S.dir
                        if S.mode in (1, 2): S.pos %= S.steps
                        elif S.pos < 0: S.pos = 1; S.dir = -S.dir
                        elif S.pos >= S.steps: S.pos = S.steps - 2; S.dir = -S.dir
            if S.velflag and not fired[0] and not S.root:
                out[t].append((now, 'vol', 0, int(254 * S.velf))); stats['vel_only'] += 1
    return out, sq, L, stats

out_txt = txt
removed_seq = 0
allstats = {}
OUTS = []
for dg, pc in KITS.items():
    pcb = B[pc]
    assert field(pcb, 'Library') == 'BTDSys PeerChord', pc
    data = base64.b64decode(field(pcb, 'Data'))
    targets = re.findall(rb'\xff([^\x00\xff]+)\x00\xff(....)\xff(....)', data, re.S)
    targets = [(n.decode(), struct.unpack('<i', a)[0], struct.unpack('<i', b)[0]) for n, a, b in targets]
    assert all(a == 0 and b == 2 for _, a, b in targets), targets
    trk = [n for n, _, _ in targets]
    roles = [n[0] for n in trk]
    assert roles == list('kshtc'), trk
    ntr = groups(pcb)[2][1][0][4]; ntr = len(ntr)
    assert ntr == len(trk)
    _, sq = seq_of(pc)
    L = pat_lengths(pcb)
    end_tick = SONG_END                                           # arps outlive the last pattern
    tcount = []
    for name in trk:
        g3 = re.findall(r'<ParameterGroup>(.*?)</ParameterGroup>', B[name], re.S)[2]
        tcount.append(int(re.search(r'<TrackCount>(\d+)', g3).group(1)))
    evs, sq, L, stats = simulate(pc, ntr, end_tick, tcount)
    allstats[dg] = stats
    # trackers: wave timeline, sanity
    hits = []                                                     # (time128, role, wave, note, vol, cut128 or None)
    vol_only = 0
    for t, name in enumerate(trk):
        tb = B[name]
        assert field(tb, 'Library') in ('Matilde Tracker', 'Matilde Tracker3'), name
        gg = groups(tb); tp = gg[2][1]
        assert len(tp[0][4]) == tcount[t], (name, 'tracks')
        wave0 = tp[1][4]
        tev, _, _ = song_events(name)
        wchg = sorted((tt, tr, v) for tt, d in tev.items() for (ci, tr), v in d.items() if ci == 5)
        other = sorted((tt, ci, v) for tt, d in tev.items() for (ci, tr), v in d.items() if ci != 5)
        for o in other: rep.append('X | %s | %s tick %d column %d = %d not carried over' % (dg, name, o[0], o[1], o[2]))
        def wave_at(tr_, tm):
            w = wave0[tr_]
            for tt, tr2, v in wchg:
                if tr2 == tr_ and tt * 128 <= tm: w = v
            return w
        es = sorted(evs[t], key=lambda e: (e[0], {'off': 0, 'on': 1, 'vol': 2}[e[1]]))
        vol_only += sum(1 for e in es if e[1] == 'vol')
        for tr_ in range(tcount[t]):
            ons = [e for e in es if e[1] == 'on' and e[2] == tr_]
            offl = [e[0] for e in es if e[1] == 'off' and e[2] == tr_]
            for k, (tm, _, _, (note, vol)) in enumerate(ons):
                nxt = ons[k + 1][0] if k + 1 < len(ons) else None
                off = [x for x in offl if x > tm and (nxt is None or x <= nxt)]
                cut = off[0] - tm if off else None
                hits.append((tm, roles[t], tr_, wave_at(tr_, tm), note, vol, cut, name))
    # lanes
    lanekeys = []
    for h in hits:
        key = (h[1], h[2], h[3])
        if key not in lanekeys: lanekeys.append(key)
    lanekeys.sort(key=lambda k: (ROLE_BUS[k[0]], k[1], k[2]))
    missing = [k for k in lanekeys if k[2] not in waves]
    for k in missing:
        n = sum(1 for h in hits if (h[1], h[2], h[3]) == k)
        rep.append('W | %s | %s track %d wave %d does not exist in the wavetable: %d hits dropped (silent in the original)' % (dg, k[0], k[1], k[2], n))
    lanekeys = [k for k in lanekeys if k[2] in waves]
    hits = [h for h in hits if h[3] in waves]
    assert len(lanekeys) <= 16, (dg, len(lanekeys), lanekeys)
    LANE = {k: i for i, k in enumerate(lanekeys)}
    CHOKE = {}
    for k in lanekeys: CHOKE.setdefault((k[0], k[1]), len(CHOKE) + 1)
    G = max(h[5] for h in hits) / 128.0
    MG = min(254, math.ceil(100 * G))
    velof = lambda vol: max(0, min(127, round(127 * (vol / 128.0) / (MG / 100.0))))
    # patterns: one per PeerChord sequence entry
    windows = []
    for k, (t0, pn) in enumerate(sq):
        end = min(t0 + L[pn], sq[k + 1][0] if k + 1 < len(sq) else 10 ** 9)
        windows.append((t0, end, pn))
    rows_hits = {}
    outside = 0; dropped_cut = 0; cuts = 0; delays = 0; pitches = 0
    for tm, role, trk_, wave, note, vol, cut, name in hits:
        T, d128 = divmod(tm, 128)
        dsub = int(math.floor(d128 * SUB / 128 + 0.5))
        if dsub >= SUB: T += 1; dsub -= SUB
        lane = LANE[(role, trk_, wave)]
        if not [x for x in windows if x[0] <= T < x[1]]:
            outside += 1; OUTS.append((dg, T, role, trk_, note, vol)); continue
        semis = (note >> 4) * 12 + (note & 15) - wroot[wave] // 16 * 12 - (wroot[wave] & 15)
        cmds = []
        if dsub: cmds.append((1, dsub)); delays += 1
        if semis: assert -127 <= semis <= 127; cmds.append((5, semis & 0xFF)); pitches += 1
        if cut is not None:
            cs = int(math.floor(cut * SUB / 128 + 0.5)) - 0
            if 0 < cs <= 254:
                if len(cmds) < 2: cmds.append((6, cs)); cuts += 1
                else: dropped_cut += 1
        w = [x for x in windows if x[0] <= T < x[1]]
        t0, _, pn = w[0]
        key = (t0, pn)
        cell = rows_hits.setdefault(key, {})
        assert (T - t0, lane) not in cell, (dg, 'two hits on one lane in one row', T, lane)
        cell[(T - t0, lane)] = (velof(vol), cmds)
    # build editor patterns (dedupe identical content per pattern name)
    ed = field(pcb, 'EditorMachine')
    _, oldpats = editor_pats(pc)
    beats_of = {p['name'].decode('latin1'): (p['beats'], p['rpb']) for p in oldpats}
    variants = {}           # (pn, content) -> new name
    seq_names = []
    newpats = []
    def make_pat(name, beats, rpb, cell):
        recs = []
        def rec(ci, tr, e): return dict(m=dg.encode(), ci=ci, tr=tr, flag=0, ev=sorted(e), tail=[rpb] * beats)
        for i in range(NGD):
            e = [(r * 240, 1) for (r, ln) in cell if ln == i] if i < 16 else []
            recs.append(rec(i, 0, e))
        for ln in range(16):
            vel = [(r * 240, v) for (r, l2), (v, c) in cell.items() if l2 == ln]
            c1 = [(r * 240, c[0][0]) for (r, l2), (v, c) in cell.items() if l2 == ln and len(c) > 0]
            a1 = [(r * 240, c[0][1]) for (r, l2), (v, c) in cell.items() if l2 == ln and len(c) > 0]
            c2 = [(r * 240, c[1][0]) for (r, l2), (v, c) in cell.items() if l2 == ln and len(c) > 1]
            a2 = [(r * 240, c[1][1]) for (r, l2), (v, c) in cell.items() if l2 == ln and len(c) > 1]
            for ci, e in zip(range(NGD, NGD + 6), (vel, [], c1, a1, c2, a2)):
                recs.append(rec(ci, ln, e))
        return dict(name=name.encode('latin1'), beats=beats, rpb=rpb, recs=recs)
    used_names = set()
    for t0, end, pn in windows:
        cell = rows_hits.get((t0, pn), {})
        content = tuple((k, v, tuple(map(tuple, c))) for k, (v, c) in sorted(cell.items()))
        if (pn, content) in variants: seq_names.append((t0, variants[(pn, content)])); continue
        nm = pn; k = 2
        while nm in used_names: nm = '%s_%d' % (pn, k); k += 1
        used_names.add(nm); variants[(pn, content)] = nm; seq_names.append((t0, nm))
        beats, rpb = beats_of[pn]
        newpats.append(make_pat(nm, beats, rpb, cell))
    for p in oldpats:                      # unsequenced PeerChord patterns: kept as empty DrumGrid patterns
        pn = p['name'].decode('latin1')
        if pn not in used_names:
            used_names.add(pn); newpats.append(make_pat(pn, p['beats'], p['rpb'], {}))
    blob = base64.b64encode(mpe.encode(newpats)).decode()
    # machine block
    lanes = []
    for i in range(16):
        if i < len(lanekeys):
            role, tr_, wv = lanekeys[i]
            lanes.append((1, '%s%s %s' % (role, tr_ + 1 if tr_ else '', waves[wv]), CHOKE[(role, tr_)], wv))
        else:
            lanes.append((0, '', 0, 0))
    sb = struct.pack('<IB', 0x44475250, 8) + struct.pack('<H', 0) + bytes([0, 0]) + bytes([16])
    for kind, name, choke, widx in lanes:
        nb = name.encode('utf-8')
        sb += bytes([kind]) + struct.pack('<H', len(nb)) + nb + struct.pack('<i', choke)
        if kind == 1: sb += struct.pack('<i', widx)
    sb += bytes([ROLE_BUS[lanekeys[i][0]] if i < len(lanekeys) else i + 1 for i in range(16)])
    x = '<?xml version="1.0" encoding="utf-8"?>\r\n<base64Binary>%s</base64Binary>' % base64.b64encode(sb).decode()
    xb = b'\xef\xbb\xbf' + x.encode()
    state = base64.b64encode(b'\x02' + struct.pack('<i', len(xb)) + xb).decode()
    b = REFB
    b = setfield(b, 'Name', dg)
    b = setfield(b, 'EditorMachine', ed)
    for f in ('X', 'Y', 'IsMuted', 'IsBypassed'):
        b = setfield(b, f, field(pcb, f))
    b = re.sub(r'(^      <Data>).*?(</Data>)', lambda q: q.group(1) + state + q.group(2), b, count=1, flags=re.M)
    pcx = ''.join('        <Pattern>' + NL + '          <Name>%s</Name>' % p['name'].decode('latin1') + NL +
                  '          <Length>%d</Length>' % (p['beats'] * p['rpb']) + NL + '          <Columns />' + NL + '        </Pattern>' + NL
                  for p in newpats)
    b = re.sub(r'(^      <Patterns>\r\n).*?(^      </Patterns>\r\n)', lambda q: q.group(1) + pcx + q.group(2), b, count=1, flags=re.M | re.S) \
        if '<Patterns>\r\n' in b else re.sub(r'^      <Patterns />\r\n', '      <Patterns>' + NL + pcx + '      </Patterns>' + NL, b, count=1, flags=re.M)
    def setval(b, pname, track, v):
        i = b.index('<Name>%s</Name>' % pname)
        vs = b.rindex('<Values>', 0, i); ve = b.index('</Values>', vs)
        seg, k = re.subn(r'(<Track>%d</Track>\s*<Value>)-?\d+(</Value>)' % track, r'\g<1>%d\2' % v, b[vs:ve])
        assert k == 1, (pname, track)
        return b[:vs] + seg + b[ve:]
    b = setval(b, 'Master_x0020_Gain', 0, MG)
    first_vel = {}
    for (t0, pn) in [(w[0], w[2]) for w in windows]:
        for (r, ln), (v, c) in sorted(rows_hits.get((t0, pn), {}).items()):
            first_vel.setdefault(ln, v)
    for ln in range(16):
        b = setval(b, 'Velocity', ln, first_vel.get(ln, 127))
        b = setval(b, 'Humanize_x0020_Vel', ln, 0)
    # splice: PeerChord block -> DrumGrid, editor blob, trackers + their editors removed
    m = [x for x in blocks(out_txt) if field(x.group(0), 'Name') == pc][0]
    out_txt = out_txt[:m.start()] + b + out_txt[m.end():]
    em = [x for x in blocks(out_txt) if field(x.group(0), 'Name') == ed][0]
    eb = re.sub(r'(^      <Data>).*?(</Data>)', lambda q: q.group(1) + blob + q.group(2), em.group(0), count=1, flags=re.M)
    out_txt = out_txt[:em.start()] + eb + out_txt[em.end():]
    gone = set(trk) | {field(B[n], 'EditorMachine') for n in trk}
    for n in sorted(gone):
        mm = [x for x in blocks(out_txt) if field(x.group(0), 'Name') == n]
        assert len(mm) == 1, n
        out_txt = out_txt[:mm[0].start()] + out_txt[mm[0].end():]
    # connections: tracker -> X becomes DrumGrid ch bus -> X; editors' and PeerChord's connections to Master go
    conns = list(re.finditer(r'^    <MachineConnection>\r\n.*?^    </MachineConnection>\r\n', out_txt, re.M | re.S))
    new = []
    moved = 0
    for c in conns:
        cb = c.group(0)
        s, d = re.search(r'<Source>(.*?)</Source>', cb).group(1), re.search(r'<Destination>(.*?)</Destination>', cb).group(1)
        if s in trk:
            bus = ROLE_BUS[s[0]]
            assert '<SourceChannel>0</SourceChannel>' in cb and '<SourceChannels>\r\n        <int>0</int>' in cb
            cb = cb.replace('<Source>%s</Source>' % s, '<Source>%s</Source>' % dg)
            cb = cb.replace('<SourceChannel>0</SourceChannel>', '<SourceChannel>%d</SourceChannel>' % bus)
            cb = cb.replace('<SourceChannels>\r\n        <int>0</int>', '<SourceChannels>\r\n        <int>%d</int>' % bus)
            moved += 1
        elif s in gone or d in gone:
            continue
        elif s == pc:
            continue
        new.append((c.start(), c.end(), cb))
    for st, en, cb in reversed([(c.start(), c.end(), None) for c in conns]):
        pass
    # rebuild the MachineConnections body in order
    a = out_txt.index(conns[0].group(0)); z = conns[-1].end()
    out_txt = out_txt[:a] + ''.join(cb for _, _, cb in new) + out_txt[z:]
    pairs = re.findall(r'<Source>(.*?)</Source>\s*<Destination>(.*?)</Destination>', out_txt)
    assert len(pairs) == len(set(pairs)), 'duplicate connection pair'
    # sequences: trackers removed, PeerChord's renamed to the DrumGrid with the variant names
    for n in trk:
        s_, _ = seq_of(n)
        assert out_txt.count(s_) == 1; out_txt = out_txt.replace(s_, ''); removed_seq += 1
    s_, _ = seq_of(pc)
    evx = re.findall(r'        <Event>\r\n.*?        </Event>\r\n', s_, re.S)
    assert len(evx) == len(seq_names)
    s2 = s_
    for e, (t0, nm) in zip(evx, seq_names):
        assert '<Time>%d</Time>' % t0 in e
        s2 = s2.replace(e, re.sub(r'<Pattern>.*?</Pattern>', '<Pattern>%s</Pattern>' % nm, e), 1)
    s2 = s2.replace('<Machine>%s</Machine>' % pc, '<Machine>%s</Machine>' % dg)
    out_txt = out_txt.replace(s_, s2)
    total_hits = sum(len(v) for v in rows_hits.values())
    rep.append('M | %s <- %s + %s | editor %s | Master Gain %d (loudest hit %.3f) | %d hits in %d patterns %s | arp steps %d | '
               'chord notes on missing tracks (silent) %d' % (dg, pc, ', '.join(trk), ed, MG, G, total_hits, len(newpats),
               [n for _, n in seq_names], stats['arp_steps'], stats['silent_chord_notes']))
    rep.append('L | %s | lanes %s' % (dg, ['%d %s trk%d w%d %s' % (i + 1, k[0], k[1], k[2], waves[k[2]]) for i, k in enumerate(lanekeys)]))
    rep.append('C | %s | 01 Delay on %d hits, 05 Pitch on %d, 06 Cut on %d, cuts dropped (no free command slot) %d, '
               'hits outside the PeerChord patterns %d, volume-only changes (not carried) %d, connections moved %d' % (
               dg, delays, pitches, cuts, dropped_cut, outside, vol_only, moved))

# ModernSequenceEditor track list
m = re.search(r'(<Name>ModernSequenceEditor</Name>\s*<Data>)(.*?)(</Data>)', out_txt, re.S)
mb = base64.b64decode(m.group(2)); old = struct.unpack_from('<i', mb, 20)[0]
assert len(mb) == 24 + 8 * old and list(struct.unpack_from('<%dq' % old, mb, 24)) == list(range(old))
n = old - removed_seq
out_txt = out_txt[:m.start(2)] + base64.b64encode(mb[:20] + struct.pack('<i', n) + struct.pack('<%dq' % n, *range(n))).decode() + out_txt[m.end(2):]

name = OUT.rsplit('/', 1)[-1].rsplit('.', 1)[0]
out_txt = re.sub(r'(<ReBuzzSong [^>]*? Name=")[^"]*(")', lambda q: q.group(1) + name + q.group(2), out_txt, count=1)
open(OUT, 'wb').write((b'\xef\xbb\xbf' if bom else b'') + out_txt.encode('utf-8'))
import collections as _c
rep.append('O | hits after the drum patterns (arps still running, not written): %s' % dict(_c.Counter((o[0], o[2], o[4]) for o in OUTS)))
rep.append('O | first and last: %s' % ({d: (min(o[1] for o in OUTS if o[0] == d), max(o[1] for o in OUTS if o[0] == d)) for d in sorted({o[0] for o in OUTS})}))
open(REP, 'w').write('\n'.join(rep) + '\n')
print('\n'.join(rep))
