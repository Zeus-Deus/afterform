# Afterform

![A runner on the indoor track in Afterform](Docs/Preview.jpg)

Modular character physics for **Unreal Engine 5.9**. Add secondary motion, cloth, hair, contact and wetness to prepared characters. Use the plugins separately or try them together in the sample.

## Run the sample

1. Install UE 5.9 and its C++ toolchain. Clone this repo or extract the source ZIP.
2. Build **AfterformEditor**. On Linux, run `UE_ROOT=/path/to/UE_5.9 bash Tools/build.sh` from the project folder.
3. Open `Afterform.uproject`, then play `L_Gallery` in a standalone window. Press **F10** for Waterline.

Select **Tie**, drag an orange cord sideways, then grab the loose hem. **C** switches Mira to the example cape. Select **Pool exit** and press **B** to compare animation only with live simulation.

## Use it in another C++ project

Close the editor. Preview a cloth-only install, then repeat with `--apply` and rebuild your Editor target:

```sh
python3 Tools/Shore/install.py /path/to/Game.uproject cloth
```

This selects `AfterformCloth` and `AfterformCore`. [Prepare a garment](Docs/Garments.md), [choose other layers](Docs/Integration.md), or add a project-owned provider through [Afterform Extensions](Docs/Extensions.md). For body motion alone, use [AfterformDynamics](Plugins/AfterformDynamics/README.md).

[Waterline controls](Docs/Waterline.md) · [Movement Lab](Docs/Manual.md) · [Credits and asset terms](Docs/Credits.md)
