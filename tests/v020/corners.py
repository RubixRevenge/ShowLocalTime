"""Check emitted movie placement with a modeled parent and visible rectangle."""
from math import isclose
from itertools import product
import vector_checks as graphics
from viewport import DISPLAYS


def check(vm,markers,default_size=36):
    run=vm["run"]
    vm["now"]=(8,8,12)
    def new(marker, parent=None):
        obj=vm["Node"](vm["fields"], stage=True, parent=parent,
                       loaderInfo={"loader":{"name":marker}}, x=0,y=0,scaleX=1,scaleY=1)
        run(obj,2)
        return obj
    def host(w,h,left=0,top=0,transform=1):
        rect={"topLeft":(left,top),"bottomRight":(left+w,top+h)}
        vm["domain"]={"scaleform.gfx.Extensions":{"visibleRect":rect}}
        # Deliberately independent of the current clock position and scale.
        return {"globalToLocal":lambda p:{"x":p[0]/transform-764,"y":p[1]/transform-32}}
    def verify(obj,corner,size,mode,dx,dy,w,h,left=0,top=0,transform=1):
        # Reference in global space. Compare the full allocation, not the
        # sparse actual strokes of a narrow character like 1.
        scale=min(h/1080,w*48/(size*(146+82*bool(mode&2)+66*bool(mode&1))))
        height=size*scale
        width=height*(146+82*bool(mode&2)+66*bool(mode&1))/48
        x=height if corner[1]=="L" else w-height-width
        y=height if corner[0]=="T" else h-2*height
        x=left+min(max(x+dx*scale,0),w-width)
        y=top+min(max(y-dy*scale,0),h-height)
        assert isclose(obj["scaleX"]*transform,scale) and isclose(obj["scaleY"]*transform,scale)
        right=(obj["x"]+764+1120*obj["scaleX"])*transform
        top_edge=(obj["y"]+32+4*obj["scaleY"])*transform
        assert isclose(right-width,x,abs_tol=1e-6) and isclose(top_edge,y,abs_tol=1e-6), (corner,dx,dy,w,h,right-width,x,top_edge,y)
        graphics.inspect(obj,vm["now"],mode,size)
    count=0
    for (w,h),side,mode,(size,dx,dy) in product(DISPLAYS,("TL","TR","BL","BR"),range(4),
                     [(default_size,0,0),(36,-12,-9),(37,18,11),(8,-8192,8192),(96,8192,-8192)]):
        marker=f"ShowLocalTime|{mode&1}|{mode>>1}|{size}|segments|0|{side}|{dx}|{dy}"
        obj=new(marker,host(w,h,13,-9,1.25))
        verify(obj,side,size,mode,dx,dy,w,h,13,-9,1.25)
        count+=1
    small=new("ShowLocalTime|1|1|96|segments|0|BR|10|-10",host(400,1080))
    verify(small,"BR",96,3,10,-10,400,1080)
    # Default INI, a retained instance, a resize and an equal-time reattach.
    obj=new(markers["LOADER"],host(1920,1080))
    verify(obj,"TR",default_size,0,0,0,1920,1080)
    before=obj["clears"]
    host(3440,1440)
    run(obj,obj["enterFrame"],None)
    assert obj["clears"]==before
    vm["now"]=(8,9,0)
    run(obj,obj["enterFrame"],None)
    verify(obj,"TR",default_size,0,0,0,3440,1440)
    obj["stage"]=None
    run(obj,obj["removedFromStage"],None)
    host(1920,1200)
    obj["stage"]=True
    run(obj,obj["addedToStage"],None)
    verify(obj,"TR",default_size,0,0,0,1920,1200)
    legacy=new(markers["OPTIONS"],host(5120,1440))
    assert (legacy["x"],legacy["y"],legacy["scaleX"],legacy["scaleY"])==(0,0,1,1)
    parent=host(0,0)
    bad=vm["domain"]
    host(float("nan"),1080)
    invalid=vm["domain"]
    for domain in (None, {"other":True},{"scaleform.gfx.Extensions":{"visibleRect":None}},bad,invalid):
        vm["domain"]=domain
        obj=new("ShowLocalTime|0|0|36|segments|0|BL|12|9",parent)
        verify(obj,"BL",36,0,12,9,1920,1080)
    vm["domain"]=None
    print("PASS",count,"corner layouts, signed axes, clamping, resize on redraw, reattach, missing bounds and legacy coordinates")
    return count
