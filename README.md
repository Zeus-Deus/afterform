# Afterform

![A runner on the indoor track in Afterform](Docs/Preview.jpg)

Modular physics for **Unreal Engine 5.9**. Add water to a world, or contact, cloth, hair and secondary motion to prepared characters. Choose the layers you need.

## Run the sample

1. Install UE 5.9 and its C++ toolchain. Clone this repo or extract the source ZIP.
2. Build **AfterformEditor**. On Linux, run `UE_ROOT=/path/to/UE_5.9 bash Tools/build.sh` from the project folder.
3. Open `Afterform.uproject`, then play `L_Gallery` in a standalone window. Press **F7** for Shoal or **F10** for Waterline.

In Shoal, click the water and press **V** to cycle cameras. In Waterline, select **Tie**, drag an orange cord sideways, then grab the loose hem. **C** switches Mira to the example cape. Select **Pool exit** and press **B** to compare animation only with live simulation.

## Use it in another C++ project

Close the editor. Preview a cloth-only install, then repeat with `--apply` and rebuild your Editor target:

```sh
python3 Tools/Shore/install.py /path/to/Game.uproject cloth
```

This selects `AfterformCloth` and `AfterformCore`. [Prepare a garment](Docs/Garments.md), [choose other layers](Docs/Integration.md), or add a project-owned provider through [Afterform Extensions](Docs/Extensions.md). For body motion alone, use [AfterformDynamics](Plugins/AfterformDynamics/README.md). [AfterformMotion](Plugins/AfterformMotion/README.md) makes characters walk instead of glide, [AfterformFace](Plugins/AfterformFace/README.md) makes them talk and look at you. Both are previews.

For water alone, substitute `environment` for `cloth`. See [water and the browser examples](Docs/Hydro.md) and [safe updates](Docs/Updates.md).

[Shoal and film export](Docs/Shoal.md) · [Waterline controls](Docs/Waterline.md) · [Movement Lab](Docs/Manual.md) · [Credits and asset terms](Docs/Credits.md)

---

AfterformFace's optional test head, and the optional tool that adds face shapes to a character, use the expression shapes of [ICT-FaceKit](https://github.com/USC-ICT/ICT-FaceKit), © 2020 USC Institute for Creative Technologies ([MIT](Docs/Notices/ICT-FaceKit.txt)). Nothing else here uses it.
