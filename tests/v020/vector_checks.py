"""Check serialized 0.2.2 drawing commands against the independent SCW-010 study."""
import datetime
import hashlib
import locale
import math
import segments
import indicators


def stamp(n):
    return n//3600,n//60%60,n%60


def expected(now,mode):
    return datetime.time(*now).strftime(("%H:%M","%I:%M %p","%H:%M:%S","%I:%M:%S %p")[mode])


def pen(obj,mode,size=48,solid=False):
    """Read back fills from the AVM2 interpreter. Require complete draw triples."""
    trace=obj["graphics"]
    assert trace and len(trace)%3==0
    width=146+82*bool(mode&2)+66*bool(mode&1)
    unit=size/48
    origin=1120-width*unit
    black,white=[],[]
    for i in range(0,len(trace),3):
        begin,draw,end=trace[i:i+3]
        assert begin[0]=="beginFill" and begin[1] in (0,0xffffff) and len(begin)==2
        assert draw[0]=="drawRect" and end==("endFill",)
        _,x,y,w,h=draw
        assert 0<=origin<=x+1e-8 and y>=4 and w>0 and h>0
        assert x+w<=1120+1e-8 and y+h<=4+size+1e-8 and 4+size<=160
        r=((x-origin)/unit,(y-4)/unit,w/unit,h/unit)
        assert all(math.isclose(k,round(k),abs_tol=1e-7) for k in r)
        if not begin[1]:assert not white
        (white if begin[1] else black).append(tuple(map(round,r)))
    assert black and white
    if mode==0 and not solid:
        # The actual outer ink reaches the anchor even when a glyph is narrow.
        assert max(x+w for x,y,w,h in black)==width
        assert min(y for x,y,w,h in black)==0 and max(y+h for x,y,w,h in black)==48
    if solid:assert black==[(0,0,width,48)]
    else:assert black==[(x-2,y-2,w+4,h+4) for x,y,w,h in white]
    return white


def inspect(obj,now,mode,size=48,solid=False):
    text=expected(now,mode)
    assert obj["rcLast"]==text
    rects=pen(obj,mode,size,solid)
    main=segments.plan(text[:5])
    if mode&2:
        main.append((152,12,6,6));main.append((152,30,6,6))
        for x,y,w,h in segments.plan("00:"+text[6:8]):
            if x>=84:main.append((x+82,y,w,h))
    if mode&1:
        # Check the A/P difference and the two stems and central notch of M.
        base=228 if mode&2 else 146
        suffix=[r for r in rects if r[0]>=base]
        assert len(suffix)==11
        def white(x,y):
            return any(l<=x+base<l+w and t<=y<t+h for l,t,w,h in suffix)
        assert white(13,34) and white(29,34)==(text[-2]=="A")
        assert white(41,35) and white(62,35) and white(51,24)
        assert not white(51,12) and not white(51,34)
        rects=[r for r in rects if r[0]<base]
    assert sorted(rects)==sorted(main),(text,rects,main)
    return rects


def check(vm,markers,default_size=36):
    locale.setlocale(locale.LC_TIME,"C")
    suffix="|TR|0|0" if vm["corners"] else ""
    assert markers=={"LOADER":"ShowLocalTime|0|0|24|Both|0|TR|0|0",
                     "PC":f"ShowLocalTime|0|0|{default_size}|segments|0"+suffix,"OPTIONS":"ShowLocalTime|1|1|37|segments|1",
                     "BOTH":"ShowLocalTime|0|1|36|Both|0|TR|0|0",
                     "PLANET":"ShowLocalTime|0|1|36|Planet|0|TR|0|0"}
    assert [kind for kind,_ in vm["tags"]]==[69,82,76,1,0]
    assert indicators.Bits(vm["movie"][8:]).rect()==[0,1152,0,160]
    for forbidden in (b"TextField",b"GlowFilter",b"TextFormat",b"$MAIN",b"rcMarked",b"addChild"):
        assert forbidden not in vm["movie"]
    run=vm["run"]
    def new(marker=None,stage=True):
        obj=vm["Node"](vm["fields"],stage=stage,loaderInfo={"loader":{"name":marker}})
        run(obj,2)
        assert not obj["mouseEnabled"] and not obj["mouseChildren"] and not obj.get("children")
        return obj
    def signal(obj,name="enterFrame"):
        run(obj,obj[name],None)

    # Decouple clock fidelity from the costly drawing checks below. Count
    # actual rcPaint dispatches, omitting only the body in this full-day lane.
    counts=[]
    paints=[]
    paint_index=vm["methods"]["rcPaint"]
    def sampled(obj,index,*args):
        if index==paint_index:
            paints.append(args[0])
            return
        return run(obj,index,*args)
    try:
        vm["run"]=sampled
        for mode in range(4):
            vm["now"]=(23,59,59)
            obj=new(f"ShowLocalTime|{mode&1}|{mode>>1}|48|segments|0")
            paints.clear()
            last=expected(vm["now"],mode)
            for second in range(86400):
                vm["now"]=stamp(second)
                n=len(paints)
                signal(obj)
                text=expected(vm["now"],mode)
                assert obj["rcLast"]==paints[-1]==text and len(paints)-n==int(last!=text)
                last=text
            counts.append(len(paints))
    finally:
        vm["run"]=run
    assert counts==[1440,1440,86400,86400]
    print("PASS full-day clock model, 345600 samples and redraw dispatch counts",counts)

    # Execute the entire emitted renderer and check the actual rectangle list.
    vm["now"]=(23,59,59)
    obj=new(markers["PC"])
    prior=obj["graphics"]
    distinct=set()
    for minute in range(1440):
        vm["now"]=stamp(60*minute)
        signal(obj)
        assert obj["graphics"] is prior and obj["clears"]==minute+2
        white=inspect(obj,vm["now"],0,default_size)
        mask=segments.paint(white)
        assert segments.readback(mask)==expected(vm["now"],0)
        distinct.add(hashlib.sha256(b"".join(mask)).digest())
        vm["now"]=stamp(60*minute+59)
        signal(obj)
        assert obj["clears"]==minute+2
    assert len(distinct)==1440
    print("PASS 1440 distinct outlined minute masks, clear once per change, independent segment decode")

    # Check the synthetic host's custom settings, all widths and both backings.
    vm["now"]=(11,59,59)
    opt=new(markers["OPTIONS"])
    inspect(opt,vm["now"],3,37,True)
    frozen=opt["graphics"].copy()
    total=0
    for mode in range(4):
        for size in (8,24,36,37,48,96):
            for solid in (0,1):
                marker=f"ShowLocalTime|{mode&1}|{mode>>1}|{size}|segments|{solid}"
                target=new(marker)
                prior=target["rcLast"]
                for sec in [0,1,9,10,59,60,3599,3600,7199,10800,43199,43200,46801,65519,86399,0,3661,0]:
                    vm["now"]=stamp(sec)
                    before=target["clears"]
                    signal(target)
                    inspect(target,vm["now"],mode,size,solid)
                    assert target["clears"]-before==int(prior!=target["rcLast"])
                    prior=target["rcLast"]
                    total+=1
    assert opt["graphics"]==frozen and opt["graphics"] is not target["graphics"]
    print("PASS",total,"complete drawings, all modes, midnight, noon, civil time jumps, sizes, backing and isolation")

    # Retain a queued callback and exercise actual removal and reattachment.
    fallback=36 if vm["corners"] else 48
    vm["now"]=(20,27,45)
    for info in [None,{"loader":None}]+[{"loader":{"name":v}} for v in
            (None,"","other","ShowLocalTime","ShowLocalTime|1|0|48||0","ShowLocalTime|0|0|48|old|0",
             "ShowLocalTime|1|0|invalid|segments|1","ShowLocalTime|1|0|7|segments|1","ShowLocalTime|1|0|97|segments|1")]:
        obj=new(stage=None)
        assert "graphics" not in obj
        obj["loaderInfo"]=info
        obj["stage"]=True
        signal(obj,"addedToStage")
        inspect(obj,vm["now"],0,fallback)
        obj["loaderInfo"]={"loader":{"name":markers["OPTIONS"]}}
        vm["now"]=(20,28,0)
        signal(obj)
        inspect(obj,vm["now"],0,fallback)
        vm["now"]=(20,27,45)
    for i in range(256):
        callback=obj["enterFrame"]
        n=obj["clears"]
        obj["stage"]=None
        signal(obj,"removedFromStage");signal(obj,"removedFromStage")
        vm["now"]=stamp(60*i)
        run(obj,callback,None)
        assert not vm["active"](obj) and obj["clears"]==n
        obj["stage"]=True
        signal(obj,"addedToStage");signal(obj,"addedToStage")
        assert vm["active"](obj) and obj["clears"]==n+1
        inspect(obj,vm["now"],0,fallback)
    print("PASS unavailable/late options, 256 queued callbacks and reactivations, one private frame listener")
    return dict(dispatch_counts=counts,distinct_minutes=len(distinct),drawing_controls=total,
                reactivations=256,display="emitted drawing commands only")
