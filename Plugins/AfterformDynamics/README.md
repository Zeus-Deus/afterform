# Afterform Dynamics 0.11.0 · Unreal Engine 5.9

A source-only runtime component for secondary motion on a **prepared** skeletal mesh. One shared model covers five region classes. A character can have many independent bindings, including separate left and right regions. No GPU inference service, Python, downloaded weights, or network connection is required at runtime.

## Connect your character

1. Copy the `AfterformDynamics` directory into `YourProject/Plugins/`. It should contain `AfterformDynamics.uplugin` and `Source/` directly. Enable the plugin in the project, close the editor and build the project's Editor target. For a Blueprint-only project, create a C++ class first to get a supported build target. For C++ calls, add `AfterformDynamics` to the calling module's dependency list.
2. In your DCC tool, paint a smooth weight mask for each mobile region, fading to zero at rigid attachments. For one region, author three morphs **on the same bind mesh** called e.g. `TissueBellyX`, `TissueBellyY`, `TissueBellyZ`. Move the masked area by a known distance, say 4 cm times the mask, along each positive *imported mesh* axis. Check axis signs after FBX conversion. Import morphs on the skeletal mesh and include them in the LODs you plan to use. Check both +1 and −1 for foldovers. Do not have an animation curve write the same names.
3. Add **Afterform Component** to the character. In **Bindings**, add an entry: Region `Belly`, Bone `spine` (or your skeleton's equivalent), Offset in the bone's local coordinates in cm, Morph Prefix `TissueBelly`, Morph Span Cm `4`. Set Size, Firmness, Support and Damping from 0 to 1. The sample app's mesh axes are X lateral, Y forward, Z up. For differently oriented characters, align the custom samples and authored axes or adapt the basis before applying the response.
4. On Begin Play call **Bind Mesh** with the correct skeletal component, then **Validate Bindings**. The component auto-selects the owner's first skeletal component if no mesh was supplied. Keep **Read Bones**, **Simulate** and **Neural** on for normal animation. Validation checks the actual bone names, distinct prefixes, positive spans and three morphs per entry; it cannot judge the painted weights. Call **Reset Motion** after a teleport, mesh or binding change. Bind again after replacing the target.
5. Play a walk, jump and landing. Use **Get Offset** for signed displacement of one region in rest-mesh axes (cm). Toggle **Neural** off for the separate coupled spring reference. Turn **Simulate** off to clear all dynamic morphs on the next tick. Keep the visual size sliders and physical parameters separate; this code does not deduce composition from sex, clothing, or a mesh file.

## A seat that follows the leg

**Quick setup:** in Blender, select the body and its tight clothing, then the armature, and run `Tools/Tissue/add_seat.py`. Export, import with morph targets on and normals computed, then:

```cpp
Dynamics->BindMesh(Character->GetMesh());
Dynamics->AddSeat(0.9f, 0.8f); // size, heavy swing
```

`AddSeat` finds the hip joints, binds the seat and the upper thighs on both sides, and returns false if a bone or morph is missing. Add Afterform Motion to the same character and its steps drive the tissue. For clothing on its own skeletal mesh, also call **Add Follower**. The rest of this section explains what the call sets up.

By default a region follows one bone, so a seat bound to the pelvis does not notice a leg lifting. Four optional fields change that:

- **Limb Bone** and **Limb Share**: the second bone the tissue hangs on, e.g. `thigh_l`, and how much of its motion counts. 0.35 is a good start for a seat.
- **Crease Morph**: one morph for the fold under the seat. It deepens as the leg goes back and opens slightly as it comes forward.
- **Stretch Morph**: one morph for the seat pulled long and flat by a raised leg.
- **Heavy**: adds the slow swing of heavier tissue. It grows with **Size**, so the same setting barely shows on a slim body. 0.6 is a good start; 0 keeps the original response.

`Tools/Tissue/seat_shapes.py` computes the crease, the stretch and the two weight masks from vertex positions alone. Run it on the body *and* on tight clothing, import the morphs under the same names on both meshes, then call **Add Follower** with the garment so it moves with the skin. The shapes are a starting point: check them at 25 degrees back and 50 and 95 degrees forward on your own mesh, and sculpt further where it needs it. They do not repair poor hip weights, and there is no collision between seat, thigh and hand.

## Feed an animation event from C++ or Blueprint

```cpp
#include "AfterformComponent.h"

// Dynamics is an existing UAfterformComponent* with bindings already configured.
void TryAfterform(USkeletalMeshComponent* Target, UAfterformComponent* Dynamics)
{
    if (!Target || !Dynamics) return;
    Dynamics->BindMesh(Target);
    if (!Dynamics->ValidateBindings()) return;
    Dynamics->AddRegionImpulse(0, FVector(0, 0, -12)); // world-space delta velocity, cm/s
}
```

`AddRegionImpulse` queues a bounded one-shot velocity change. `SetRegionPressure(index, acceleration)` holds a world-space acceleration in cm/s² until explicitly set to zero; `ClearRegionLoads()` clears queued input from every binding. Both calls return false for disabled dynamics, invalid indices or non-finite vectors. Map your own animation events to region indices. The component samples after the target, estimates smoothed acceleration and unrotates the drive into the bind basis. Its gravity term is relative to the upright rest shape.

For deterministic fixed-step poses, set `bReadBones = false`, supply `FAfterformSample` values in binding order to `Advance(dt, samples)`, then call `Apply()` before rendering. Positions are world-space cm. `RestToWorld` maps **rest mesh axes** to the current world orientation, not a local parent-relative joint quaternion. `ExternalAcceleration` is in the rest axes. The demo uses 1/120 s substeps. A gap above 125 ms or inconsistent sample count clears history. Use unit scale and a matching skeleton. Validate your own LOD transitions, extreme forms, collision and animation order.

## What the plugin does and does not include

- `AfterformNeural.h` / `AFNetwork.inl`: 8 → 40 → 40 → 18 network; its parameters predict three damped modes on each of three axes. The modal integrator, not the network alone, stores velocity and displacement. The synthetic training set is not human measurement data.
- `AfterformModel.h`: independent spring reference. `AfterformLoad.h`: bounded input accumulation. `AfterformContact.h`: optional point response for a surface hit, including normal and tangent motion. With `LocalContact::Grab`, the last argument to `step` is an optional signed grip command in cm: positive requests an outward pull, negative an inward press. It is not the measured displacement. These headers are testable without Unreal.
- The full **Afterform** project shows nine bindings in `Source/Afterform/LabPawn.cpp`. Its pointer projection, skinned picking proxy, wardrobe, camera, sample actors and contact shader are **application code**, not a universal plug-in. See `Interaction.cpp`, `ContactMesh.cpp`, `Tools/Lab/contact.py` and `Tools/Lab/skin.py` there. For another mesh regenerate the proxy or supply your own hit logic. A separate outfit needs compatible deformation or another garment solution; copying the component alone does not provide collision or automatic retargeting.

To repeat a gesture on a moving mesh, see `Source/Afterform/Repeat.cpp` in the full project. It stores a triangle and barycentric coordinates, expresses the drag in that triangle's frame, and replays the requested input rather than the result. It never assumes that the same triangle index exists on a different athlete.

This is a visual animation model for game development, not an anatomical, injury, or force predictor. Refit and validate the parameter range before using it with other rigs.
