import struct
def rz(b, o):
    e = b.index(b'\0', o)
    return b[o:e], e + 1
class Param:
    def __init__(s, type, name, mn, mx, nov, flags, dflt):
        s.type, s.name, s.min, s.max, s.nov, s.flags, s.dflt = type, name, mn, mx, nov, flags, dflt
    @property
    def size(s): return 2 if s.type == 3 else 1
class Mach: pass
class Song:
    def __init__(s, raw):
        n = struct.unpack_from('<I', raw, 4)[0]; s.sec = {}
        for i in range(n):
            name, off, size = struct.unpack_from('<4sII', raw, 8 + i * 12)
            s.sec[name.decode()] = raw[off:off + size]
        b = s.sec['PARA']; n = struct.unpack_from('<I', b, 0)[0]; o = 4; s.para = []
        for i in range(n):
            m = Mach(); m.name, o = rz(b, o); m.long, o = rz(b, o)
            ng, nt = struct.unpack_from('<II', b, o); o += 8; ps = []
            for j in range(ng + nt):
                t = b[o]; nm, o = rz(b, o + 1)
                mn, mx, nov, fl, df = struct.unpack_from('<iiiii', b, o); o += 20
                ps.append(Param(t, nm, mn, mx, nov, fl, df))
            m.g = ps[:ng]; m.t = ps[ng:]; s.para.append(m)
        b = s.sec['MACH']; n = struct.unpack_from('<H', b, 0)[0]; o = 2; s.mach = []
        for i in range(n):
            p = s.para[i]; m = Mach(); m.name, o = rz(b, o); m.type = b[o]; o += 1; m.dll = None
            if m.type != 0: m.dll, o = rz(b, o)
            m.x, m.y = struct.unpack_from('<ff', b, o); o += 8
            ds = struct.unpack_from('<I', b, o)[0]; o += 4; m.data = b[o:o + ds]; o += ds
            na = struct.unpack_from('<H', b, o)[0]; o += 2; m.attrs = []
            for j in range(na):
                an, o = rz(b, o); av = struct.unpack_from('<i', b, o)[0]; o += 4; m.attrs.append((an, av))
            m.gv = []
            for q in p.g:
                m.gv.append(struct.unpack_from('<H', b, o)[0] if q.size == 2 else b[o]); o += q.size
            nt = struct.unpack_from('<H', b, o)[0]; o += 2; m.tv = []
            for k in range(nt):
                row = []
                for q in p.t:
                    row.append(struct.unpack_from('<H', b, o)[0] if q.size == 2 else b[o]); o += q.size
                m.tv.append(row)
            s.mach.append(m)
