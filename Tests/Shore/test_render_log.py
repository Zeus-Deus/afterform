"""A UE process may return 0 after substituting the default grey checker shader."""

import argparse
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
mode = parser.add_mutually_exclusive_group()
mode.add_argument("--shoal", action="store_true", help="Require a completed water capture and clean exit")
mode.add_argument(
    "--interactive-shoal",
    action="store_true",
    help="Require paired water sessions and clean exit, without a film",
)
parser.add_argument("logs", nargs="+", type=Path)
args = parser.parse_args()
if not __debug__:
    parser.error("Assertions are required for render checks")

for p in args.logs:
    lines = p.read_text(errors="replace").splitlines()
    bad = [
        line
        for line in lines
        if any(
            word in line
            for word in (
                "Failed to compile Material",
                "Default Material will be used",
                "Fatal error:",
                "Ensure condition failed",
                "AF failed",
                "Shader compilation failures",
                "Fatal X11",
                "LogVulkanRHI: Error:",
                "LogMaterial: Warning:",
                "null PlayerInput",
                "LogTemp: Error:",
                "LogLinker: Warning: Failed to load",
                "LogMaterial: Error:",
                "LogShaderCompilers: Error:",
                "enable the overide settings boolean",
            )
        )
    ]
    assert not bad, bad[:4]
    if args.interactive_shoal:
        # A player session has no film report. Do not silently relax the required
        # capture markers, or accept a stale successful session before a failed reopening.
        events = [
            key
            for line in lines
            for key in ("SHOAL READY ", "SHOAL CLOSED", "SHOAL END {", "LogExit: Exiting.")
            if key in line
        ]
        count = events.count("SHOAL READY ")
        assert count and events == ["SHOAL READY ", "SHOAL CLOSED"] * count + ["LogExit: Exiting."], (
            p,
            events,
        )
        print("PASS interactive Shoal", count, "complete visits, no reported render failures", p.name)
        continue
    markers = (
        ("SHOAL READY ", "SHOAL END {", "LogExit: Exiting.")
        if args.shoal
        else ("AF Shore ready", "AF END {")
    )
    start = 0
    for token in markers:
        hit = next((i for i in range(start, len(lines)) if token in lines[i]), None)
        assert hit is not None, (p, "missing or out of order", token)
        start = hit + 1
    print("PASS no fallback shaders, failed bindings, missing materials or ensures", p.name)
