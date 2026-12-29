"""Optional read-only SCW-008F evidence. Persist metadata only, never game assets."""
from pathlib import Path
import hashlib,struct,sys,json,zlib
from collections import Counter

DATA=Path(r"D:\SteamLibrary\steamapps\common\Starfield\Data")
ARCHIVE=DATA/"Starfield - Interface.ba2"
HUD={"interface/hudmenu.swf","interface/hudmenu.gfx","interface/spaceshiphudmenu.swf"}
EVENTS={"ENTER_FRAME","ADDED_TO_STAGE","REMOVED_FROM_STAGE","enterFrame","addedToStage","removedFromStage","RENDER","FOCUS_OUT","MOUSE_FOCUS_CHANGE"}
TIME={"Date","getHours","getMinutes","getSeconds","getTime","getUTCHours","hours","minutes","seconds"}
def check(value,what):
    if not value:raise ValueError(what)
def sha(data):return hashlib.sha256(data).hexdigest()

def movies(data):
    magic,v,kind,n,p=struct.unpack_from("<4sI4sIQ",data)
    check((magic,v,kind)==(b"BTDX",2,b"GNRL"),"unsupported BA2")
    for i in range(n):
        size=struct.unpack_from("<H",data,p)[0];p+=2
        name=data[p:p+size].decode().lower().replace("\\","/");p+=size
        if not name.endswith((".swf",".gfx")):continue
        pos,packed,raw,tag=struct.unpack_from("<QIII",data,32+36*i+16)
        check(tag==0xbaadf00d,"record")
        blob=zlib.decompress(data[pos:pos+packed]) if packed else data[pos:pos+raw]
        check(len(blob)==raw,"length")
        yield name,blob

def blocks(blob):
    body=zlib.decompress(blob[8:]) if blob[:3] in (b"CWS",b"CFX") else blob[8:]
    check(len(body)+8==int.from_bytes(blob[4:8],"little"),"movie")
    p=(5+4*(body[0]>>3)+7)//8+4
    while p<len(body):
        tag=struct.unpack_from("<H",body,p)[0];p+=2
        size=tag&63;tag>>=6
        if size==63:size=struct.unpack_from("<I",body,p)[0];p+=4
        check(p+size<=len(body),"tag")
        if tag==82:
            payload=body[p:p+size]
            yield payload[payload.index(0,4)+1:]
        if tag==0:break
        p+=size

class Reader:
    def __init__(self,data):self.data=data;self.pos=0
    def take(self,n):
        i=self.pos;self.pos+=n
        check(self.pos<=len(self.data),"short record")
        return self.data[i:self.pos]
    def byte(self):return self.take(1)[0]
    def num(self):
        val=0
        for shift in range(0,35,7):
            b=self.byte();val|=(b&127)<<shift
            if b<128:return val
        raise ValueError("bad integer")
    def skip(self,n):
        for _ in range(n):self.num()

def pool(r):
    check(r.take(4)==b'\x10\0.\0',"ABC version")
    for _ in range(2):r.skip(max(r.num()-1,0))
    r.take(8*max(r.num()-1,0))
    return [""]+[r.take(r.num()).decode("utf-8") for _ in range(1,r.num())]

def bodies(r,strings,parents):
    u=r.num
    for _ in range(1,u()):r.byte();u()
    for _ in range(1,u()):r.skip(u())
    names=["*"]
    for _ in range(1,u()):
        k=r.byte()
        if k in (7,13):u();name=strings[u()]
        elif k in (9,14):name=strings[u()];u()
        elif k in (15,16):name=strings[u()]
        elif k in (17,18):name="*"
        elif k in (27,28):u();name="*"
        elif k==29:name=names[u()];r.skip(u())
        else:raise ValueError(("name",k))
        names.append(name)
    owners={}
    def traits(owner):
        for _ in range(u()):
            nm=names[u()];info=r.byte();k=info&15;u()
            if k in (0,6):
                u()
                if u():r.byte()
            elif k in (1,2,3,5):owners[u()]=owner+"."+nm
            elif k==4:u()
            else:raise ValueError(("trait",k))
            if info&64:r.skip(u())
    for _ in range(u()):
        n=u();r.skip(n+2);flags=r.byte()
        if flags&8:
            for _ in range(u()):u();r.byte()
        if flags&128:r.skip(n)
    for _ in range(u()):u();r.skip(u()*2)
    classes=[]
    for _ in range(u()):
        cls=names[u()];classes.append(cls);base=names[u()]
        if cls in ('HUDMenu','IMenu','BSDisplayObject','RolloverReticle','SpaceshipHudMenu'):parents[cls]=base
        if r.byte()&8:u()
        r.skip(u());owners[u()]=cls+".<init>";traits(cls)
    for cls in classes:owners[u()]=cls+".<static>";traits(cls)
    for _ in range(u()):u();traits("script")
    for _ in range(u()):
        method=u();r.skip(4);code=r.take(u());r.skip(u()*5);traits("local")
        yield owners.get(method,"method"+str(method)),code,names
    check(r.pos==len(r.data),"trailing bytes")

def ops(code,strings,names):
    r=Reader(code)
    while r.pos<len(code):
        pos=r.pos;op=r.byte();value=""
        if op in range(0x0c,0x1b):r.take(3)
        elif op==0x1b:r.take(3);r.take((1+r.num())*3)
        elif op==0xef:r.byte();r.num();r.byte();r.num()
        elif op in (0x24,0x65):r.byte()
        elif op in (0x32,0x43,0x44):r.skip(2)
        elif op==0x2c:value=strings[r.num()]
        elif op in (4,5,0x45,0x46,0x4a,0x4c,0x4e,0x4f,0x59,0x5d,0x5e,0x5f,0x60,0x61,0x66,0x68,0x6a,0x80,0x86,0xb2):
            value=names[r.num()]
            if op in (0x45,0x46,0x4a,0x4c,0x4e,0x4f):r.num()
        elif op in (6,8,0x25,0x2d,0x2e,0x2f,0x31,0x40,0x41,0x42,0x49,0x53,0x55,0x56,0x58,0x5a,0x62,0x63,0x67,0x6c,0x6d,0x6e,0x6f,0x92,0x94,0xc2,0xc3,0xf0,0xf1,0xf2):r.num()
        elif op not in {1,2,3,7,9,0x1c,0x1d,0x1e,0x1f,0x20,0x21,0x23,0x26,0x27,0x28,0x29,0x2a,0x2b,0x30,0x47,0x48,0x57,0x64,0x6b,0x90,0x91,0x93,0x95,0x96,0x97,0xb1,0xb3,0xb4,0xc0,0xc1,0xc4,0xc5,0xc6,0xc7,*range(0x35,0x3f),*range(0x50,0x53),*range(0x70,0x79),*range(0x81,0x86),0x87,*range(0xa0,0xb1),*range(0xd0,0xd8)}:
            raise ValueError(("opcode",hex(op),pos))
        yield op,value

def inspect(blob):
    sites=[];timestamps=[];count=0;symbols=set();lifecycle=[];parents={};flags=[];menu_calls={}
    for block in blocks(blob):
        r=Reader(block);strings=pool(r);symbols.update(strings)
        for owner,code,names in bodies(r,strings,parents):
            count+=1
            sequence=list(ops(code,strings,names))
            if owner in ("HUDMenu.onAddedToStage","IMenu.onRemovedFromStage","BSDisplayObject.requestRedraw"):
                menu_calls[owner]=[v for op,v in sequence if v and op in (0x45,0x46,0x4e,0x4f,0x2c)]
            if owner.split(".")[-1].lower() in {"onaddedtostage","onremovedfromstage","onenterframe","dispose","shutdown","onmenuopen","onmenuclose","onupdate"}:
                lifecycle.append(owner)
            for i,(op,v) in enumerate(sequence):
                if v=="noInvisibleAdvance" and op==0x61 and i>=2 and sequence[i-2:i]==[(0x60,"Extensions"),(0x26,"")]:
                    flags.append([owner,v,True])
                if v in TIME and op!=0x2c:timestamps.append([owner,v])
                if op not in (0x46,0x4f) or v not in ("addEventListener","removeEventListener"):continue
                # Straight-line evidence only: event constant, receiver, handler, optional flags, call.
                window=sequence[max(0,i-10):i]
                for j,(q,event) in enumerate(window):
                    if q not in (0x66,0x2c) or event not in EVENTS:continue
                    tail=window[j+1:]
                    if any(o in (0x46,0x4f) or 0x0c<=o<=0x1b for o,_ in tail):continue
                    if (len(tail)>=2 and tail[0][0] in (0xd0,0x62) and tail[1][0]==0x66
                        and all(o in (0x24,0x25,0x26,0x27) for o,_ in tail[2:])):
                        sites.append([owner,v,event,tail[1][1]])
    return dict(sha256=sha(blob),methods=count,sites=sites,time_refs=timestamps,
                symbols=sorted(symbols&(TIME|EVENTS)),lifecycle=lifecycle,parents=parents,flags=flags,menu_calls=menu_calls)

def scan():
    data=ARCHIVE.read_bytes()
    info=dict(archive=sha(data),hud={},references={})
    counts=Counter()
    for name,blob in movies(data):
        counts["movies"]+=1
        if name in HUD:
            info["hud"][name]=inspect(blob)
            if (DATA/name).is_file():info["hud"]["loose:"+name]=inspect((DATA/name).read_bytes())
        for block in blocks(blob):
            counts["abc"]+=1
            names=set(pool(Reader(block)))
            counts.update(names & (EVENTS|TIME|{"getTimer","noInvisibleAdvance"}))
            if names&TIME:info["references"][name]=sorted(names&TIME)
    info["counts"]={s:counts[s] for s in sorted(counts.keys()|TIME)}
    check(HUD<=info["hud"].keys(),"HUD samples")
    import zipfile
    path=Path.home()/"Downloads/Clock widget-3710-1-0-1-1695731605.zip"
    if path.is_file() and sha(path.read_bytes())=="628d4993271f49ad2918725a24204faf7e8cf78abcc5d43533846bdae5b762e7":
        with zipfile.ZipFile(path) as z:
            original=inspect(z.read("Data/Interface/DEF_TOLS.swf"))
        info["historical"]=dict(sha256=original["sha256"],symbols=original["symbols"],
                                time_refs=original["time_refs"],sites=original["sites"])
    return info
if __name__=="__main__":
    print(json.dumps(scan(),indent=2))
