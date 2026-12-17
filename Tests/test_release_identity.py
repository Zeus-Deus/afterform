"""Check the packaged player's bytes, production run and supporting data from the delivered archives."""

from pathlib import Path
import hashlib, sys, zipfile, json, csv, io, math, stat

D = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("Dist")
base = "Afterform-0.6.0-"
archives = [D / (base + "Linux.zip"), D / (base + "UE59-source.zip"), D / "AfterformDynamics-0.6.0.zip"]
assert all(p.is_file() for p in archives), "All three distribution archives are required"
with zipfile.ZipFile(archives[0]) as game, zipfile.ZipFile(archives[1]) as source:

    def data(name):
        return source.read("Afterform/Docs/" + name)

    record = json.loads(data("Validation/Capture.json"))
    proof = json.loads(data("Validation/Evidence.json"))
    live = json.loads(data("Validation/Live.json"))
    assert live["build"] == record["build"]
    assert data("Rebound.html") == (D / "Afterform-Rebound.html").read_bytes()
    assert json.loads(data("Side/Side.json"))["build"] == record["build"]
    assert "Rebound.html" in proof["files"] and "Side/Trace.csv" in proof["files"]
    assert live["film"] == proof["media"]["Afterform-Live.mp4"]
    assert data("Examples/Live.csv") == (D / "Afterform-Live.csv").read_bytes()
    assert live["series"] == hashlib.sha256(data("Examples/Live.csv")).hexdigest()
    assert all(
        needle in data("Start.html")
        for needle in (b'id="toRelease"', b'id="toQuiet"', b"plotLeft", b'id="pairedView"', b'id="pairTime"')
    )
    # Match the exact, portable shipping executable and all of its Unreal packs.
    for key, value in record["build"].items():
        with game.open("Afterform-Linux/" + key) as handle:
            assert hashlib.file_digest(handle, "sha256").hexdigest() == value, key
    assert len(record["build"]) == 7
    assert len(record["takes"]) == len({x["name"] for x in record["takes"]}) == 83
    shots = 0
    total = 0
    for s in record["takes"]:
        report = json.loads(data("Validation/" + s["name"] + ".json"))
        assert report["bindings_ok"] and report["glove_ready"]
        for k in ("width", "height", "frames"):
            assert report[k] == s[k], (s, k)
        total += s["frames"]
        if "-AFProbe" not in s["params"] and "-AFPerf" not in s["params"]:
            shots += s["frames"]
    for name, value in proof["files"].items():
        assert hashlib.sha256(data(name)).hexdigest() == value, name
    for name, value in proof["media"].items():
        with (D / name).open("rb") as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == value, name
    assert (
        data("Start.html")
        == game.read("Afterform-Linux/Start.html")
        == (D / "Afterform-Guide.html").read_bytes()
    )
    assert 'id="studioTab"' in data("Start.html").decode() and 'id="stillWrap"' in data("Start.html").decode()
    assert json.loads(data("Validation/Glove.json"))["glove_tools"] == 31
    assert all(
        term in data("Start.html") for term in (b'id="studyZoom"', b'id="photoDetail"', b'id="photoBank"')
    )
    assert len(json.loads(data("Validation/Retest.json"))["returns_ms"]) == 2
    assert proof["trace_hashes"]["GloveWet"] == proof["trace_hashes"]["Glove"]
    assert proof["trace_hashes"]["KitsCleanLumen"] == proof["trace_hashes"]["KitsWetLumen"]
    for name in ("Mira", "Theo"):
        q = json.loads(data("Validation/" + name + "Light7.json"))
        assert q["strands_ready"] and q["expression_ready"] and q["strand_frames"] == q["frames"]
        assert q["strand_curves"] > 26000 and q["brow_ready"] and q["corneal_lens"]
        for slot, setup in enumerate(("Studio", "Window", "Dusk", "Rim")):
            assert json.loads(data("Validation/" + name + setup + ".json"))["light_look"] == slot
        assert json.loads(data("Validation/" + name + "PoolWet.json"))["pool_time_lock"]
        for a, b in [
            ("Light7", "Light7Lite"),
            ("PoolDry", "PoolWet"),
            ("Recover", "RecoverPlain"),
            ("Recover", "RecoverStillBrow"),
            ("Light7", "Light7Rest"),
            ("Light7", "BareLens"),
            ("Bright", "BrightStatic"),
            ("Shade", "ShadeStatic"),
        ]:
            assert proof["trace_hashes"][name + a] == proof["trace_hashes"][name + b]
    assert total == 18865 and shots == 9685
    assert (
        proof["trace_hashes"]["TouchTools"]
        == proof["trace_hashes"]["Glove"]
        == proof["files"]["Examples/Contact.csv"]
    )
    assert (
        proof["trace_hashes"]["Depth"]
        == proof["trace_hashes"]["Plain"]
        == proof["files"]["Examples/DepthSide.csv"]
    )
    assert set(proof["footage"]) == {s["name"] for s in record["takes"]}
    for f in (
        "Tools/Release/capture.sh",
        "Tools/Release/desktop_qa.sh",
        "Tools/Release/browser_qa.sh",
        "Tools/Training/reproduce.sh",
        "Tools/view.sh",
    ):
        assert source.getinfo("Afterform/" + f).external_attr >> 16 & stat.S_IXUSR
    print(
        "PASS: identical captured and shipped player, all reports and media,",
        total,
        "rendered frames,",
        shots,
        "source PNGs and",
        len(proof["files"]),
        "evidence files",
    )
