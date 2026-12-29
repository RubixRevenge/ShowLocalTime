"""SCW-008E. Native lease model versus our serialized movie on the same event tape."""
import datetime as dt
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys

from menu_callback_tests import BASE, SOURCE, digest, require

TEST = Path(__file__).resolve()
CPP = TEST.with_name("native_clock_fixture.cpp")
EMITTER = BASE / "src/widget.py"
DECODER = TEST.with_name("movie.py")
SWF_HASH = "1b785c46d6b230874dc890b340fae3d3b7c28be820e82f47fbb4cff22a0f36c0"


def format_time(seconds, mode):
    stamp = dt.time(seconds//3600, seconds//60%60, seconds%60)
    fmt = ("%I" if mode & 1 else "%H") + ":%M" + (":%S" if mode & 2 else "")
    return stamp.strftime(fmt) + ((" AM" if seconds < 43200 else " PM") if mode & 1 else "")


def tape():
    rows = []
    def add(label, op, epoch=1, pc=43200, game=7200, sample=None):
        # Game seconds are an independent decoy for the scorer. Neither engine sees them.
        rows.append(dict(label=label, op=op, epoch=epoch, pc=pc, game=game,
                         sample=pc if sample is None else sample))
    def setup(name, pc=43200):
        add(name+" reset","reset",0)
        add(name+" selected","select",1,pc)
        add(name+" opened","attach",1,pc)
    setup("time",43199)
    add("duplicate attach","attach",1,43199)
    add("pause with delivery","pulse",1,43200)
    add("sleep","pulse",1,43201,36000)
    add("wait","pulse",1,43201,64800)
    add("fast travel","pulse",1,43261,110000)
    add("pause without delivery","hold",1,43321,110000)
    add("resume","pulse",1,43402,110000)
    add("last second","pulse",1,86399)
    add("midnight","pulse",1,0)
    add("unchanged","pulse",1,0)
    add("clock corrected back","pulse",1,86340)
    add("sample unavailable","pulse",1,120,sample=-1)
    add("sample marked stale","pulse",1,180,sample=-2)
    add("undetectably stale","pulse",1,240,sample=60)
    add("fresh recovery","pulse",1,240)
    setup("replacement")
    add("new selection","select",2)
    add("opening missed","pulse",2,43260)
    add("delayed opening","attach",2,43260)
    add("old removal missed","pulse",1,43320)
    add("stage cleared silently","offstage",1,43320)
    add("offstage timer still running","pulse",1,43380)
    add("old removed","remove",1)
    add("old close duplicate","remove",1)
    add("queued after stop","pulse",1,43440)
    add("replacement independent","pulse",2,43380)
    add("delayed old opening","attach",1,43500)
    add("old closed again","remove",1)
    add("address recycled","select",3)
    add("new lifetime","attach",3,43500)
    add("previous lifetime event","pulse",1,43620)
    add("previous lifetime close","remove",1)
    add("new lifetime survives","pulse",3,43620)
    add("no selection","select",0)
    add("shutdown without notice","pulse",3,43680)
    add("shutdown","remove",3)
    add("shutdown second","remove",2)
    setup("affinity")
    add("foreign thread","worker",1,43260)
    add("no authoritative provider","unverified",1,43320)
    add("owner recovery","pulse",1,43380)
    for change in ("before","during","broken"):
        setup(change)
        add(change+" switch",change,1,43260)
        add(change+" replacement","attach",2,43320)
        add(change+" close","remove",1)
        add(change+" final","remove",2)
    setup("closing")
    add("teardown during write","teardown",1,43260)
    add("after teardown","pulse",1,43320)
    add("teardown notice","remove",1)
    add("conflict reset","reset",0)
    add("conflict selected","select",1)
    add("foreign marker","conflict")
    add("collision refused","attach")
    add("foreign preserved","pulse",1,43260)
    return rows


def decode(swf):
    # Run the shared project decoder and its own checks. Its Date value is a module global.
    saved=sys.argv
    try:
        sys.argv=[str(DECODER),str(swf)]
        module=runpy.run_path(str(DECODER))
    finally:
        sys.argv=saved
    vm=module["run"].__globals__
    class Tracker(vm["Node"]):
        writes=0
        def __setitem__(self, key, value):
            if key=="text":
                self.writes += 1
            super().__setitem__(key,value)
    vm["Node"]=Tracker
    return vm


def movie_cases(vm, rows, mode):
    run, Node = vm["run"], vm["Node"]
    frame = 'rcBound' in vm['fields']
    objects, foreign, results = {}, set(), {}
    current=0
    def label(obj):
        return obj["rcLabel"]["text"] if obj is not None else "-"
    for row in rows:
        op, k, sample = row["op"], row["epoch"], row["sample"]
        if sample >= 0:
            vm["now"]=(sample//3600,sample//60%60,sample%60)
        if op=="reset":
            # Independent test fixture. Do not credit host disposal as a successful timer stop.
            current=0
            objects,foreign={},set()
        if op=="select":
            current=k
        obj=objects.get(k)
        old=label(obj)
        prior_writes=obj["rcLabel"].writes if obj else 0
        if op=="conflict":
            foreign.add(k)
        if op=="attach" and k not in foreign:
            if obj is None:
                marker=f"ShowLocalTime|{mode&1}|{(mode>>1)&1}|48|$MAIN_Font_Bold"
                obj=Node(vm["fields"],stage=None,loaderInfo={"loader":{"name":marker}})
                run(obj,2)
                objects[k]=obj
            prior=obj.get("rcLabel" if frame else "rcTimer")
            obj["stage"]=True
            run(obj,obj["addedToStage"],None)
            require(prior is None or prior is obj["rcLabel" if frame else "rcTimer"],"duplicate resource")
            require(vm["active"](obj),"not active after admission")
            require(len(obj["children"])==1 and not obj["mouseEnabled"] and
                    not obj["rcLabel"]["selectable"] and not obj["rcLabel"]["mouseEnabled"],
                    "child/input drift")
        if op=="offstage":
            obj["stage"]=None  # Stage cleared without delivering the removal notification.
        if op=="remove" and obj is not None:
            obj["stage"]=None
            run(obj,obj["removedFromStage"],None)
            require(not vm["active"](obj),"update source did not stop")
        dispatch=False
        if op in ("pulse","unverified","before","during","broken","teardown") and obj is not None and sample>=0:
            # Challenge even a detached listener with a queued call. No driver-side stage check.
            dispatch=True
            if op=="broken":
                current=2  # owner switched before the queued assignment, visible only to the scorer
            run(obj,vm["methods"]["rcTick"] if frame else obj["rcTimer"]["timer"],None)
        text="FOREIGN" if k in foreign else label(obj)
        change=int(op!="conflict" and text!=old and k not in foreign)
        if obj is not None:
            require(obj["rcLabel"].writes-prior_writes==change,"redundant movie assignment: "+row["label"])
        stale=int(change and k!=current)
        if op=="teardown":
            current=0
        if op in ("before","during"):
            current=2
        results[row["label"]]=dict(text=text, changed=change, stale=stale, delivered=dispatch,
            **{("listeners" if frame else "timers"):sum(bool(vm["active"](x)) for x in objects.values())})
    return results


def native_cases(exe, work, rows, mode):
    data="".join(f"{r['op']} {r['epoch']} {r['sample']} {mode}\n" for r in rows)
    p=subprocess.run([exe],input=data,text=True,cwd=work,capture_output=True,timeout=30)
    if p.stderr:
        (work/f"{exe.stem}-{mode}.stderr").write_text(p.stderr,encoding="utf-8")
    require(not p.returncode and not p.stderr, f"native exit {p.returncode}: {p.stderr[:300]}")
    result={}
    for row,line in zip(rows,p.stdout.splitlines(),strict=True):
        selected,reads,writes,geom,stale,text=line.split(" ",5)
        require(int(geom)==3*int(writes),"partial geometry")
        result[row["label"]]=dict(text=text,changed=int(writes),stale=int(stale),
            acquired=int(reads),geometry=int(geom),selection=int(selected))
    return result


def check(rows, mode, native, raw, guarded):
    cases=(native,raw,guarded)
    good=("time opened","duplicate attach","pause with delivery","sleep","wait","fast travel",
          "resume","last second","midnight","unchanged","clock corrected back","fresh recovery",
          "delayed opening","replacement independent","new lifetime","new lifetime survives",
          "owner recovery","teardown during write","before switch","during switch","before replacement","during replacement")
    times={r["label"]:format_time(r["pc"],mode) for r in rows}
    require(len(times)==len(rows),"duplicate event names")
    for m in cases:
        for name in good:
            require(m[name]["text"]==times[name] and not m[name]["stale"],"wrong local time: "+name)
        for name in ("duplicate attach","unchanged","wait","pause without delivery","sample unavailable",
                     "sample marked stale","foreign thread","opening missed","collision refused","foreign preserved"):
            require(not m[name]["changed"],"unexpected change: "+name)
        require(m["pause without delivery"]["text"]==times["fast travel"]!=times["pause without delivery"],
                "suspension not discriminating")
        require(m["opening missed"]["text"]=="-" and m["foreign preserved"]["text"]=="FOREIGN",
                "admission control failed")
        require(m["undetectably stale"]["text"]!=times["undetectably stale"],"stale sample not exposed")
        require(m["broken switch"]["stale"]>0,"missing failure when serialization removed")
    for name in ("old removal missed","offstage timer still running","queued after stop","delayed old opening","previous lifetime event",
                 "shutdown without notice","after teardown","no authoritative provider","foreign thread"):
        require(not native[name]["acquired"],"native gate: "+name)
    require(native["teardown during write"]["selection"]==0,"teardown did not drain")
    require(native["broken switch"]["stale"]==3,"expected geometry after replacement")
    for name in ("before","during"):
        require(native[name+" switch"]["selection"]==2,"lease did not drain")
    for m in (raw,guarded):
        require(m["duplicate attach"]["timers"]==1 and m["delayed opening"]["timers"]==2 and
                m["old removed"]["timers"]==1 and m["shutdown second"]["timers"]==0,
                "timer isolation")
        require(m["no authoritative provider"]["text"]==times["no authoritative provider"],
                "movie unexpectedly required native lease")
        for name in ("old removal missed","delayed old opening","shutdown without notice","after teardown"):
            require(m[name]["stale"]==1,"missing lifecycle counterexample: "+name)
        require(m["offstage timer still running"]["timers"]==2,"lost timer leak control")
    for name in ("offstage timer still running","queued after stop","previous lifetime event"):
        require(raw[name]["stale"]==1 and guarded[name]["delivered"] and not guarded[name]["changed"],"queued tick control")
    require(native["no authoritative provider"]["text"]!=times["no authoritative provider"],
            "unverified authority must withhold the native update")
    for m in cases:
        require(m["sample marked stale"]["text"]==m["clock corrected back"]["text"] and
                m["sample unavailable"]["text"]==m["clock corrected back"]["text"],"source loss")
    return {k:[name for name,v in m.items() if v["stale"]]
            for k,m in zip(("native","movie","local_guard"),cases)}


def main():
    require(__debug__ and len(sys.argv)==2 and re.fullmatch("[A-Za-z0-9_-]+",sys.argv[1]),"fresh label required")
    require(os.environ.get("VSCMD_ARG_TGT_ARCH")=="x64","initialize the x64 developer shell")
    work=BASE/"build"/("SCW008E-"+sys.argv[1])
    work.mkdir(exist_ok=False)
    os.environ["TEMP"]=os.environ["TMP"]=str(work)
    inputs=(SOURCE,TEST,CPP,EMITTER,DECODER,TEST.with_name("menu_callback_tests.py"))
    hashes={p.name:digest(p) for p in inputs}
    swf=work/"fixture.swf"
    subprocess.run([sys.executable,"-B",EMITTER,swf],cwd=work,check=True)
    require(digest(swf)==SWF_HASH,"historical movie drift")
    hashes[swf.name]=digest(swf)
    # A second test-only SWF adds exactly one admission check before reading Date.
    src=EMITTER.read_text(encoding="utf-8")
    anchor="t.begin();t.new('Date')"
    require(src.count(anchor)==1,"review the rcTick entry")
    variant=work/"stage_guard.py"
    variant.write_text(src.replace(anchor,"t.begin();t.prop('stage');t.jump(0x12,'end');t.new('Date')"),
                       encoding="utf-8",newline="\n")
    guarded_swf=work/"stage_guard.swf"
    subprocess.run([sys.executable,"-B",variant,guarded_swf],cwd=work,check=True)
    hashes[guarded_swf.name]=digest(guarded_swf)
    require(hashes[guarded_swf.name]!=SWF_HASH,"guard was not emitted")
    vm,guard_vm=decode(swf),decode(guarded_swf)
    rows=tape()
    reference={}
    for build, flags in (("asan",["/fsanitize=address","/DSCW_EXPECT_ASAN"]),("optimized",["/O2"])):
        exe=work/(build+".exe")
        subprocess.run(["cl.exe","/nologo","/std:c++20","/W4","/WX","/MT","/EHsc","/Z7",
                        "/Fo"+build+".obj","/Fe"+exe.name,*flags,str(CPP),"/link","/INCREMENTAL:NO",
                        "/DEBUG","bcrypt.lib","shell32.lib","ole32.lib","uuid.lib"],cwd=work,check=True)
        hashes[exe.name]=digest(exe)
        for mode in range(4):
            a=native_cases(exe,work,rows,mode)
            if build=="asan":
                raw=movie_cases(vm,rows,mode)
                guard=movie_cases(guard_vm,rows,mode)
                summary=check(rows,mode,a,raw,guard)
                reference[mode]=dict(native=a,movie=raw,local_guard=guard,stale_events=summary)
            else:
                require(a==reference[mode]["native"],"native build divergence")
    require(all(digest(p)==hashes[p.name] for p in inputs),"input drift")
    out=dict(inputs=hashes,msvc=os.environ.get("VCToolsVersion"),sdk=os.environ.get("WindowsSDKVersion"),
             tape=rows,by_mode=reference)
    (work/"results.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8",newline="\n")
    print("PASS comparative controls:",len(rows),"events x 4 modes. Stale writes reproduced. Runtime unqualified.")


if __name__=="__main__":
    main()
