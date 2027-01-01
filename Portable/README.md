# Afterform · C++20

Use the simulation without Unreal, JavaScript, an editor or a renderer. This is a header library, not a Unity or Godot plugin. The samples use a little-endian host, ordinary IEEE floating point and C++20. Don't compile the solvers with fast-math. All loops, rendering, asset setup and collision geometry belong to your game.

## Run the kit

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel 4
ctest --test-dir build --output-on-failure
```

In the full source repository, use `-S Portable` in the first command instead. `Example.cpp` drives water, a body load and guides from one fixed clock and tests the provider lifecycle. The other executables are independent working examples.

## Add to a game

Extract as `vendor/Afterform`, then add these lines to your CMake project, replacing `MyGame` with your target:

```cmake
add_subdirectory(vendor/Afterform)
target_link_libraries(MyGame PRIVATE Afterform::Afterform)
```

Without CMake, put `Include` on your C++20 include path and keep the `.inl` file with the headers. No runtime library to install. Example:

```cpp
#include "AFSea.h"
#include "AFHydroForces.h"
af::hydro::Sea sea;
if (!sea.configure({}, {}, 200, {})) return false;
const auto water = sea({0, 0, 0}, 0.0);
const auto lift = af::hydro::sphereLoad(water, {}, 10, {}, {}).forceN.z;
```

The native coordinate frame is +X forward, +Y right, +Z up. Native distances are **centimetres**, time seconds, forces N and torque N·m. The shallow-water grid itself is metric, and several APIs explicitly name other units. Convert at the boundary. Web uses metres. Skeletal inputs, contact pads, shape names and wetness response are game assets and choices. A point, a guide or a hand pose doesn't draw anything on its own.

| Need | First example |
| --- | --- |
| Fixed clocks, optional synchronous providers | `Example.cpp`, `AFExtensions.h` |
| Budgets and priorities | `Tests/Shore/Governor.cpp` |
| Planted steps, hands, learned walks and dance | `Tests/Shore/Gait.cpp`, `Hand.cpp`, `Style.cpp`, `Dance.cpp` |
| Audio, words and expression weights | `Tests/Shore/Talk.cpp` |
| Tissue, spring, fold and grabs | `Tests/FoldTest.cpp`, `ContactTest.cpp`, `LoadTest.cpp`, `ModalTest.cpp` |
| Free-hanging capes, skirts and cowls | `Tests/Shore/Drape.cpp` |
| Finger contacts, hair and cloth | `Tests/Shore/Pressure.cpp`, `Guides.cpp`, `Cloth.cpp`, `Drawcord.cpp` |
| Water, currents, wakes, spray and buoyancy | `Tests/Shore/Water*.cpp`, `Shallows.cpp` |

Use `af::RiggedHand` for finger bones and `af::PressureHand` for collision pads. The old `af::Hand` remains available when including just one hand header. Don't mix frame owners. A provider's `canAdvance` must only read; `advance` commits synchronously without rejection, exception or teardown. Register one shared object per provider, never let it own its own registry, and remove it before tearing the game down.

The data notices do not license Afterform’s own code. No separate open-source licence for that code is included. Check permission before redistribution.

Keep the notices in `Content/Motion/WALKS.md` and `Content/Face/LIPS.md` with the learned weights. Only the examples using those data need them. No original recordings or character models are included. Mesh authoring tools, Unreal materials, camera and the sample rooms are separate from these solvers. This is game animation, not a measurement of anatomy, impacts or vessel safety.
