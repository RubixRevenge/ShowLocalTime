"""SCW-010 Run01, offline 24-hour layout study. No renderer or game execution."""
import datetime as dt
import hashlib
from pathlib import Path
import sys

assert __debug__
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import compare_native_and_movie_clocks as movie
import clock_instance_isolation_tests as events

# Seven segment rectangles (a..g), tabular 26 x 44 digits with a 2 px outline.
BARS=((0,0,26,6),(20,0,6,22),(20,22,6,22),(0,38,26,6),
      (0,22,6,22),(0,0,6,22),(0,19,26,6))
LIT=("abcdef","bc","abdeg","abcdg","bcfg","acdfg","acdefg","abc","abcdefg","abcdfg")
OFFSETS=(2,36,84,118)
WIDTH,HEIGHT=146,48


def plan(text):
    assert len(text)==5 and text[2]==":"
    result=[(70,12,6,6),(70,30,6,6)]
    for dx,digit in zip(OFFSETS,text.replace(":",""),strict=True):
        for key in LIT[int(digit)]:
            x,y,w,h=BARS[ord(key)-97]
            result.append((dx+x,2+y,w,h))
    return result


def paint(rects):
    pixels=[bytearray(WIDTH) for _ in range(HEIGHT)]
    # Black underlay before white. Never erase an adjacent active segment.
    for pad,color in ((2,1),(0,2)):
        for x,y,w,h in rects:
            assert 0<=x-pad<x+w+pad<=WIDTH and 0<=y-pad<y+h+pad<=HEIGHT
            for row in pixels[y-pad:y+h+pad]:
                row[x-pad:x+w+pad]=bytes([color])*(w+pad*2)
    return pixels


def readback(pixels):
    # Conventional segment masks, sampled independently of the drawing tables.
    codes=(0x3f,0x06,0x5b,0x4f,0x66,0x6d,0x7d,0x07,0x7f,0x6f)
    assert pixels[15][73]==pixels[33][73]==2
    digits=""
    for x in (2,36,84,118):
        probes=((13,5),(23,12),(23,34),(13,43),(3,34),(3,12),(13,24))
        mask=sum(1<<i for i,(dx,y) in enumerate(probes) if pixels[y][x+dx]==2)
        digits+=str(codes.index(mask))
    return digits[:2]+":"+digits[2:]


def main(path):
    assert hashlib.sha256(path.read_bytes()).hexdigest()=="84e010eb6a2d62f7db1245d7ac2433c3249f498c65d57c7cb188461e125343ab"
    vm=movie.decode(path)
    vm["now"]=(23,59,59)
    obj=vm["Node"](vm["fields"],stage=True,loaderInfo=None)
    vm["run"](obj,2)
    field=obj["rcLabel"]
    assert field["x"]+field["width"]==1120 and field["y"]==4
    # Observed cyan origin in Henry's crop = (239,67), local = (1130,20).
    x,y=239-1130+1120-WIDTH,67-20+4
    assert 0<=x<x+WIDTH<239 and 0<=y<y+HEIGHT<=122
    seen=set()
    cost=[]
    for m in range(1440):
        hh,mm=divmod(m,60)
        vm["now"]=(hh,mm,0)
        events.signal(vm,obj,"enterFrame")
        rects=plan(field["text"])
        bitmap=paint(rects)
        assert readback(bitmap)==dt.time(hh,mm).strftime("%H:%M")
        seen.add(hashlib.sha256(b"".join(bitmap)).digest())
        cost.append(2*len(rects))
    assert len(seen)==1440
    # Missing top bar changes the first 7 to a 1. A shifted bar must fail bounds.
    assert readback(paint(plan("17:07")[:4]+plan("17:07")[5:]))=="11:07"
    try:paint([(1,3,5,5)])
    except AssertionError:pass
    else:raise AssertionError("missing outline bounds check")
    print(f"PASS {len(seen)} distinct HH:MM masks from the 021 instruction model")
    print(f"Layout {WIDTH}x{HEIGHT}, projected crop origin {x},{y}, black margin 2")
    print(f"Rectangle fills per changed time {min(cost)}..{max(cost)}")
    print("PASS missing segment and clipped outline controls. No host rendering or legibility claim.")


if __name__=="__main__":
    main(Path(sys.argv[1]))
