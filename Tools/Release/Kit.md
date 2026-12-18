# Afterform 0.8.0 · Unreal Engine 5.9

This is the **source plugin kit**, not the Waterline player. It includes an editable two-bone garment under `Examples/`, its exported surface and UV data, and no demo maps, actors or precompiled binaries.

1. Back up your C++ project and close its editor. Install the matching UE 5.9 toolchain.
2. From this directory, preview with `python3 Tools/Shore/install.py /path/to/Game.uproject cloth`. Add `--apply` when the list is right. Rebuild your project's Editor target.
3. Read [integration](Docs/Integration.md) and [garment setup](Docs/Garments.md). To change an example, edit a copy of `Examples/TideCape.blend` in Blender and run the exporter. Your wearer needs matching bind geometry and bones. The installer does not change your characters or import materials.

**Optional Blender panel:** Install `Afterform-Blender.zip` using Blender’s **Preferences → Add-ons → Install from Disk**. Open `Examples/Crew.blend`. Its 18 front edges are selected. Choose **Afterform → Make Opening on Copy** in the viewport sidebar, then **Export .afw**. To convert your own mesh, mark pins and select a collar-to-hem edge path first. [Step-by-step guide](Docs/Garments.md).

Other choices: `dynamics`, `hair`, `interaction`, `environment`, `core`, `extensions`. Request the layers you need in one invocation. `extensions` installs the project-owned provider registry; it does not add a solver or automatically add Core. You can also install manually.

[Body bindings](Plugins/AfterformDynamics/README.md) · [Credits and terms](Docs/Credits.md)
