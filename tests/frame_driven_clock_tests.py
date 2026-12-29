"""SCW-008F. A serialized clock without an independent timer. No game input."""
import json
import os
import re
import statistics
import subprocess
import sys
from pathlib import Path
from time import perf_counter_ns

from menu_callback_tests import BASE, digest, require
import compare_native_and_movie_clocks as e
import inspect_hud_movie_assets as assets

TEST = Path(__file__).resolve()

# Reuse the old test Sprite's layout and formatter. Only replace update ownership.
LISTEN = """a.label('resume');a.prop('stage');a.jump(0x12,'done')
a.prop('rcBound');a.jump(0x11,'sample')
a.listen('enterFrame','rcTick')
a.local();a.emit(0x26);a.put('rcBound')
a.label('sample');a.local();a.emit(0x20);a.call('rcTick',1,True)
a.label('done');a.ret()
stop=Code();stop.begin();stop.prop('rcBound');stop.jump(0x12,'end')
stop.local();stop.emit(0x27);stop.put('rcBound')
stop.local();stop.text('enterFrame');stop.prop('rcTick');stop.call('removeEventListener',2,True)
stop.label('end');stop.ret()

"""


def emit(work):
    src=e.EMITTER.read_text(encoding="utf-8")
    begin=src.index("a.local();a.new('flash.utils.Timer'")
    end=src.index("# rcTick reads",begin)
    src=src[:begin]+LISTEN+src[end:]
    for old,new in (
        ("a.prop('rcTimer')","a.prop('rcLabel')"),
        ("'rcOptions','rcTimer'","'rcOptions','rcBound'"),
        ("t.begin();t.new('Date')",
         "t.begin();t.prop('rcBound');t.jump(0x12,'end');t.prop('stage');t.jump(0x12,'off');t.new('Date')"),
        ("t.label('end');t.ret()",
         "t.label('end');t.ret();t.label('off');t.local();t.emit(0x20);t.call('rcStop',1,True);t.ret()")):
        require(src.count(old)==1,"review emitter anchor: "+old)
        src=src.replace(old,new)
    variant=work/"frames.py"
    variant.write_text(src,encoding="utf-8",newline="\n")
    movie=work/"frames.swf"
    subprocess.run([sys.executable,"-B",variant,movie],cwd=work,check=True)
    blob=movie.read_bytes()
    facts=assets.inspect(blob)
    require(b"timer" not in blob.lower(),"timer reference")
    require(facts["time_refs"]==[["ShowLocalTime.rcTick",name] for name in
                                 ("Date","getHours","getMinutes","getSeconds")],"time scan control")
    require(facts["sites"]==[
        ["ShowLocalTime.<init>","addEventListener","addedToStage","rcStart"],
        ["ShowLocalTime.<init>","addEventListener","removedFromStage","rcStop"],
        ["ShowLocalTime.rcStart","addEventListener","enterFrame","rcTick"],
        ["ShowLocalTime.rcStop","removeEventListener","enterFrame","rcTick"]],"listener control")
    return movie,facts


def compare(vm,rows,mode):
    trace=e.movie_cases(vm,rows,mode)
    stale=[name for name,row in trace.items() if row["stale"]]
    require(stale==["old removal missed","delayed old opening","shutdown without notice",
                    "broken switch","after teardown"],"lost retirement counterexample")
    for name,count in (("duplicate attach",1),("delayed opening",2),("stage cleared silently",2),
                       ("offstage timer still running",1),("old removed",1),("shutdown second",0)):
        require(trace[name]["listeners"]==count,"frame listener count: "+name)
    for name in ("offstage timer still running","queued after stop","previous lifetime event"):
        require(trace[name]["delivered"] and not trace[name]["changed"],"queued callback: "+name)
    for name in ("duplicate attach","unchanged","wait","pause without delivery","sample unavailable",
                 "sample marked stale","foreign thread","opening missed","collision refused","foreign preserved"):
        require(not trace[name]["changed"],"unexpected write: "+name)
    require(trace["foreign preserved"]["text"]=="FOREIGN","foreign marker")
    for row in rows:
        result=trace[row["label"]]
        if result["changed"] or row["label"] in ("resume","new lifetime survives","fresh recovery"):
            require(result["text"]==e.format_time(row["sample"],mode),"sample mismatch: "+row["label"])
    for name in ("undetectably stale","pause without delivery"):
        pc=next(r["pc"] for r in rows if r["label"]==name)
        require(trace[name]["text"]!=e.format_time(pc,mode),"stale display control")
    return dict(stale_events=stale,trace=trace)


def new_clock(vm,mode,seconds):
    vm["now"]=stamp(seconds)
    marker=f"ShowLocalTime|{mode&1}|{mode>>1}|48|$MAIN_Font_Bold"
    obj=vm["Node"](vm["fields"],stage=True,loaderInfo={"loader":{"name":marker}})
    vm["run"](obj,2)
    require(obj["rcLabel"]["text"]==e.format_time(seconds,mode),"initial stage")
    return obj


def stamp(s):
    return s//3600,s//60%60,s%60


def civil_time(vm,mode):
    # Inputs are civil readings, not a timezone conversion or a change to the machine.
    obj=new_clock(vm,mode,7199)
    initial_reads=vm["date_reads"]
    label=obj["rcLabel"]
    log=[]
    for event,pc,delivered in (("spring forward",10800,True),("set back",7199,True),
                                ("fall back",3600,True),("adjust forward",86399,True),
                                ("midnight",0,True),("suspended",3723,False),
                                ("resume after gap",67349,True),("same second",67349,True),
                                ("correction back",67199,True)):
        before,writes=label["text"],label.writes
        vm["now"]=stamp(pc)
        if delivered:
            vm["run"](obj,obj["enterFrame"],None)
        expected=e.format_time(pc,mode) if delivered else before
        require(label["text"]==expected and label.writes-writes==int(before!=expected),event)
        log.append(dict(event=event,pc=pc,frame=delivered,text=expected,writes=label.writes-writes))
    require(vm["date_reads"]-initial_reads==sum(row["frame"] for row in log),"sampling count")
    return log


def retained(vm):
    # One simulated slot, two distinct movie instances. No generation ID reaches the movie.
    slots={7:new_clock(vm,0,0)}
    old=slots[7]
    callback=old["enterFrame"]
    before=vm["date_reads"]
    old["stage"]=None
    require(vm["active"](old),"missing removal with no further frame must stay exposed")
    slots[7]=new_clock(vm,0,60)
    new=slots[7]
    vm["now"]=stamp(120)
    vm["run"](old,callback,None)
    require(not vm["active"](old) and old["rcLabel"]["text"]=="00:00","offstage cleanup")
    vm["run"](old,old["removedFromStage"],None)
    vm["run"](old,callback,None)
    require(vm["date_reads"]==before+1,"only replacement construction should sample")
    vm["run"](new,new["enterFrame"],None)
    require(new["rcLabel"]["text"]=="00:02" and vm["active"](new),"slot isolation")
    # Retired with a non-null stage. Neither silence nor subsequent delivery proves retirement.
    vm["now"]=stamp(180)
    require(new["rcLabel"]["text"]=="00:02" and vm["active"](new),"retained silent control")
    vm["run"](new,new["enterFrame"],None)
    require(new["rcLabel"]["text"]=="00:03","retained delivery counterexample")
    return dict(no_notice_no_frame="still bound",offstage_frame="unbound without write",
                reused_slot="new instance unaffected",retained_onstage_frame="stale write")


def cadence(vm,mode):
    # Different rates of delivery near a minute boundary. Compare to a deliberately wrong 60-frame clock.
    rows=[]
    for fps in (30,60,120,144):
        obj=new_clock(vm,mode,3598)
        label=obj["rcLabel"]
        start=label.writes
        first_read=vm["date_reads"]
        for frame in range(1,3*fps+1):
            pc=3598+frame//fps
            vm["now"]=stamp(pc)
            vm["run"](obj,obj["enterFrame"],None)
            require(label["text"]==e.format_time(pc,mode),"cadence drift")
        writes=label.writes-start
        require(writes==(3 if mode&2 else 1),"redundant display write")
        reads=vm["date_reads"]-first_read
        require(reads==3*fps,"one Date per callback")
        rows.append(dict(fps=fps,callbacks=3*fps,reads=reads,writes=writes,final=label["text"],
                         counted_seconds_error=(3*fps)//60-3))
    require(len({r["final"] for r in rows})==1 and
            any(r["counted_seconds_error"] for r in rows),"weak rate control")
    return rows


def irregular(vm):
    # Replay a burst, skips and a long gap. No intervening callbacks are fabricated.
    baseline=12*3600
    obj=new_clock(vm,2,baseline)
    label=obj["rcLabel"]
    log=[]
    first_read=vm["date_reads"]
    for ms in (1,9,9,919,2164,60260,60264,30*86400*1000+67000):
        pc=(baseline+ms//1000)%86400
        vm["now"]=stamp(pc)
        initial,writes=label["text"],label.writes
        vm["run"](obj,obj["enterFrame"],None)
        require(label["text"]==e.format_time(pc,2) and
                label.writes-writes==int(label["text"]!=initial),"irregular delivery")
        log.append(dict(elapsed_ms=ms,display=label["text"],writes=label.writes-writes))
    require(vm["date_reads"]-first_read==len(log),"catch-up reads")
    return log


def measure(vm):
    # CPython interpreter cost only. Include event invocation, exclude dispatch search and rendering.
    batches=5
    n=1200
    obj=new_clock(vm,0,0)
    label=obj["rcLabel"]
    run,tick=vm["run"],obj["enterFrame"]
    def batch(change):
        start=label.writes
        t=perf_counter_ns()
        for i in range(n):
            vm["now"]=(0,(i+1)%2 if change else 0,0)
            run(obj,tick,None)
        elapsed=perf_counter_ns()-t
        require(label.writes-start==(n if change else 0),"benchmark assignment control")
        return round(elapsed/n)
    batch(False)
    raw={k:[] for k in ("stable","changing")}
    for rep in range(batches):
        for k in (list(raw) if rep%2==0 else list(reversed(raw))):
            raw[k].append(batch(k=="changing"))
    return dict(engine="CPython instruction model only",frames_per_batch=n,
                ns_per_frame=raw,median_ns={k:statistics.median(v) for k,v in raw.items()})


def main():
    require(__debug__ and len(sys.argv)==2 and re.fullmatch("[A-Za-z0-9_-]+",sys.argv[1]),"fresh label required")
    work=BASE/"build"/("SCW008F-"+sys.argv[1])
    work.mkdir(exist_ok=False)
    os.environ["TEMP"]=os.environ["TMP"]=str(work)
    inputs=[TEST,Path(assets.__file__),Path(e.__file__),TEST.with_name("menu_callback_tests.py"),e.EMITTER,e.DECODER]
    hashes={p.name:digest(p) for p in inputs}
    swf,metadata=emit(work)
    vm=e.decode(swf)
    rows=e.tape()
    modes={}
    for mode in range(4):
        modes[mode]=dict(**compare(vm,rows,mode),civil_time=civil_time(vm,mode),rates=cadence(vm,mode))
    out=dict(inputs=hashes,movie=metadata,tape=rows,by_mode=modes,retention=retained(vm),irregular=irregular(vm),
             measurement=measure(vm),runtime="INCONCLUSIVE")
    require(all(digest(p)==hashes[p.name] for p in inputs),"input drift")
    (work/"results.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8",newline="\n")
    print("PASS frame controls:",len(rows),"events x 4 modes, five stale cases per mode. Model ns/frame:",
          out["measurement"]["median_ns"],"Runtime unqualified.")


if __name__=="__main__":
    main()
