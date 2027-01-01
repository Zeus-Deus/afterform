# Updating a managed Unreal project

For the browser SDK, download the new [release](https://github.com/Zeus-Deus/afterform/releases/tag/v0.12.0) tarball and run `npm install ./vendor/Afterform-0.12.0-Web.tgz` from your game after saving it in `vendor/`. Keep the tarball with `package.json` and the lockfile. For a manual install, replace the entire extracted `Afterform-Web/` folder. Rebuild, refresh offline caches and keep the previous files for rollback. For C++20, replace the `Afterform-Portable/` folder and recompile. Neither uses the Unreal installer.

Use a **fresh, trusted, complete plugin kit** outside the game. Keep project code in `Source/` or a separate [provider plugin](Extensions.md), not in the stock modules. Back up the project **including `Saved/AfterformInstall/`**; Unreal cleanups and source control often omit `Saved`.

From the new kit root, with the editor, builds and other writers stopped:

```sh
python3 Tools/Shore/install.py /path/to/Game.uproject --status
python3 Tools/Shore/install.py /path/to/Game.uproject --update
python3 Tools/Shore/install.py /path/to/Game.uproject --update --apply
```

The version compared is **the kit you are running**, not a network lookup. Check the published checksum before extracting the release archive. The plugin kit requires `Plugins/Afterform-SHA256.json` for installation, status and updates, even for one layer. It detects damaged or missing module files; it does not authenticate the publisher. If it is missing, extract a fresh kit. Only the full Afterform source project (checkout or source archive with `Afterform.uproject`) can run without this inventory.

Only `--apply` writes. Supply no layer names. The manifest selects the original managed set; other plugins (including a separate engine water adapter), game code and the **exact `.uproject` bytes** stay untouched. Each managed reference must still be enabled exactly once. Rebuild the project's **Editor** target, restart, test your providers, and rebuild any packaged game. Do not rely on Live Coding or hot reload.

For automation, `--status --json` reports installed and kit versions, managed plugins, descriptor changes, rollback version and `legacy_providers` paths.

- `current` means the managed plugins match this kit. It does **not** mean your providers will build. Check `legacy_providers` even after an acknowledged update.
- `update_available` is the only status to consider for an automated update.
- `migration_required` means a newer kit is available but a legacy callback was detected. Never auto-acknowledge a migration.
- `blocked` includes a reason and exits nonzero.

## Including both native hand headers

When both `AFPressure.h` and `AFHand.h` are visible, write `af::PressureHand` for contact pads and `af::RiggedHand` for finger joints. The old `af::Hand` remains available with either header alone. Blueprint functions are unchanged.

## Older providers

The official v0.7.0 release did not include `AfterformExtensions`. Public v0.8 already uses the current two-phase API. If you built a provider against an early development tree, replace its `bool AdvanceAfterformExtension_Implementation(float Seconds)` override with:

```cpp
bool CanAdvanceAfterformExtension_Implementation(float Seconds) const override;
void AdvanceAfterformExtension_Implementation(float Seconds) override;
```

Move all rejection checks into the side-effect-free preflight. Commit once, without returning a result. Update both declaration and definition. The installer checks common C++ signatures in game and project-plugin sources, not Blueprints, symlinked code or every macro. Review these separately.

A detected old callback blocks applying an update unless you deliberately pass `--ack-legacy-provider`. This accepts a potential build break for **one invocation**. It neither edits your provider nor suppresses future warnings. The file stays listed until the old signature is gone.

## Testing a release

Run `python3 Tests/Shore/test_update_layers.py` for local fault and rollback checks. To replay a real version change, run `python3 Tests/Shore/test_update_release.py /path/to/Afterform-0.11.0-Plugins.zip` from the new kit. The optional test accepts only the checksum-pinned original 0.7.0, 0.8.0, 0.9.0, 0.10.0 and 0.11.0 plugin archives. It runs their original installers **on temporary projects only**, adds a local plugin and edits the descriptor, then checks the new updater and exact rollback. No game path or download is needed.

## Recovery

```sh
python3 Tools/Shore/install.py /path/to/Game.uproject --rollback
python3 Tools/Shore/install.py /path/to/Game.uproject --rollback --apply
```

Updates and rollbacks stage and verify source files, archive displaced folders (including generated files) under `Saved/AfterformInstall/update-…`, and restore the old folders and receipt on ordinary swap errors. Rollback uses the verified previous receipt and sources, not old binaries. Revert any **project-side** API changes separately and rebuild. `--undo` instead removes the original installation and restores its descriptor; it refuses subsequent descriptor edits. Both recovery commands use local records, not the kit inventory.

Manual copy, missing records, modified sources, mixed versions or a damaged backup? Stop. Restore a matching clean installation and its records from backup, or compare with the original release and merge manually in a disposable copy. Never fabricate a manifest. For a fresh managed install, move the manually installed folders out of the project after preserving local changes, then follow [Integration](Integration.md). An interrupted process can leave an `updating` marker; confirm no writer is running and recover the matched folders and receipt before clearing it.
