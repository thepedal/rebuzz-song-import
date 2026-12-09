import sys, struct, re, collections
import os as _os; sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import bmx, patt
import xml.etree.ElementTree as ET
A=bmx.load(sys.argv[1]); B=bmx.load(sys.argv[2])
raw=B.raw
# directory contiguous
n=struct.unpack_from('<I',raw,4)[0]; pos=None
for i in range(n):
    nm,off,size=struct.unpack_from('<4sII',raw,8+i*12)
    assert pos is None or off==pos, nm; pos=off+size
assert pos==len(raw); print('directory contiguous,',n,'sections,',len(raw),'bytes')
assert B.build()==raw; print('PARA/MACH re-serialise to the same bytes')
print('sections differing:',[k for k in A.order if A.sec[k]!=B.sec[k]])
assert A.order==B.order
# per machine
def mrec(S,i):
    m,p=S.mach[i],S.para[i]
    return (m.name,m.dll,m.xy,m.data,tuple(m.attrs),tuple(m.gv),tuple(map(tuple,m.tv)),p.long,tuple(q.pack() for q in p.g+p.t))
same=sum(mrec(A,i)==mrec(B,i) for i in range(len(A.mach)))
print('machines',len(B.mach),'identical',same)
changed=collections.Counter()
for i in range(len(A.mach)):
    a,b=A.mach[i],B.mach[i]
    assert a.xy==b.xy and a.type==b.type and (len(a.tv)==len(b.tv) or (b.dll==b'Pedal Bass Filterer' and len(b.tv)==0))
    if mrec(A,i)!=mrec(B,i): changed[(a.dll,b.dll)]+=1
    if a.dll==b.dll:
        assert a.gv==b.gv and a.tv==b.tv and a.attrs==b.attrs and len(A.para[i].g)==len(B.para[i].g)
        if a.data!=b.data: assert a.dll in (b'Jeskola Pattern XP',b'BTDSys PeerChord',b'BTDSys Peer LFO'), a.name
    # ranges
    if b.dll and b.dll.startswith(b'Pedal '):
        for q,v in zip(B.para[i].g,b.gv): assert q.min<=v<=q.max or (b.dll in (b'Pedal BlockFX',b'Pedal ReTrig') and v==q.nov and q.flags==0),(b.name,q.name,v)
    if b.dll==b'Pedal BlockFX':
        assert b.gv[:7]==a.gv and b.gv[7:]==[0,0,0,1] and a.tv==b.tv and [q.pack() for q in B.para[i].g[:7]+B.para[i].t]==[q.pack() for q in A.para[i].g+A.para[i].t]
    if b.dll==b'Pedal 30-band':
        assert b.gv==a.gv and not b.data and not b.attrs and [(q.name,q.min,q.max,q.dflt) for q in B.para[i].g]==[(q.name,q.min,q.max,q.dflt) for q in A.para[i].g]
        assert all((q.type,q.nov)==((3,65535) if q.max>254 else (2,255)) for q in B.para[i].g)
    if b.dll==b'Pedal Bass Filterer':
        assert b.gv[:8]==a.tv[0] and b.gv[8]==dict(a.attrs)[b'Theviderness factor'] and b.gv[9]==(1 if a.dll==b'FSM Philta (Stereo)' else 0)
        assert [q.name for q in B.para[i].g[:8]]==[q.name for q in A.para[i].t] and not B.para[i].t and not b.data and not b.attrs
    if b.dll==b'Pedal Comp':
        assert not b.data and not b.attrs and [q.name for q in B.para[i].g][7]==b'Wet/Dry' and b.gv[1]==30 and b.gv[2]==0
    if b.dll in (b'Pedal K-samoid',b'Pedal MegaKick'):
        assert a.gv==b.gv and a.tv==b.tv
        assert [q.pack() for q in A.para[i].g+A.para[i].t]==[q.pack() for q in B.para[i].g+B.para[i].t]
    if b.dll==b'Pedal 3Band':
        assert b.gv[:15]==a.gv and b.gv[15]==a.attrs[0][1] and [q.name for q in B.para[i].g[:15]]==[q.name for q in A.para[i].g]
    if b.dll==b'Pedal K-samoid':
        assert b.data[0]==2 and struct.unpack_from('<i',b.data,1)[0]==len(b.data)-5 and b.data[5:8]==b'\xef\xbb\xbf'
        r=ET.fromstring(b.data[8:].decode()); assert r.tag=='KsamoidState' and [c.tag for c in r]==['Matrix','Envelopes','Attributes']
        assert [len(c) for c in r]==[24,6,31]
        assert [int(x.text) for x in r[2]]==[v for _,v in a.attrs]
        assert [int(x.text) for x in r[0]]==list(struct.unpack('<24i',a.data[-96:]))
        for e in r[1]:
            if e.text: assert sum(int(x.split(':')[0]) for x in e.text.split(';'))==1536; [float(x.split(':')[1]) for x in e.text.split(';')]
        assert not b.attrs
for k,v in sorted(changed.items(),key=str): print('  ',v,k[0],'->',k[1])
print('libraries:',dict(collections.Counter(m.dll for m in B.mach if m.dll and m.dll.startswith(b'Pedal'))))
names=[m.name for m in B.mach]; assert len(set(names))==len(names)
for kw in (b'Qsamo',b'Funkyverb',b'Fverb_',b'Doof',b'doof',b'ld gate',b'Enceladus',b'dt_blockfx',b'DT Bl',b'LarsHa',b'Hyperion',b'jzComp',b'Joachims Compressor',b'Intoxicat',b'Philta'):
    for k in B.order:
        if k!='WAVE': assert kw not in B.sec[k],(kw,k)
print('old names gone outside WAVE')
MC=patt.master_cols(A); out,o,ln=patt.walk(B,MC); assert o==ln; print('PATT walks to its end')
OA,_,_=patt.walk(A,MC)
rew=[]
for i in range(len(B.mach)):
    bf_pats=B.mach[i].dll==b'Pedal Bass Filterer' and OA[i][0]>0
    if OA[i]!=out[i]:
        if bf_pats: assert out[i]==(OA[i][0],0,OA[i][2]) and OA[i][1]==1, B.mach[i].name
        else: assert B.mach[i].dll==b'Pedal Bass Filterer' and out[i]==(0,0,[]) and OA[i]==(0,1,[]), B.mach[i].name
    if B.mach[i].dll in (b'Pedal 3Band',b'Pedal 30-band') and OA[i][0] or bf_pats:
        assert patt.empty_rows(A,i,patt.offsets(A,MC)[i],patt.conns(A)) and patt.empty_rows(B,i,patt.offsets(B,MC)[i],patt.conns(B)), B.mach[i].name
        rew.append(i)
pa,pb=A.sec['PATT'],B.sec['PATT']
if not rew:
    assert len(pa)==len(pb) and sum(x!=y for x,y in zip(pa,pb))<=2*sum(1 for m in B.mach if m.dll==b'Pedal Bass Filterer')
else:
    oa,ob=patt.offsets(A,MC)+[len(pa)],patt.offsets(B,MC)+[len(pb)]
    for i in range(len(B.mach)):
        if i in rew: continue
        x,y=pa[oa[i]:oa[i+1]],pb[ob[i]:ob[i+1]]
        assert x==y or (B.mach[i].dll==b'Pedal Bass Filterer' and x[4:]==y[4:]), B.mach[i].name
print('PATT differs only in the Bass Filterer track counts and %d empty 3Band/30-band/Bass Filterer pattern block(s) in the new layout' % len(rew))
# PAT2: unchanged except a Bass Filterer's column records, group 2 (track) -> 1 (global), index and track kept
pa,pb=A.sec['PAT2'],B.sec['PAT2']; assert len(pa)==len(pb)
diff=[k for k in range(len(pa)) if pa[k]!=pb[k]]
if diff:
    o=1; ok=set()
    for i in range(len(B.mach)):
        n=struct.unpack_from('<H',pb,o)[0]; o+=2
        for _ in range(n):
            nm,o=bmx.rz(pb,o); nc=struct.unpack_from('<I',pb,o)[0]; o+=4
            for _ in range(nc):
                if B.mach[i].dll==b'Pedal Bass Filterer':
                    assert pa[o+2]==2 and pb[o+2]==1; ok.add(o+2)
                o+=22
    assert o==len(pb) and set(diff)<=ok
print('PAT2 differs only in %d Bass Filterer column group(s)' % len(diff))
CA,CB=patt.conns(A),patt.conns(B)
for x,y in zip(CA,CB):
    assert x[:2]==y[:2] and x[3]==y[3]
    if x!=y: print('  CONN',B.mach[x[0]].name.decode(),'->',B.mach[x[1]].name.decode(),x[2],'->',y[2])
# MACX names equal MACH names in order
b=B.sec['MACX']; nn=struct.unpack_from('<H',b,0)[0]; o=2; mx=[]
for _ in range(nn):
    nm,o=bmx.rz(b,o); c=struct.unpack_from('<I',b,o)[0]; o+=4
    for _ in range(c):
        k,o=bmx.rz(b,o); o+=4+struct.unpack_from('<I',b,o)[0]
    mx.append(nm)
assert o==len(b) and mx==names; print('MACX names match MACH order')
# PeerChord targets resolve
for m in B.mach:
    if m.dll==b'BTDSys PeerChord':
        t=re.findall(b'\xff([^\x00\xff]+)\x00\xff(....)\xff(....)',m.data,re.S)
        print('  ',m.name.decode(),[(x.decode(),)+struct.unpack('<i',y)+struct.unpack('<i',z) for x,y,z in t])
        assert all(x in names for x,_,_ in t)
for m in B.mach:
    if m.dll==b'BTDSys Peer LFO':
        t=re.findall(b'\xff([^\x00\xff]+)\x00(.{4})(.{4})',m.data,re.S)
        print('  ',m.name.decode(),[(x.decode(),)+struct.unpack('<i',y)+struct.unpack('<i',z) for x,y,z in t])
        for x,y,z in t:
            assert x in names; ti=names.index(x); pi,g=struct.unpack('<i',y)[0],struct.unpack('<i',z)[0]
            assert pi < len(B.para[ti].g if g==1 else B.para[ti].t)
print('OK')
