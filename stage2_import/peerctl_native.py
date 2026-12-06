"""Native BTDSys PeerCtrl v2 data decoder (format: claude/ReBuzz_BMX_NativeToManaged_StateCrash_2026-11-05.md)."""
import struct, bmxfull
def decode(d):
    assert d[0] == 2
    o = 2; tracks = []
    for t in range(255):
        na = struct.unpack_from('<i', d, o)[0]; o += 4; asg = []
        for _ in range(na):
            has = d[o + 1]; o += 2; mn = pi = grp = None
            if has:
                mn, o = bmxfull.rz(d, o); pi, grp = struct.unpack_from('<ii', d, o); o += 8
            tt, npt = struct.unpack_from('<ii', d, o); o += 8
            pts = [struct.unpack_from('<ii', d, o + 8 * j) for j in range(npt)]; o += 8 * npt
            asg.append(dict(mn=mn, pi=pi, grp=grp, tt=tt, pts=pts))
        ch, cc = struct.unpack_from('<ii', d, o); o += 8
        fb, idc, wrap = d[o], d[o + 1], d[o + 2]; o += 7
        tracks.append(dict(asg=asg, ch=ch, cc=cc, fb=fb, idc=idc, wrap=wrap))
    return tracks
