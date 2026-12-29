"""Independent checks of 0.2.1 timeline placement, defaults and first text readback."""
from struct import unpack_from

WHITE=[("beginFill",0),("drawRect",1128,37,14,14),("endFill",),
       ("beginFill",0xFFFFFF),("drawRect",1130,39,10,10),("endFill",)]


class Bits:
    def __init__(self,data):
        self.data=data
        self.pos=0

    def take(self,n,signed=False):
        v=0
        for _ in range(n):
            byte,bit=divmod(self.pos,8)
            self.pos+=1
            v=(v<<1)|((self.data[byte]>>(7-bit))&1)
        if signed and (v>>(n-1)):
            v-=1<<n
        return v

    def align(self):
        assert self.take(-self.pos%8)==0

    def rect(self):
        n=self.take(5)
        result=[self.take(n,True)/20 for _ in range(4)]
        self.align()
        return result


def check_timeline(vm):
    header=Bits(vm["movie"][8:])
    assert header.rect()==[0,1152,0,160]
    assert unpack_from("<HH",header.data,header.pos//8)==(30*256,1)
    for depth,x,y,side,rgba in [(1,1128,18,14,0x000000FF),(2,1130,20,10,0x4CE0FFFF)]:
        shape,place=vm["tags"][1+2*depth:3+2*depth]
        assert shape[0]==32 and place[0]==26
        assert unpack_from("<BHHB",place[1])==(6,depth,depth,0) and len(place[1])==6
        assert unpack_from("<H",shape[1])==(depth,)
        s=Bits(shape[1][2:])
        assert s.rect()==[x,x+side,y,y+side]
        assert s.take(8)==1 and s.take(8)==0 and s.take(32)==rgba and s.take(8)==0
        assert (s.take(4),s.take(4))==(1,0)
        assert s.take(6)==5  # style change, move and fill1
        n=s.take(5)
        point=[s.take(n,True)/20,s.take(n,True)/20]
        assert point==[x,y] and s.take(1)==1
        for target in [[x+side,y],[x+side,y+side],[x,y+side],[x,y]]:
            assert s.take(2)==3
            n=s.take(4)+2
            assert s.take(1)==0
            axis=s.take(1)
            point[axis]+=s.take(n,True)/20
            assert point==target
        assert s.take(6)==0
        s.align()
        assert s.pos==len(s.data)*8
    print("PASS authored cyan mark and border, axial edges, transforms, movie bounds")


def check_defaults(vm,markers):
    run=vm["run"]
    Node=vm["Node"]
    def frame(obj):
        run(obj,obj["enterFrame"],None)
    invalid=[None,{"loader":None}]+[{"loader":{"name":name}} for name in
             (None,"","foreign","ShowLocalTime","ShowLocalTime|1|0|48|",
              "ShowLocalTime|1|0|invalid|Font","ShowLocalTime|1|0|7|Font","ShowLocalTime|1|0|97|Font")]
    for info in invalid:
        vm["now"]=(23,59,45)
        obj=Node(vm["fields"],stage=True,loaderInfo=info)
        run(obj,2)
        label=obj["rcLabel"]
        assert label["text"]=="23:59" and label["defaultTextFormat"]==("$MAIN_Font_Bold",48,0xFFFFFF,True)
        assert (label["x"],label["y"],label["width"])==(1020,4,100)
        assert label["filters"]==[("flash.filters.GlowFilter",0,1,4,4,10,1,False,False)]
        assert vm["active"](obj) and obj["rcMarked"] and obj["graphics"]==WHITE
        obj["loaderInfo"]={"loader":{"name":markers["OPTIONS"]}}
        frame(obj)
        vm["now"]=(0,0,0)
        frame(obj)
        assert label["text"]=="00:00" and label.writes==2
        assert obj["graphics"]==WHITE and len(obj["children"])==1

    # If assignment does not stick the success marker must stay absent.
    class Dropped(Node):
        def __setitem__(self,k,v):
            if k!="text":
                super().__setitem__(k,v)
    try:
        vm["Node"]=Dropped
        obj=Dropped(vm["fields"],stage=True,loaderInfo=None)
        run(obj,2)
        frame(obj)
        assert obj["rcLabel"]["text"]=="" and not obj["rcMarked"] and "graphics" not in obj
    finally:
        vm["Node"]=Node
    print("PASS",len(invalid),"option fallback cases, midnight, no white mark after dropped write")
