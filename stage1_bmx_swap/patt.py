import struct, bmx
def conns(s):
    b=s.sec['CONN']; n=struct.unpack_from('<H',b,0)[0]
    assert len(b)==2+8*n
    return [list(struct.unpack_from('<HHHH',b,2+8*k)) for k in range(n)]
def walk(s, master_inputs=None):
    b=s.sec['PATT']; C=conns(s); o=0; out=[]
    for i,(m,p) in enumerate(zip(s.mach,s.para)):
        nin=sum(1 for c in C if c[1]==i)
        if i==0 and master_inputs is not None: nin=master_inputs
        npat,ntr=struct.unpack_from('<HH',b,o); o+=4
        gs=sum(q.size for q in p.g); ts=sum(q.size for q in p.t)
        pats=[]
        for k in range(npat):
            nm,o=bmx.rz(b,o); rows=struct.unpack_from('<H',b,o)[0]; o+=2
            o+=nin*(2+rows*4)+rows*gs+ntr*rows*ts
            pats.append((nm,rows))
        out.append((npat,ntr,pats))
    return out,o,len(b)

def offsets(s, master_inputs=None):
    """Offset of each machine's (pattern count, track count) header in PATT."""
    b=s.sec['PATT']; C=conns(s); o=0; out=[]
    for i,(m,p) in enumerate(zip(s.mach,s.para)):
        nin=sum(1 for c in C if c[1]==i)
        if i==0 and master_inputs is not None: nin=master_inputs
        out.append(o)
        npat,ntr=struct.unpack_from('<HH',b,o); o+=4
        gs=sum(q.size for q in p.g); ts=sum(q.size for q in p.t)
        for k in range(npat):
            nm,o=bmx.rz(b,o); rows=struct.unpack_from('<H',b,o)[0]; o+=2
            o+=nin*(2+rows*4)+rows*gs+ntr*rows*ts
    assert o==len(b)
    return out

def master_cols(s):
    """Master's input-column count in PATT: the one value that walks PATT exactly to its end
    (3 in scarap/scarce/scarp/scumerous/sprawl, 2 in traumient_017)."""
    ok = []
    for k in range(0, 64):
        try:
            _, o, ln = walk(s, k)
            if o == ln: ok.append(k)
        except Exception:
            pass
    assert len(ok) == 1, ('Master input columns ambiguous', ok)
    return ok[0]


def empty_rows(s, i, off, C):
    """True if machine i's patterns hold only no-values (globals and tracks) and empty input columns."""
    b = s.sec['PATT']; p = s.para[i]; o = off
    nin = sum(1 for c in C if c[1] == i)
    npat, ntr = struct.unpack_from('<HH', b, o); o += 4
    for k in range(npat):
        nm, o = bmx.rz(b, o); rows = struct.unpack_from('<H', b, o)[0]; o += 2
        for _ in range(nin):
            if set(b[o + 2:o + 2 + rows * 4]) - {255}: return False
            o += 2 + rows * 4
        for r in range(rows * (1 + ntr)):
            for q in (p.g if r < rows else p.t):
                v = struct.unpack_from('<H', b, o)[0] if q.size == 2 else b[o]
                if v != q.nov: return False
                o += q.size
    return True

def rewrite_empty(block, nin, oldg, newg):
    """One machine's PATT block (no tracks, empty patterns) rewritten with globals newg, all no-values."""
    o = 0; npat, ntr = struct.unpack_from('<HH', block, o); o += 4
    assert ntr == 0
    out = [block[:4]]
    gs_old = sum(q.size for q in oldg)
    row = b''.join(struct.pack('<H', q.nov) if q.size == 2 else bytes([q.nov]) for q in newg)
    for k in range(npat):
        nm, o2 = bmx.rz(block, o); rows = struct.unpack_from('<H', block, o2)[0]; o2 += 2
        o2 += nin * (2 + rows * 4)
        out.append(block[o:o2] + row * rows)
        o = o2 + rows * gs_old
    assert o == len(block)
    return b''.join(out)

def rewrite_empty_tracks(block, nin, oldg, oldt, newg):
    """One machine's PATT block (empty patterns, with tracks) rewritten with no tracks and globals newg, all
    no-values (FSM Philta -> Pedal Bass Filterer: track parameters become globals)."""
    o = 0; npat, ntr = struct.unpack_from('<HH', block, o); o += 4
    out = [struct.pack('<HH', npat, 0)]
    gs_old = sum(q.size for q in oldg); ts_old = sum(q.size for q in oldt)
    row = b''.join(struct.pack('<H', q.nov) if q.size == 2 else bytes([q.nov]) for q in newg)
    for k in range(npat):
        nm, o2 = bmx.rz(block, o); rows = struct.unpack_from('<H', block, o2)[0]; o2 += 2
        o2 += nin * (2 + rows * 4)
        out.append(block[o:o2] + row * rows)
        o = o2 + rows * gs_old + ntr * rows * ts_old
    assert o == len(block)
    return b''.join(out)
