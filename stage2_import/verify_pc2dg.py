"""Checks for pc2dg.py: python3 -I verify_pc2dg.py in.bmxml out.bmxml config.json
- every machine outside the kits (PeerChord, its trackers and their editors, the PeerChord's editor) is byte-identical
- connections: unchanged except tracker sources moved to the DrumGrid (same destination, amp, pan, order) on the
  role's bus; tracker/editor/PeerChord connections to Master gone; every name resolves; no duplicate pairs
- sequences: unchanged except the trackers' removed and the PeerChord's renamed (same times)
- DrumGrid: state v8 parses, lanes wavetable with existing waves, routing = role buses, choke set; editor blob
  round-trips, 125 records per pattern, PatternCore names/lengths = editor patterns, sequence patterns exist
- waves and everything after </Machines> other than connections, sequences, ModernSequenceEditor identical"""
import sys, re, json, base64, struct
import os as _os; sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import mpe
IN, OUT, CFG = sys.argv[1:4]
KITS = json.load(open(CFG))['kits']
rd = lambda p: open(p, 'rb').read().decode('utf-8-sig')
A, Z = rd(IN), rd(OUT)
blocks = lambda t: re.findall(r'^    <Machine>\r\n.*?^    </Machine>\r\n', t, re.M | re.S)
nm = lambda b: re.search(r'^      <Name>(.*?)</Name>', b, re.M).group(1)
fld = lambda b, n: (re.search(r'^      <%s>(.*?)</%s>' % (n, n), b, re.M) or [None, None])[1]
BA = {nm(b): b for b in blocks(A)}; BZ = {nm(b): b for b in blocks(Z)}
gone, trk_of, ed_of = set(), {}, {}
for dg, pc in KITS.items():
    data = base64.b64decode(fld(BA[pc], 'Data'))
    trk = [n.decode() for n in re.findall(rb'\xff([^\x00\xff]+)\x00\xff', data)]
    trk_of[dg] = trk; ed_of[dg] = fld(BA[pc], 'EditorMachine')
    gone |= set(trk) | {fld(BA[n], 'EditorMachine') for n in trk} | {pc}
same = [n for n in BA if n not in gone and n not in ed_of.values()]
bad = [n for n in same if BA[n] != BZ.get(n)]
print('untouched machines identical:', not bad, len(same), bad[:5])
assert not bad
assert [n for n in BZ if n not in BA] == [] or set(BZ) - set(BA) == set(KITS), set(BZ) - set(BA)
print('machines', len(BA), '->', len(BZ), '| removed', sorted(set(BA) - set(BZ))[:8], '... added', sorted(set(BZ) - set(BA)))
order_a = [nm(b) for b in blocks(A) if nm(b) not in gone or nm(b) in KITS.values()]
order_z = [nm(b) for b in blocks(Z)]
inv = {pc: dg for dg, pc in KITS.items()}
assert [inv.get(n, n) for n in order_a] == order_z, 'machine order'
# connections
cA = re.findall(r'^    <MachineConnection>\r\n.*?^    </MachineConnection>\r\n', A, re.M | re.S)
cZ = re.findall(r'^    <MachineConnection>\r\n.*?^    </MachineConnection>\r\n', Z, re.M | re.S)
src = lambda c: re.search(r'<Source>(.*?)</Source>', c).group(1)
dst = lambda c: re.search(r'<Destination>(.*?)</Destination>', c).group(1)
BUS = dict(k=1, s=2, h=3, t=4, c=5)
exp = []
for c in cA:
    s, d = src(c), dst(c)
    dg = [k for k, v in trk_of.items() if s in v]
    if dg:
        b = BUS[s[0]]
        exp.append(c.replace('<Source>%s<' % s, '<Source>%s<' % dg[0]).replace('<SourceChannel>0<', '<SourceChannel>%d<' % b)
                   .replace('<SourceChannels>\r\n        <int>0<', '<SourceChannels>\r\n        <int>%d<' % b))
    elif s in gone or d in gone: continue
    else: exp.append(c)
assert exp == cZ, 'connections'
names = set(BZ)
assert all(src(c) in names and dst(c) in names for c in cZ)
pairs = [(src(c), dst(c)) for c in cZ]; assert len(pairs) == len(set(pairs))
print('connections: %d -> %d, %d moved to DrumGrid buses, all resolve, no duplicates' % (len(cA), len(cZ), sum(1 for c in cZ if src(c) in KITS)))
# sequences
sA = re.findall(r'^    <Sequence>\r\n.*?^    </Sequence>\r\n', A, re.M | re.S)
sZ = re.findall(r'^    <Sequence>\r\n.*?^    </Sequence>\r\n', Z, re.M | re.S)
sm = lambda s: re.search(r'<Machine>(.*?)</Machine>', s).group(1)
keepA = [s for s in sA if sm(s) not in gone or sm(s) in KITS.values()]
assert len(keepA) == len(sZ)
for a, z in zip(keepA, sZ):
    if sm(a) in inv:
        assert sm(z) == inv[sm(a)]
        assert re.findall(r'<Time>(\d+)</Time>', a) == re.findall(r'<Time>(\d+)</Time>', z)
    else: assert a == z
print('sequences: %d -> %d, kits renamed with the same times' % (len(sA), len(sZ)))
assert all(sm(s) in names for s in sZ)
# DrumGrids
waves = {int(i) + 1 for i in re.findall(r'^    <Wave>\r\n      <Name>.*?</Name>\r\n      <Index>(\d+)</Index>', Z, re.M)}
for dg in KITS:
    b = BZ[dg]
    assert fld(b, 'Library') == 'Pedal DrumGrid' and fld(b, 'EditorMachine') == ed_of[dg]
    st = base64.b64decode(fld(b, 'Data')); assert st[0] == 2
    x = st[5:].decode('utf-8-sig'); sb = base64.b64decode(re.search(r'<base64Binary>(.*?)</base64Binary>', x).group(1))
    magic, ver = struct.unpack_from('<IB', sb, 0); assert (magic, ver) == (0x44475250, 8)
    o = 5; pl = struct.unpack_from('<H', sb, o)[0]; o += 2 + pl; flags, form, n = sb[o], sb[o + 1], sb[o + 2]; o += 3
    assert (flags, form, n) == (0, 0, 16)
    lanes = []
    for i in range(16):
        kind = sb[o]; L = struct.unpack_from('<H', sb, o + 1)[0]; name = sb[o + 3:o + 3 + L].decode(); o += 3 + L
        choke = struct.unpack_from('<i', sb, o)[0]; o += 4
        wi = None
        if kind == 1: wi = struct.unpack_from('<i', sb, o)[0]; o += 4; assert wi in waves, (dg, wi)
        else: assert kind == 0
        lanes.append((kind, name, choke, wi))
    outs = list(sb[o:o + 16]); assert o + 16 == len(sb)
    for (kind, name, choke, wi), ob in zip(lanes, outs):
        if kind: assert ob == BUS[name[0]] and choke >= 1, (dg, name, ob)
    eb = base64.b64decode(fld(BZ[ed_of[dg]], 'Data')); pats = mpe.decode(eb); assert mpe.encode(pats) == eb
    pc_ = dict(re.findall(r'<Pattern>\s*<Name>(.*?)</Name>\s*<Length>(\d+)</Length>', b))
    assert {p['name'].decode(): str(p['beats'] * p['rpb']) for p in pats} == pc_
    nh = 0
    for p in pats:
        assert len(p['recs']) == 29 + 16 * 6 and all(r['m'] == dg.encode() for r in p['recs'])
        for i in range(16):
            for pos, v in p['recs'][i]['ev']:
                assert v == 1 and lanes[i][0] == 1; nh += 1
    seqp = re.findall(r'<Pattern>(.*?)</Pattern>', [s for s in sZ if sm(s) == dg][0])
    assert set(seqp) <= set(pc_)
    print('%s: lanes %d, buses ok, editor round-trips, %d patterns, %d hits, sequence %s' % (dg, sum(1 for l in lanes if l[0]), len(pats), nh, seqp))
# the rest of the file
tail = lambda t: re.sub(r'<Name>ModernSequenceEditor</Name>\s*<Data>.*?</Data>', '', t[t.index('</Machines>'):], flags=re.S)
ta = re.sub(r'<MachineConnections>.*?</MachineConnections>|<Sequences>.*?</Sequences>', '', tail(A), flags=re.S)
tz = re.sub(r'<MachineConnections>.*?</MachineConnections>|<Sequences>.*?</Sequences>', '', tail(Z), flags=re.S)
assert ta == tz, 'tail'
mse = lambda t: re.sub(r'(<Name>ModernSequenceEditor</Name>\s*<Data>).*?(</Data>)', r'\1\2', t, flags=re.S)
ha = A[:A.index('<Machines>')]; hz = Z[:Z.index('<Machines>')]
assert re.sub(r' Name="[^"]*"', '', mse(ha)) == re.sub(r' Name="[^"]*"', '', mse(hz))
def msen(t):
    b = base64.b64decode(re.search(r'<Name>ModernSequenceEditor</Name>\s*<Data>(.*?)</Data>', t, re.S).group(1))
    n = struct.unpack_from('<i', b, 20)[0]; assert list(struct.unpack_from('<%dq' % n, b, 24)) == list(range(n)) and len(b) == 24 + 8 * n
    return n
print('ModernSequenceEditor list %d -> %d (sequences %d -> %d)' % (msen(A), msen(Z), len(sA), len(sZ)))
assert msen(A) - msen(Z) == len(sA) - len(sZ)
print('waves, song settings and header identical (song Name aside); OK')
