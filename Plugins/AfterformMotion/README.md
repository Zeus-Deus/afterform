# Afterform Motion

**Early preview.** Portable C++ headers that work out how a character moves: planted steps, toes, fingers, a face driven by a voice, and learned walks and dances. You bring the character and decide where it goes.

There is no component or Blueprint node yet. Your game passes in joint positions and applies the returned transforms to its own skeleton. The walk has been run on skeletal characters in UE 5.9. Hands, face, learned walks and dances compile there but have only been tested on their own. The installer and the release archives do not include this module yet; build it from source.

| Header | What it does |
|---|---|
| `AFGait.h` | Steps that stay where they land, balance, arm swing, toe bend, reaching |
| `AFHand.h` | Finger shapes, closing around a prop, wrist angles |
| `AFFace.h` | Mouth shapes from audio, smile, blinks |
| `AFStyle.h` | 25 learned walks from `Walks.afs`, and blends between them |
| `AFDance.h` | Two example dances from `Dances.afs`: tempo, mirroring and blending |

Enable the plugin in your project, add `AfterformMotion` to your module, then each frame:

```cpp
af::Gait Gait;
Gait.bind(Rig, Position, Facing);      // once, with the joints of the bind pose in cm
Gait.advance(Position, Facing, Delta); // where the game has the character now, in cm and radians
// then apply Gait.pose to your skeleton
```

The character needs normal limb bones. Finger, toe and face features need finger bones, a toe bone and face controls. `Tests/Shore/Gait.cpp`, `Hand.cpp`, `Voice.cpp`, `Style.cpp` and `Dance.cpp` are working examples.

[Learned movement: credits, and how to train your own](../../Content/Motion/WALKS.md)
