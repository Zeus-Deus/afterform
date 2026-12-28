# Afterform Face

**Preview.** Makes a character talk, look, blink and react. For the people a player stands in front of, not for a whole crowd.

## Add it to a character

It works with a MetaHuman as it is, or with any face that has the usual 52 expression shapes, named like `jawOpen` and `eyeBlinkLeft`. Many character tools can export those as ARKit blendshapes.

1. Install the `face` layer and rebuild: `python3 Tools/Shore/install.py /path/to/Game.uproject face --apply`
2. Open your character Blueprint, choose **Add**, then **Afterform Face**.
3. Call `Speak` with a sound and, if you have them, its words.

If shapes or the head bone are missing, the log and `GetProblem` name them. For differently named shapes, fill in **Rename**.

| Setting or call | What it does |
|---|---|
| `Speak` | Plays a recording and speaks it. With the words, the lips close at the right moment |
| `SpeakSamples`, `Hear` | The same for a generated voice, or for live sound such as a microphone |
| `Language` | Language of the words: `en nl fr de es it pt pl` |
| `Mood` | Joy, anger, sadness, fear, surprise and disgust, in any mix |
| `Listener`, `Attention` | Whom the eyes are on, and how firmly. Empty means the player's camera |
| `Glance`, `Flinch` | Look at something for a moment, or startle |
| `Gain` | Strength per shape, for a face whose brows or lids move too little |
| `FrontYaw` | Only for a face without eye bones that does not look where its actor's arrow points |
| `NearDistance`, `FarDistance` | Beyond the first only mouth and lids move. Beyond the second the face rests |

## Your character has no face shapes?

`Tools/Face/add_shapes.py` adds them. You need Blender 5, [uv](https://docs.astral.sh/uv) and a graphics card. The first run downloads the face finder.

```
git clone https://github.com/USC-ICT/ICT-FaceKit
blender -b --python-exit-code 1 --python Tools/Face/add_shapes.py -- character.fbx --out character_face.fbx --kit ICT-FaceKit --sheet sheet.png
```

It reads `.blend`, `.fbx`, `.glb` and `.vrm`, and never changes your original. Shapes you already have are kept unless you add `--replace`.

The head needs a human-like face, a gap between the lips with some inside behind it, and separate eyeballs behind open lids. If something is missing, the tool tells you what.

If the mouth is empty, add `--teeth` to give it teeth, gums and a tongue. They become part of the same mesh, with their own `Teeth`, `BackTeeth` and `Gums` materials.

Look at `sheet.png` before you use the result, especially the corners of the mouth and eyes. If the face is not found, run it with `--marks marks.blend` instead of `--out`, move the named points into place in Blender, save, and run it again on that file.

The shapes come from ICT-FaceKit (MIT). Keep the license file that is saved next to your character.

## No face to try it on?

`Tools/Face/make_head.py` builds a plain test head from [ICT-FaceKit](https://github.com/USC-ICT/ICT-FaceKit) by the USC Institute for Creative Technologies (MIT). Keep the license file it saves next to the head. The plugin itself contains nothing from that kit.

## Limits

- It moves a face. Skin, eyes, hair and light still decide how real it looks.
- A MetaHuman needs the Post Process Anim Blueprint it comes with, `ABP_Face_PostProcess`, on its face mesh. The log says so if it is missing.
- When a body animation turns the head far away, the eyes hold on to the listener only as far as eyes can turn.
- Words work in English, Dutch, French, German, Spanish, Italian, Portuguese and Polish. For any other language leave them out: the lips then follow the sound alone, less precisely. [How well each one works](https://github.com/Zeus-Deus/afterform/blob/main/Content/Face/LIPS.md)
- The tongue does not move.
- `Speak` starts the sound after listening to it first, which takes a moment on long lines.

## C++ only

The parts do not need Unreal: `AFHear.h` (mouth shapes from sound), `AFLine.h` (word timing) and `AFPerformance.h` (everything the face does). `Tests/Shore/Talk.cpp` is a working example.

[How the lip timing was made, and its credits](https://github.com/Zeus-Deus/afterform/blob/main/Content/Face/LIPS.md)
