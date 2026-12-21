# Game-side wiring

**MillRace** answers a question: what water is here? **DockGear** keeps a history: how much water has a material taken on? One can be replaced without inheriting the other. The demo uses a steady channel and two example material curves, not a flood forecast or calibrated textile measurements.

## Unreal

The game needs a UE 5.9 C++ project. With both example plugins copied into `Plugins/`, append these two objects inside the existing `Plugins` list in the `.uproject` (merge by name, never duplicate or replace that list):

```json
[
  {"Name": "MillRace", "Enabled": true},
  {"Name": "DockGear", "Enabled": true}
]
```

In the gameplay module’s `Build.cs`, for use from `.cpp` files:

```csharp
PrivateDependencyModuleNames.AddRange(new[] {
    "AfterformCore", "AfterformEnvironment", "AfterformExtensions", "MillRace", "DockGear"
});
```

Omit unrelated modules for a single-plugin setup. If you expose a module in public headers, declare that dependency publicly. Do not copy the host fixture’s primary game module over an existing game.

Use actor-owned components, or keep strong `UPROPERTY` references for as long as you sample them. The world registry does not discover a plugin merely because it is enabled. Run the calls on the game thread, outside another dispatch. Here `Source`, `Flow` and `Gear` are existing `UMillRaceSourceComponent`, `UAfterformFlowComponent` and `UDockExposureComponent` pointers.

```cpp
#include "MillRaceSourceComponent.h"
#include "DockExposureComponent.h"

// Setup once, not every frame. World centimetres; A and B are water-level centres.
const FVector A(0,0,0), B(0,1000,-10);
FAfterformFlowSetup Setup;
Setup.Origin = A;
Setup.Wakes = EAfterformWakes::Off;
auto* Registry = GetWorld()->GetSubsystem<UAfterformExtensionSubsystem>();
if (!Registry || !Source->SetSurvey(A, B, 200, 100, 60, 40, 1.2f)
    || !Flow->InitializeFlow(Setup, Source) || !Registry->RegisterProvider(Gear))
    return; // Stay out of the running state. Handle setup failures in your game.
```

`SetSurvey` receives upstream/downstream **half-widths** then centre depths in cm, and signed discharge in m³/s. It rebases double positions before using local floats. The steady surface is a bounded approximation between sections. An invalid replacement leaves the current survey intact. Positive flow runs A → B. The game can reverse the current between steps by setting `-1.2f` without replacing the `Flow` component. `Dry` includes a bank. `Unknown` is missing coverage; do not silently dry a wet object there. A water column still exists above its surface and below its bed.

```cpp
// One owner, explicit 60 Hz. This example needs a steady query only, not a wake solver.
// ProbeCm is the measurement point. StepId starts at 0 and increases after success.
const auto Load = Flow->Pontoon(ProbeCm, 10.f, FVector::ZeroVector, ProbeCm);
if (!Load.bKnown || !Gear->StageExposure(StepId, Load.ImmersedFraction, 200.f))
    return;
if (!Registry->AdvanceExtensions(1.f / 60.f)) {
    Gear->DiscardExposure(); // Or keep it and retry dispatch, without staging it twice.
    return;
}
++StepId;
const FDockGearReading Reading = Gear->ReadGear();
// Use Reading.Cotton or Reading.Shell as a material parameter in your own game.
```

Only one rack may own `dock_gear` / `dock.weathering` in a world. Reject duplicate IDs. Stage all cooperating providers first, then call `AdvanceExtensions` once per world step. The explicit `DiscardExposure` abandons this rack’s pending input, not any other provider's. Reset or unregister at teardown. If an earlier provider rejects, no provider should commit. Neither component opts into automatic ticking.

For time-varying water or disturbances, advance `Flow` exactly once per accepted water step. It has a **separate** clock and is not included in the registry transaction. If a later system refuses, retain the successful water result rather than injecting the same hit again. [Proof.cpp](Tests/Proof.cpp) exercises unknown coverage, retry, a ring wake, reverse flow, and a combined case with one explicit step per subsystem. The first 120 steps fully immerse the probe, followed by 180 dry steps at 200 cm/s air speed. The load multipliers are ratios, not weights in kg.

## Portable game

`Public/MillChannel.h` and `Public/DockExposure.h` inside the respective plugin modules have no Unreal dependency. Their inputs and storage belong to the game. The sample [reactor](Web/Probe.cpp) compiles them and the stock force and sorption headers to WebAssembly. The [browser controller](Web/Experiment.js) owns inputs and the clock; the [illustration](Web/Survey.js) never ticks the simulation. The moving ribbons indicate flow, not tracked particles. To replace the view, keep the same explicit steps and implement a new renderer. To replace the physics, keep the units, wet/dry/unknown distinction and tests.

The downloadable water module in the separate Web kit exposes the coastal `createShoal` API. The river example uses its own small reactor because it includes native **game-owned** C++ code. Neither is an export of an Unreal scene.
