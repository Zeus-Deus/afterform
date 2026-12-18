"""Build the offline Waterline viewer. Requires ffprobe and ffmpeg at packaging time only."""

import argparse
import json
import subprocess
from base64 import b64encode
from pathlib import Path


LIMIT = 88 * 1024**2
REQUIRED = (
    "Waterline-compare",
    "Cord-study",
    "Zipper-and-seam",
    "Hair-Guide",
    "Bring-your-own",
    "Hands-on",
    "Wet-fabric",
    "Three-closures",
)
FONT = Path(__file__).resolve().parents[2] / "SourceArt/Interface"


def thumbnail(path):
    """Use a frame from the actual take; for paired takes crop into the right view."""
    probe = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,duration:format=format_name",
            "-of",
            "json",
            str(path),
        ]
    )
    info = json.loads(probe)
    if (
        "mp4" not in info["format"]["format_name"].split(",")
        or not info.get("streams")
        or info["streams"][0]["codec_name"] != "h264"
    ):
        raise ValueError(f"Expected an H.264 MP4: {path}")
    duration = float(info["streams"][0]["duration"])
    paired = path.stem not in ("Cord-study", "Hands-on", "Three-closures")
    crop = "crop=iw*0.46:ih*0.75:iw*0.52:ih*0.125," if paired else ""
    if path.stem == "Three-closures":
        crop = "crop=iw*0.32:ih*0.75:iw*0.34:ih*0.125,"
    jpeg = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-ss",
            str(duration * 0.53),
            "-i",
            str(path),
            "-frames:v",
            "1",
            "-vf",
            crop + "scale=180:126:force_original_aspect_ratio=increase,crop=180:126",
            "-c:v",
            "mjpeg",
            "-q:v",
            "3",
            "-f",
            "image2pipe",
            "-",
        ]
    )
    if not jpeg:
        raise ValueError(f"Cannot decode preview: {path}")
    return b64encode(jpeg).decode("ascii")


def build(media, out):
    paths = [media / f"{name}.mp4" for name in REQUIRED]
    for path in paths:
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Missing or empty recording: {path}")
    if out.resolve() in paths:
        raise ValueError("Output would replace an input recording")
    payload = sum(4 * ((p.stat().st_size + 2) // 3) for p in paths)
    if payload >= LIMIT:
        raise ValueError("Embedded recordings alone exceed the 88 MiB viewer limit")

    template = Path(__file__).with_name("Waterline.html.in").read_text(encoding="utf-8")
    template = template.replace("@@FONT@@", b64encode((FONT / "Inter.ttf").read_bytes()).decode("ascii"))
    template = template.replace("@@LICENSE@@", (FONT / "Inter-OFL.txt").read_text(encoding="utf-8"))
    previews = {path.stem: thumbnail(path) for path in paths}
    before, after = template.replace("@@PREVIEWS@@", json.dumps(previews)).encode().split(b"@@MEDIA@@")
    tags = [f'<script type="application/octet-stream" id="{path.stem}">'.encode() for path in paths]
    end = b"</script>\n"
    size = len(before) + len(after) + payload + sum(len(tag) + len(end) for tag in tags)
    if size >= LIMIT:
        raise ValueError(f"Viewer must be smaller than 88 MiB; got {size:,} bytes")

    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("wb") as html:
        html.write(before)
        for path, tag in zip(paths, tags):
            html.write(tag)
            with path.open("rb") as clip:
                while block := clip.read(3 * 1024**2):
                    html.write(b64encode(block))
            html.write(end)
        html.write(after)
        if html.tell() != size:
            raise ValueError("Recording size changed while packaging; rebuild the viewer")
    print(f"{out}: {len(paths)} recordings, {size:,} bytes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--media", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        build(args.media.resolve(), args.out)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
