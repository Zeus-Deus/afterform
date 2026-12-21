# Afterform Extensions

`AfterformExtensions` is an optional runtime plugin for project-owned behavior. It does not modify or tick the official Afterform solvers.

## Contract

Keep the official Afterform plugins stock. Add a separate project plugin that implements `IAfterformExtensionProvider` and depends only on the public modules it uses. Register the provider with the world-local `UAfterformExtensionSubsystem` during the owning project's setup, then call `AdvanceExtensions(Seconds)` exactly once from that project's fixed-step clock. The registry has no automatic tick, so manual-clock and automatic components cannot silently double-step through this contract.

Each provider declares a bounded descriptor:

- `Id`: unique ASCII token, 1–64 characters.
- `Version`: positive int32 owned by the project extension.
- `Capabilities`: one or more of `contact`, `tissue`, `guides`, `fasteners`, `materials`, `water`.
- `Providers`: unique project-owned provider names.

The runtime descriptor is data-only. It contains no commands, paths, credentials or authority decisions. Duplicate IDs and provider names are rejected. `CanAdvanceAfterformExtension(Seconds)` is a pure preflight; if any provider rejects, no provider advances. After all preflights pass, the registry commits every provider with `AdvanceAfterformExtension(Seconds)`, which cannot reject. A rejected fixed step is therefore safe to retry without double-stepping an earlier provider.

Callbacks run synchronously. Do not destroy a participant during dispatch. A nested advance, registration or removal is rejected; a nested reset does nothing. Finish the batch before changing the registry.

## Manifest

Projects may keep matching declarations under `.afterform/extensions/`. They are optional expectations for tooling and handoff; they do not register runtime code. Validate them before sharing the project:

```sh
python3 Tools/Afterform/extensions.py .afterform/extensions
```

A manifest is a flat UTF-8 JSON file of at most 64 KiB:

```json
{
  "id": "animal_fur",
  "version": 1,
  "capabilities": ["guides", "contact"],
  "providers": ["quadruped_fur", "tail_contact"]
}
```

The directory accepts at most 32 JSON files. IDs and provider names must be unique across the directory. The manifest is not a permission grant and is never imported as executable code.

## Domains

This contract supports animal, object-contact and project-specific extensions without claiming automatic conversion. An animal extension still needs an authored skeleton/rest pose, guide groups, weights, collision shapes, materials and region mapping. An object-contact extension should convert its engine hit into an explicit Afterform load and keep tissue, garment compression and recovery as separate signals.
