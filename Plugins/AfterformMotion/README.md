# Afterform Motion

**Preview.** Makes a character walk instead of glide. Feet stay where they land, on flat ground, slopes and stairs, and the body follows. You bring the character and decide where it goes.

## Add it to a character

1. Install the `motion` layer and rebuild: `python3 Tools/Shore/install.py /path/to/Game.uproject motion --apply`
2. Open your character Blueprint, choose **Add**, then **Afterform Motion**.
3. Press Play.

It runs on top of the animation you already have. Standing still, your animation keeps the upper body. While falling, crouching, simulating physics or moving faster than **Max Walk Speed**, your animation takes over completely.

Common bone names are found automatically, including the Unreal mannequin's. Otherwise fill in **Bones** on the component. If a bone is missing, the log and `GetProblem` say which one.

| Setting or call | What it does |
|---|---|
| `Weight`, `UpperBody`, `Arms` | How much to use. Lower `Arms` when the character carries something |
| `SetWalk` | 25 learned walks such as Old, Drunk or Strutting, blended over time |
| `ArmSwing`, `HipSway`, `Bounce`, `StepLength`, `StepWidth` | Shape the walk |
| `Dance`, `StopDancing` | Two example dances |
| `IsFootDown`, `GetFootLocation` | Footstep sounds and prints |
| `HeelCm`, `ToeCm` | Shoe length, if the estimate is off |
| `HipCm` | Room the arms leave around the hips. Zero reads the thighs in the physics asset. Raise it if hands still touch, or set -1 to turn it off |

`GetNaturalSpeed` gives a good walking speed for a style and leg length. A character that moves much faster takes long steps.

## Limits

- Two legs only. Running, crouching and jumping stay with your own animation.
- Very sharp turns can still cross the legs for a moment.
- Characters whose coat and sleeves are one piece of mesh stretch when the arms swing. Lower `Arms` for those.
- Hands are a C++ header without a component yet. For faces, install the `face` layer.

## C++ only

The solvers do not need Unreal: `AFGait.h` (steps and balance), `AFHand.h` (fingers), `AFFace.h` (mouth shapes from audio), `AFStyle.h` and `AFDance.h` (learned movement). `Tests/Shore/Gait.cpp`, `Hand.cpp`, `Voice.cpp`, `Style.cpp` and `Dance.cpp` are working examples. `FAfterformBody` poses an Unreal skeleton without an actor.

[Learned movement: credits, and how to train your own](https://github.com/Zeus-Deus/afterform/blob/main/Content/Motion/WALKS.md)
