"""Compare a real UE take's measurements to a fresh native simulation of the same script."""

import argparse
import csv
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("take", type=Path)
parser.add_argument("--rate", type=int, default=30)
parser.add_argument("--start", type=int, default=0)
parser.add_argument("--drop", type=int, default=-1)
parser.add_argument("--frames", type=int, required=True)
parser.add_argument("--no-float", action="store_true")
parser.add_argument("--no-spray", action="store_true")
parser.add_argument("--no-mirror", action="store_true")
parser.add_argument("--no-runup", action="store_true", help="Disable game-owned rock wetting history")
parser.add_argument(
    "--pass-id",
    type=int,
    choices=range(5),
    default=0,
    help="0 beauty, 1 reflection, 2 transmission, 3 air/wetness/depth, 4 without rock reflections",
)
parser.add_argument("--rendered", action="store_true")
parser.add_argument(
    "--water-only", action="store_true", help="Require a direct launch with no character data"
)
parser.add_argument("--optics", choices=("low", "medium", "high"), help="Independent drawing budget")
parser.add_argument("--performance", action="store_true")
parser.add_argument("--open-bed", action="store_true", help="Use the open beach, not the coastal survey.")
args = parser.parse_args()
if not __debug__:
    parser.error("Assertions must be enabled")
report = json.loads((args.take / "report.json").read_bytes())
rows = list(csv.DictReader((args.take / "water.csv").read_text().splitlines()))
assert report["frames"] == len(rows) == args.frames
# Opening a water-only take must not allocate the two athlete meshes, nine
# wardrobe materials or motion/pose data just to hide them below the camera.
if args.water_only:
    assert report.get("lab_assets") == 0, "water-only launch initialized the character lab"
assert 15 <= args.rate <= 120 and args.frames > 0
assert report["impacts"] == (0 <= args.drop < args.frames)
assert report.get("bed") == ("open" if args.open_bed else "survey"), "Missing or wrong physical bed"
assert report.get("marker") == int(not args.no_float), "Missing or wrong mooring state"
assert report.get("rate") == args.rate and report.get("start") == args.start
assert report.get("spray") == int(not args.no_spray) and "drops" in rows[0], "No spray measurements"
assert math.isfinite(report["median_ms"]) and 0 <= report["median_ms"] <= report["p95_ms"] < 120000
# Start uploads once. Above 60 fps a repeated tick reuses its field unless a drop dirties it.
previous = args.start
uploads = int(args.rendered)
for i, row in enumerate(rows):
    tick = int(row["tick"])
    if args.rendered and (tick != previous or i == args.drop):
        uploads += 1
    assert int(row["uploads"]) == uploads and int(row["deferred"]) == 0, (i, row)
    previous = tick
assert report["uploads"] == uploads and report["deferred"] == 0, report
if args.rendered and not args.performance:
    names = sorted(p.name for p in args.take.glob("frame*.png"))
    assert names == [f"frame{i:05d}.png" for i in range(args.frames)]
profile = ["low", "medium", "high"].index(report["quality"])
edge_count = report.get("runup")
assert type(edge_count) is int and (
    edge_count > 0 if args.rendered and not args.open_bed and not args.no_runup else edge_count == 0
), ("missing, unexpected or stale runup history", edge_count)
presentation = args.optics or report["quality"]
assert report.get("optics") == presentation, "wrong optical budget"
assert report.get("linked") == int(args.optics is None), "optical linkage not retained"
mirror = args.rendered and presentation == "high" and args.pass_id not in (2, 3, 4) and not args.no_mirror
assert report.get("mirror") == int(mirror), "missing or incorrect 3D reflection path"
views = report["mirror_views"]
assert type(views) is int and (uploads <= views <= uploads + 2 if mirror else views == 0), (
    "mirror views vs uploads",
    views,
    uploads,
)
coast = ["still", "swell"].index(report["mode"])
assert report["view"] in ("shore", "float", "aerial", "drift", "impact", "wash")
assert report.get("pass") == args.pass_id, "wrong optical pass"
reference = r"""
#include "ShoalBed.h"
#include "ShoalSpray.h"
#include <cstdio>
int main(){
 int budget,mode,count,fps,drop,marker,start,open,spray;
 if(std::scanf("%d%d%d%d%d%d%d%d%d",&budget,&mode,&count,&fps,&drop,&marker,&start,&open,&spray)!=9)return 1;
 station::Spindrift air;int landed=0;
 station::Shoal site;
 if(!site.reset(station::Profile(budget),station::Scenario(mode),marker!=0,open?nullptr:station::survey))return 2;
 int tick=0;
 while(tick<start){if(!site.tick())return 3;++tick;}
 for(int frame=0;frame<count;++frame){
   if(frame==drop && !site.splash(.14f,.16f,1.8f))return 4;
   if(frame==drop && spray && !air.emit(site,.14f,.16f,1.8f,budget))return 6;
   int target=start+((frame+1)*60+fps/2)/fps;
   while(tick<target){if(!site.tick())return 5;landed+=air.advance(site);++tick;}
   auto s=site.water(station::Shoal::MarkerX,station::Shoal::MarkerY);
   std::printf("%d %d %.8f %.7f %.7f %.7f %.7f %.7f %d %.10f %.10f %d %d\n",frame,tick,site.elapsed(),site.frontM(),site.markerZ(),.01*s.surface.z,site.patch().peakCm(),site.patch().peakFoam(),int(drop>=0 && frame>=drop),site.volume(),site.boundary(),air.count(),landed);
 }
}
"""
with tempfile.TemporaryDirectory(dir=os.getenv("TMPDIR")) as tmp:
    exe = Path(tmp) / "shoal"
    inc = [
        "-I" + str(root / f"Plugins/Afterform{s}/Source/Afterform{s}/Public") for s in ("Core", "Environment")
    ]
    subprocess.run(
        [
            os.environ.get("CXX", "clang++"),
            "-O3",
            "-ffp-contract=off",
            "-fno-exceptions",
            "-std=c++20",
            *inc,
            "-I" + str(root / "Source/Afterform"),
            "-x",
            "c++",
            "-",
            "-o",
            exe,
        ],
        input=reference,
        text=True,
        check=True,
    )
    results = subprocess.check_output(
        [exe],
        input=f"{profile} {coast} {args.frames} {args.rate} {args.drop} {int(not args.no_float)} {args.start} {int(args.open_bed)} {int(not args.no_spray)}",
        text=True,
        timeout=240,
    ).splitlines()
keys = [
    "frame",
    "tick",
    "time_s",
    "wet_edge_m",
    "marker_z_m",
    "base_z_m",
    "peak_cm",
    "foam",
    "impact_count",
    "volume_m3",
    "exchange_m3",
    "drops",
    "reentry",
]
errors = dict.fromkeys(keys, 0.0)
for row, expected in zip(rows, results, strict=True):
    for key, v in zip(keys, expected.split(), strict=True):
        delta = abs(float(row[key]) - float(v))
        assert math.isfinite(delta)
        errors[key] = max(errors[key], delta)
limits = (0, 0, 1e-6, 1e-5, 1e-4, 1e-4, 0.01, 0.002, 0, 0.001, 0.001, 0, 0)
assert all(errors[k] <= limit for k, limit in zip(keys, limits, strict=True)), errors
assert report["ticks"] == int(rows[-1]["tick"])
print("PASS native vs UE frames", len(rows), "max errors", errors)
