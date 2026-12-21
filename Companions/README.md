# Game-owned examples

These are independent clients of Afterform. They are **not** installed by the stock installer, enabled in `Afterform.uproject`, or included in the 0.9.0 source archive. Build one without the other. The companion downloads include built demos; this directory keeps the editable sources and tests only.

| If your game needs… | Start here | Keep in your project |
| --- | --- | --- |
| A bounded river with a reversible current | [MillRace](Harbour/Wiring.md) | Survey, coverage, coordinate origin and discharge |
| A reaction that remembers contact | [DockGear](Harbour/README.md) | Input staging, material choice, animation and visuals |
| Buoyancy over your own JavaScript water | [Keel](Keel/README.md) | Water callback, moving cargo, rigid body and drawing |
| A CPU budget before entering a scene | [Water budget](WaterBudget/README.md) | Allowance, maximum detail and no-fit behaviour |
| A preview of an upgrade, including a separate build copy | [Checkpoint](Checkpoint/README.md) | Your project, installation receipt and working copies |

## Try one

For the river and drying demo, use the extracted Afterform plugin kit (`KIT`) and WASI SDK 35 (`WASI`). From the repository root, choose a **new output directory outside this tree**:

```sh
python3 -IB Companions/Harbour/Tests/test_native.py --kit "$KIT"
python3 -IB Companions/Harbour/Web/build.py --kit "$KIT" --sdk "$WASI" --out ../DryDock
```

Open `../DryDock/Harbour.html`. Reverse the current or run the five-second test. The browser and Unreal use the same portable C++ for the channel and material response. [UE wiring](Harbour/Wiring.md) · [Installed-kit and browser tests](Harbour/Tests/README.md)

For the ferry, use the same `KIT` and `WASI`:

```sh
python3 -IB Companions/Keel/build.py --kit "$KIT" --sdk "$WASI" --out ../Ferry
node Companions/Keel/Tests/test_tender.mjs ../Ferry
```

Open `../Ferry/Keel.html`. Drag the crate, then try **Swell**. Your game can import just `AfterformKeel.mjs` and supply a water callback. [Types and usage](Keel/README.md) · [Verification](Keel/Tests/README.md)

For the performance example, use the **separate Web kit** (`WEB`):

```sh
node Companions/WaterBudget/Tests/test_budget.mjs "$WEB/AfterformWater.mjs"
python3 -IB Companions/WaterBudget/build.py "$WEB" ../WaterBudget
```

Open `../WaterBudget/WaterBudget.html`. Measure the target device, not a live game world. Timings cover water and probes, not drawing or whole-game FPS.

## Update without a fork

Keep project plugins beside `Afterform*`, never inside them. Use a direct read-only source for a water query; use the [optional registry](../Docs/Extensions.md) only to coordinate providers. Give each simulation one time owner. Stage inputs before a batch, advance once, then let renderers read the result. A missing tile is not a dry bank.

If an agent is building a different copy, use [Checkpoint](Checkpoint/README.md) to compare the sources and rehearse the update and rollback on a temporary copy. It never replaces your project, and it cannot tell you what is loaded in a running process.

Use the new kit to [preview and apply updates](../Docs/Updates.md) at a checkpoint. Preserve the project and receipt, build the changed native code, relaunch, and run your own behaviour test. DockGear was tested through 0.8.0 → 0.9.0 → 0.8.0. MillRace needs the new water interface. The UE tests pin exact kit checksums; review a new version before changing those pins.
