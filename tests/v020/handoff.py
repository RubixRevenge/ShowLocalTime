"""SCW-009/010/011 tests against the round-tripped movie and native host handoff."""
import datetime
import hashlib
import locale
import json
from pathlib import Path
import subprocess
import sys

assert __debug__
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import indicators
import compare_native_and_movie_clocks as e
import frame_driven_clock_tests as f
import clock_instance_isolation_tests as g
import inspect_hud_movie_assets as assets


def control_flow(vm):
    # Validate both arms of every branch, stack joins, scope and register bounds.
    # This does not implement the target VM's type verifier or its renderer.
    sizes=[]
    for index,(body,limit,locals_,scope_limit) in enumerate(vm["bodies"]):
        seen={}
        queue=[(0,0,0)]
        while queue:
            pc,stack,scope=queue.pop()
            if pc in seen:
                assert seen[pc]==(stack,scope),(index,pc,"join")
                continue
            seen[pc]=(stack,scope)
            op,v,n,next_pc=body[pc]
            if op in (0x62,0x63):
                assert v<locals_
            if op==0x65:
                assert v<scope
            if op in (0x62,0x65,0x60,0x25,0x2c,0x20,0x26,0x27):
                need,add=0,1
            elif op in (0x63,0x30,0x11,0x12,0x48):
                need,add=1,0
            elif op in (0x15,0x19,0x61,0x68):
                need,add=2,0
            elif op in (0x66,0x58,0x90,0x73,0x74):
                need,add=1,1
            elif op in (0xa0,0xa1,0xa2,0xa3,0xa4,0xac):
                need,add=2,1
            elif op in (0x46,0x4f):
                need,add=n+1,int(op==0x46)
            elif op in (0x42,0x49):
                need,add=v+1,int(op==0x42)
            else:
                assert op in (0x10,0x1d,0x47)
                need,add=0,0
            assert stack>=need
            stack+=add-need
            scope+=int(op==0x30)-int(op==0x1d)
            assert stack<=limit and 0<=scope<=scope_limit
            if op in (0x47,0x48):
                assert stack==0 and scope==1
                continue
            if op in (0x10,0x11,0x12,0x15,0x19):
                queue.append((v,stack,scope))
            if op!=0x10:
                queue.append((next_pc,stack,scope))
        assert seen.keys()==body.keys()
        sizes.append(len(seen))
    return sizes


def inspect_handoff(vm,markers):
    for kind,expected,size,font in [("LOADER","23:59",48,"$MAIN_Font_Bold"),
                                    ("OPTIONS","11:59:59 PM",37,"My Font")]:
        vm["now"]=(23,59,59)
        obj=vm["Node"](vm["fields"],stage=True,loaderInfo={"loader":{"name":markers[kind]}})
        vm["run"](obj,2)
        field=obj["rcLabel"]
        assert field["text"]==expected and field["defaultTextFormat"]==(font,size,16777215,True)
        if kind=="LOADER":
            assert not field.get("background")
            assert field["filters"]==[("flash.filters.GlowFilter",0,1,4,4,10,1,False,False)]
            initial=field["filters"]
            vm["now"]=(0,0,0)
            g.signal(vm,obj,"enterFrame")
            assert field["filters"] is initial and len(obj["children"])==1
        else:
            assert field["background"] and field["backgroundColor"]==0 and "filters" not in field
        assert field["autoSize"]=="right" and field["x"]+field["width"]==(1120 if vm["modern"] else 0)
        assert not field["mouseEnabled"] and not obj["mouseChildren"]
        assert not field["selectable"] and not obj["tabEnabled"]
    if vm["modern"]:
        indicators.check_defaults(vm,markers)
        return
    for info in (None,{"loader":None},{"loader":{"name":None}},{"loader":{"name":"foreign"}}):
        obj=vm["Node"](vm["fields"],stage=True,loaderInfo=info)
        vm["run"](obj,2)
        assert obj["rcLabel"] is None and not vm["active"](obj) and not obj.get("children")
        obj["loaderInfo"]={"loader":{"name":markers["LOADER"]}}
        g.signal(vm,obj,"addedToStage")
        assert vm["active"](obj) and len(obj["children"])==1


def check_late_options(vm,marker):
    """Compare releases when the loader name arrives after the only attachment.

    Completion belongs to the native observer. It doesn't dispatch another
    addedToStage event to the movie. This exercises the emitted instructions,
    without assuming this ordering occurred in the game.
    """
    def attach(name):
        obj=vm["Node"](vm["fields"],stage=None,loaderInfo={"loader":{"name":name}})
        vm["run"](obj,2)
        obj["stage"]=True
        g.signal(vm,obj,"addedToStage")
        return obj

    vm["now"]=(20,27,45)
    early=attach(marker)
    late=attach(None)
    assert early["rcLabel"]["text"]=="20:27" and vm["active"](early)
    late["loaderInfo"]["loader"]["name"]=marker
    # Give both instances the same frame opportunities, across a minute change.
    # Deliver only registered listeners, never call rcStart on their behalf.
    for stamp in ((20,27,46),(20,28,0)):
        vm["now"]=stamp
        for obj in (early,late):
            if "enterFrame" in obj:
                g.signal(vm,obj,"enterFrame")
    assert early["rcLabel"]["text"]=="20:28" and len(early["children"])==1
    if vm["modern"]:
        assert vm["active"](late) and late["rcLabel"]["text"]=="20:28"
        assert late["rcLabel"].writes==2 and late["rcLabel"] is not early["rcLabel"]
        assert late["graphics"]==early["graphics"]==indicators.WHITE
    else:
        assert late["rcLabel"] is None and not vm["active"](late) and not late.get("children")
    # A real detach/reattach in the model is a positive control, not a retry plan.
    late["stage"]=None
    g.signal(vm,late,"removedFromStage")
    late["stage"]=True
    g.signal(vm,late,"addedToStage")
    assert vm["active"](late) and len(late["children"])==1
    assert late["rcLabel"]["text"]=="20:28"
    if vm["modern"]:
        assert late["graphics"]==indicators.WHITE
        print("0.2.1 model: both clocks advance on the only attachment, one success mark each")
    else:
        print("0.2.0 model: early options advance, late options stay blank until reattachment")


def full_day(vm):
    # Independent wall-clock oracle for the serialized update, including no-op seconds.
    locale.setlocale(locale.LC_TIME,"C")
    counts=[]
    for mode,fmt in enumerate(("%H:%M","%I:%M %p","%H:%M:%S","%I:%M:%S %p")):
        obj=f.new_clock(vm,mode,86399)
        field=obj["rcLabel"]
        callback=obj["enterFrame"]
        for s in range(86400):
            vm["now"]=f.stamp(s)
            vm["run"](obj,callback,None)
            assert field["text"]==datetime.time(*vm["now"]).strftime(fmt),(mode,s)
        counts.append(field.writes-1)
    assert counts==[1440,1440,86400,86400]
    print("PASS 345600 displayed times, day rollover, actual assignments by mode",counts)
    return counts


def check_planet(vm,marker):
    """Exercise actual movie instructions with independently supplied local-day fractions."""
    vm["now"]=(7,11,9)
    before=vm["date_reads"]
    vm["domain"]={}
    obj=vm["Node"](vm["fields"],stage=True,parent=None,loaderInfo={"loader":{"name":marker}})
    vm["run"](obj,2)
    assert not obj.get("graphics"), "unavailable planet must not display PC time"
    provider={"dataReady":False,"data":None}
    vm["domain"]["Shared.AS3.Data.BSUIDataManager"]={
        "LocalEnvData_Frequent":provider,
        "LocalEnvironmentData":{"dataReady":True,"data":{"bInSpaceship":False}}}
    def tick():
        vm["run"](obj,obj["enterFrame"],None)
    tick()
    assert not obj.get("graphics")
    provider["dataReady"]=True
    for value,expected in [(0,"00:00:00"),(.5,"12:00:00"),(.999999,"23:59:59"),
                           (.25,"06:00:00"),(.875,"21:00:00")]:
        provider["data"]={"fLocalPlanetTime":value,"fGalacticStandardTime":.125,
                          "fLocalPlanetHoursPerDay":49}
        tick()
        assert obj["rcLast"]==expected and obj["graphics"]
        count=obj["clears"]
        tick()
        assert obj["clears"]==count
    for bad in [None,{},{"fLocalPlanetTime":-1},{"fLocalPlanetTime":1.5},
                {"fLocalPlanetTime":float("nan")},{"fLocalPlanetTime":None},
                {"fLocalPlanetTime":.5,"fLocalPlanetHoursPerDay":0}]:
        provider["data"]=({"fLocalPlanetHoursPerDay":24,**bad} if bad is not None else None)
        tick()
        assert not obj["graphics"]
        provider["data"]={"fLocalPlanetTime":.5,"fLocalPlanetHoursPerDay":24}
        tick()
        assert obj["rcLast"]=="12:00:00" and obj["graphics"]
    env=vm["domain"]["Shared.AS3.Data.BSUIDataManager"]["LocalEnvironmentData"]["data"]
    env["bInSpaceship"]=True
    tick()
    assert not obj["graphics"]
    env["bInSpaceship"]=False
    obj["rcOptions"][1:3]=["1","0"]
    tick()
    assert obj["rcLast"]=="12:00 PM" and vm["date_reads"]==before
    obj["stage"]=None
    vm["run"](obj,obj["removedFromStage"],None)
    vm["domain"]={}
    obj["stage"]=True
    vm["run"](obj,obj["addedToStage"],None)
    assert not obj["graphics"], "stale planet on reattachment"
    vm["domain"]=None


def check_both(vm,marker):
    """Two independent readings share a corner, with labels and no stale second row."""
    import vector_checks
    vm["now"]=(7,11,9)
    env={"bInSpaceship":False}
    planet={"fLocalPlanetTime":.75,"fLocalPlanetHoursPerDay":49}
    vm["domain"]={"Shared.AS3.Data.BSUIDataManager":{
        "LocalEnvironmentData":{"dataReady":True,"data":env},
        "LocalEnvData_Frequent":{"dataReady":True,"data":planet}}}
    for mode in range(4):
        options=marker.split("|")
        options[1:4]=[str(mode&1),str(mode>>1),"24"]
        options[5:7]=[str(mode&1),("TR","TL","BR","BL")[mode]]
        obj=vm["Node"](vm["fields"],stage=True,parent=None,loaderInfo={"loader":{"name":"|".join(options)}})
        vm["run"](obj,2)
        def tick():
            vm["run"](obj,obj["enterFrame"],None)
        pc=vector_checks.expected(vm["now"],mode)
        game=vector_checks.expected((18,0,0),mode)
        assert obj["rcLast"]==pc+"|"+game, obj["rcLast"]
        count=obj["clears"]
        tick()
        assert obj["clears"]==count
        def white():
            trace=obj["graphics"]
            return [trace[i+1][1:] for i in range(0,len(trace),3) if trace[i][1]==0xffffff]
        width=(146+82*bool(mode&2)+66*bool(mode&1))/2
        rows=white()
        assert any(x<1120-width and y<28 for x,y,w,h in rows)
        assert any(x<1120-width and y>=32 for x,y,w,h in rows)
        assert all(4<=y and y+h<=56 and (y+h<=28 or y>=32) for x,y,w,h in rows)
        assert obj["y"]+32+4==(1080-24-52 if mode>=2 else 24)
        env["bInSpaceship"]=True
        tick()
        assert obj["rcLast"]==pc+"|" and white() and all(y+h<=28 for x,y,w,h in white())
        env["bInSpaceship"]=False
        tick()
        assert white()==rows
        # Advance each source alone. The opposite row must remain unchanged.
        planet["fLocalPlanetTime"]=.25
        tick()
        changed=white()
        assert [r for r in changed if r[1]<28]==[r for r in rows if r[1]<28]
        assert changed!=rows
        vm["now"]=(8,12,10)
        reads=vm["date_reads"]
        tick()
        assert vm["date_reads"]==reads+1
        assert [r for r in white() if r[1]>=32]==[r for r in changed if r[1]>=32]
        assert white()!=changed
        vm["now"]=(7,11,9)
        planet["fLocalPlanetTime"]=.75
    print("PASS Both independent rows, four formats and corners, ship suppression and recovery")
    vm["domain"]=None


def run():
    movie,ini,exe=map(lambda x:Path(x).resolve(),sys.argv[1:4])
    db="-" if sys.argv[4]=="-" else Path(sys.argv[4]).resolve()
    blob=movie.read_bytes()
    # Same length and header, distinct payload. Never executed.
    altered=Path("wrong-hash.fixture").resolve()
    altered.write_bytes(blob[:-1]+bytes([blob[-1]^1]))
    result=subprocess.run([exe,movie,ini,db,altered],capture_output=True,text=True,timeout=45)
    print(result.stdout,end="")
    if result.returncode or result.stderr:
        raise RuntimeError((result.returncode,result.stderr))
    markers=dict(line.split(" ",1) for line in result.stdout.splitlines() if not line.startswith("PASS"))
    assert "PASS native host" in result.stdout and markers.keys()=={"LOADER","OPTIONS","PLANET","BOTH","PC"}
    log=Path("synthetic.log").read_text(encoding="ascii")
    for message in ("SFSE host","Missing SFSE menu interface",f"Cannot read Data/Interface/{movie.name}",
                    "Clock SWF invalid","Cannot open Address Library","Address Library unreadable","Menu callback registered",
                    "SWF complete","SWF ioError","SWF securityError","load failed; removed",
                    "load failed; removal unconfirmed","Existing marker","Ambiguous display lookup"):
        assert message in log,message
    assert log.count("Menu callback registered")==1 and log.count("SWF requested")==100
    meta=assets.inspect(blob)
    assert b"timer" not in blob.lower() and b"unload" not in blob.lower()
    assert meta["sites"]==[
        ["ShowLocalTime.<init>","addEventListener","addedToStage","rcStart"],
        ["ShowLocalTime.<init>","addEventListener","removedFromStage","rcStop"],
        ["ShowLocalTime.rcStart","addEventListener","enterFrame","rcTick"],
        ["ShowLocalTime.rcStop","removeEventListener","enterFrame","rcTick"]]
    assert meta["time_refs"]==[["ShowLocalTime.rcTick",key] for key in ("Date","getHours","getMinutes","getSeconds")]
    vm=e.decode(movie)
    check_planet(vm,markers["PLANET"])
    check_both(vm,markers["LOADER"])
    check_both(vm,markers["BOTH"])
    if vm["vector"]:
        import vector_checks
        if vm["corners"]:
            assert movie.name in ("ShowLocalTime023.swf","ShowLocalTime110.swf")
        else:
            assert movie.name=="ShowLocalTime022.swf"
        default_size=24 if movie.name=="ShowLocalTime110.swf" else 36
        result_native=result.stdout.splitlines()
        if vm["corners"]:
            import corners
            layouts=corners.check(vm,markers,default_size)
        result=vector_checks.check(vm,markers,default_size)
        if vm["corners"]:result["placements"]=layouts
        result.update(movie=meta,native=result_native,ini=hashlib.sha256(ini.read_bytes()).hexdigest(),
                      instructions=control_flow(vm),actual_scaleform="unverified")
        Path("handoff.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8",newline="\n")
        return
    assert movie.name==("ShowLocalTime021.swf" if vm["modern"] else "ShowLocalTime020.swf")
    if vm["modern"]:
        indicators.check_timeline(vm)
    sizes=control_flow(vm)
    inspect_handoff(vm,markers)
    check_late_options(vm,markers["LOADER"])
    counts=full_day(vm)
    audit=g.Audit(vm)
    modes=g.replay(audit)
    for mode in range(4):
        f.civil_time(vm,mode)
        f.cadence(vm,mode)
    f.irregular(vm)
    repeat=g.reactivate(vm,256)
    if vm["modern"]:
        assert repeat["children"]==1  # one script-owned label, excluding authored shapes
    assert all(w["source"]==w["target"] for w in audit.writes)
    assert all(a==b for a,b in audit.reads)
    report=dict(assignments=counts,movie=meta,native=result.stdout.splitlines(),ini=hashlib.sha256(ini.read_bytes()).hexdigest(),
                instructions=sizes,modes=modes,reactivation=repeat,actual_scaleform="unverified")
    if vm["modern"]:
        report["indicators"]={"static":"two shapes, black rim and cyan fill",
            "after_readback":"white over black, one draw", "late_options":"default advances",
            "rendering":"requires gameplay"}
    Path("handoff.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8",newline="\n")
    print("PASS host-to-SWF markers, metadata controls, bytecode control flow, civil adjustments and private ownership")


if __name__=="__main__":
    run()
