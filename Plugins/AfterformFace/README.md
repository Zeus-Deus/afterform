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
| `Mood` | Joy, anger, sadness, fear, surprise and disgust, in any mix |
| `Listener`, `Attention` | Whom the eyes are on, and how firmly. Empty means the player's camera |
| `Glance`, `Flinch` | Look at something for a moment, or startle |
| `Gain` | Strength per shape, for a face whose brows or lids move too little |
| `FrontYaw` | Only for a face without eye bones that does not look where its actor's arrow points |
| `NearDistance`, `FarDistance` | Beyond the first only mouth and lids move. Beyond the second the face rests |

## No face to try it on?

`Tools/Face/make_head.py` builds a plain test head from [ICT-FaceKit](https://github.com/USC-ICT/ICT-FaceKit) by the USC Institute for Creative Technologies (MIT). Keep the license file it saves next to the head. The plugin itself contains nothing from that kit.

## Limits

- It moves a face. Skin, eyes, hair and light still decide how real it looks.
- A MetaHuman needs the Post Process Anim Blueprint it comes with, `ABP_Face_PostProcess`, on its face mesh. The log says so if it is missing.
- When a body animation turns the head far away, the eyes hold on to the listener only as far as eyes can turn.
- The word timing is for English. Without words, any language works, less precisely.
- The tongue does not move.
- `Speak` starts the sound after listening to it first, which takes a moment on long lines.

## C++ only

The parts do not need Unreal: `AFHear.h` (mouth shapes from sound), `AFLine.h` (word timing) and `AFPerformance.h` (everything the face does). `Tests/Shore/Talk.cpp` is a working example.

[How the lip timing was made, and its credits](https://github.com/Zeus-Deus/afterform/blob/main/Content/Face/LIPS.md)
