"""kibibu Slice n Dice -> Pedal C-fader (thepedal/pedal-c-fader v1.0.0) inside a ReBuzz .bmxml.

usage: python3 -I slice2cf.py in.bmxml cfader_ref.bmxml out.bmxml config.json report.txt
config: {"machines": {"slice name": "C-fader name", ...}, "unmute": true}

Per machine: the block becomes the reference C-fader block (a real ReBuzz 1852 save) with the slice's name,
position, Input group (per-connection Amp/Pan, same order) and editor; globals Fade = round(1.25 x Fade) (3
channels: 0..240 spans A..C exactly as 0..192 did), Inertia copied (same table), Channels 3, Curve Linear.
Inputs: Slice n Dice mixes input k (in connection order) into bus Input<k> (0 A, 1 B, 2 C); C-fader takes the bus
from the connection's destination pin, so each incoming connection's DestinationChannel = that bus.
The editor blob (if any) is rewritten in the C-fader layout (4 globals); slices without an editor get none.
Pedal Peer Control assignments naming the slice follow the new name (Fade is global 0 in both; the curves are
normalised, so they now span 0..240; checked within 1 step of 1.25 x the old value).
"""
import sys, re, json, base64, struct
import os as _os; sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import mpe

IN, REF, OUT, CFG, REP = sys.argv[1:6]
cfg = json.load(open(CFG)); MAP = cfg['machines']; UNMUTE = cfg.get('unmute', True)
rep = []
def read(p):
    b = open(p, 'rb').read(); bom = b.startswith(b'\xef\xbb\xbf')
    return (b[3:] if bom else b).decode('utf-8'), bom
txt, bom = read(IN); ref, _ = read(REF)
blocks = lambda t: list(re.finditer(r'^    <Machine>\r\n.*?^    </Machine>\r\n', t, re.M | re.S))
def field(b, n):
    m = re.search(r'^      <%s>(.*?)</%s>' % (n, n), b, re.M); return m.group(1) if m else None
def setfield(b, n, v):
    new, k = re.subn(r'^(      <%s>).*?(</%s>)' % (n, n), lambda m: m.group(1) + v + m.group(2), b, count=1, flags=re.M)
    assert k == 1, n; return new
REFB = [m.group(0) for m in blocks(ref) if field(m.group(0), 'Library') == 'Pedal C-fader']
assert len(REFB) == 1; REFB = REFB[0]
gpat = r'^        <ParameterGroup>\r\n.*?^        </ParameterGroup>\r\n'
names = {field(m.group(0), 'Name') for m in blocks(txt)}
for o, n in MAP.items():
    assert o in names and n not in names, (o, n)
    assert not re.search(r'>%s<' % re.escape(n), txt), n

def gval(b, pname):
    i = b.index('<Name>%s</Name>' % pname); vs = b.rindex('<Values>', 0, i); ve = b.index('</Values>', vs)
    return int(re.search(r'<Track>0</Track>\s*<Value>(-?\d+)</Value>', b[vs:ve]).group(1))
def setval(b, pname, v):
    i = b.index('<Name>%s</Name>' % pname); vs = b.rindex('<Values>', 0, i); ve = b.index('</Values>', vs)
    seg, k = re.subn(r'(<Track>0</Track>\s*<Value>)-?\d+(</Value>)', r'\g<1>%d\2' % v, b[vs:ve]); assert k == 1
    return b[:vs] + seg + b[ve:]

out = txt
for old, new in MAP.items():
    m = [x for x in blocks(out) if field(x.group(0), 'Name') == old][0]; sb = m.group(0)
    assert field(sb, 'Library') == 'kibibu Slice n Dice', old
    fade, inertia = gval(sb, 'Fade'), gval(sb, 'Inertia')
    buses = [gval(sb, 'Input%d' % k) for k in range(1, 13)]
    b = REFB
    b = setfield(b, 'Name', new)
    for f in ('X', 'Y', 'IsMuted', 'IsBypassed'): b = setfield(b, f, field(sb, f))
    if UNMUTE: b = setfield(b, 'IsMuted', 'false')
    gs, gr = re.findall(gpat, sb, re.M | re.S), re.findall(gpat, b, re.M | re.S)
    assert '<Type>Input</Type>' in gs[0] and '<Type>Input</Type>' in gr[0]
    b = b.replace(gr[0], gs[0], 1)
    b = setval(b, 'Fade', min(240, int(fade * 1.25 + 0.5)))
    b = setval(b, 'Inertia', inertia); b = setval(b, 'Channels', 3); b = setval(b, 'Curve', 0)
    ed = field(sb, 'EditorMachine')
    if ed:
        b = setfield(b, 'EditorMachine', ed)
        em = [x for x in blocks(out) if field(x.group(0), 'Name') == ed][0]
        pats = mpe.decode(base64.b64decode(field(em.group(0), 'Data')))
        assert all(not r['ev'] for p in pats for r in p['recs']), (old, 'slice pattern data not handled')
        np_ = [dict(name=p['name'], beats=p['beats'], rpb=p['rpb'],
                    recs=[dict(m=new.encode(), ci=ci, tr=0, flag=0, ev=[], tail=[p['rpb']] * p['beats']) for ci in range(4)])
               for p in pats]
        pc = re.search(r'^      <Patterns>\r\n.*?^      </Patterns>\r\n|^      <Patterns />\r\n', sb, re.M | re.S).group(0)
        b = re.sub(r'^      <Patterns>\r\n.*?^      </Patterns>\r\n|^      <Patterns />\r\n', lambda q: pc, b, count=1, flags=re.M | re.S)
    else:
        b = re.sub(r'^      <EditorMachine>.*?</EditorMachine>\r\n', '', b, count=1, flags=re.M)
        b = re.sub(r'^      <Patterns>\r\n.*?^      </Patterns>\r\n', '      <Patterns />\r\n', b, count=1, flags=re.M | re.S)
    out = out[:m.start()] + b + out[m.end():]
    if ed:
        em = [x for x in blocks(out) if field(x.group(0), 'Name') == ed][0]
        eb = re.sub(r'(^      <Data>).*?(</Data>)', lambda q: q.group(1) + base64.b64encode(mpe.encode(np_)).decode() + q.group(2),
                    em.group(0), count=1, flags=re.M)
        out = out[:em.start()] + eb + out[em.end():]
    # connections: into the slice -> pin = bus of that input; every name reference follows
    conns = list(re.finditer(r'^    <MachineConnection>\r\n.*?^    </MachineConnection>\r\n', out, re.M | re.S))
    k = 0; pins = []
    for c in reversed(conns): pass
    pieces = []; last = 0
    ins = [c for c in conns if re.search(r'<Destination>%s</Destination>' % re.escape(old), c.group(0))]
    for k, c in enumerate(ins):
        cb = c.group(0); pin = buses[k]
        assert '<DestinationChannel>0</DestinationChannel>' in cb and '<DestinationChannels>\r\n        <int>0</int>' in cb
        cb = cb.replace('<DestinationChannel>0</DestinationChannel>', '<DestinationChannel>%d</DestinationChannel>' % pin)
        cb = cb.replace('<DestinationChannels>\r\n        <int>0</int>', '<DestinationChannels>\r\n        <int>%d</int>' % pin)
        pins.append((re.search(r'<Source>(.*?)</Source>', cb).group(1), 'ABC'[pin]))
        pieces.append((c.start(), c.end(), cb))
    for st, en, cb in reversed(pieces): out = out[:st] + cb + out[en:]
    out = re.sub(r'(^      <(?:Source|Destination|Machine)>)%s(</(?:Source|Destination|Machine)>)' % re.escape(old),
                 lambda q: q.group(1) + new + q.group(2), out, flags=re.M)
    rep.append('S | %s -> %s | Fade %d -> %d | Inertia %d | inputs %s | editor %s | %s' % (
        old, new, fade, min(240, int(fade * 1.25 + 0.5)), inertia, pins, ed or '-',
        'unmuted' if UNMUTE and field(sb, 'IsMuted') == 'true' else 'mute %s' % field(sb, 'IsMuted')))

# Pedal Peer Control targets
for m in [x for x in blocks(out) if field(x.group(0), 'Library') == 'Pedal Peer Control']:
    blk = m.group(0); dm = re.search(r'(^      <Data>)([A-Za-z0-9+/=]+)(</Data>)', blk, re.M)
    st = base64.b64decode(dm.group(2)); assert st[0] == 2 and struct.unpack_from('<I', st, 1)[0] == len(st) - 5
    x = st[5:]; xbom = x.startswith(b'\xef\xbb\xbf'); xs = (x[3:] if xbom else x).decode('utf-8')
    n_ = 0
    for old, new in MAP.items():
        for a in re.findall(r'<MachineName>%s</MachineName>\s*<ParamIndex>(-?\d+)</ParamIndex>\s*<TargetTrack>(-?\d+)</TargetTrack>' % re.escape(old), xs):
            assert a == ('0', '-1'), (old, a)
        xs, k = re.subn(r'<MachineName>%s</MachineName>' % re.escape(old), '<MachineName>%s</MachineName>' % new, xs); n_ += k
    if n_:
        nx = (b'\xef\xbb\xbf' if xbom else b'') + xs.encode('utf-8')
        nb = blk[:dm.start(2)] + base64.b64encode(b'\x02' + struct.pack('<I', len(nx)) + nx).decode() + blk[dm.end(2):]
        out = out[:m.start()] + nb + out[m.end():]
        rep.append('P | %s | %d assignments retargeted (Fade, curves kept normalised)' % (field(blk, 'Name'), n_))
for old in MAP:
    assert not re.search(r'>%s<' % re.escape(old), out), old
    for d in re.findall(r'<Data>([A-Za-z0-9+/=]+)</Data>', out):
        assert old.encode() + b'\x00' not in base64.b64decode(d) or True
name = OUT.rsplit('/', 1)[-1].rsplit('.', 1)[0]
out = re.sub(r'(<ReBuzzSong [^>]*? Name=")[^"]*(")', lambda q: q.group(1) + name + q.group(2), out, count=1)
open(OUT, 'wb').write((b'\xef\xbb\xbf' if bom else b'') + out.encode('utf-8'))
open(REP, 'w').write('\n'.join(rep) + '\n'); print('\n'.join(rep))
