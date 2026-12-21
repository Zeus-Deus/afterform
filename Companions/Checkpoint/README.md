# Checkpoint · rehearse an Afterform update

**Check the managed game and the copy your agent is building.** From this folder, run with Python 3.12+ on Linux. Pick an existing private scratch directory **outside** either game, or set `TMPDIR` to it.

```sh
python3 -IB checkpoint.py "$GAME" --copy "$BUILD_COPY" --scratch "$WORK"
```

`GAME` and `BUILD_COPY` point to `.uproject` files. Omit `--copy "$BUILD_COPY"` for a single project. The download includes the exact private 0.9.0 plugin ZIP. From the repository, add `--kit "$KIT_ZIP"` to point to that same archive. No Internet, Unreal installation, running process, or user account is needed. A different kit is refused; review a future release before updating the checksum pin.

## What the answer means

- **Current** means recorded stock source files match this specific kit, not the latest online release or loaded code.
- **Rehearsed** means the official installer updated and then rolled back a disposable source copy. It preserved the descriptor, project code, plugin code, settings in `Config/` and original receipt. No changes were made to the inputs. This is not a build or a gameplay test.
- **Copy differences** are counts of added, removed or changed files. A separate copy can have identical modules and different game edits. Preserve both sides before refreshing the copy. A `has_receipt` value reports file presence only, never validity. A working tree with no receipt is not a managed update target.
- **Blocked** means stop. Check the original installer's `--status --json` from the extracted trusted kit for private diagnostics. Recover the actual installation history including `Saved/AfterformInstall/` from backup when necessary. Do not invent a receipt. Do not use `--undo` for an upgrade.

For agent handoff, add `--json`. The output contains counts and stock names, not project paths, local filenames, code or logs. Schema 1: exit **0** = current or rehearsed, **2** = blocked or invalid arguments, **3** = inspect a legacy provider before updating, **4** = working copy differs. Check the exit status and `reason` for a block, or `next` otherwise. A successful rehearsal does **not** override `preserve_copy_edits`. A migration takes precedence over copy warnings. No exit code grants permission to apply changes.

For `invalid_arguments`, the installer never ran. Check `--help` and use `--copy` before the second project. Checkpoint does not accept `--apply` or other installer flags. With `--json`, even usage errors return one path-free `blocked` object on stdout; without it, a short usage error goes to stderr.

## If you decide to update

1. At a safe checkpoint, save and reconcile edits from every working copy. Back up the project including `Saved/AfterformInstall/`. Close the editor and stop builds and other writers. Extract the **trusted plugin kit** into a separate directory.
2. From `Afterform-Kit`, run `python3 Tools/Shore/install.py "$GAME" --status --json`, then `python3 Tools/Shore/install.py "$GAME" --update`. Only after approval repeat the second command with `--apply`. Use no layer names. Existing managed modules are selected from the receipt; project plugins stay separate.
3. Refresh the actual build tree, rebuild the Editor target, restart Unreal, verify providers in play and rebuild any packaged game. The agent can keep its conversation. A running binary does not pick up a source change. See `Docs/Updates.md` in the kit for migration and rollback.

**To roll back an update**, stop writers and back up again. From the trusted kit, preview with `python3 Tools/Shore/install.py "$GAME" --rollback`. Confirm the previous version and only then, with approval, repeat with `--apply`. This restores managed sources and the receipt, not binaries, game-side migrations or settings. Reconcile those edits separately, refresh the build tree and repeat the rebuild and verification above. `--undo` removes the original installation instead.

## Scope and trust

Use trusted, stable local trees. The kit is pinned to SHA-256 `7943778197899bc1542f981e54722833a68eb108ff0d40b6777cef0e051ca8bd`. Verify the download source independently. Only the original kit's **read-only status** sees the managed input directly. All commands with `--apply` run exclusively on a fresh scratch copy. The build copy is only read. No game code is executed.

The snapshot covers the selected descriptor, `Source`, `Config`, `Plugins`, `.afterform/extensions` and `Saved/AfterformInstall`. Source snapshots omit plugin build caches and ordinary game-plugin content. Assets, tools, generated binaries, saves elsewhere and engine plugins are **not** compared. Keep them separately. Only the managed project's declarations get the stock validator; it does not register them, inspect Blueprints, or check every C++ callback signature. The copy comparison checks **bytes**, not authored intent. Paths must be ordinary files/directories. Limits per snapshot: 16,384 files and 128 MiB. No live lock is taken: run again after any changes.

The temporary directory holds real project files and may include private settings. It is cleaned on normal exit; after a crash, inspect your private scratch area. Do not publish it. No telemetry is sent. To exercise the tests, supply the original release plugin ZIPs:

```sh
python3 -IB Tests/test_checkpoint.py --kit "$KIT_ZIP" --v7 "$KIT_07" --v8 "$KIT_08" -v
```
