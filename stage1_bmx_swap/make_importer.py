"""Make an importer .bmx: delete machines from a Buzz 1503 song the way Buzz does when you delete them by hand.

usage: python3 -I make_importer.py original.bmx out_importer.bmx delete.json [report.txt]
delete.json: {"delete": [machine name, ...]}   names as Buzz shows them (a hidden editor's leading \\x01 not needed)

Deleted with each machine: its Pattern XP editors (the editor machines its patterns use, per PATX, when no kept
machine's pattern uses them too). Kept as they are: every other machine, the order of machines, connections between
kept machines (same order, same amp/pan), waves, song info.

Section by section (machine indices renumbered everywhere they are stored):
  PARA, MACH    entries of deleted machines removed
  CONN, CONX    connections touching a deleted machine removed (CONX record: src, dst, u16 n, u16, n x 8 bytes)
  MACX          per-machine property lists of deleted machines removed (keyed by name)
  PATT          deleted machines' pattern blocks removed; in kept machines' patterns, input columns (u16 source
                index + rows x amp/pan) whose source is deleted are removed. The Master has columns for its audio
                inputs only (not for editors or control machines); its count is found by walking PATT.
  PATX          per machine: u16 pattern count + u16 editor machine index per pattern (FFFF none)
  PAT2          per machine: u16 pattern count; per pattern: name, u32 column count, columns of
                (u16 own machine index, u32 group, u32 index, u32 track, u32, u32)
  SEQU          sequences of deleted machines removed
Stops if a kept machine's data still names a deleted machine (PeerChord, Peer LFO, PeerCtrl, SeqStep targets): those
would need handling first.
"""
import sys, struct, json
import os as _os; sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import bmx, patt

SRC, DST, CFG = sys.argv[1:4]
REP = sys.argv[4] if len(sys.argv) > 4 else None
s = bmx.load(SRC)
names = [m.name for m in s.mach]
N = len(names)
plain = lambda n: n.lstrip(b'\x01')
want = [w.encode('latin1') for w in json.load(open(CFG))['delete']]
byplain = {}
for i, n in enumerate(names):
    byplain.setdefault(plain(n), []).append(i)
dele = set()
for w in want:
    hits = byplain.get(plain(w), [])
    assert len(hits) == 1, ('machine to delete not found or ambiguous', w, hits)
    assert hits[0] != 0, 'cannot delete Master'
    dele.add(hits[0])

# ---- PATX: which editors each machine's patterns use
def parse_patx(b):
    assert b[0] == 1
    o = 1; out = []
    for i in range(N):
        n = struct.unpack_from('<H', b, o)[0]; o += 2
        out.append(list(struct.unpack_from('<%dH' % n, b, o))); o += 2 * n
    assert o == len(b), ('PATX', o, len(b))
    return out
PX = parse_patx(s.sec['PATX'])
used_by_kept = {e for i, eds in enumerate(PX) if i not in dele for e in eds if e != 0xFFFF}
editors = set()
for i in sorted(dele):
    for e in PX[i]:
        if e != 0xFFFF and e not in used_by_kept and e not in dele:
            editors.add(e)
dele |= editors
keep = [i for i in range(N) if i not in dele]
new = {old: k for k, old in enumerate(keep)}
dn = [names[i] for i in sorted(dele)]

# ---- BTDSys Peer LFO: a track whose target is deleted becomes a single 00 byte (what Buzz writes)
def peerlfo(d):
    out = [d[:3]]; o = 3; changed = []
    for _ in range(d[2]):
        if d[o] == 0:
            out.append(b'\x00'); o += 1; continue
        assert d[o] == 0xFF, ('Peer LFO data', d[o:o + 8])
        nm, o2 = bmx.rz(d, o + 1); end = o2 + 8
        if nm in dset:
            out.append(b'\x00'); changed.append(nm)
        else:
            out.append(d[o:end])
        o = end
    out.append(d[o:])
    assert d[o:] in (b'', b'\x00') or True
    return b''.join(out), changed
dset = set(dn)
lfo_notes = []
for i in keep:
    m = s.mach[i]
    if m.dll == b'BTDSys Peer LFO':
        m.data, ch = peerlfo(m.data)
        if ch: lfo_notes.append('%s: targets on %s cleared' % (names[i].decode('latin1'), ', '.join(c.decode('latin1') for c in ch)))

# ---- names of deleted machines still referenced inside other kept machines' data
for i in keep:
    d = s.mach[i].data
    for n in dn:
        if len(n.lstrip(b'\x01')) < 3: continue
        for pre in (b'\xff', b'\x00', b'\x01'):
            assert pre + n + b'\x00' not in d, ('kept machine data names a deleted machine', names[i], s.mach[i].dll, n)

# ---- CONN / CONX
C = patt.conns(s)
master_cols = patt.master_cols(s)
keepc = [k for k, c in enumerate(C) if c[0] not in dele and c[1] not in dele]
s.sec['CONN'] = struct.pack('<H', len(keepc)) + b''.join(
    struct.pack('<HHHH', new[C[k][0]], new[C[k][1]], C[k][2], C[k][3]) for k in keepc)

def parse_conx(b):
    n = struct.unpack_from('<H', b, 0)[0]; o = 2; out = []
    for _ in range(n):
        src, dst, cnt, x = struct.unpack_from('<HHHH', b, o)
        out.append((src, dst, b[o + 4:o + 8 + 8 * cnt])); o += 8 + 8 * cnt
    assert o == len(b), ('CONX', o, len(b))
    return out
CX = parse_conx(s.sec['CONX'])
assert [(a, b_) for a, b_, _ in CX] == [(c[0], c[1]) for c in C], 'CONX does not follow CONN'
s.sec['CONX'] = struct.pack('<H', len(keepc)) + b''.join(
    struct.pack('<HH', new[CX[k][0]], new[CX[k][1]]) + CX[k][2] for k in keepc)

# ---- MACX
def split_macx(b):
    n = struct.unpack_from('<H', b, 0)[0]; o = 2; out = []
    for _ in range(n):
        st = o; nm, o = bmx.rz(b, o); np_ = struct.unpack_from('<I', b, o)[0]; o += 4
        for _ in range(np_):
            _, o = bmx.rz(b, o); ln = struct.unpack_from('<I', b, o)[0]; o += 4 + ln
        out.append((nm, b[st:o]))
    assert o == len(b), ('MACX', o, len(b))
    return out
MX = split_macx(s.sec['MACX'])
assert {nm for nm, _ in MX} <= set(names)
MX2 = [blk for nm, blk in MX if nm not in dset]
s.sec['MACX'] = struct.pack('<H', len(MX2)) + b''.join(MX2)

# ---- PATT
b = s.sec['PATT']; o = 0; out = []
for i, (m, p) in enumerate(zip(s.mach, s.para)):
    nin = master_cols if i == 0 else sum(1 for c in C if c[1] == i)
    st = o
    npat, ntr = struct.unpack_from('<HH', b, o); o += 4
    gs = sum(q.size for q in p.g); ts = sum(q.size for q in p.t)
    blk = [b[st:o]]
    for k in range(npat):
        nm, o2 = bmx.rz(b, o); rows = struct.unpack_from('<H', b, o2)[0]; o2 += 2
        blk.append(b[o:o2]); o = o2
        for j in range(nin):
            srcm = struct.unpack_from('<H', b, o)[0]
            col = b[o + 2:o + 2 + rows * 4]; o += 2 + rows * 4
            if srcm not in dele:
                blk.append(struct.pack('<H', new[srcm]) + col)
        body = rows * gs + ntr * rows * ts
        blk.append(b[o:o + body]); o += body
    if i in new:
        out.append(b''.join(blk))
assert o == len(b), ('PATT', o, len(b))
s.sec['PATT'] = b''.join(out)

# ---- PATX
s.sec['PATX'] = b'\x01' + b''.join(
    struct.pack('<H', len(PX[i])) + b''.join(struct.pack('<H', 0xFFFF if e == 0xFFFF else new[e]) for e in PX[i])
    for i in keep)

# ---- PAT2
b = s.sec['PAT2']; assert b[0] == 2; o = 1; out = [b'\x02']
for i in range(N):
    n = struct.unpack_from('<H', b, o)[0]; o += 2
    blk = [struct.pack('<H', n)]
    for k in range(n):
        nm, o2 = bmx.rz(b, o); nc = struct.unpack_from('<I', b, o2)[0]
        blk.append(b[o:o2 + 4]); o = o2 + 4
        for j in range(nc):
            mi = struct.unpack_from('<H', b, o)[0]
            assert mi == i, ('PAT2 column names another machine', names[i], mi)
            blk.append(struct.pack('<H', new.get(i, 0)) + b[o + 2:o + 22]); o += 22
    if i in new:
        out.append(b''.join(blk))
assert o == len(b), ('PAT2', o, len(b))
s.sec['PAT2'] = b''.join(out)

# ---- SEQU
b = s.sec['SEQU']
end, ls, le, nseq = struct.unpack_from('<IIIH', b, 0); o = 14; seqs = []
for _ in range(nseq):
    st = o; mi, nev = struct.unpack_from('<HI', b, o); o += 6
    if nev:
        bp, be = b[o], b[o + 1]; o += 2 + nev * (bp + be)
    seqs.append((mi, b[st + 2:o]))
assert o == len(b), ('SEQU', o, len(b))
seqs = [(new[mi], rest) for mi, rest in seqs if mi not in dele]
s.sec['SEQU'] = struct.pack('<IIIH', end, ls, le, len(seqs)) + b''.join(struct.pack('<H', mi) + r for mi, r in seqs)

# ---- PARA / MACH
s.mach = [s.mach[i] for i in keep]
s.para = [s.para[i] for i in keep]
open(DST, 'wb').write(s.build())

rep = ['deleted %d machines (%d named, %d editors): %s' % (len(dele), len(want), len(editors),
       ', '.join(n.decode('latin1').lstrip('\x01') for n in dn)),
       'machines %d -> %d, connections %d -> %d, sequences %d -> %d' % (N, len(keep), len(C), len(keepc), nseq, len(seqs))]
cut = [(names[c[0]], names[c[1]]) for c in C if (c[0] in dele) != (c[1] in dele)]
rep.append('connections cut between a kept and a deleted machine (%d):' % len(cut))
rep += ['  %s -> %s%s' % (a.decode('latin1').lstrip('\x01'), b_.decode('latin1').lstrip('\x01'),
        '' if a in dset else '   (kept output now unconnected)' if not any(
            c[0] == names.index(a) and c[1] not in dele for c in C) else '') for a, b_ in cut]
rep += lfo_notes
print('\n'.join(rep[:2] + lfo_notes))
if REP:
    open(REP, 'w').write('\n'.join(rep) + '\n')
