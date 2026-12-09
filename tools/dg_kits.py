"""Pedal DrumGrid wavetable lanes -> kits: a .pdrumgrid.xml per DrumGrid and, optionally, the song with every
wavetable lane turned into an embedded lane (the audio inside the machine state, as Load Kit leaves it).

usage: python3 -I tools/dg_kits.py song.bmxml kit_dir [out.bmxml]
  kit_dir   gets <DrumGrid name>.pdrumgrid.xml for every DrumGrid that has wavetable lanes
  out.bmxml (optional) the song with those DrumGrids' lanes embedded; the out file's stem becomes the song Name.
            Everything outside the DrumGrids' <Data> and the song Name stays byte-identical. The wavetable is
            left as it is.

Formats from thepedal/pedal-drumgrid 713cdfb (v1.8.1):
- kit file (DrumKit.SaveToFile / ParseKitFile): <PedalDrumGrid version="2" name="..."><Lane index name>
  <Sample kind="embedded" rootNote>base64 WAV</Sample><Defaults velocity pitch chokeGroup out/></Lane>...
- MachineState v8 full form (PedalDrumGrid.MachineState, DrumKit.WriteLanes): MAGIC, 8, kitPath, flags, form 0,
  lane count, per lane kind + name + choke (+ wave index | root note + int32 length + WAV), 16 routing bytes.
- WAV as WavWriter writes it: the wave's own format (Int16/Int24/Int32 PCM, Float32), rate and channel count.
  The .bmxml stores samples as float32 x 32768, so Int16 waves come out exactly.
- Root note: BuzzByteToMidi(layer RootNote), as a wavetable lane reports it (playback does not use it).
Lane defaults: velocity 127, pitch 0, choke from the state, out = the lane's routing byte.
"""
import sys, os, re, base64, struct
import xml.etree.ElementTree as ET

SONG, KITDIR = sys.argv[1:3]
OUT = sys.argv[3] if len(sys.argv) > 3 else None
MAGIC = 0x44475250
K_NONE, K_WT, K_FILE, K_EMB, K_REF = 0, 1, 2, 3, 4

raw = open(SONG, 'rb').read()
bom = raw.startswith(b'\xef\xbb\xbf')
txt = (raw[3:] if bom else raw).decode('utf-8')
root = ET.fromstring(txt)

def dec(n):
    return re.sub(r'_x([0-9A-Fa-f]{4})_', lambda m: chr(int(m.group(1), 16)), n)

# ---------------------------------------------------------------- wavetable (0-based Index)
waves = {}
for w in root.find('Waves'):
    lay = w.find('Layers')
    assert len(lay) >= 1
    L = lay[0]
    ch, n, rate = int(L.findtext('ChannelCount')), int(L.findtext('SampleCount')), int(L.findtext('SampleRate'))
    fmt = L.findtext('Format')
    stereo = 'Stereo' in (w.findtext('Flags') or '')
    assert ch == (2 if stereo else 1), (w.findtext('Name'), ch, w.findtext('Flags'))
    data = base64.b64decode(L.findtext('Samples') or '')
    assert len(data) == 4 * n * ch, (w.findtext('Name'), len(data), n, ch)
    waves[int(w.findtext('Index'))] = dict(name=dec(w.findtext('Name')), ch=ch, n=n, rate=rate, fmt=fmt,
                                           root=int(L.findtext('RootNote')), f=data, vol=w.findtext('Volume'))

def buzz_to_midi(b):
    oct_, semi = b >> 4, (b & 15) - 1
    return max(0, min(127, (oct_ + 1) * 12 + max(semi, 0)))

def wav_bytes(w):
    fl = struct.unpack('<%df' % (w['n'] * w['ch']), w['f'])
    if w['fmt'] == 'Float32':
        bits, tag, body = 32, 3, struct.pack('<%df' % len(fl), *[v / 32768.0 for v in fl])
    else:
        bits = {'Int16': 16, 'Int24': 24, 'Int32': 32}[w['fmt']]; tag = 1
        sc = 2 ** (bits - 16)                         # float x 32768 -> native integer
        ints = [int(round(v * sc)) for v in fl]
        lo, hi = -2 ** (bits - 1), 2 ** (bits - 1) - 1
        bad = sum(1 for v, i in zip(fl, ints) if abs(v * sc - i) > 1e-3 or not lo <= i <= hi)
        assert bad == 0, (w['name'], 'samples not on the', w['fmt'], 'grid', bad)
        if bits == 16: body = struct.pack('<%dh' % len(ints), *ints)
        elif bits == 32: body = struct.pack('<%di' % len(ints), *ints)
        else: body = b''.join(struct.pack('<i', i)[:3] for i in ints)
    ba = w['ch'] * bits // 8
    hdr = b'RIFF' + struct.pack('<I', 36 + len(body)) + b'WAVE' + b'fmt ' + struct.pack(
        '<IHHIIHH', 16, tag, w['ch'], w['rate'], w['rate'] * ba, ba, bits) + b'data' + struct.pack('<I', len(body))
    return hdr + body

# ---------------------------------------------------------------- DrumGrid states
def unwrap(d64):
    st = base64.b64decode(d64)
    assert st[0] == 2 and struct.unpack_from('<i', st, 1)[0] == len(st) - 5
    x = st[5:].decode('utf-8-sig')
    m = re.fullmatch(r'<\?xml version="1.0" encoding="utf-8"\?>\r?\n<base64Binary>([A-Za-z0-9+/=]*)</base64Binary>', x.strip())
    assert m, x[:120]
    return base64.b64decode(m.group(1)), st[5:8] == b'\xef\xbb\xbf'

def wrap(sb, xbom, crlf):
    x = '<?xml version="1.0" encoding="utf-8"?>%s<base64Binary>%s</base64Binary>' % ('\r\n' if crlf else '\n', base64.b64encode(sb).decode())
    xb = (b'\xef\xbb\xbf' if xbom else b'') + x.encode()
    return base64.b64encode(b'\x02' + struct.pack('<i', len(xb)) + xb).decode()

def parse_state(sb):
    mg, v = struct.unpack_from('<IB', sb, 0); assert mg == MAGIC and v == 8, (hex(mg), v)
    o = 5; L = struct.unpack_from('<H', sb, o)[0]; o += 2; kit = sb[o:o + L]; o += L
    flags, form = sb[o], sb[o + 1]; o += 2
    assert form == 0, 'linked DrumGrid state'
    n = sb[o]; o += 1; lanes = []
    for _ in range(n):
        k = sb[o]; L = struct.unpack_from('<H', sb, o + 1)[0]; nm = sb[o + 3:o + 3 + L].decode('utf-8'); o += 3 + L
        choke = struct.unpack_from('<i', sb, o)[0]; o += 4
        if k == K_WT: lanes.append(dict(kind=k, name=nm, choke=choke, wave=struct.unpack_from('<i', sb, o)[0])); o += 4
        elif k == K_NONE: lanes.append(dict(kind=k, name=nm, choke=choke))
        else: raise SystemExit('lane kind %d not handled' % k)
    routing = list(sb[o:o + 16]); o += 16
    assert o == len(sb), (o, len(sb))
    return dict(kit=kit, flags=flags, lanes=lanes, routing=routing)

def build_state(st, emb):
    b = struct.pack('<IB', MAGIC, 8) + struct.pack('<H', len(st['kit'])) + st['kit'] + bytes([st['flags'], 0, len(st['lanes'])])
    for i, ln in enumerate(st['lanes']):
        nb = ln['name'].encode('utf-8')
        if ln['kind'] == K_NONE:
            b += bytes([K_NONE]) + struct.pack('<H', len(nb)) + nb + struct.pack('<i', ln['choke'])
        else:
            rn, wav = emb[i]
            b += bytes([K_EMB]) + struct.pack('<H', len(nb)) + nb + struct.pack('<iii', ln['choke'], rn, len(wav)) + wav
    return b + bytes(st['routing'])

os.makedirs(KITDIR, exist_ok=True)
out_txt = txt; report = []
mblocks = list(re.finditer(r'^    <Machine>\r?\n.*?^    </Machine>\r?\n', txt, re.M | re.S))
for mb in mblocks:
    blk = mb.group(0)
    if '<Library>Pedal DrumGrid</Library>' not in blk: continue
    name = dec(re.search(r'^      <Name>(.*?)</Name>', blk, re.M).group(1))
    dm = re.search(r'^(      <Data>)([A-Za-z0-9+/=]+)(</Data>)', blk, re.M)
    sb, xbom = unwrap(dm.group(2))
    crlf = b'\r\n' in base64.b64decode(dm.group(2))[5:200]
    st = parse_state(sb)
    assert build_state(st, {}) == sb if all(l['kind'] == K_NONE for l in st['lanes']) else True
    emb, lanes_xml = {}, []
    for i, ln in enumerate(st['lanes']):
        if ln['kind'] != K_WT: continue
        w = waves[ln['wave'] - 1]                     # WaveIndex is 1-based
        wav = wav_bytes(w); rn = buzz_to_midi(w['root'])
        emb[i] = (rn, wav)
        lname = ln['name'] or w['name']
        lanes_xml.append('  <Lane index="%d" name="%s">\n    <Sample kind="embedded" rootNote="%d">%s</Sample>\n'
                         '    <Defaults velocity="127" pitch="0" chokeGroup="%d" out="%d" />\n  </Lane>\n' % (
                             i, lname.replace('&', '&amp;').replace('"', '&quot;').replace('<', '&lt;'), rn,
                             base64.b64encode(wav).decode(), ln['choke'], st['routing'][i]))
        assert w['vol'] in ('1', None), (w['name'], 'wave volume', w['vol'])
        report.append('%s lane %d: wave %d %s, %s %s ch %d Hz, %d frames, bus %d, %d bytes WAV' % (
            name, i + 1, ln['wave'], w['name'], w['fmt'], w['ch'], w['rate'], w['n'], st['routing'][i], len(wav)))
    if not emb: continue
    kit = '<?xml version="1.0" encoding="utf-8"?>\n<PedalDrumGrid version="2" name="%s">\n%s</PedalDrumGrid>\n' % (name, ''.join(lanes_xml))
    kp = os.path.join(KITDIR, name + '.pdrumgrid.xml')
    open(kp, 'w', encoding='utf-8', newline='\n').write(kit)
    report.append('%s: %s (%d lanes, %d bytes)' % (name, kp, len(emb), len(kit)))
    if OUT:
        new = wrap(build_state(st, emb), xbom, crlf)
        nb = blk[:dm.start(2)] + new + blk[dm.end(2):]
        out_txt = out_txt.replace(blk, nb, 1)

if OUT:
    stem = os.path.splitext(os.path.basename(OUT))[0]
    out_txt, k = re.subn(r'^(<ReBuzzSong[^>]*?\sName=")[^"]*(")', lambda m: m.group(1) + stem + m.group(2), out_txt, count=1, flags=re.M)
    assert k == 1, 'song Name not found'
    report.append('song Name -> %s' % stem)
    open(OUT, 'wb').write((b'\xef\xbb\xbf' if bom else b'') + out_txt.encode('utf-8'))
print('\n'.join(report))
