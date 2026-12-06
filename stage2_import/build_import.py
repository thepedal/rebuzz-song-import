"""Import buzz_new_control_template into a song and wire it as scarap_26_029 is wired (wiring from a config).

Text-level splice: every byte of the song outside the changed spots is kept.
Usage: python3 -I build_import.py <song.bmxml> <template.bmxml> <template_layout.json> <out.bmxml> <wire.json>
template_layout.json: reference/template_layout.json (the user's layout of the template in scarap_26_029).
"""
import sys, re, base64, struct
import xml.etree.ElementTree as ET

SC, TPL, LAYOUT, OUT, CFG = sys.argv[1:6]
NL = '\r\n'

def read(p):
    b = open(p, 'rb').read()
    bom = b.startswith(b'\xef\xbb\xbf')
    return (b[3:] if bom else b).decode('utf-8'), bom

sc, sc_bom = read(SC)
tp, _ = read(TPL)

def section(txt, tag):
    a = txt.index('  <%s>' % tag + NL); b = txt.index('  </%s>' % tag + NL)
    return a + len('  <%s>' % tag + NL), b          # body start, body end

def blocks(txt, tag, item, ind):
    a, b = section(txt, tag)
    body = txt[a:b]
    op, cl = ind + '<%s>' % item + NL, ind + '</%s>' % item + NL
    out = []; i = 0
    while i < len(body):
        assert body.startswith(op, i), (tag, body[i:i + 80])
        j = body.index(cl, i) + len(cl)
        out.append(body[i:j]); i = j
    return out

def field(blk, name):
    m = re.search(r'^      <%s>(.*?)</%s>' % (name, name), blk, re.M)
    return m.group(1) if m else None

def setfield(blk, name, val):
    new, n = re.subn(r'^(      <%s>).*?(</%s>)' % (name, name), lambda m: m.group(1) + val + m.group(2), blk, count=1, flags=re.M)
    assert n == 1, name
    return new

import json as _json
_cfgall = _json.load(open(CFG))
POS = _cfgall.get('positions', {})

# ---------------------------------------------------------------- machines
sc_m = blocks(sc, 'Machines', 'Machine', '    ')
tp_m = blocks(tp, 'Machines', 'Machine', '    ')
sc_names = [field(b, 'Name') for b in sc_m]
tp_by = {field(b, 'Name'): b for b in tp_m}
pos29 = {n: tuple(xy) for n, xy in _json.load(open(LAYOUT))['positions'].items()}

# Left out, as in scarap_26_029: the template's Master and its editor (Import Song never brings a Master),
# and Pedal Follower PFol_mx702a with its editor (its follow target MX7_02a is in neither song).
DROP = {'Master', '_x0001_pe52222', 'PFol_mx702a', '_x0001_pe14'}
imported = [field(b, 'Name') for b in tp_m if field(b, 'Name') not in DROP]

# Name clashes: ReBuzz appends " | N", N = first free from 2 (029: pe2|2, pe6|2, pe7|2, pe10|5).
taken = set(sc_names) | set(imported)
ren = {}
for n in imported:
    if n in sc_names:
        k = 2
        while '%s_x0020__x007C__x0020_%d' % (n, k) in taken: k += 1
        ren[n] = '%s_x0020__x007C__x0020_%d' % (n, k); taken.add(ren[n])
R = lambda n: ren.get(n, n)

new_m = []
for n in imported:
    b = tp_by[n]
    if n in ren: b = setfield(b, 'Name', ren[n])
    ed = field(b, 'EditorMachine')
    if ed and ed in ren: b = setfield(b, 'EditorMachine', ren[ed])
    x, y = pos29[n]
    if n in POS: x, y = ('%.7g' % POS[n][0]), ('%.7g' % POS[n][1])   # moved off this song's own machines
    b = setfield(setfield(b, 'X', x), 'Y', y)
    if n == 'MLoop':   # Enable 1 -> 0, as in 029: enabled, it moves the song loop over 28 x 256 ticks
        pat = r'(<Name>Enable</Name>)'
        i = b.index('<Name>Enable</Name>')
        vs = b.rindex('<Values>', 0, i)
        seg = b[vs:i]
        seg2, k = re.subn(r'(<Track>0</Track>\s*<Value>)1(</Value>)', r'\g<1>0\2', seg)
        assert k == 1
        b = b[:vs] + seg2 + b[i:]
    new_m.append(b)
all_names = sc_names + [R(n) for n in imported]
assert len(set(all_names)) == len(all_names)

# ---------------------------------------------------------------- connections
sc_c = blocks(sc, 'MachineConnections', 'MachineConnection', '    ')
tp_c = blocks(tp, 'MachineConnections', 'MachineConnection', '    ')

def cfield(blk, name):
    return re.search(r'<%s>(.*?)</%s>' % (name, name), blk).group(1)

def csub(blk, name, val):
    return re.sub(r'(<%s>).*?(</%s>)' % (name, name), lambda m: m.group(1) + val + m.group(2), blk, count=1)

new_c = []
for b in tp_c:
    s, d = cfield(b, 'Source'), cfield(b, 'Destination')
    if s in DROP or (d in DROP and d != 'Master'): continue
    new_c.append(csub(csub(b, 'Source', R(s)), 'Destination', R(d)))

def conn(src, dst, dc, amp=16384, pan=16384):
    return ('    <MachineConnection>' + NL +
            '      <Source>%s</Source>' % src + NL + '      <Destination>%s</Destination>' % dst + NL +
            '      <Amp>%d</Amp>' % amp + NL + '      <Pan>%d</Pan>' % pan + NL +
            '      <SourceChannel>0</SourceChannel>' + NL + '      <DestinationChannel>%d</DestinationChannel>' % dc + NL +
            '      <SourceChannels>' + NL + '        <int>0</int>' + NL + '      </SourceChannels>' + NL +
            '      <DestinationChannels>' + NL + '        <int>%d</int>' % dc + NL + '      </DestinationChannels>' + NL +
            '    </MachineConnection>' + NL)

# Wiring from the config: [[source, destination, destination channel, amp], ...], grouped by destination in channel
# order so the Input rows load in port order (claude/ReBuzz_BMXML_InputOrder_Reshuffle_2026-12-05.md).
import json
WIRING = [tuple(w) for w in json.load(open(CFG))['wiring']]
for s, d, ch, amp in WIRING:
    assert s in all_names and d in all_names, (s, d)
    new_c.append(conn(s, d, ch, amp))

final_c = sc_c + new_c
pairs = [(cfield(b, 'Source'), cfield(b, 'Destination')) for b in final_c]
assert len(set(pairs)) == len(pairs), 'duplicate machine pair (dropped on load, BMXMLFile.cs:383)'
for s, d in pairs: assert s in all_names and d in all_names, (s, d)

# ---------------------------------------------------------------- Input groups (rebuilt from connections)
def input_group(blk, mname):
    ins = [b for b in final_c if cfield(b, 'Destination') == mname]
    amps = [cfield(b, 'Amp') for b in ins]; pans = [cfield(b, 'Pan') for b in ins]
    def vals(xs):
        if not xs: return '<Values />'
        ind = ' ' * 14
        return ('<Values>' + NL + ''.join(ind + '  <Value>' + NL + ind + '    <Track>%d</Track>' % i + NL +
                ind + '    <Value>%s</Value>' % v + NL + ind + '  </Value>' + NL for i, v in enumerate(xs)) + ind + '</Values>')
    a = blk.index('<ParameterGroup>'); b = blk.index('</ParameterGroup>', a)
    g = blk[a:b]
    assert '<Type>Input</Type>' in g, mname
    pa = g.index('<Name>Amp</Name>'); pp = g.index('<Name>Pan</Name>')
    def repl(seg, xs):
        return re.sub(r'<Values />|<Values>.*?</Values>', lambda m: vals(xs), seg, count=1, flags=re.S)
    i1 = g.rindex('<Parameter>', 0, pa); i2 = g.rindex('<Parameter>', 0, pp)
    g2 = g[:i1] + repl(g[i1:i2], amps) + repl(g[i2:], pans)
    g2 = re.sub(r'<TrackCount>\d+</TrackCount>', '<TrackCount>%d</TrackCount>' % len(ins), g2)
    return blk[:a] + g2 + blk[b:]

# Self-check: the generator reproduces every untouched scarce machine's Input group.
old_c = final_c; final_c = sc_c
bad = [n for n, b in zip(sc_names, sc_m) if '<Type>Input</Type>' in b[:b.index('</ParameterGroup>')] and input_group(b, n) != b]
final_c = old_c
print('input-group generator mismatches on scarce as saved:', bad)

dests = {d for s, d in [(cfield(b, 'Source'), cfield(b, 'Destination')) for b in new_c]} - {"Master"}   # ReBuzz saves Master with an empty Input group
sc_m = [input_group(b, n) if n in dests else b for n, b in zip(sc_names, sc_m)]
new_m = [input_group(b, field(b, 'Name')) if field(b, 'Name') in dests else b for b in new_m]

# ---------------------------------------------------------------- sequences (template first, as in 029)
tp_s = blocks(tp, 'Sequences', 'Sequence', '    ')
sc_s = blocks(sc, 'Sequences', 'Sequence', '    ')
for b in tp_s:
    assert cfield(b, 'Machine') in imported and cfield(b, 'Machine') not in ren
seqs = tp_s + sc_s

# ---------------------------------------------------------------- ModernSequenceEditor track order
def mse(data, n):
    b = base64.b64decode(data)
    old = struct.unpack_from('<i', b, 20)[0]
    assert len(b) == 24 + 8 * old and list(struct.unpack_from('<%dq' % old, b, 24)) == list(range(old))
    return base64.b64encode(b[:20] + struct.pack('<i', n) + struct.pack('<%dq' % n, *range(n))).decode()

# ---------------------------------------------------------------- assemble
out = sc
def replace_body(txt, tag, body):
    a, b = section(txt, tag)
    return txt[:a] + body + txt[b:]
out = replace_body(out, 'Machines', ''.join(sc_m + new_m))
out = replace_body(out, 'Sequences', ''.join(seqs))
out = replace_body(out, 'MachineConnections', ''.join(final_c))
m = re.search(r'(<Name>ModernSequenceEditor</Name>\s*<Data>)(.*?)(</Data>)', out, re.S)
out = out[:m.start(2)] + mse(m.group(2), len(seqs)) + out[m.end(2):]
name = OUT.rsplit('/', 1)[-1].rsplit('.', 1)[0]
out = re.sub(r'(<ReBuzzSong [^>]*? Name=")[^"]*(")', lambda m: m.group(1) + name + m.group(2), out, count=1)
open(OUT, 'wb').write((b'\xef\xbb\xbf' if sc_bom else b'') + out.encode('utf-8'))

print('machines %d -> %d (+%d), connections %d -> %d (+%d template, +%d wiring), sequences %d -> %d'
      % (len(sc_names), len(all_names), len(imported), len(sc_c), len(final_c), len(new_c) - len(WIRING), len(WIRING), len(sc_s), len(seqs)))
print('renamed on import:', {k: v for k, v in ren.items()})
