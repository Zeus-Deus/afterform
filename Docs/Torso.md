# Afterform · torso study 01

In the full UE 5.9 project, open `/Game/Studio/L_Torso` and press **Play** for the three-quarter study camera. On Linux, run `bash Tools/view.sh` with `AF_MAP=/Game/Studio/L_Torso` (after `bash Tools/build.sh`). The original study is kept separate from the interactive laboratory; no gameplay pawn, body simulation or clothing controls are active on that map.

## Change the form

Open `Content/Study/SK_Torso` in the Skeletal Mesh Editor. Under **Window → Morph Target Preview** set the preview weights manually. Reset other sliders to zero before comparing full presets. Preview weights are not saved to the level.

| Shape | Compact | Pectoral | Adipose |
|---|---:|---:|---:|
| Reference silhouette | 0 | 0 | 0 |
| Compact | 1 | 0 | 0 |
| Broad, muscular contour | 0 | 1 | 0 |
| Fuller, softer contour | 0 | 0 | 1 |

Use intermediate weights to blend; keep their sum ≤ 1. In a Blueprint, call **Set Morph Target** on the skeletal mesh component with those names. This is a sculpt study, not a reconstruction of another artist’s mesh. The comparison sheet is a Blender render.

## What the asset contains

- `Content/Studio/L_Torso`: three movable lights, dark backdrop, camera and the reference rest shape. The mesh faces +Y in Unreal; dimensions are in cm.
- `SourceArt/Torso.blend`: editable procedural sculpture, masks, shape keys and studio. `SourceArt/SK_Torso.fbx`: skinned interchange asset. Armature: root → spine → thorax.
- Vertex colors are normalized region weights: red and green isolate opposite chest regions, blue is the complement. The colors mark candidate mobile regions; they are **not** measured stiffness, mass or tissue composition.

This study has no soft-body solver or trained model. The shape coordinates describe rest geometry only. Future materials, anatomical attachments, damping, muscle activation and external support should not be inferred from sex or from these morph sliders. Validate the same movement across multiple profiles and body shapes, including unseen intermediate shapes.

## Rebuild in a disposable copy

The generation scripts replace assets. Run from this directory with Blender 5.3 and Unreal Editor 5.9 installed. For a fresh build start with an empty Content folder. The optional preview generator uses Pillow, NumPy and fontconfig.

```sh
blender -b --factory-startup --python-exit-code 1 --python Tools/sculpt.py
bash Tools/ue.sh import_mesh
bash Tools/ue.sh studio
bash Tools/ue.sh verify
python Tools/preview.py
```

`verify` reopens the saved map and checks camera activation, material, skeleton, region colors, scale and setting/reading back each morph weight. The shape generator reports non-adjacent surface intersections at the four endpoints. It does not certify every possible blend or physical behavior.
