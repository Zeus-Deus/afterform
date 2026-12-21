# Harbour · two game-owned plugins

Open **Dry dock** (`Demo/Harbour.html` in the companion ZIP). Drag the probe, reverse the current or run the five-second comparison. No server, engine or GPU setup is needed in a modern WebAssembly browser. The diagram is a separate renderer, not Unreal in a browser.

## Add to a UE 5.9 C++ project

Choose just the row you need. `MillRace` reads a surveyed river. `DockGear` can use *any* wet fraction. Neither requires a map, Epic Water, PlayRelay or an automatic tick.

| Game plugin | Stock layers for a fresh install | Supported here |
| --- | --- | --- |
| `DockGear` | `core extensions` | 0.8.0 and 0.9.0 |
| `MillRace` | `environment` (includes Core) | 0.9.0 |
| Both | `core extensions environment` | 0.9.0 |

1. Back up your game, including `Saved/AfterformInstall/`, and close the editor. From the trusted, extracted **Afterform-Kit**, preview `python3 Tools/Shore/install.py /path/to/Game.uproject core extensions environment`. For a new installation, repeat with `--apply` after reviewing the plan. Already installed? Check `--status` first; the kit's `Docs/Updates.md` covers managing existing installs.
2. Copy the chosen directories from `Harbour/Plugins/` to `Game/Plugins/` **beside** the stock modules. Enable each by name in your project's `Plugins` list. Add the module names you use to your game's `Build.cs` dependencies, then rebuild the Editor target. Preserve unrelated entries. The optional `.afterform/extensions/dock_gear.json` is a declaration for tools, not runtime registration.
3. Follow [the working game module](Tests/Proof.cpp) or [the wiring guide](Wiring.md). Your game supplies terrain, clock, contact and rendering. Change the game modules, not `Afterform*`.

**Updating:** the new kit can replace the managed modules without changing the game plugins. It cannot change code already loaded by a running editor. Rebuild, restart and test. [Run the isolated tests](Tests/README.md) to reproduce the install, upgrade, rollback and browser checks.
