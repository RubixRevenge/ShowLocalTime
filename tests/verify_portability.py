"""Reject workstation-only build paths and verify staged files against a known good package."""
import argparse
from pathlib import Path
import re
import filecmp

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--baseline", type=Path, help="extracted reference package root containing Data")
parser.add_argument("--candidate", type=Path, help="staging or extracted output root containing Data")
args = parser.parse_args()
if bool(args.baseline) != bool(args.candidate):
    parser.error("provide both reference and candidate roots")
for path in [root / "Build.ps1", *root.glob("*.vcxproj"), *root.glob("*.slnx")]:
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if re.search(r"(?i)(?<![a-z0-9])([a-z]:[\\/]|Initialize-DevelopmentEnvironment\.ps1|[\\/]SteamLibrary[\\/])", line):
            raise SystemExit(f"Workstation-specific dependency in {path.name}:{i}")
print("PASS build entry points contain no fixed workstation paths")
if args.baseline:
    def members(directory):
        return {p.relative_to(directory) for p in directory.rglob("*") if p.is_file()}
    expected = {Path("Data/Interface/ShowLocalTime110.swf"), Path("Data/SFSE/Plugins/ShowLocalTime.dll"),
                Path("Data/SFSE/Plugins/ShowLocalTime.ini")}
    if not members(args.baseline) == members(args.candidate) == expected:
        raise SystemExit("Package members differ from the release contract")
    for member in sorted(expected):
        if not filecmp.cmp(args.baseline / member, args.candidate / member, shallow=False):
            raise SystemExit(f"Byte mismatch: {member}")
        print(f"PASS byte-identical {member}")
