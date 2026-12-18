"""The shipping capture plan must protect reruns, cover both actors and test separate layers."""

import importlib.util, tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
p = root / "Tools/Release/waterline_capture.py"
assert p.exists(), "Missing release capture plan"
spec = importlib.util.spec_from_file_location("study", p)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
plan = m.plan()
shots = {s["name"]: s for s in plan}
assert len(plan) == len(shots)
for a, b, delta in [
    ("Pool", "PoolRef", "-AFReference"),
    ("Cotton", "Shell", "-AFShell"),
    ("Knit", "Opaque", "-AFOpaque"),
    ("Pressure", "Direct", "-AFOneWay"),
    ("Hair", "Rigid", "-AFNoGuides"),
    ("Hair", "WetHair", "-AFWet"),
    ("Drawcord", "Cape", "-AFCape"),
]:
    left = dict(shots[a])
    right = dict(shots[b])
    left.pop("name")
    right.pop("name")
    assert delta in right["params"]
    right["params"] = [k for k in right["params"] if k != delta]
    assert left == right, (a, b)
assert "-AFTheo" in shots["Theo"]["params"] and "-AFShell" in shots["Theo"]["params"]
for closure, n in enumerate(("Slider", "Drawcord", "Rupture")):
    assert "-AFClosure=" + str(closure) in shots[n]["params"] and "-AFPerform" in shots[n]["params"]
    assert "-AFCape" in shots[("CapeZip", "Cape", "CapeRip")[closure]]["params"]
assert shots["Rupture"]["frames"] == shots["Slider"]["frames"] and shots["Slider"]["frames"] >= 190
assert "-AFCheckCord" in shots["Drawcord"]["params"]
assert "-AFClean" not in shots["Controls"]["params"]
with tempfile.TemporaryDirectory(prefix="AF captures ") as tmp:
    folder = Path(tmp)
    (folder / "Build").mkdir()
    run = folder / "Run"
    try:
        m.identity(folder / "Build")
    except (ValueError, FileNotFoundError):
        pass
    else:
        raise AssertionError("Cannot certify a player without binaries and packs")
    recipe = {"runtime": {"Play.sh": "A"}, "shots": plan}
    m.begin(run, recipe, False)
    m.begin(run, recipe, True)
    for r, resume in (
        (recipe, False),
        ({"runtime": {"Play.sh": "B"}, "shots": plan}, True),
        ({"runtime": recipe["runtime"], "shots": plan[1:]}, True),
    ):
        try:
            m.begin(run, r, resume)
        except (ValueError, FileExistsError):
            pass
        else:
            raise AssertionError("Unsafe reuse of an old capture folder")
    # Absence is an error, not a way to silently skip a title.
    try:
        m.check(run / "Pool", shots["Pool"], existing=True)
    except (ValueError, FileNotFoundError):
        pass
    else:
        raise AssertionError("Cannot certify an absent shot")
print(
    "PASS named release plan",
    len(plan),
    "takes,",
    sum(s["frames"] for s in plan),
    "frames; refusal on stale, incomplete and missing data",
)
