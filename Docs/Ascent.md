# Shore ascent · AFA1

`Content/Motion/{Mira,Theo}.afa` is a non-looping barefoot take. Little-endian header: ASCII `AFA1`, `uint32 count`, `float32 fps`. Frame `i` starts at byte `12 + 344*i`: 3 world-root floats (XYZ cm), 3 mesh-space `Pose.Translation` floats, then 20 model-space delta quaternions (XYZW, AFM joint order, joint 0 identity). Sample `clamp(seconds*fps, 0, count-1)`; lerp positions and slerp rotations. Body yaw −90°. No extra placement, fit, balance or AFG corrections.

120 Hz, frames 0–1400 (11.667 s). Start (−324, 0, −171) cm. Alternating plants starting left: 180, 282, 379, 472, 561, 646, 728, 807; first deck plant 884, then 959, 1027, 1095, 1160. Both feet flat from 1174. Look right peaks at 1228; return to forward. End (166.5, 0, 0) cm.

Rebake with `python Tools/Shore/ascent.py` (NumPy, SciPy), then `python Tests/test_ascent.py`. Tests replay the delivered bytes against the bind rig and barefoot hulls at keys and half-frames, not the garment or water simulation.
