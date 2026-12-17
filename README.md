# Afterform

![A runner on the indoor track in Afterform](Docs/Preview.jpg)

Afterform is an Unreal Engine 5.9 sample for testing secondary motion on animated characters. Adjust firmness and damping, then replay the same gesture to compare the results.

## Run the sample

1. Install Unreal Engine 5.9 with its C++ toolchain. Clone this repo or extract the ZIP.
2. Build the **AfterformEditor** target. On Linux, run `UE_ROOT=/path/to/UE_5.9 bash Tools/build.sh` from the project folder.
3. Open `Afterform.uproject` in Unreal Editor and press **Play** in `L_Gallery`. The plugin is already enabled.

Move with **WASD** or the arrow keys. Right-drag to orbit. Press **G**, left-drag an arm, then release. Change **Firmness** and press **Enter** to repeat. **H** shows the controls.

## Use the plugin in your project

Copy [AfterformDynamics](Plugins/AfterformDynamics) into your C++ project's `Plugins/` folder, enable it and rebuild. [Set up the mesh and morph targets](Plugins/AfterformDynamics/README.md) before adding the component.

[Full guide](Docs/Manual.md) · [Credits and asset terms](Docs/Credits.md)
