# Connect a project to Afterform · 0.11.0

For a **browser** project, use the [JavaScript and TypeScript SDK](https://github.com/Zeus-Deus/afterform/tree/v0.11.0/Web). For another C++20 host, see [Portable](https://github.com/Zeus-Deus/afterform/tree/v0.11.0/Portable). Those are separate downloads. The instructions below are for **Unreal Engine 5.9**.

The optional `AfterformExtensions` plugin provides a formal project-owned extension contract. Keep the official modules stock, register custom providers in a separate game plugin, and use one explicit fixed-step owner. See [Extensions](Extensions.md).

The sample project enables all nine modules. **A consumer does not need the sample.** Use a UE 5.9 C++ project, or add a C++ class to a Blueprint-only project to get build targets. Linux x86-64 is the tested platform. No editor Python, training framework or inference service is required at runtime.

For waves, run-up, moisture, local wakes and buoyancy, see [water](Hydro.md). For an existing managed install, use [status, update or rollback](Updates.md), not a second install.

## Install only the layers you need

Back up your project. Close Unreal Editor. From the source or kit root:

```sh
python3 Tools/Shore/install.py /path/to/Game.uproject cloth interaction
python3 Tools/Shore/install.py /path/to/Game.uproject cloth interaction --apply
```

The first command only previews. The second copies the selected sources, adds plugin references and checks the copies. **Choose the set in one invocation.** If the project descriptor or plugin sources have not since changed, `python3 Tools/Shore/install.py /path/to/Game.uproject --undo --apply` restores the previous descriptor and moves the installed folders into `Saved/AfterformInstall/`. Keep that backup until setup is complete. A conflict is a reason to merge manually, not delete the working folder.

Alternatively, copy just the named `Plugins/Afterform…` directories (including each `.uplugin` and `Source/`), enable them, then rebuild the project's **Editor** target. For C++ calls add the module names you use to your calling module's `Build.cs`. Keep asset references on your actor or asset manager so the cooker can see them.

| Installer name | Module | Dependency beyond UE | Add or call |
| --- | --- | --- | --- |
| `cloth` | AfterformCloth | Core; UE Procedural Mesh Component | Afterform Garment → `Fit` |
| `dynamics` | AfterformDynamics | Standalone | Afterform Component → `BindMesh` |
| `hair` | AfterformHair | Core | Afterform Guide → `SetGuides` |
| `interaction` | AfterformInteraction | Core | `FingerContacts` or `PressureOffset` |
| `motion` | AfterformMotion | Core | Afterform Motion component on a character |
| `face` | AfterformFace | Core | Afterform Face component → `Speak`; see [its guide](../Plugins/AfterformFace/README.md) |
| `environment` | AfterformEnvironment | Core | Afterform Flow → `InitializeFlow`, `AdvanceFlow`, `ReadWater`, `Pontoon`; older Afterform Water remains available |
| `core` | AfterformCore | Standalone | `ChooseQuality`, `AssignBudget` or a group budget component |
| `extensions` | AfterformExtensions | Standalone | `UAfterformExtensionSubsystem` / `IAfterformExtensionProvider` |

**Core** in the dependency column means AfterformCore. It is installed automatically when required. Dynamics does not depend on it. No optional module needs the other optional solvers. Waterline's room, models, materials, hand graphics and UI are sample content, not plugin dependencies.

## A first garment

See [Garments](Garments.md) for the Blender exporter, physical seams and the complete clothing workflow. Set the surface and optional trim materials on the component; use the wearer's skeletal mesh, not a simultaneous second cloth solver on the same vertices. Keep a separate fitted underlayer where needed. Turning on a module does not turn a texture into a movable panel or generate a character rig.

## Contacts and feedback

Use world centimetres and seconds. `FAfterformCollider` is a capsule with `Start`, `End`, `RadiusCm`; equal endpoints make a sphere. At most 32 valid shapes are copied per input list. Supply the current pose, then update contacts once per simulation tick. Use `Contacts` for limbs and `PressurePads` for one-sided pressing tools. Do not feed the same tool through both. The five pads from `FingerContacts` are a starting approximation; replace them with tracked joints if available.

For cloth → body feedback, paint the receiving region on the garment. `RegionResponse(i)` is a **summed projection correction** in world space, not a calibrated force. Sample it after cloth motion, apply your own gain, smoothing and cap, and send the resulting acceleration to `SetRegionPressure(i, acceleration)` on a prepared Dynamics component for the **next** step. Clear the pressure when the interaction ends or a layer sleeps. Do not also apply a direct hit for the same press. If the underlying deformation uses morphs, provide the changed contact plane or colliders back to the garment; a skeleton alone does not include arbitrary morph displacements. The sample implements this loop explicitly. See [Dynamics](../Plugins/AfterformDynamics/README.md) for binding, impulse and region setup.

## Hair and water

- **Hair:** provide equal-length groups of rest points in world space, root first. `SetGuides` binds them. Call `AdvanceGuides` with the animated rest curves and frame delta, and use `SampleGuide(index, fraction)` to drive your own renderer. Supply wetness, immersion, wind and optional colliders. This does not turn an arbitrary Groom asset into a dynamic hairstyle. Avoid simulating the same strands twice.
- **Environment (legacy component):** the wake is a local height field, not a fluid-volume solver. Set the center and height. For each crossing, call `DisturbSurface(previous, current, radii, seconds)` with the previous and current world positions and horizontal radii in centimetres. Add discrete impacts with `Impact`, then advance once per step. Sample `SurfaceAt` and `FoamAt` to drive height and a short-lived aeration mask on your own water surface. The sample adds falling drops and deck shading separately. `UpdateMoisture` takes the previous value, position, surface type and elapsed seconds. Wetness can drive other materials and hair. Cloth also accepts `SetWaterline` directly, without installing Environment.

## Bound the cost

`ChooseQuality` applies a distance ceiling. `AssignBudget` distributes relative work units by priority then distance. A group can instead call `PlanFrame` once per frame with a target and the previous measured cost in milliseconds. Use one request per subject in stable order. Feature bits: cloth 1, guides 2, water 4, tissue 8, touch 16. The planner **returns** tiers; the caller applies them. Work units are not measured frame times.

| Tier | Cloth interval | Iterations | Sample guides | Self-separation |
| --- | ---: | ---: | ---: | --- |
| Hero | 1/120 s | 5 | 16 | on |
| Balanced | 1/60 s | 3 | 9 | on |
| Lite | 1/30 s | 2 | 4 | off |
| Dormant | none | 0 | 0 | off |

Use `SetQualityLevel` on the garment, supply the matching number of rest guides yourself, and stop advancing unused explicit-clock systems. Dormant keeps the garment visible and follows the wearer with zero cloth solver iterations, but still performs presentation/skinning work. Use `EnableMotion(false)` when you intentionally want to hide and stop the dynamic surface. Waking rebases to the current pose without repairing a broken seam. A disabled solver is not the same as removing a plugin or its assets. The body component has its own simulation switch.
