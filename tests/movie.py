"""Small independent decoder and behavioral model for the emitted AVM2 subset.
Does not emulate Flash display rendering, verification or the Bethesda VM."""
import sys,struct,datetime
from pathlib import Path
assert __debug__
movie=Path(sys.argv[1]).read_bytes()
modern=movie[:4]==b'FWS\x0c'
assert movie[:4] in (b'FWS\x0f',b'FWS\x0c') and len(movie)==int.from_bytes(movie[4:8],'little')
p=8+(5+4*(movie[8]>>3)+7)//8+4
tags=[]
while p<len(movie):
    h,=struct.unpack_from('<H',movie,p); p+=2
    n=h&63
    if n==63:n,=struct.unpack_from('<I',movie,p);p+=4
    tags.append((h>>6,movie[p:p+n]));p+=n
vector=modern and len(tags)==5
assert p==len(movie) and [a for a,b in tags]==([69,82,76,32,26,32,26,1,0] if modern and not vector else [69,82,76,1,0])
assert tags[0][1]==bytes([8,0,0,0]) and tags[2][1]==b'\x01\0\0\0ShowLocalTime\0'
abc=tags[1][1][5:]
class Reader:
    def __init__(self,b):self.b=b;self.i=0
    def read(self,n):
        b=self.b[self.i:self.i+n];self.i+=n
        assert len(b)==n
        return b
    def num(self):
        result=0
        for shift in range(0,35,7):
            v=self.read(1)[0];result|=(v&127)<<shift
            if v<128:return result
        raise ValueError
r=Reader(abc);u=r.num
assert r.read(4)==b'\x10\0.\0' and [u(),u(),u()]==[1,1,1]
strings=['']+[r.read(u()).decode() for _ in range(u()-1)]
ns=['']
for _ in range(u()-1):
    assert u()==22
    ns.append(strings[u()])
assert u()==1
names=['']
for _ in range(u()-1):
    assert u()==7
    prefix=ns[u()];names.append((prefix+'.' if prefix else '')+strings[u()])
corners=vector and "rcPlace" in names
params=[]
for i in range(u()):
    n=u();params.append(n)
    assert names[u()]==('String' if i==6 else 'void')
    assert all(u()==0 for _ in range(n+2))
assert params==[0,0,0,1,1,1,5]+([1,4,4,6] if vector else [])+([1] if corners else [])
assert u()==0 and u()==1 and names[u()]=='ShowLocalTime' and names[u()]==('flash.display.MovieClip' if modern else 'flash.display.Sprite')
trait_count=14 if corners else 13 if vector else 8 if modern else 7
assert [u(),u(),u(),u()]==[1,0,2,trait_count]
fields={};methods={}
for i in range(trait_count):
    key=names[u()];kind=u();slot=u()
    if kind==0:assert u()==0 and u()==0;fields[key]=None
    else:assert kind==1;methods[key]=u()
assert [u(),u(),u(),u(),u()]==[1,0,1,0,1] and names[u()]=='ShowLocalTime'
assert [u(),u(),u(),u()]==[4,1,0,len(params)]
bodies=[]
for i in range(len(params)):
    assert u()==i
    limit,locals_,scope,maximum=u(),u(),u(),u()
    assert scope==([0,8]+[9]*(len(params)-2) if modern else [0,7,8,8,8,8,8])[i] and locals_>=params[i]+1
    code=Reader(r.read(u()));decoded={}
    while code.i<len(code.b):
        offset=code.i;op=code.read(1)[0]
        v=w=None
        if op in (16,17,18,21,25):
            v=int.from_bytes(code.read(3),'little',signed=True)+code.i
        elif op in (0x62,0x63,0x25,0x42,0x49,0x58,0x65):v=code.num()
        elif op==0x2c:v=strings[code.num()]
        elif op in (0x60,0x61,0x66,0x68,0x46,0x4f):
            v=names[code.num()]
            if op in (0x46,0x4f):w=code.num()
        else:assert op in (0x20,0x26,0x27,0x30,0x1d,0x47,0x48,0x73,0x74,0x90,0xa0,0xa1,0xa2,0xa3,0xa4,0xac),hex(op)
        decoded[offset]=(op,v,w,code.i)
    assert u()==0 and u()==0
    bodies.append((decoded,limit,locals_,maximum-scope))
assert r.i==len(abc)
class Node(dict):
    pass
now=(0,0,0)
date_reads=0
domain=None
def run(obj,i,*args):
    global date_reads
    ops,limit,localcount,depth=bodies[i]
    assert len(args)==params[i]
    loc=[obj,*args]+[None]*(localcount-len(args)-1)
    stack=[];pop=stack.pop;push=stack.append;pc=0;scope=[]
    def arguments(n):return [pop() for _ in range(n)][::-1]
    for _ in range(400 if corners and i==11 else 250):
        op,v,w,pc=ops[pc]
        if op==0x62:push(loc[v])
        elif op==0x63:loc[v]=pop()
        elif op==0x30:scope.append(pop())
        elif op==0x1d:scope.pop()
        elif op==0x65:push(scope[v])
        elif op==0x60:push(v)
        elif op==0x58:assert pop()==scope[-1]==('flash.display.MovieClip' if modern else 'flash.display.Sprite');push('ShowLocalTime')
        elif op==0x49:assert v==0 and pop() is obj
        elif op==0x42:
            a=arguments(v);cls=pop()
            if cls=='Date':date_reads+=1;push(now)
            elif cls=='flash.text.TextFormat':push(tuple(a))
            elif cls=='flash.filters.GlowFilter':push((cls,*a))
            elif cls=='Array':
                assert (len(a)==1 and isinstance(a[0],tuple)) or (modern and len(a)==6 and all(isinstance(x,str) for x in a))
                push(a)
            elif cls=='flash.text.TextField':push(Node(text=''))
            elif cls=='flash.utils.Timer':push(Node(delay=a[0]))
            else:raise ValueError(cls)
        elif op==0x66:
            x=pop()
            if isinstance(x,list):push(len(x) if v=='length' else x[int(v)])
            elif x is obj and v in methods:push(methods[v])
            elif modern and x is obj and v=='graphics':
                push(obj.setdefault('graphics',[]))
            elif corners and x is obj and v in ('parent','x','y','scaleX','scaleY'):
                push(obj.get(v,1 if v.startswith('scale') else None if v=='parent' else 0))
            elif corners and x=='flash.system.ApplicationDomain' and v=='currentDomain':push(domain)
            elif isinstance(x,dict):push(x.get(v))
            else:push(x[v])
        elif op in (0x61,0x68):
            val=pop();pop()[v]=val
        elif op in (0x25,0x2c):push(v)
        elif op==0x20:push(None)
        elif op in (0x26,0x27):push(op==0x26)
        elif op in (0x46,0x4f):
            a=arguments(w);receiver=pop();result=None
            if v in methods:result=run(receiver,methods[v],*a)
            elif corners and v in ('getDefinition','hasDefinition'):
                assert receiver is domain and a in (['scaleform.gfx.Extensions'],['Shared.AS3.Data.BSUIDataManager'])
                push_definition=a[0] in domain
                result=push_definition if v=='hasDefinition' else domain[a[0]]
            elif corners and v=='GetDataFromClient':
                assert receiver is domain['Shared.AS3.Data.BSUIDataManager'] and len(a)==1
                result=receiver.get(a[0])
            elif corners and v=='globalToLocal':
                assert receiver is obj['parent'] and len(a)==1
                result=receiver[v](a[0])
            elif v=='slice':result=receiver[a[0]:] if len(a)==1 else receiver[a[0]:a[1]]
            elif v=='split':result=receiver.split(*a)
            elif v=='addEventListener':
                # Stricter than a dispatcher that silently coalesces duplicates.
                assert a[0] not in receiver
                receiver[a[0]]=a[1]
            elif v=='removeEventListener':
                assert receiver.pop(a[0])==a[1]
            elif v=='addChild':receiver.setdefault('children',[]).append(a[0])
            elif vector and v=='clear':
                assert receiver is obj['graphics'] and not a
                obj['clears']=obj.get('clears',0)+1
                receiver.clear()
            elif modern and v in ('beginFill','drawRect','endFill'):
                assert receiver is obj['graphics']
                receiver.append((v,*a))
            elif v in ('start','stop'):receiver['running']=v=='start'
            elif v in ('getHours','getMinutes','getSeconds'):result=receiver[['getHours','getMinutes','getSeconds'].index(v)]
            else:raise ValueError(v)
            if op==0x46:push(result)
        elif op==0x90:push(-pop())
        elif op in (0x73,0x74):
            value=pop()
            if isinstance(value,(int,float)):
                push(int(value))
                continue
            try:push(int(value,16 if value.lower().startswith('0x') else 10))
            except ValueError:
                assert modern and op==0x73 and value.isalpha()  # nonnumeric ASCII to int
                push(0)
        elif op==0xa0:
            b=pop();a=pop();push(str(a)+str(b) if isinstance(a,str) or isinstance(b,str) else a+b)
        elif op==0xa1:b=pop();push(pop()-b)
        elif op==0xa2:b=pop();push(pop()*b)
        elif op==0xa3:b=pop();push(pop()/b)
        elif op==0xa4:b=pop();push(pop()%b)
        elif op==0xac:push(pop()==pop())
        elif op==16:pc=v
        elif op in (17,18):
            if bool(pop())==(op==17):pc=v
        elif op in (21,25):
            b=pop();a=pop()
            # Missing dynamic data fields compare unordered in AVM2.
            if (a is not None and b is not None and a<b if op==21 else a==b):pc=v
        elif op in (0x47,0x48):
            result=pop() if op==0x48 else None
            assert not stack
            return result
        else:raise ValueError(op)
        assert len(stack)<=limit and len(scope)<=depth
    raise ValueError('unexpected loop')
run(Node(),0);run(Node(),1)
frame='rcBound' in fields
if vector:
    assert set(fields)=={'rcLast','rcOptions','rcBound','rcScale','rcRow'}
    assert list(methods)==['rcStart','rcStop','rcTick','rcFormat','rcPaint','rcLine','rcGlyph','rcBox']+(['rcPlace'] if corners else [])
else:assert set(fields)==({'rcLabel','rcOptions','rcBound' if frame else 'rcTimer'}|({'rcMarked'} if modern else set()))
def active(obj):
    if frame:
        assert bool(obj['rcBound'])==('enterFrame' in obj)
        return obj['rcBound']
    return obj['rcTimer']['running']
if not vector:
    count=0
    for twelve in [0,1]:
     for seconds in [0,1]:
        obj=Node(fields,stage=None,loaderInfo={'loader':{'name':f'ShowLocalTime|{twelve}|{seconds}|24|$MAIN_Font_Bold'}})
        run(obj,2)
        # Model the stage property as well as its notification.
        obj['stage']=True
        run(obj,obj['addedToStage'],None)
        label=obj['rcLabel'];tick=obj['enterFrame'] if frame else obj['rcTimer']['timer']
        assert label['defaultTextFormat']==('$MAIN_Font_Bold',24,16777215,True)
        assert not obj['mouseEnabled'] and not label['selectable'] and active(obj)
        for h in range(24):
         for m in range(60):
          for sec in (0,9,59):
            now=h,m,sec
            run(obj,tick,None)
            fmt=('%I' if twelve else '%H')+':%M'+(':%S' if seconds else '')+(' %p' if twelve else '')
            assert label['text']==datetime.time(*now).strftime(fmt),(now,label['text'])
            count+=1
        obj['stage']=None
        run(obj,obj['removedFromStage'],None);assert not active(obj)
        now=0,0,0
        obj['stage']=True
        run(obj,obj['addedToStage'],None);assert active(obj) and len(obj['children'])==1
        assert label['text'].startswith('12:00' if twelve else '00:00')
    obj=Node(fields,stage=True,loaderInfo={'loader':{'name':'ShowLocalTime|1|1|37|My Font'}})
    now=23,59,59
    run(obj,2)
    assert obj['rcLabel']['text']=='11:59:59 PM' and obj['rcLabel']['defaultTextFormat']==('My Font',37,16777215,True)
    run(obj,obj['addedToStage'],None)
    assert len(obj['children'])==1 and active(obj)
    print('PASS serialized SWF model:',count,'times, custom font, initial stage, input flags, stop/resume, single child')
