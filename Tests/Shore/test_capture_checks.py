"""The shipping capture plan must protect reruns, cover both actors and test separate layers."""

import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

if not __debug__:
    raise SystemExit("Assertions must be enabled")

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
    # Under -O even identical control frames used to pass the optical checks.
    # Reject that interpreter before loading a take, compiling code or writing files.
    for name, args in {
        "runup": [folder, folder],
        "budget": [folder] * 3,
        "optics": [folder] * 3,
        "spray": [folder, folder],
        "trace": [folder, "--frames", "1"],
        "film": ["--player", folder],
        "art": ["--path", folder],
    }.items():
        result = subprocess.run(
            [sys.executable, "-IBO", Path(__file__).with_name(f"test_shoal_{name}.py"), *args],
            capture_output=True,
            timeout=10,
            check=False,
        )
        assert result.returncode == 2 and b"Assertions must be enabled" in result.stderr, name
    # A missing log argument, only a start, or a stale success followed by an error is not proof.
    checker = Path(__file__).with_name("test_render_log.py")

    def accepted(*args):
        return (
            subprocess.run(
                [sys.executable, "-IB", checker, *args], capture_output=True, timeout=8, check=False
            ).returncode
            == 0
        )

    assert not accepted(), "an empty set of render logs passed"
    log = folder / "editor.log"
    done = 'SHOAL READY Shoal | still\nSHOAL END {"frames":4}\nLogExit: Exiting.\n'
    for value, ok in (
        (done, True),
        (done.partition("SHOAL END")[0], False),
        (done.partition("LogExit")[0], False),
        (done.replace("SHOAL READY", "AF Shore ready"), False),
        (done + "LogMaterial: Warning: Failed to compile Material", False),
        (done + "LogVulkanRHI: Error: Out of memory", False),
    ):
        log.write_text(value)
        assert accepted("--shoal", log) == ok, (value, ok)
    live = "SHOAL READY Shoal | still\nSHOAL CLOSED\n"
    exit_line = "LogExit: Exiting.\n"
    for value, ok in (
        (live + exit_line, True),
        (live * 2 + exit_line, True),
        (live, False),
        (done, False),
        (live + "SHOAL READY Shoal | swell\n" + exit_line, False),
        ("SHOAL CLOSED\n" + live + exit_line, False),
        (live + exit_line + live, False),
        (live + "LogMaterial: Warning: Failed to compile Material\n" + exit_line, False),
    ):
        log.write_text(value)
        assert accepted("--interactive-shoal", log) == ok, (value, ok)
        assert not accepted("--interactive-shoal", "--shoal", log)
    log.write_text('AF Shore ready\nAF END {"frames":4}\n')
    assert accepted(log) and not accepted("--shoal", log)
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
