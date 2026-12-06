"""Buzz .bmx section, PARA and MACH parser / writer."""
import struct


def rz(b, o):
    e = b.index(b'\0', o)
    return b[o:e], e + 1


class Param:
    def __init__(s, type, name, mn, mx, nov, flags, dflt):
        s.type, s.name, s.min, s.max, s.nov, s.flags, s.dflt = type, name, mn, mx, nov, flags, dflt

    @property
    def size(s):
        return 2 if s.type == 3 else 1

    def pack(s):
        return bytes([s.type]) + s.name + b'\0' + struct.pack('<iiiii', s.min, s.max, s.nov, s.flags, s.dflt)


class Mach:
    pass


class Song:
    def __init__(s, raw):
        s.raw = raw
        n = struct.unpack_from('<I', raw, 4)[0]
        s.order = []
        s.sec = {}
        for i in range(n):
            name, off, size = struct.unpack_from('<4sII', raw, 8 + i * 12)
            name = name.decode()
            s.order.append(name)
            s.sec[name] = raw[off:off + size]
        s.head_extra = raw[8 + n * 12:min(struct.unpack_from('<4sII', raw, 8 + i * 12)[1] for i in range(n))]
        s.parse_para()
        s.parse_mach()

    def parse_para(s):
        b = s.sec['PARA']
        n = struct.unpack_from('<I', b, 0)[0]
        o = 4
        s.para = []
        for i in range(n):
            m = Mach()
            m.name, o = rz(b, o)
            m.long, o = rz(b, o)
            ng, nt = struct.unpack_from('<II', b, o)
            o += 8
            ps = []
            for j in range(ng + nt):
                t = b[o]
                nm, o = rz(b, o + 1)
                mn, mx, nov, fl, df = struct.unpack_from('<iiiii', b, o)
                o += 20
                ps.append(Param(t, nm, mn, mx, nov, fl, df))
            m.g = ps[:ng]
            m.t = ps[ng:]
            s.para.append(m)
        assert o == len(b), (o, len(b))

    def parse_mach(s):
        b = s.sec['MACH']
        n = struct.unpack_from('<H', b, 0)[0]
        o = 2
        s.mach = []
        assert n == len(s.para)
        for i in range(n):
            p = s.para[i]
            m = Mach()
            m.name, o = rz(b, o)
            assert m.name == p.name, (m.name, p.name)
            m.type = b[o]
            o += 1
            m.dll = None
            if m.type != 0:
                m.dll, o = rz(b, o)
            m.x, m.y = struct.unpack_from('<ff', b, o)
            m.xy = b[o:o + 8]
            o += 8
            ds = struct.unpack_from('<I', b, o)[0]
            o += 4
            m.data = b[o:o + ds]
            o += ds
            na = struct.unpack_from('<H', b, o)[0]
            o += 2
            m.attrs = []
            for j in range(na):
                an, o = rz(b, o)
                av = struct.unpack_from('<i', b, o)[0]
                o += 4
                m.attrs.append((an, av))
            m.gv = []
            for q in p.g:
                if q.size == 2:
                    m.gv.append(struct.unpack_from('<H', b, o)[0])
                else:
                    m.gv.append(b[o])
                o += q.size
            nt = struct.unpack_from('<H', b, o)[0]
            o += 2
            m.tv = []
            for k in range(nt):
                row = []
                for q in p.t:
                    if q.size == 2:
                        row.append(struct.unpack_from('<H', b, o)[0])
                    else:
                        row.append(b[o])
                    o += q.size
                m.tv.append(row)
            s.mach.append(m)
        assert o == len(b), (o, len(b))

    def build_para(s):
        out = struct.pack('<I', len(s.para))
        for m in s.para:
            out += m.name + b'\0' + m.long + b'\0' + struct.pack('<II', len(m.g), len(m.t))
            for q in m.g + m.t:
                out += q.pack()
        return out

    def build_mach(s):
        out = [struct.pack('<H', len(s.mach))]
        for m, p in zip(s.mach, s.para):
            o = m.name + b'\0' + bytes([m.type])
            if m.type != 0:
                o += m.dll + b'\0'
            o += m.xy + struct.pack('<I', len(m.data)) + m.data + struct.pack('<H', len(m.attrs))
            for an, av in m.attrs:
                o += an + b'\0' + struct.pack('<i', av)
            for q, v in zip(p.g, m.gv):
                o += struct.pack('<H', v) if q.size == 2 else bytes([v])
            o += struct.pack('<H', len(m.tv))
            for row in m.tv:
                for q, v in zip(p.t, row):
                    o += struct.pack('<H', v) if q.size == 2 else bytes([v])
            out.append(o)
        return b''.join(out)

    def build(s):
        s.sec['PARA'] = s.build_para()
        s.sec['MACH'] = s.build_mach()
        n = len(s.order)
        off = 8 + n * 12 + len(s.head_extra)
        hdr = b'Buzz' + struct.pack('<I', n)
        body = b''
        parts = []
        for name in s.order:
            d = s.sec[name]
            hdr += struct.pack('<4sII', name.encode(), off, len(d))
            parts.append(d)
            off += len(d)
        return hdr + s.head_extra + b''.join(parts)


def load(path):
    return Song(open(path, 'rb').read())
