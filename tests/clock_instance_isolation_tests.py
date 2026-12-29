"""SCW-008G. Consequences of retirement in the SCW-008F serialized movie model."""
import gc
import json
import os
from pathlib import Path
import re
import sys
import weakref

from menu_callback_tests import BASE, digest, require
import compare_native_and_movie_clocks as e
import frame_driven_clock_tests as f

TEST=Path(__file__).resolve()
FIXTURE="15f553c3f9359cb363ad3a981773704db7883e496ec45e06b412ed8adcdbcb5c"
EVENTS=("addedToStage","removedFromStage","enterFrame")


class InvalidAccess(Exception):
    """Stop the model at an attempted invalid operation, before touching its data."""


class Binding(int):
    """Preserve the decoder method index, adding an explicit strong receiver edge."""
    def __new__(cls,index,owner):
        result=super().__new__(cls,index)
        result.receiver=owner
        return result


class Audit:
    """Instrument actual rcTick field accesses without feeding host state to the movie."""
    def __init__(self,vm):
        self.vm=vm
        self.serial=0
        self.caller=None
        self.after_read=None
        self.reads=[]
        self.writes=[]
        run=vm["run"]
        tick=vm["methods"]["rcTick"]
        audit=self

        class Observed(vm["Node"]):
            alive=True
            def __getitem__(self,key):
                if not self.alive:
                    raise InvalidAccess("read "+key)
                value=super().__getitem__(key)
                if key=="text" and audit.caller is not None:
                    audit.reads.append((audit.caller.serial,self.creator))
                if key=="text" and audit.caller is not None and audit.after_read:
                    action,audit.after_read=audit.after_read,None
                    action()
                return value

            def __setitem__(self,key,value):
                if not self.alive:
                    raise InvalidAccess("write "+key)
                if key in EVENTS:
                    value=Binding(value,self)
                if key=="rcLabel" and not hasattr(value,"creator"):
                    audit.serial+=1
                    self.serial=value.creator=audit.serial
                if key=="text":
                    require(audit.caller is not None,"unexpected writer")
                    audit.writes.append(dict(source=audit.caller.serial,target=self.creator,text=value))
                super().__setitem__(key,value)

        def observed(obj,index,*args):
            prior=audit.caller
            if index==tick:
                audit.caller=obj
            try:
                return run(obj,index,*args)
            finally:
                audit.caller=prior
        vm["Node"],vm["run"]=Observed,observed


def replay(audit):
    # Preserve F's obsolete-write classifier. Add separate writer and field provenance.
    result={}
    for mode in range(4):
        audit.reads.clear()
        audit.writes.clear()
        trace=f.compare(audit.vm,e.tape(),mode)["trace"]
        changed=[(name,row) for name,row in trace.items() if row["changed"]]
        retired={}
        for (name,row),write in zip(changed,audit.writes,strict=True):
            require(row["text"]==write["text"] and write["source"]==write["target"],name)
            if row["stale"]:
                retired[name]=write
        require(len(retired)==5,"retirement coverage")
        require(all(source==target for source,target in audit.reads),"foreign read in replay")
        result[mode]=dict(assignments=len(changed),reads=len(audit.reads),retired=retired,
                          visibility="unknown",lifetime="assumed valid")
    return result


def signal(vm,obj,key):
    vm["run"](obj,obj[key],None)


def remove(vm,obj):
    obj["stage"]=None
    signal(vm,obj,"removedFromStage")


def overlap(audit,kind):
    # The actual children are the display layers. Changing a field reference does not
    # silently change layer ownership. Distinct formats make a foreign update observable.
    vm=audit.vm
    old=f.new_clock(vm,0 if kind=="same text alias" else 3,43199)
    current=f.new_clock(vm,0,43200)
    old_field=old["children"][0]
    new_field=current["children"][0]
    require(old_field is not new_field,"shared initialization")
    if kind in ("alias","same text alias"):
        old["rcLabel"]=new_field
    layers=[new_field]
    if kind=="old visible":
        layers.append(old_field)
    before=[x["text"] for x in layers]
    prior=new_field.writes
    audit.reads.clear()
    audit.writes.clear()
    vm["now"]=f.stamp(43200)
    signal(vm,old,"enterFrame")
    after=[x["text"] for x in layers]
    (source,target),=audit.reads
    foreign_read=source!=target
    require(foreign_read==(kind in ("alias","same text alias")),"foreign read control")
    require(len(audit.writes)==int(kind!="same text alias"),"update count")
    write=audit.writes[0] if audit.writes else None
    foreign=bool(write and write["source"]!=write["target"])
    require(foreign==(kind=="alias")==bool(new_field.writes-prior),"field identity control")
    require((before!=after)==(kind in ("old visible","alias")),"display projection control")
    require((new_field["text"]!="12:00")==foreign,"replacement text control")
    # Recovery from the same sampled second. Active movie is independently dispatched.
    signal(vm,current,"enterFrame")
    require(new_field["text"]=="12:00","replacement recovery")
    return dict(write=write,foreign_read=foreign_read,foreign_write=foreign,layers_before=before,layers_after=after,
                replacement_writes_from_old=int(foreign),recovered=new_field["text"])


def boundary(audit,kind):
    vm=audit.vm
    obj=f.new_clock(vm,0,0)
    field=obj["rcLabel"]
    callback=obj["enterFrame"]
    audit.writes.clear()
    events=[]

    def destroy():
        events.append("destroy")
        obj.alive=field.alive=False

    def during():
        events.append("after label read")
        if kind=="invalidate label":
            field.alive=False
        elif kind=="destroy during":
            destroy()
        elif kind=="remove during":
            remove(vm,obj)
        elif kind=="defer":
            events.append("request destruction")

    if kind in ("invalidate label","destroy during","remove during","defer"):
        audit.after_read=during
    if kind in ("destroy before","reject dead"):
        destroy()
    if kind=="remove before":
        remove(vm,obj)
    vm["now"]=f.stamp(60)
    invalid=None
    if kind=="reject dead" and not obj.alive:
        events.append("host refused delivery")
    else:
        try:
            events.append("dispatch")
            vm["run"](obj,callback,None)
            events.append("return")
        except InvalidAccess as error:
            invalid=str(error)
            events.append("intercepted "+invalid)
    if kind in ("destroy after","defer"):
        destroy()
    require(audit.after_read is None and audit.caller is None,"unconsumed boundary")
    require(bool(invalid)==(kind in ("destroy before","destroy during","invalidate label")),"invalid control")
    expected=int(kind in ("destroy after","defer","remove during"))
    require(field.writes==1+expected and len(audit.writes)==expected,"teardown assignment")
    if kind.startswith("remove"):
        require(not vm["active"](obj),"future listener still active")
        vm["now"]=f.stamp(120)
        vm["run"](obj,callback,None)
        require(field.writes==1+expected,"queued after removal")
    return dict(events=events,invalid_attempt=invalid,updates=expected)


def reactivate(vm,n):
    obj=f.new_clock(vm,0,0)
    label=obj["rcLabel"]
    for i in range(1,n+1):
        remove(vm,obj)
        remove(vm,obj)
        require(not vm["active"](obj),"still bound")
        vm["now"]=f.stamp(i*60)
        obj["stage"]=True
        signal(vm,obj,"addedToStage")
        signal(vm,obj,"addedToStage")
        require(vm["active"](obj) and sum(k in obj for k in EVENTS)==3,"binding count")
        require(len(obj["children"])==1 and obj["children"][0] is label,"replaced child")
        require(label["text"]==e.format_time(i*60,0) and label.writes==1+i,"reactivation")
    return dict(cycles=n,children=1,stage_listeners=2,frame_listeners=1,assignments=label.writes)


def retire(vm,case,held):
    # Return weak observations only. No live object is kept in a test report.
    obj=f.new_clock(vm,0,0)
    field=obj["rcLabel"]
    if case=="queued after removal":
        held.append(obj["enterFrame"])
    if case in ("removed but retained","queued after removal"):
        remove(vm,obj)
    if case=="parent link":
        field.parent=obj
    if case in ("host","removed but retained"):
        held.append(obj)
    elif case=="queued receiver":
        held.append(obj["enterFrame"])
    elif case=="weak registry":
        held.append(weakref.ref(obj))
    elif case in ("field only","parent link"):
        held.append(field)
    require(all(obj[k].receiver is obj for k in EVENTS if k in obj),"callback receiver")
    return weakref.ref(obj),weakref.ref(field)


def counts(refs):
    live=[x() for x,_ in refs if x() is not None]
    return dict(clocks=len(live),labels=sum(y() is not None for _,y in refs),
                frames=sum("enterFrame" in x for x in live),
                stage=sum(int("addedToStage" in x)+int("removedFromStage" in x) for x in live))


def resource_cases(vm):
    # Consumer-visible reachability assumptions, not a claim about GFx internals.
    # Each tuple gives a possible external edge, optional parent edge, removal flag.
    cases={"silent":(None,False,False),"host":("clock",False,False),
           "queued receiver":("frame",False,False),"weak registry":(None,False,False),
           "queued after removal":("frame",False,True),
           "removed but retained":("clock",False,True),"field only":("label",False,False),
           "parent link":("label",True,False)}
    report={}
    enabled=gc.isenabled()
    try:
        gc.disable()
        for name,(root,parent,removed) in cases.items():
            refs,held,checkpoints=[],[],[]
            for n in (1,16,64,256):
                while len(refs)<n:
                    refs.append(retire(vm,name,held))
                gc.collect()
                stats=counts(refs)
                clocks=n if root in ("clock","frame") or parent else 0
                require(stats==dict(clocks=clocks,labels=n if root else 0,
                                    frames=0 if removed else clocks,stage=2*clocks),name)
                checkpoints.append(dict(created=n,**stats))
            reads=vm["date_reads"]
            held.clear()
            gc.collect()
            released=counts(refs)
            require(not any(released.values()) and vm["date_reads"]==reads,"silent release: "+name)
            report[name]=dict(root=root,parent=parent,removed=removed,checkpoints=checkpoints,released=released)
    finally:
        if enabled:
            gc.enable()
    return report


def main():
    require(__debug__ and len(sys.argv)==2 and re.fullmatch("[A-Za-z0-9_-]+",sys.argv[1]),"fresh label required")
    work=BASE/"build"/("SCW008G-"+sys.argv[1])
    work.mkdir(exist_ok=False)
    os.environ["TEMP"]=os.environ["TMP"]=str(work)
    inputs=[TEST,Path(f.__file__),Path(e.__file__),Path(f.assets.__file__),e.EMITTER,e.DECODER,
            TEST.with_name("menu_callback_tests.py")]
    hashes={p.name:digest(p) for p in inputs}
    movie,meta=f.emit(work)
    require(meta["sha256"]==FIXTURE,"SCW-008F movie changed")
    vm=e.decode(movie)
    audit=Audit(vm)
    provenance=replay(audit)
    projections={name:overlap(audit,name) for name in ("private","old visible","alias","same text alias")}
    boundaries={name:boundary(audit,name) for name in (
        "remove before","remove during","destroy before","reject dead","destroy during",
        "invalidate label","defer","destroy after")}
    activation=reactivate(vm,256)
    resources=resource_cases(vm)
    require(all(digest(p)==hashes[p.name] for p in inputs),"input drift")
    out=dict(inputs=hashes,fixture=FIXTURE,by_mode=provenance,overlap=projections,
             boundaries=boundaries,reactivation=activation,resources=resources,
             collector="CPython forced collection of modeled strong receiver cycles",
             runtime="INCONCLUSIVE")
    (work/"results.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8",newline="\n")
    print("PASS retirement controls: 4 modes, 4 projections, 8 callback boundaries,",
          "256 reactivations, 8 x 256 retired instances. Runtime unqualified.")


if __name__=="__main__":
    main()
