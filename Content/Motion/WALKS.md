# Learned movement

`AFStyle.h` runs `Walks.afs`; `AFDance.h` runs `Dances.afs`. Both are small networks that describe how the body is
carried. The solver keeps the feet.

## Walks.afs

Neutral, Drunk, Old, Depressed, Proud, Angry, Zombie, Rushed, Heavyset, Strutting, HandsInPockets, LimpLeft, March,
Tiptoe, Robot, Crouched, ArmsFolded, LeanBack, WiggleHips, SwingShoulders, OnPhoneLeft, Stiff, Monk, Heroic, Casual.

All but Casual are trained on the forward walks of the 100STYLE dataset by Ian Mason, Sebastian Starke and Taku Komura,
https://zenodo.org/records/8127870, licensed CC BY 4.0. The recordings were converted to body directions per step and
are not included. Keep this credit if you ship the file or a network trained from it.

Casual comes from a five second clip generated with Wan 2.2 (Apache 2.0) and read with MediaPipe Pose (Apache 2.0).

## Dances.afs

House and Salsa, each from one five second Wan 2.2 clip. They are examples: train your own to replace them.

## Your own walks and dances

Film or generate one person, whole body in view, with a camera that does not move. Use footage you have the right to
train on; many video services forbid it. Then, with NumPy, SciPy, OpenCV, PyTorch and MediaPipe, from the folder that
holds `disco.mp4` and `pose_landmarker_heavy.task`:

    python Tools/Motion/pose.py disco
    python Tools/Motion/dances.py disco
    python Tools/Motion/embed.py

The last line compiles the new files into the plugin.

Dances are read facing the camera with one foot staying in place. Walks are read from the side, on a treadmill.
`train_walks.py` also needs `WALKS_ZIP=/path/to/100STYLE.zip`; choose styles in its list `S`.
