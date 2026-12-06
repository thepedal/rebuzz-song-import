"""Joachims Compressor v3 (Zephod remix) values -> Pedal Comp 1.5 values.
Read from 'Joachims Compressor - Zephod remix.dll' (Tick 0x10001E10, Work 0x10001F70 / 0x10002160).
Rules: claude/ReBuzz_scarap_26_jzComp_to_PedalComp_in_BMX_2026-12-05.md"""
import math

SR = 44100.0          # the original's coefficients are per sample; Buzz ran it at 44.1 kHz


def up(x):
    return int(math.floor(x + 0.5))


def f32(x):
    import struct
    return struct.unpack('<f', struct.pack('<f', x))[0]


def jz(T, R, A, Rel, O):
    """The original's internal values, as Tick computes them (float)."""
    thr = f32(f32((T - 1) ** 3) * f32(4.881899258180056e-07))       # linear, of full scale
    mix = f32(R * 0.0078125)                                          # compressed share
    att = f32(0.055 / (math.exp(A * f32(0.07)) - f32(0.9)))           # per-sample step toward target
    rel = f32(0.007 / (math.exp(Rel * f32(0.0761)) - f32(0.9)))       # per-sample linear gain rise
    out = f32(f32((O - 1) ** 3) * f32(0.09598205238580704)) / 32768   # output gain (on wet and dry)
    return thr, mix, att, rel, out


def convert(v):
    T, R, A, Rel, O = v
    thr, mix, att, rel, out = jz(T, R, A, Rel, O)
    notes = []
    thr_db = 20 * math.log10(thr)
    out_db = 20 * math.log10(out)
    # Output gain applies to wet and dry alike, Pedal Comp's makeup to wet only. The machine is level-homogeneous,
    # so the gain goes on the input connection and the threshold moves with it.
    if abs(out_db) <= 0.5:
        notes.append('output %+.2f dB dropped' % out_db)
        in_gain = 1.0
    else:
        in_gain = out
    t = thr_db + 20 * math.log10(in_gain)
    thr_v = up(-t)
    if thr_v < 0 or thr_v > 60:
        notes.append('threshold %.1f dB outside 0 to -60' % t)
        thr_v = max(0, min(60, thr_v))
    att_ms = -1 / math.log(1 - att) / SR * 1000
    # release: the original raises the gain linearly by rel per sample; Pedal Comp's detector falls exponentially.
    # Matched on the time to recover from 6 dB of gain reduction (at ratio 30 the detector falls 6 dB x 30/29).
    t6 = 0.5 / rel / SR
    rel_ms = t6 / (6.0206 * 30 / 29 / 8.6859) * 1000
    o = {'Threshold': thr_v, 'Ratio': 30, 'Knee': 0, 'Attack': max(1, min(200, up(att_ms))),
         'Release': max(10, min(2000, up(rel_ms))), 'Makeup Gain': 0, 'Auto Makeup': 0,
         'Wet/Dry': up(mix * 100), 'Lookahead': 0, 'Detection': 0}
    if att_ms < 0.5:
        notes.append('attack %.2f ms raised to 1 ms' % att_ms)
    if rel_ms > 2000.5:
        notes.append('release %.0f ms lowered to 2000 ms' % rel_ms)
    o.update(thr_db=thr_db, out_db=out_db, att_ms=att_ms, t6=t6, rel_ms=rel_ms, mix=mix, notes=notes,
             in_gain=in_gain, thr_err=-thr_v - t)
    return o


if __name__ == '__main__':
    for v in ([64, 103, 1, 84, 58], [84, 41, 1, 45, 21], [87, 123, 4, 70, 49], [93, 82, 39, 60, 71],
              [76, 102, 22, 59, 83], [107, 57, 6, 73, 69], [40, 110, 36, 66, 71]):
        o = convert(v)
        print(v, 'thr %.2f dB out %+.2f dB att %.2f ms rel-6dB %.2f s -> rel %.0f ms mix %.3f' % (
            o['thr_db'], o['out_db'], o['att_ms'], o['t6'], o['rel_ms'], o['mix']),
            {k: o[k] for k in ('Threshold', 'Attack', 'Release', 'Wet/Dry')}, 'thr err %+.2f' % o['thr_err'], o['notes'])
