"""SampleGrid 3 BETA 1 - S16 -> Pedal DrumGrid (v1.8.x, 29 globals + 6 track params x 16) inside a ReBuzz .bmxml.

usage: python3 -I sg2dg.py in.bmxml drums_singer_ref.bmxml out.bmxml config.json report.txt
config: {"machines": {"SGrid name": "DrumGrid name", ...}}

Per SampleGrid: the machine block is replaced by the reference DrumGrid block (renamed, SG position / mute kept),
its pattern editor blob is rewritten in the DrumGrid layout (same editor machine, same pattern names and lengths),
and every reference to the name (connections, sequences) follows. Everything else stays byte-identical.

Mapping (claude/ReBuzz_SampleGrid_to_DrumGrid_Port_Analysis_2026-11-10.md, ..._amanita_virosa_2026-11-28.md):
- lanes: Wave No 0 (auto) -> wavetable lane, WaveIndex (1-based) = First Wave + lane; name = wave name;
  Group 1..8 (Output N) -> lane bus N; group 0 -> default bus (lane + 1); no choke.
- Trigger n = 1 -> Trig n+1; Trigger n = 0 dropped (DrumGrid has no stop without a hit).
- level g = track Volume x Velocity x global Volume x Velocity / 128^4, held, walked along the sequence;
  Velocity = round(127 g / G), Master Gain = round(100 G), G = max g of the machine (Master Gain capped at 254).
  Velocity is written at row 0 of every pattern (patterns self-contained) and wherever g changes.
- Human Vel h -> Humanize Vel round(h * 100 / 128). Global Human Vel in patterns (tormalescent): written on every
  kit lane's Humanize Vel at that row, and as their start value; only when no track Human Vel is set anywhere in
  the machine (asserted), since how SampleGrid combines the two is not known.
- 02 xy retrigger (x Len Units of tick/6 = 2x DrumGrid subticks, y ticks): interval a multiple of 12 subticks ->
  explicit hits on rows; > 12 -> explicit hits, each with 01 Delay = remainder; < 12 -> native 02 (iv << 4 | y).
  Explicit hits carry the held level of their row.
- Shuffle: not carried over when Size <= 32 (below one DrumGrid subtick); larger sizes stop the script unless the
  config has "shuffle": "drop" (tormalescent: Size 128 at Step 12/16, about 0.25 tick); the report then says what
  was dropped.
"""
import sys, re, json, base64, struct
import os as _os; sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import mpe

IN, REF, OUT, CFG, REP = sys.argv[1:6]
_CFG = json.load(open(CFG)); MAP = _CFG['machines']
SHUF_DROP = _CFG.get('shuffle') == 'drop'
assert _CFG.get('shuffle') in (None, 'drop'), _CFG.get('shuffle')
NL = '\r\n'
SUB = 12                      # DrumGrid subticks per tick
rep = []

def read(p):
    b = open(p, 'rb').read(); bom = b.startswith(b'\xef\xbb\xbf')
    return (b[3:] if bom else b).decode('utf-8'), bom
txt, bom = read(IN)
ref, _ = read(REF)
if '\r\n' not in ref: ref = ref.replace('\n', '\r\n')       # git checkout may have LF

def blocks(t):
    return [m for m in re.finditer(r'^    <Machine>\r\n.*?^    </Machine>\r\n', t, re.M | re.S)]
def field(b, n):
    m = re.search(r'^      <%s>(.*?)</%s>' % (n, n), b, re.M); return m.group(1) if m else None
def setfield(b, n, v):
    new, k = re.subn(r'^(      <%s>).*?(</%s>)' % (n, n), lambda m: m.group(1) + v + m.group(2), b, count=1, flags=re.M)
    assert k == 1, n; return new
dec = lambda n: re.sub(r'_x([0-9A-F]{4})_', lambda m: chr(int(m.group(1), 16)), n)

refdg = [m.group(0) for m in blocks(ref) if field(m.group(0), 'Library') == 'Pedal DrumGrid']
assert len(refdg) == 1
REFB = refdg[0]

def groups(b):
    """[(type, [(name, min, max, nov, {track: value})])] from a machine block's ParameterGroups."""
    out = []
    for g in re.findall(r'<ParameterGroup>(.*?)</ParameterGroup>', b, re.S):
        ps = []
        for p in re.findall(r'<Parameter>(.*?)</Parameter>', g, re.S):
            f = lambda t: re.search(r'<%s>(.*?)</%s>' % (t, t), p, re.S).group(1)
            vals = {int(t): int(v) for t, v in re.findall(r'<Track>(\d+)</Track>\s*<Value>(-?\d+)</Value>', p)}
            ps.append((dec(f('Name')), int(f('MinValue')), int(f('MaxValue')), int(f('NoValue')), vals))
        out.append((re.search(r'<Type>(\w+)</Type>', g).group(1), ps))
    return out

RG = groups(REFB)
assert [t for t, _ in RG] == ['Input', 'Global', 'Track']
DG_G = [p[0] for p in RG[1][1]]; DG_T = [p[0] for p in RG[2][1]]
assert DG_G[:16] == ['Trig %d' % i for i in range(1, 17)] and DG_G[16:21] == ['Swing', 'Swing Unit', 'Swing Phase', 'Humanize', 'Master Gain']
assert DG_T == ['Velocity', 'Humanize Vel', 'Command 1', 'Argument 1', 'Command 2', 'Argument 2']
NGD = len(DG_G)
GI = {n: i for i, n in enumerate(DG_G)}; TI = {n: NGD + i for i, n in enumerate(DG_T)}

waves = {int(i): dec(n) for n, i in re.findall(r'^    <Wave>\r\n      <Name>(.*?)</Name>\r\n      <Index>(\d+)</Index>', txt, re.M)}
assert waves, 'no waves found'
editors = {field(m.group(0), 'Name'): (m, field(m.group(0), 'Data')) for m in blocks(txt)}
seqs = re.findall(r'^    <Sequence>\r\n.*?^    </Sequence>\r\n', txt, re.M | re.S)

def seq_of(name):
    out = []
    for s in seqs:
        if re.search(r'<Machine>%s</Machine>' % re.escape(name), s):
            out += [(int(t), p) for t, p in re.findall(r'<Time>(\d+)</Time>\s*<Type>PlayPattern</Type>\s*<Span>\d+</Span>\s*<Pattern>(.*?)</Pattern>', s, re.S)]
    return sorted(out)

def state_bytes(lanes, outs):
    b = struct.pack('<IB', 0x44475250, 8) + struct.pack('<H', 0) + bytes([0, 0]) + bytes([16])
    for kind, name, widx in lanes:
        nb = name.encode('utf-8')
        b += bytes([kind]) + struct.pack('<H', len(nb)) + nb + struct.pack('<i', 0)
        if kind == 1: b += struct.pack('<i', widx)
    return b + bytes(outs)

def wrap_state(sb):
    x = '<?xml version="1.0" encoding="utf-8"?>\r\n<base64Binary>%s</base64Binary>' % base64.b64encode(sb).decode()
    xb = b'\xef\xbb\xbf' + x.encode()
    return base64.b64encode(b'\x02' + struct.pack('<i', len(xb)) + xb).decode()

out_txt = txt
total = {'hits': 0, 'zero': 0, 'explicit_roll_hits': 0, 'native_rolls': 0}
for sg, dg in MAP.items():
    m = [x for x in blocks(out_txt) if field(x.group(0), 'Name') == sg]
    assert len(m) == 1, sg
    sgb = m[0].group(0)
    assert field(sgb, 'Library').startswith('SampleGrid 3'), sg
    G = groups(sgb)
    sgG = [p[0] for p in G[1][1]]; sgT = [p[0] for p in G[2][1]]
    ng = len(sgG)
    gval = {p[0]: p[4].get(0) for p in G[1][1]}
    tval = {p[0]: p[4] for p in G[2][1]}
    ed = field(sgb, 'EditorMachine')
    pats = mpe.decode(base64.b64decode(editors[ed][1]))
    pat_by = {p['name'].decode('latin1'): p for p in pats}
    # lanes
    lanes, outs = [], []
    for t in range(16):
        wn = tval['Wave No'][t]; grp = tval['Group'][t]
        assert wn == 0, (sg, t, 'explicit Wave No not handled')
        outs.append(grp if 1 <= grp <= 8 else t + 1)
    fw = gval['First Wave']
    # events per pattern: {(param name, track or None): {row: value}}
    def events(p):
        ev = {}
        for r in p['recs']:
            if not r['ev']: continue
            assert r['m'] == sg.encode(), (sg, r['m'])
            nm = sgG[r['ci']] if r['ci'] < ng else sgT[r['ci'] - ng]
            key = (nm, None) if r['ci'] < ng else (nm, r['tr'])
            for pos, v in r['ev']:
                assert pos % 240 == 0, (sg, 'off-row event')
                ev.setdefault(key, {})[pos // 240] = v
        return ev
    EV = {n: events(p) for n, p in pat_by.items()}
    used_lanes = set(); shuf = {}; ghv_used = set()
    for n, ev in EV.items():
        for (nm, tr), d in ev.items():
            if nm.startswith('Trigger ') and tr is None: used_lanes.add(int(nm.split()[1]))
            assert not (nm == 'Trigger' and tr is not None), (sg, 'track Trigger column not handled')
            if nm == 'First Wave': assert set(d.values()) == {fw}, (sg, 'First Wave changes')
            if nm == 'Shuffle Size' and max(d.values()) > 32:
                assert SHUF_DROP, (sg, 'shuffle too large to drop')
                shuf.setdefault('size', set()).update(d.values())
            if nm == 'Shuffle Step' and SHUF_DROP: shuf.setdefault('step', set()).update(d.values())
            if nm in ('Wave No', 'Group', 'Tune', 'Pan', 'Start', 'End', 'Len Unit'):
                raise SystemExit('%s: %s in patterns not handled' % (sg, nm))
    if shuf.get('size'):
        rep.append('S | %s | shuffle dropped: Size %s (about %s tick), Step %s' % (dg, sorted(shuf['size']),
            '/'.join('%.2f' % (z / 254 * 0.5) for z in sorted(shuf['size'])), sorted(shuf.get('step', ()))))
    # every lane SampleGrid had set up (a bus and a wave) gets its wave, played or not
    hit_lanes = set(used_lanes)
    kit_lanes = {t for t in range(16) if 1 <= tval['Group'][t] <= 8 and (fw + t - 1) in waves}
    assert hit_lanes <= kit_lanes, (sg, 'hits on a lane without a wave', hit_lanes - kit_lanes)
    used_lanes = kit_lanes
    lanes = [(1, waves[fw + t - 1], fw + t) if t in used_lanes else (0, '', 0) for t in range(16)]
    # levels along the sequence
    hold = {'gv': gval['Volume'], 'gl': gval['Velocity'], 'tv': dict(tval['Volume']), 'tl': dict(tval['Velocity'])}
    def g_of(h, t): return h['tv'][t] * h['tl'][t] * h['gv'] * h['gl'] / 128.0 ** 4
    start_levels = {}; gmax = max(g_of(hold, t) for t in used_lanes)
    order = seq_of(sg)
    for time, pn in order:
        snap = {t: g_of(hold, t) for t in range(16)}
        if pn in start_levels:
            if start_levels[pn] != snap: rep.append('W | %s | pattern %s starts at different levels on later plays; first kept' % (dg, pn))
        else:
            start_levels[pn] = snap
        ev = EV[pn]; rows = pat_by[pn]['beats'] * pat_by[pn]['rpb']
        for row in range(rows):
            for (nm, tr), d in ev.items():
                if row in d:
                    if nm == 'Volume' and tr is None: hold['gv'] = d[row]
                    if nm == 'Velocity' and tr is None: hold['gl'] = d[row]
                    if nm == 'Volume' and tr is not None: hold['tv'][tr] = d[row]
                    if nm == 'Velocity' and tr is not None: hold['tl'][tr] = d[row]
            gmax = max([gmax] + [g_of(hold, t) for t in used_lanes])
    init = {t: g_of({'gv': gval['Volume'], 'gl': gval['Velocity'], 'tv': tval['Volume'], 'tl': tval['Velocity']}, t) for t in range(16)}
    G_ = gmax
    mg = min(254, round(100 * G_))
    vel = lambda g: max(0, min(127, round(127 * g / G_)))
    # new editor patterns
    newpats = []
    for p in pats:
        pn = p['name'].decode('latin1'); ev = EV[pn]; rows = p['beats'] * p['rpb']
        lv = dict(start_levels.get(pn, init))
        h = {'gv': None, 'gl': None}
        # rebuild per-row held values inside the pattern
        tv = {t: None for t in range(16)}; tl = {t: None for t in range(16)}
        # reconstruct component values at pattern start from the walk is not needed: derive per-row g by replaying
        comp = {'gv': gval['Volume'], 'gl': gval['Velocity'], 'tv': dict(tval['Volume']), 'tl': dict(tval['Velocity'])}
        # find the component state at the pattern's first play
        st = {'gv': gval['Volume'], 'gl': gval['Velocity'], 'tv': dict(tval['Volume']), 'tl': dict(tval['Velocity'])}
        for time, qn in order:
            if qn == pn: comp = {k: (dict(v) if isinstance(v, dict) else v) for k, v in st.items()}; break
            q = pat_by[qn]; qev = EV[qn]
            for row in range(q['beats'] * q['rpb']):
                for (nm, tr), d in qev.items():
                    if row in d:
                        if nm == 'Volume' and tr is None: st['gv'] = d[row]
                        if nm == 'Velocity' and tr is None: st['gl'] = d[row]
                        if nm == 'Volume' and tr is not None: st['tv'][tr] = d[row]
                        if nm == 'Velocity' and tr is not None: st['tl'][tr] = d[row]
        rowg = []
        for row in range(rows):
            for (nm, tr), d in ev.items():
                if row in d:
                    if nm == 'Volume' and tr is None: comp['gv'] = d[row]
                    if nm == 'Velocity' and tr is None: comp['gl'] = d[row]
                    if nm == 'Volume' and tr is not None: comp['tv'][tr] = d[row]
                    if nm == 'Velocity' and tr is not None: comp['tl'][tr] = d[row]
            rowg.append({t: g_of(comp, t) for t in range(16)})
        trig = {t: set() for t in range(16)}
        for t in range(16):
            for row, v in ev.get(('Trigger %d' % t, None), {}).items():
                if v == 1: trig[t].add(row); total['hits'] += 1
                elif v == 0: total['zero'] += 1
                else: raise SystemExit('%s: Trigger value %d' % (sg, v))
        cmd = {t: {} for t in range(16)}          # row -> (cmd, arg) slot 1
        hum = {}
        for t in range(16):
            c1 = ev.get(('Command 1', t), {}); a1 = ev.get(('Argument 1', t), {})
            assert not ev.get(('Command 2', t)), (sg, 'Command 2 not handled')
            for row, c in c1.items():
                a = a1.get(row, 0)
                if c != 2: raise SystemExit('%s: command %02X not handled' % (sg, c))
                x, y = a >> 4, a & 15
                iv = 2 * x                                   # subticks (Len Unit 6 -> tick/6 = 2 subticks)
                assert tval['Len Unit'][t] == 0 and gval['Len Unit'] == 6, (sg, 'Len Unit')
                if row not in trig[t]:
                    raise SystemExit('%s: retrigger without a hit at %s row %d lane %d' % (sg, pn, row, t))
                if iv % SUB == 0 or iv > SUB:
                    k = 1; n_add = 0
                    while k * iv < y * SUB:
                        at = row * SUB + k * iv; r2, rem = divmod(at, SUB)
                        if r2 < rows:
                            trig[t].add(r2)
                            if rem: cmd[t][r2] = (1, rem)
                            n_add += 1
                        k += 1
                    total['explicit_roll_hits'] += n_add
                    rep.append('R | %s | %s row %d lane %d | 02 %02X: every %d subticks for %d ticks -> %d explicit hits%s' % (
                        dg, pn, row, t + 1, a, iv, y, n_add, ' with 01 delays' if iv % SUB else ''))
                else:
                    cmd[t][row] = (2, (iv << 4) | y); total['native_rolls'] += 1
                    rep.append('R | %s | %s row %d lane %d | 02 %02X -> native 02 %02X (single velocity)' % (dg, pn, row, t + 1, a, (iv << 4) | y))
        for t in range(16):
            hv = ev.get(('Human Vel', t), {})
            for row, h_ in hv.items(): hum.setdefault(t, {})[row] = round(h_ * 100 / 128)
        ghv = ev.get(('Human Vel', None), {})
        if ghv:
            assert not any(tval['Human Vel'].values()) and not any(
                v for e in EV.values() for (nm, tr), d in e.items() if nm == 'Human Vel' and tr is not None for v in d.values()), \
                (sg, 'global and track Human Vel both set')
            ghv_used.update(ghv.values())
            for t in used_lanes:
                for row, h_ in ghv.items(): hum.setdefault(t, {})[row] = round(h_ * 100 / 128)
        # records
        recs = []
        def rec(ci, tr, evs): return dict(m=dg.encode(), ci=ci, tr=tr, flag=0, ev=sorted(evs), tail=[p['rpb']] * p['beats'])
        for i in range(NGD):
            evs = []
            if i < 16: evs = [(r * 240, 1) for r in sorted(trig[i])]
            recs.append(rec(i, 0, evs))
        for t in range(16):
            velev = []
            if t in used_lanes:
                last = None
                for row in range(rows):
                    v = vel(rowg[row][t])
                    if row == 0 or v != last: velev.append((row * 240, v)); last = v
            humev = [(r * 240, v) for r, v in sorted(hum.get(t, {}).items())]
            c1 = [(r * 240, c) for r, (c, a) in sorted(cmd[t].items())]
            a1 = [(r * 240, a) for r, (c, a) in sorted(cmd[t].items())]
            for ci, evs in zip(range(NGD, NGD + 6), (velev, humev, c1, a1, [], [])):
                recs.append(rec(ci, t, evs))
        newpats.append(dict(name=p['name'], beats=p['beats'], rpb=p['rpb'], recs=recs))
    blob = base64.b64encode(mpe.encode(newpats)).decode()
    # machine block
    b = REFB
    b = setfield(b, 'Name', dg)
    b = setfield(b, 'EditorMachine', ed)
    for f in ('X', 'Y', 'IsMuted', 'IsBypassed'):
        b = setfield(b, f, field(sgb, f))
    b = re.sub(r'(^      <Data>).*?(</Data>)', lambda q: q.group(1) + wrap_state(state_bytes(lanes, outs)) + q.group(2), b, count=1, flags=re.M)
    # PatternCore: SG pattern names/lengths, empty columns (playback uses the editor)
    pc = ''.join('        <Pattern>' + NL + '          <Name>%s</Name>' % n + NL + '          <Length>%s</Length>' % L + NL +
                 '          <Columns />' + NL + '        </Pattern>' + NL
                 for n, L in re.findall(r'<Pattern>\s*<Name>(.*?)</Name>\s*<Length>(\d+)</Length>', sgb))
    b = re.sub(r'(^      <Patterns>\r\n).*?(^      </Patterns>\r\n)', lambda q: q.group(1) + pc + q.group(2), b, count=1, flags=re.M | re.S) \
        if '<Patterns>\r\n' in b else re.sub(r'^      <Patterns />\r\n', '      <Patterns>' + NL + pc + '      </Patterns>' + NL, b, count=1, flags=re.M)
    # saved parameter values: Master Gain, per-lane Velocity / Humanize Vel at song start
    def setval(b, pname, track, v):
        i = b.index('<Name>%s</Name>' % pname)
        vs = b.rindex('<Values>', 0, i); ve = b.index('</Values>', vs)
        seg, k = re.subn(r'(<Track>%d</Track>\s*<Value>)-?\d+(</Value>)' % track, r'\g<1>%d\2' % v, b[vs:ve])
        assert k == 1, (pname, track)
        return b[:vs] + seg + b[ve:]
    b = setval(b, 'Master_x0020_Gain', 0, mg)
    for t in range(16):
        b = setval(b, 'Velocity', t, vel(init[t]) if t in used_lanes else 127)
        hv0 = gval['Human Vel'] if ghv_used and t in used_lanes else tval['Human Vel'][t]
        b = setval(b, 'Humanize_x0020_Vel', t, round(hv0 * 100 / 128))
    if ghv_used:
        rep.append('H | %s | global Human Vel %s in patterns (saved %d) -> Humanize Vel %s on every kit lane' % (
            dg, sorted(ghv_used), gval['Human Vel'], sorted(round(h_ * 100 / 128) for h_ in ghv_used)))
    rep.append('M | %s <- %s | editor %s | First Wave %d | lanes %s | buses %s | G %.3f Master Gain %d | start velocities %s' % (
        dg, sg, ed, fw, [(t + 1, waves[fw + t - 1]) for t in sorted(used_lanes)], outs[:10], G_, mg,
        [vel(init[t]) for t in sorted(used_lanes)]))
    out_txt = out_txt[:m[0].start()] + b + out_txt[m[0].end():]
    # editor blob
    em = [x for x in blocks(out_txt) if field(x.group(0), 'Name') == ed][0]
    eb = re.sub(r'(^      <Data>).*?(</Data>)', lambda q: q.group(1) + blob + q.group(2), em.group(0), count=1, flags=re.M)
    out_txt = out_txt[:em.start()] + eb + out_txt[em.end():]
    # references
    out_txt = re.sub(r'(^      <(?:Source|Destination|Machine)>)%s(</(?:Source|Destination|Machine)>)' % re.escape(sg),
                     lambda q: q.group(1) + dg + q.group(2), out_txt, flags=re.M)

assert not any(re.search(r'>%s<' % re.escape(sg), out_txt) for sg in MAP)
name = OUT.rsplit('/', 1)[-1].rsplit('.', 1)[0]
out_txt = re.sub(r'(<ReBuzzSong [^>]*? Name=")[^"]*(")', lambda q: q.group(1) + name + q.group(2), out_txt, count=1)
open(OUT, 'wb').write((b'\xef\xbb\xbf' if bom else b'') + out_txt.encode('utf-8'))
rep.append('T | hits %(hits)d, Trigger 0 dropped %(zero)d, explicit roll hits added %(explicit_roll_hits)d, native rolls %(native_rolls)d' % total)
open(REP, 'w').write('\n'.join(rep) + '\n')
print('\n'.join(rep))
