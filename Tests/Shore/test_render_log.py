"""A UE process may return 0 after substituting the default grey checker shader."""

from pathlib import Path
import sys

for arg in sys.argv[1:]:
    p = Path(arg)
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
                "LogTemp: Error:",
                "LogLinker: Warning: Failed to load",
                "LogMaterial: Error:",
                "LogShaderCompilers: Error:",
                "enable the overide settings boolean",
            )
        )
    ]
    assert not bad, bad[:4]
    assert any("AF Shore ready" in line for line in lines), p
    assert any("AF END {" in line for line in lines), p
    print("PASS no fallback shaders, failed bindings, missing materials or ensures", p.name)
