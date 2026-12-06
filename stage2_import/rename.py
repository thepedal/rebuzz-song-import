"""Rename machines in a .bmxml everywhere a name is stored.

Places: machine <Name>, <EditorMachine>, connection <Source>/<Destination>, sequence <Machine>, PatternCore
column <Machine>, and inside
<Data> blobs: Modern Pattern Editor column records (asciiz, blob length at bytes 2-5 rewritten) and native
target lists (BTDSys PeerChord, Peer LFO: 0xFF or 0x00, name, 0x00).
Usage: python3 -I rename.py in.bmxml out.bmxml map.json
map.json: {"renames": {"old": "new", ...}, "side": {"old": "left"|"right", ...}}   (side optional: checked
against canvas X, left = X < 0)
"""
import sys, re, base64, struct, json

IN, OUT, MAP = sys.argv[1:4]
_m = json.load(open(MAP))
REN = _m['renames']
SIDE = _m.get('side', {})

raw = open(IN, 'rb').read()
bom = raw.startswith(b'\xef\xbb\xbf')
txt = (raw[3:] if bom else raw).decode('utf-8')

dec = lambda n: re.sub(r'_x([0-9A-F]{4})_', lambda m: chr(int(m.group(1), 16)), n)
names = re.findall(r'^      <Name>(.*?)</Name>', txt, re.M)
assert len(names) == len(set(names))
for o, n in REN.items():
    assert o in names, o
    assert n not in names, n
    # XmlConvert-encoded form: a leading digit is stored as _x003N_, everything else as-is
    assert re.fullmatch(r'(?:[A-Za-z]|_x003[0-9]_)[A-Za-z0-9_\-]*', n), n
assert len(set(REN.values())) == len(REN)

# side check from canvas positions
for m in re.finditer(r'^    <Machine>\r\n.*?^    </Machine>\r\n', txt, re.M | re.S):
    b = m.group(0); nm = re.search(r'^      <Name>(.*?)</Name>', b, re.M).group(1)
    if nm in REN:
        x = float(re.search(r'^      <X>(.*?)</X>', b, re.M).group(1))
        if nm in SIDE: assert (x < 0) == (SIDE[nm] == 'left'), (nm, x)

# 1. element text
counts = {}
def sub_tag(t, tag, ind):
    def f(m):
        v = m.group(2)
        if v in REN:
            counts[tag] = counts.get(tag, 0) + 1
            return m.group(1) + REN[v] + m.group(3)
        return m.group(0)
    return re.sub(r'(^%s<%s>)(.*?)(</%s>)' % (ind, tag, tag), f, t, flags=re.M)
def sub_colmachine(t):
    # PatternCore <PatternColumn><Machine> (ignored for playback, kept consistent)
    def f(m):
        v = m.group(2)
        if v in REN:
            counts['PatternColumn'] = counts.get('PatternColumn', 0) + 1
            return m.group(1) + REN[v] + m.group(3)
        return m.group(0)
    return re.sub(r'(<PatternColumn>\r\n {14}<Machine>)(.*?)(</Machine>)', f, t)
txt = sub_tag(txt, 'Name', '      ')
txt = sub_tag(txt, 'EditorMachine', '      ')
txt = sub_tag(txt, 'Source', '      ')
txt = sub_tag(txt, 'Destination', '      ')
txt = sub_tag(txt, 'Machine', '      ')
txt = sub_colmachine(txt)

# 2. names inside Data blobs
BREN = {dec(o).encode(): dec(n).encode() for o, n in REN.items()}
pat = re.compile(rb'(?<=[\x00\xff])(' + b'|'.join(re.escape(k) for k in sorted(BREN, key=len, reverse=True)) + rb')(?=\x00)')
blob_hits = {}
def fix_data(m):
    b = base64.b64decode(m.group(2))
    nb, k = pat.subn(lambda mo: BREN[mo.group(1)], b)
    if not k:
        return m.group(0)
    if nb[:2] == b'\xff\x01':                      # Modern Pattern Editor: total length at bytes 2-5
        assert struct.unpack_from('<I', b, 2)[0] == len(b)
        nb = nb[:2] + struct.pack('<I', len(nb)) + nb[6:]
    blob_hits[len(blob_hits)] = k
    return m.group(1) + base64.b64encode(nb).decode() + m.group(3)
txt = re.sub(r'(<Data>)([A-Za-z0-9+/=]+)(</Data>)', fix_data, txt)

# 3. nothing left: no old name as an element value or as a zero-terminated string in any blob
for o in REN:
    assert not re.search(r'>%s<' % re.escape(o), txt), o
left = []
for d in re.findall(r'<Data>([A-Za-z0-9+/=]+)</Data>', txt):
    b = base64.b64decode(d)
    for k in BREN:
        if re.search(rb'(?<=[\x00\xff])' + re.escape(k) + rb'\x00', b): left.append(k)
        if b'<MachineName>' + k + b'</MachineName>' in b: left.append(k)
assert not left, left

name = OUT.rsplit('/', 1)[-1].rsplit('.', 1)[0]
txt = re.sub(r'(<ReBuzzSong [^>]*? Name=")[^"]*(")', lambda m: m.group(1) + name + m.group(2), txt, count=1)
open(OUT, 'wb').write((b'\xef\xbb\xbf' if bom else b'') + txt.encode('utf-8'))
print('renamed %d machines; element edits %s; blobs changed %d (%d names)' % (len(REN), counts, len(blob_hits), sum(blob_hits.values())))
