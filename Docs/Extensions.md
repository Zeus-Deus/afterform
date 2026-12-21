# Project extensions

Afterform keeps the official modules stock and lets a game add a separate Unreal plugin. This is the supported extension path; do not edit `Plugins/Afterform*` to add project behavior.

## Runtime registration

Install the optional `extensions` layer when the game needs the registry:

```sh
python3 Tools/Shore/install.py /path/to/Game.uproject extensions --apply
```

In the project-owned plugin, implement `IAfterformExtensionProvider` and depend on `AfterformExtensions` plus only the Afterform modules you use. During world setup:

```cpp
auto* Registry = GetWorld()->GetSubsystem<UAfterformExtensionSubsystem>();
Registry->RegisterProvider(MyProvider);
```

The provider returns a unique `FAfterformExtensionDescriptor`:

- `Id` — 1–64 ASCII letters, digits, `_`, `.`, `:` or `-`.
- `Version` — positive project-owned API version.
- `Capabilities` — `contact`, `tissue`, `guides`, `fasteners`, `materials` or `water`.
- `Providers` — unique names owned by the project extension.

Call `AdvanceExtensions(Seconds)` exactly once from the project's explicit fixed-step clock. The registry does not tick automatically. Provider callbacks must not register, unregister or mutate the registry while a preflight or commit is running; perform lifecycle changes between fixed steps. All providers are preflighted with `CanAdvanceAfterformExtension`; a rejected step advances none of them and can be retried. The subsequent `AdvanceAfterformExtension` calls are commits and cannot reject. Call `ResetExtensions` or unregister during teardown. This ownership rule prevents a manual clock and an automatic component from double-stepping the same provider.

## Data-only handoff manifests

A project may mirror its runtime declarations under `.afterform/extensions/`. They are expectations for tooling and handoff, not executable registration. Validate them with:

```sh
python3 Tools/Afterform/extensions.py .afterform/extensions
```

Manifests are flat, UTF-8 JSON files with only `id`, `version`, `capabilities` and `providers`; there can be at most 32 files and each file is at most 64 KiB. Commands, paths, credentials and permission decisions do not belong in them.

The kit includes three manifest examples under `Examples/Extensions/`: `animal_fur.json`, `estuary.json` and `seat_pressure.json`. They are declarations only; the corresponding project plugin still owns the provider implementation.

## Examples of valid extensions

- `estuary`: project-specific current and wet-bank history. The `water` label is metadata, not a dependency, registration hook or permission. To supply data directly, implement `IAfterformWaterSource` in the project and pass the instance to `InitializeFlow`; the registry is not required. Never have the game and registry both advance the same state.
- `animal_fur`: guide providers for mane, tail, ears, whiskers or feathers, with authored animal rest pose, weights, collisions and materials.
- `seat_pressure`: a contact provider that converts a chair/seat hit into a bounded tissue load and separate garment compression signal.
- `custom_fastener`: a project closure not covered by the stock zipper, drawcord or tear mechanisms.

The contract does not automatically convert an arbitrary animal, Groom asset or character. The project still supplies compatible authoring data and owns its fixed-step behavior.
