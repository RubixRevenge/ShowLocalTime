"""Read final PE headers, DLL identity and native MSF 7 PDB without loading code."""
from pathlib import Path
import sys, struct, hashlib, uuid
assert __debug__
assert sys.argv[3:] in ([],["020"],["021"],["022"],["023"],["110"])
candidate=sys.argv[3] if len(sys.argv)==4 else None
dll,pdb=map(Path,sys.argv[1:3])
b=dll.read_bytes()
if candidate=="110":
    assert dll.name=="ShowLocalTime.dll" and pdb.name=="ShowLocalTime.pdb", "Wrong release filenames"
    assert r"\Data\SFSE\Plugins\ShowLocalTime.ini".encode("utf-16-le") in b, "Wrong INI lookup"
    assert r"\Data\Interface\ShowLocalTime110.swf".encode("utf-16-le") in b, "Wrong HUD path"
    for old in ("RubixClock","Rubix Clock"):
        assert old.encode() not in b and old.encode("utf-16-le") not in b, "Stale product identity"
def d(p):return struct.unpack_from('<I',b,p)[0]
def h(p):return struct.unpack_from('<H',b,p)[0]
pe=d(60);opt=pe+24
assert b[pe:pe+4]==b'PE\0\0' and h(pe+4)==0x8664 and h(opt)==523 and h(pe+22)&0x2000
sections=[struct.unpack_from('<8sIIII12xI',b,opt+h(pe+20)+40*i) for i in range(h(pe+6))]
def raw(r):
    for name,size,start,n,offset,flags in sections:
        if start<=r<start+n:return offset+r-start
    raise ValueError(hex(r))
def directory(i):return d(opt+112+8*i)
def c(r):return b[raw(r):].split(b'\0',1)[0].decode()
dbg=raw(directory(6))
cv=[d(i+24) for i in range(dbg,dbg+d(opt+116+6*8),28) if d(i+12)==2]
assert len(cv)==1
off=cv[0]
assert b[off:off+4]==b'RSDS'
guid=b[off+4:off+20];age=d(off+20)
assert b[off+24:].split(b'\0')[0]==b'ShowLocalTime.pdb'
p=pdb.read_bytes()
assert p.startswith(b'Microsoft C/C++ MSF 7.00')
block,_,count,size,_,table=struct.unpack_from('<6I',p,32)
def ceil(n):return (n+block-1)//block
def gather(x,j,n):
    pages=struct.unpack_from('<%dI'%ceil(n),x,j)
    assert all(k<count for k in pages)
    return b''.join(p[k*block:(k+1)*block] for k in pages)[:n]
directory_bytes=gather(p,table*block,size)
ns,=struct.unpack_from('<I',directory_bytes)
sizes=struct.unpack_from('<%dI'%ns,directory_bytes,4)
i=4+ns*4+(0 if sizes[0]==0xffffffff else ceil(sizes[0])*4)
stream=gather(directory_bytes,i,sizes[1])
assert guid==stream[12:28] and age==struct.unpack_from('<I',stream,8)[0] and age>0
print('PASS DLL and PDB',uuid.UUID(bytes_le=guid),'age',age)
for file in (dll,pdb):print(hashlib.sha256(file.read_bytes()).hexdigest(),file.name)
exp=raw(directory(0));exports={}
for i in range(d(exp+24)):
    name=c(d(raw(d(exp+32))+4*i))
    idx=h(raw(d(exp+36))+2*i)
    exports[name]=d(raw(d(exp+28))+4*idx)
if candidate:
    assert f'ShowLocalTime{candidate}.swf'.encode() in b and b'flash.display.Loader' in b and b'flash.net.URLRequest' in b
    if candidate=="110":
        assert b"SLT110/" in b and b"ShowLocalTime 1.1.0 HUD-only initialization" in b
        assert b"$MAIN_Font" not in b and b"ShowLocalTime023.swf" not in b
        assert "ShowLocalTime110.log".encode("utf-16-le") in b
    if candidate=="023":
        assert b"RC023/" in b and b"0.2.3 HUD-only" in b
        assert b"$MAIN_Font" not in b and b"ShowLocalTime022.swf" not in b
    if candidate=="022":
        assert b"RC022/" in b and b"0.2.2 HUD-only" in b
        assert b"$MAIN_Font" not in b and b"ShowLocalTime021.swf" not in b
    assert b'flash.text.TextField' not in b and b'enterFrame' not in b
else:
    assert b'ShowLocalTime.swf' not in b and b'flash.display.Loader' not in b and b'flash.text.TextField' in b
assert set(exports)=={'SFSEPlugin_Load','SFSEPlugin_Version'}
ver=raw(exports['SFSEPlugin_Version'])
assert (d(ver),d(ver+4))==(1,{None:65584,"020":0x20000,"021":0x20010,"022":0x20020,"023":0x20030,"110":0x01010000}[candidate])
assert b[ver+8:ver+264].split(b'\0')[0]==b'ShowLocalTime'
assert b[ver+264:ver+520].split(b'\0')[0]==b'Rubix Engineering'
assert struct.unpack_from('<21I',b,ver+520)==(4,0,0x01100f40,*([0]*15),0x20150,0,0)
print('PASS PE x64, exact SFSE metadata and both exports')
print(f'SFSEPlugin_Version format {d(ver)}, ShowLocalTime {d(ver+4):08X}')
imp=raw(directory(1));imports={}
while d(imp+12):
    name=c(d(imp+12)).lower()
    q=raw(d(imp) or d(imp+16));symbols=[]
    while (v:=struct.unpack_from('<Q',b,q)[0]):
        symbols.append('#'+str(v&65535) if v>>63 else c(v+2));q+=8
    imports[name]=symbols;imp+=20
assert not directory(13)
for name,syms in imports.items():print(name,' '.join(syms))
assert set(imports)<=set('kernel32.dll shell32.dll user32.dll ole32.dll bcrypt.dll advapi32.dll'.split())
assert h(opt+70)&0x4000 and h(opt+70)&0x100 and h(opt+70)&0x40
