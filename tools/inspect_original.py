"""What the Buzz 1503 original says about the parts the configs need.

usage: python3 -I tools/inspect_original.py <original.bmx>
Prints: connections into the synth mixers (mixIO_synth_*) and around every Funkyverb (slot order and which
Funkyverb became which Hallverb), each Funkyverb's saved values, and BTDSys PeerCtrl 'MixerCtrl' tracks 10-25
(channel, CC, every assignment's machine / parameter / group; a blank assignment shows as '-').
"""
import sys, os, struct
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'stage2_import'))
import bmxfull

s = bmxfull.Song(open(sys.argv[1], 'rb').read())
names = [m.name.decode('latin1') for m in s.mach]
P = {m.name: p for m, p in zip(s.mach, s.para)}
M = {m.name: m for m in s.mach}

print('# connections: synth mixers and Funkyverbs')
d = s.sec['CONN']; n = struct.unpack_from('<H', d, 0)[0]
for i in range(n):
    a, b, amp, pan = struct.unpack_from('<HHHH', d, 2 + 8 * i)
    if 'synth' in names[b] or 'Funky' in names[a] or 'Funky' in names[b]:
        print('  %s -> %s  amp %d' % (names[a], names[b], amp))

print('# Funkyverb values')
for k, m in M.items():
    if m.dll == b'LarsHa Funkyverb':
        print('  %s %s' % (k.decode('latin1'), list(m.gv)))

if b'MixerCtrl' not in M:
    raise SystemExit('# no MixerCtrl')
print('# MixerCtrl tracks 10-25 -> PControl_main tracks 21-36')
d = M[b'MixerCtrl'].data; o = 2
for t in range(26):
    na = struct.unpack_from('<i', d, o)[0]; o += 4; asg = []
    for _ in range(na):
        flag, has = d[o], d[o + 1]; o += 2; mn = None
        if has:
            mn, o = bmxfull.rz(d, o); pi, grp = struct.unpack_from('<ii', d, o); o += 8
        tt, npt = struct.unpack_from('<ii', d, o); o += 8 + 8 * npt
        if mn:
            k = mn.lstrip(b'\x01'); pl = P[k].g if grp == 1 else P[k].t
            asg.append('%s / %s%s' % (mn.decode('latin1'), pl[pi].name.decode('latin1'), '' if grp == 1 else ' (track %d)' % tt))
        else:
            asg.append('-')
    ch, cc = struct.unpack_from('<ii', d, o); o += 15
    if t >= 10:
        print('  track %d (window %d) ch %d CC %d: %s' % (t, t + 11, ch, cc, '; '.join(asg) or 'empty'))
