"""ShowLocalTime 1.1.0. Emit one AVM2 movie with no game assets as input."""
from pathlib import Path
from struct import pack
import sys

# With no argument retain the original private 0.2.0 fixture.
if __name__=="__main__" and sys.argv[2:] not in ([],["020"],["021"],["022"],["023"]):
    raise ValueError("expected REVISION 020, 021, 022 or 023")
corners=__name__=="__main__" and sys.argv[2:]==["023"]
vector=corners or (__name__=="__main__" and sys.argv[2:]==["022"])
modern=vector or (__name__=="__main__" and sys.argv[2:]==["021"])
if vector:import digits

def u(n):
    assert 0 <= n < 1 << 30
    return bytes([n]) if n < 128 else bytes([128 | (n & 127)]) + u(n >> 7)
def seq(*ns): return b''.join(map(u,ns))
def index(pool,item):
    if item not in pool: pool.append(item)
    return pool.index(item)+1
strings=[]; spaces=[]; names=[]
def string(s): return index(strings,s)
def q(s):
    pkg,_,local=s.rpartition('.')
    ns=index(spaces,string(pkg) if pkg else 0)
    return index(names,(ns,string(local)))

class Code:
    def __init__(self):
        self.data=bytearray(); self.labels={}; self.fix=[]
    def emit(self,op,*args): self.data.extend(bytes([op])+seq(*args))
    def label(self,s): self.labels[s]=len(self.data)
    def jump(self,op,s):
        self.fix.append((len(self.data)+1,s))
        self.data.extend(bytes([op,0,0,0]))
    def done(self):
        for p,k in self.fix:
            self.data[p:p+3]=(self.labels[k]-p-3).to_bytes(3,'little',signed=True)
        return bytes(self.data)
    def local(self,n=0): self.emit(0x62,n)
    def save(self,n): self.emit(0x63,n)
    def get(self,s): self.emit(0x66,q(s))
    def put(self,s): self.emit(0x61,q(s))
    def text(self,s): self.emit(0x2c,string(s))
    def integer(self,n): self.emit(0x25,n)
    def call(self,s,n=0,void=False): self.emit(0x4f if void else 0x46,q(s),n)
    def new(self,s,*args):
        self.emit(0x60,q(s))
        for v in args: v()
        self.emit(0x42,len(args))
    def prop(self,s): self.local(); self.get(s)
    def option(self,i): self.prop('rcOptions'); self.get(str(i))
    def listen(self,event,fn):
        self.local();self.text(event);self.prop(fn);self.call('addEventListener',2,True)
    def begin(self): self.local();self.emit(0x30)
    def ret(self): self.emit(0x47)

doc='ShowLocalTime'
sprite='flash.display.Sprite'
ancestors=['Object','flash.events.EventDispatcher','flash.display.DisplayObject',
           'flash.display.InteractiveObject','flash.display.DisplayObjectContainer',sprite]
if modern:
    # The static reference is placed by the timeline, before any text is required.
    sprite='flash.display.MovieClip'
    ancestors.append(sprite)
# Script initializer. Scope = global, then the ancestors in inheritance order.
s=Code();s.begin();s.emit(0x65,0)
for a in ancestors: s.emit(0x60,q(a));s.emit(0x30)
s.emit(0x60,q(sprite));s.emit(0x58,0)
for a in ancestors:s.emit(0x1d)
s.emit(0x68,q(doc));s.ret()
static=Code();static.begin();static.ret()
init=Code();init.begin();init.local();init.emit(0x49,0)
for prop in ['mouseEnabled','mouseChildren','tabEnabled']:
    init.local();init.emit(0x27);init.put(prop)
init.listen('addedToStage','rcStart');init.listen('removedFromStage','rcStop')
init.prop('stage');init.jump(0x12,'end')
init.local();init.emit(0x20);init.call('rcStart',1,True)
init.label('end');init.ret()

# The native loader owns positioning. Its name carries immutable appearance options.
a=Code();a.begin();a.prop('rcOptions' if vector else 'rcLabel');a.jump(0x11,'resume')
# 0.2.1 never waits for a second addedToStage. The native sender validates
# options. Discard an absent, foreign, short or structurally invalid marker.
missing='defaults' if modern else 'done'
a.prop('loaderInfo');a.jump(0x12,missing)
a.prop('loaderInfo');a.get('loader');a.save(2)
a.local(2);a.jump(0x12,missing)
a.local(2);a.get('name');a.jump(0x12,missing)
a.local();a.local(2);a.get('name');a.text('|')
a.call('split',1);a.put('rcOptions')
a.option(0);a.text('ShowLocalTime');a.emit(0xac);a.jump(0x12,missing)
if modern:
    a.prop('rcOptions');a.get('length');a.integer(6 if vector else 5);a.jump(0x15,missing)
    if vector:
        if corners:
            a.option(4);a.text('Both');a.emit(0xac);a.jump(0x11,'renderer')
            a.option(4);a.text('Planet');a.emit(0xac);a.jump(0x11,'renderer')
        a.option(4);a.text('segments');a.emit(0xac);a.jump(0x12,missing)
    a.label('renderer')
    a.option(4);a.jump(0x12,missing)
    a.option(3);a.emit(0x73);a.integer(8);a.jump(0x15,missing)
    a.integer(96);a.option(3);a.emit(0x73);a.jump(0x15,missing)
    a.jump(0x10,'create')
    a.label(missing)
    a.local();a.new('Array',lambda:a.text('ShowLocalTime'),lambda:a.text('0'),
                    lambda:a.text('0'),lambda:a.text('36' if corners else '48'),
                    lambda:a.text('segments' if vector else '$MAIN_Font_Bold'),lambda:a.text('0'))
    a.put('rcOptions')
    a.label('create')
if vector:
    digits.setup(a)
else:
    a.local();a.new('flash.text.TextField');a.put('rcLabel')
    for prop in ['selectable','mouseEnabled','tabEnabled','multiline','wordWrap']:
        a.prop('rcLabel');a.emit(0x27);a.put(prop)
    # Apply one high-strength black outer glow at creation. No duplicate fields.
    # The sixth option permits an opaque backing if a font cannot render filters.
    a.prop('rcOptions');a.get('length');a.integer(6);a.jump(0x15,'edge')
    a.option(5);a.text('1');a.emit(0xac);a.jump(0x12,'edge')
    a.prop('rcLabel');a.integer(0);a.put('backgroundColor')
    a.prop('rcLabel');a.emit(0x26);a.put('background')
    a.jump(0x10,'layout')
    a.label('edge')
    def outline():
        a.new('flash.filters.GlowFilter',lambda:a.integer(0),lambda:a.integer(1),
              lambda:a.integer(4),lambda:a.integer(4),lambda:a.integer(10),
              lambda:a.integer(1),lambda:a.emit(0x27),lambda:a.emit(0x27))
    a.prop('rcLabel');a.new('Array',outline);a.put('filters')
    a.label('layout')
    a.prop('rcLabel');a.integer(100);a.put('width')
    if modern:
        # 100 initial width + 1020 x. Right auto-size grows left from 1120.
        # The host subtracts this local anchor and top from the INI coordinates.
        a.prop('rcLabel');a.integer(1020);a.put('x')
        a.prop('rcLabel');a.integer(4);a.put('y')
    else:
        a.prop('rcLabel');a.integer(100);a.emit(0x90);a.put('x')
    a.prop('rcLabel');a.text('right');a.put('autoSize')
    a.prop('rcLabel')
    a.new('flash.text.TextFormat',lambda:a.option(4),lambda:(a.option(3),a.emit(0x73)),
          lambda:(a.text('0xFFFFFF'),a.emit(0x74)),lambda:a.emit(0x26))
    a.put('defaultTextFormat')
    a.local();a.prop('rcLabel');a.call('addChild',1,True)
a.label('resume');a.prop('stage');a.jump(0x12,'done')
a.prop('rcBound');a.jump(0x11,'sample')
a.listen('enterFrame','rcTick')
a.local();a.emit(0x26);a.put('rcBound')
a.label('sample');a.local();a.emit(0x20);a.call('rcTick',1,True)
a.label('done');a.ret()
stop=Code();stop.begin();stop.prop('rcBound');stop.jump(0x12,'end')
stop.local();stop.emit(0x27);stop.put('rcBound')
stop.local();stop.text('enterFrame');stop.prop('rcTick');stop.call('removeEventListener',2,True)
if corners:
    # Re-evaluate placement when a retained clock returns in the same minute.
    # Clear old planet digits before invalidating the cache on detachment.
    stop.option(4);stop.text('segments');stop.emit(0xac);stop.jump(0x11,'invalidate')
    stop.prop('graphics');stop.call('clear',0,True)
    stop.label('invalidate')
    stop.local();stop.text('');stop.put('rcLast')
stop.label('end');stop.ret()

# rcTick reads local time, avoids reflow until text changes.
t=Code();t.begin();t.prop('rcBound');t.jump(0x12,'end');t.prop('stage');t.jump(0x12,'off')
if corners:
    # Read existing HUD providers without subscribing or retaining a game object.
    # Locals 2 and 3 are reused only after their previous values are consumed.
    t.option(4);t.text('segments');t.emit(0xac);t.jump(0x11,'pc')
    manager='Shared.AS3.Data.BSUIDataManager'
    t.emit(0x60,q('flash.system.ApplicationDomain'));t.get('currentDomain');t.save(2)
    t.local(2);t.jump(0x12,'hide')
    t.local(2);t.text(manager);t.call('hasDefinition',1);t.jump(0x12,'hide')
    t.local(2);t.text(manager);t.call('getDefinition',1);t.save(2)
    t.local(2);t.jump(0x12,'hide')
    def provider(name):
        t.local(2);t.text(name);t.call('GetDataFromClient',1);t.save(3)
        t.local(3);t.jump(0x12,'hide')
        t.local(3);t.get('dataReady');t.jump(0x12,'hide')
        t.local(3);t.get('data');t.save(3)
        t.local(3);t.jump(0x12,'hide')
    provider('LocalEnvironmentData')
    t.local(3);t.get('bInSpaceship');t.jump(0x11,'hide')
    provider('LocalEnvData_Frequent')
    t.integer(0);t.local(3);t.get('fLocalPlanetHoursPerDay');t.jump(0x15,'day')
    t.jump(0x10,'hide')
    t.label('day')
    t.local(3);t.get('fLocalPlanetTime');t.save(2)
    t.local(2);t.emit(0x20);t.emit(0xac);t.jump(0x11,'hide')
    t.local(2);t.integer(0);t.jump(0x15,'hide')
    t.local(2);t.integer(1);t.jump(0x15,'valid')
    t.label('hide')
    t.option(4);t.text('Both');t.emit(0xac);t.jump(0x12,'planetOnly')
    t.text('');t.save(3);t.jump(0x10,'pc')
    t.label('planetOnly')
    t.prop('rcLast');t.jump(0x12,'end')
    t.prop('graphics');t.call('clear',0,True)
    t.local();t.text('');t.put('rcLast');t.ret()
    t.label('valid')
    # Match the Data Menu's normalized 24-hour day and truncate each component.
    t.local(2);t.integer(24);t.emit(0xa2);t.save(2)
    t.local();t.local(2);t.emit(0x73)
    for _ in range(2):
        t.local(2);t.integer(1);t.emit(0xa4);t.integer(60);t.emit(0xa2);t.save(2)
        t.local(2);t.emit(0x73)
    for i in [1,2]:t.option(i);t.text('1');t.emit(0xac)
    t.call('rcFormat',5);t.save(3)
    t.option(4);t.text('Planet');t.emit(0xac);t.jump(0x11,'paint')
    t.label('pc')
# Read the PC once per tick in either PC or Both mode.
t.new('Date');t.save(2);t.local()
for f in ['getHours','getMinutes','getSeconds']:t.local(2);t.call(f)
for i in [1,2]:t.option(i);t.text('1');t.emit(0xac)
t.call('rcFormat',5)
if corners:
    t.option(4);t.text('Both');t.emit(0xac);t.jump(0x12,'save')
    t.text('|');t.emit(0xa0);t.local(3);t.emit(0xa0)
    t.label('save')
t.save(3)
t.label('paint')
if vector:
    digits.changed(t)
else:
    t.prop('rcLabel');t.get('text');t.local(3);t.jump(0x19,'end')
    t.prop('rcLabel');t.local(3);t.put('text')
    if modern:
        # One private white square only after a non-empty assignment reads back.
        # Never draw per frame or retain a native display reference.
        t.prop('rcMarked');t.jump(0x11,'end')
        t.local(3);t.jump(0x12,'end')
        t.prop('rcLabel');t.get('text');t.local(3);t.emit(0xac);t.jump(0x12,'end')
        t.local();t.emit(0x26);t.put('rcMarked')
        for color,x,y,side in [('0x000000',1128,37,14),('0xFFFFFF',1130,39,10)]:
            t.prop('graphics');t.text(color);t.emit(0x74);t.call('beginFill',1,True)
            t.prop('graphics');t.integer(x);t.integer(y);t.integer(side);t.integer(side)
            t.call('drawRect',4,True)
            t.prop('graphics');t.call('endFill',0,True)
t.label('end');t.ret();t.label('off');t.local();t.emit(0x20);t.call('rcStop',1,True);t.ret()

# rcFormat(hours, minutes, seconds, twelveHour, showSeconds), tested as bytecode.
f=Code();f.begin();f.text('');f.save(6)
f.local(4);f.jump(0x12,'hour')
f.local(1);f.integer(12);f.jump(0x15,'am')
f.text(' PM');f.jump(0x10,'suffix')
f.label('am');f.text(' AM');f.label('suffix');f.save(6)
f.local(1);f.integer(12);f.emit(0xa4);f.save(1)
f.local(1);f.jump(0x11,'hour');f.integer(12);f.save(1)
f.label('hour')
def pair(i):
    f.text('0');f.local(i);f.emit(0xa0);f.integer(2);f.emit(0x90);f.call('slice',1)
pair(1);f.text(':');f.emit(0xa0);pair(2);f.emit(0xa0)
f.local(5);f.jump(0x12,'done')
f.text(':');f.emit(0xa0);pair(3);f.emit(0xa0)
f.label('done');f.local(6);f.emit(0xa0);f.emit(0x48)

# Assemble ABC records. Each tuple specifies body, arguments, locals, captured scopes.
outer=len(ancestors)+1
instance=outer+1
methods=[(s,0,1,0),(static,0,1,outer),(init,0,1,instance),(a,1,3,instance),
         (stop,1,2,instance),(t,1,4,instance),(f,5,7,instance)]
drawing=digits.build(Code,corners) if vector else []
if corners:
    import placement
    drawing.append(placement.build(Code,q))
methods.extend((body,n,locals_,instance) for _,body,n,locals_ in drawing)
def abc():
    void=q('void'); st=q('String')
    functions=['rcStart','rcStop','rcTick','rcFormat']
    fields=['rcLabel','rcOptions','rcBound']
    if vector:
        functions.extend(name for name,*_ in drawing)
        fields=['rcLast','rcOptions','rcBound','rcScale','rcRow']
    elif modern:fields.append('rcMarked')
    traits=b''.join(seq(q(key),0,i+1,0,0) for i,key in enumerate(fields))
    traits+=b''.join(seq(q(key),1,0,i+3) for i,key in enumerate(functions))
    info=b''.join(seq(args,st if i==6 else void,*([0]*args),0,0)
                  for i,(_,args,_,_) in enumerate(methods))
    records=seq(len(methods))+info+seq(0,1,q(doc),q(sprite),1,0,2,len(fields)+len(functions))+traits
    records+=seq(1,0,1,0,1,q(doc),4,1,0,len(methods))
    for i,(code,_,locals_,depth) in enumerate(methods):
        blob=code.done()
        records+=seq(i,16,locals_,depth,depth+(outer if i==0 else 1),len(blob))+blob+seq(0,0)
    pool=seq(1,1,1,len(strings)+1)
    for item in strings:
        b=item.encode();pool+=u(len(b))+b
    pool+=u(len(spaces)+1)+b''.join(seq(0x16,k) for k in spaces)+u(1)
    pool+=u(len(names)+1)+b''.join(seq(7,ns,k) for ns,k in names)
    return pack('<HH',16,46)+pool+records
def tag(kind,b=b''):
    return (pack('<H',kind*64+len(b)) if len(b)<63 else pack('<HI',kind*64+63,len(b)))+b
def packed(bits):
    return int(bits.ljust((len(bits)+7)//8*8,'0'),2).to_bytes((len(bits)+7)//8,'big')

def bounds(left,right,top,bottom):
    return packed('10000'+''.join(format(v*20,'016b') for v in (left,right,top,bottom)))

def square(symbol,x,y,side,rgba):
    # DefineShape3, one solid fill, no line. Move to (x,y), set fill 1,
    # then four axial edges and an EndShapeRecord. Coordinates in twips.
    shape=pack('<H',symbol)+bounds(x,x+side,y,y+side)
    shape+=bytes([1,0,*rgba,0,0x10])
    bits='00010110000'+format(x*20,'016b')+format(y*20,'016b')+'1'
    for vertical,delta in [(0,side),(1,side),(0,-side),(1,-side)]:
        bits+='1110000'+str(vertical)+format(delta*20 & 1023,'010b')
    shape+=packed(bits+'000000')
    # Identity transform, character and matrix present, depth equals symbol ID.
    return tag(32,shape)+tag(26,pack('<BHHB',6,symbol,symbol,0))

def swf():
    if modern:
        body=bounds(0,1152,0,160)+pack('<HH',30*256,1)
        body+=tag(69,pack('<I',8))+tag(82,bytes(5)+abc())
        body+=tag(76,pack('<HH',1,0)+doc.encode()+b'\0')
        if not vector:
            body+=square(1,1128,18,14,(0,0,0,255))
            body+=square(2,1130,20,10,(76,224,255,255))
        body+=tag(1)+tag(0)
        return b'FWS'+bytes([12])+pack('<I',8+len(body))+body
    # 200 x 64 logical pixels in twips, 30 fps, one frame.
    rect='01101'+''.join(format(i,'013b') for i in (0,4000,0,1280))
    body=int(rect.ljust(64,'0'),2).to_bytes(8,'big')+pack('<HH',30*256,1)
    body+=tag(69,pack('<I',8))+tag(82,bytes(5)+abc())
    body+=tag(76,pack('<HH',1,0)+doc.encode()+b'\0')+tag(1)+tag(0)
    return b'FWS'+bytes([15])+pack('<I',8+len(body))+body
if __name__=='__main__': Path(sys.argv[1]).write_bytes(swf())
