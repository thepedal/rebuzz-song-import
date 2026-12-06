"""Modern Pattern Editor blob: decode / encode (round-trips byte for byte).
Layout: FF 01, u32 total length, i32 pattern count; per pattern: asciiz name, i32 beats, i32 rows per beat,
i32 record count; per record: asciiz machine name, i32 flat param index, i32 track, u8 flag, i32 event count,
events (i32 pos = row*240, i32 value), then 'beats' x i32 rows-per-beat (one per beat)."""
import struct
def rz(b, o):
    e = b.index(b'\0', o); return b[o:e], e + 1
def decode(b):
    assert b[:2] == b'\xff\x01' and struct.unpack_from('<I', b, 2)[0] == len(b)
    n = struct.unpack_from('<i', b, 6)[0]; o = 10; pats = []
    for _ in range(n):
        nm, o = rz(b, o); beats, rpb, nrec = struct.unpack_from('<iii', b, o); o += 12; recs = []
        for _ in range(nrec):
            mn, o = rz(b, o); ci, tr = struct.unpack_from('<ii', b, o); o += 8
            flag = b[o]; o += 1; ne = struct.unpack_from('<i', b, o)[0]; o += 4
            evs = [struct.unpack_from('<ii', b, o + 8 * j) for j in range(ne)]; o += 8 * ne
            tail = list(struct.unpack_from('<%di' % beats, b, o)); o += 4 * beats
            recs.append(dict(m=mn, ci=ci, tr=tr, flag=flag, ev=evs, tail=tail))
        pats.append(dict(name=nm, beats=beats, rpb=rpb, recs=recs))
    assert o == len(b), (o, len(b))
    return pats
def encode(pats):
    out = [b'\xff\x01\0\0\0\0', struct.pack('<i', len(pats))]
    for p in pats:
        out.append(p['name'] + b'\0' + struct.pack('<iii', p['beats'], p['rpb'], len(p['recs'])))
        for r in p['recs']:
            out.append(r['m'] + b'\0' + struct.pack('<ii', r['ci'], r['tr']) + bytes([r['flag']]) + struct.pack('<i', len(r['ev'])))
            out.append(b''.join(struct.pack('<ii', *e) for e in r['ev']))
            out.append(struct.pack('<%di' % p['beats'], *r['tail']))
    b = b''.join(out)
    return b[:2] + struct.pack('<I', len(b)) + b[6:]
