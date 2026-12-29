"""Offline geometry study only. No assumptions about the live Starfield scaling mode."""
from configparser import ConfigParser
from math import isclose
from pathlib import Path
import sys

DISPLAYS = [(1280,720), (1920,1080), (2560,1440), (3840,2160),
            (1920,1200), (1600,1200), (3440,1440), (5120,1440)]


def adaptive(visible, safe, size):
    # All coordinates must already be expressed in the same local HUD space.
    left, top, right, bottom = safe
    height = (visible[3] - visible[1]) * size / 1080
    if not (visible[0] <= left < right <= visible[2] and
            visible[1] <= top < bottom <= visible[3] and height > 0):
        return None
    x, y = right - height, top + height
    if x - 146 * height / 48 < left or y + height > bottom:
        return None
    return x, y, height


def check(path):
    cfg = ConfigParser()
    with path.open(encoding="utf-8-sig") as f:
        cfg.read_file(f)
    x, y, size = (cfg.getint("Clock", k) for k in ("X","Y","Size"))
    assert (x, y, size) == (1884, 36, 36)
    assert not any(cfg.getboolean("Clock", k) for k in ("Use12Hour","ShowSeconds"))
    print("Hypothesis: centered HUD at constant design height, visible width follows aspect")
    print("display, fixed right gap px, proposed top and right gap px")
    for w, h in DISPLAYS:
        scale = h / 1080
        half = w / (2 * scale)
        view = (960-half, 0, 960+half, 1080)
        fixed = (view[2] - x) * scale
        target = h / 30
        if w * 9 == h * 16:
            assert isclose(fixed, target) and isclose(y * scale, target)
        elif w * 9 > h * 16:
            assert fixed > target
        else:
            assert fixed < 0  # Negative control: authored anchor beyond right edge.
        print(f"{w}x{h}, {fixed:.2f}, {target:.2f}")
        for left, top, right, bottom in (view, (17, 23, 17+w, 23+h)):
            visible = (left, top, right, bottom)
            px = h / (bottom - top)
            for inset in (0, 0.05):
                dx, dy = (right-left)*inset, (bottom-top)*inset
                safe = (left+dx, top+dy, right-dx, bottom-dy)
                u, v, height = adaptive(visible, safe, size)
                for gap in (safe[2]-u, v-safe[1], height):
                    assert isclose(gap * px, target)
                assert u - height*146/48 >= safe[0] and v + height <= safe[3]
    base = (0,0,1920,1080)
    assert adaptive(base, base, size) == (x,y,size)
    for bad in ((0,0,0,0), (0,0,100,100), (0,0,1921,1080)):
        assert adaptive(base, bad, size) is None
    print("PASS 32 proposed layouts, fixed-anchor controls and invalid bounds")


if __name__ == "__main__":
    assert __debug__
    check(Path(sys.argv[1]) if len(sys.argv)>1 else
          Path(__file__).resolve().parents[2] / "src/v020/Segments.ini")
