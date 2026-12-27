# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["mediapipe>=0.10.21", "numpy"]
# ///
"""Mark the eyes, brows, nose and lips in pictures of a face. add_shapes.py runs this for you.

uv run --script Tools/Face/find_face.py PICTURES OUT.json [face_landmarker.task]

Uses the MediaPipe Face Landmarker by Google (Apache 2.0). It works on this computer; no picture is sent
anywhere. The model file (4 MB) is downloaded once and kept in the user's cache folder.
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

URL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"


def model(path=None):
    if path:
        return Path(path)
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "afterform"
    file = cache / "face_landmarker.task"
    if not file.exists():
        cache.mkdir(parents=True, exist_ok=True)
        part = file.with_suffix(".part")
        urllib.request.urlretrieve(URL, part)
        part.replace(file)
    return file


def main(folder, out, path=None):
    import mediapipe as mp

    options = mp.tasks.vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_buffer=model(path).read_bytes()),
        min_face_detection_confidence=.3, min_face_presence_confidence=.3, num_faces=1)
    found = {}
    with mp.tasks.vision.FaceLandmarker.create_from_options(options) as finder:
        for picture in sorted(Path(folder).glob("*.png")):
            faces = finder.detect(mp.Image.create_from_file(str(picture))).face_landmarks
            found[picture.stem] = [[p.x, p.y, p.z] for p in faces[0]] if faces else None
    Path(out).write_text(json.dumps(found))


if __name__ == "__main__":
    main(*sys.argv[1:])
