# Reproduce the checks

Use the `Harbour` folder as the working directory. `KIT` is the extracted H `Afterform-Kit` folder. `CURRENT` points to the original H preview plugin ZIP, not the Web ZIP. `PREVIOUS` points to the public 0.8.0 plugin ZIP. Set paths to your own files. Choose new output folders. Do not use Python `-O` or `-OO`.

## Native and browser

Use Python 3.12+, Clang or GCC with C++20, WASI SDK 35, Node 22+, and on Linux a local Chromium, Playwright and Pillow. No Unreal engine is required here.

```sh
python3 -IB Tests/test_plugins.py
python3 -IB Tests/test_native.py --kit "$KIT"
python3 -IB Tests/test_native.py --kit "$KIT" --sanitize
python3 -IB Tests/test_native.py --kit "$KIT" --cxx g++
python3 -IB Web/build.py --kit "$KIT" --sdk "$WASI_SDK" --out ../Built
node Tests/test_wasm.mjs ../Built/Harbour.wasm
```

The native `--rack-only` option also works with the extracted 0.8.0 kit. If you have the companion ZIP, open `Demo/Harbour.html` as one file. No server, worker or network access is required. The browser test copies just the HTML to a new temporary directory and runs on a private headless profile. The commands below require Linux user and network namespaces; run with the Python environment that has Playwright and Pillow. The file test also compares the embedded module to the separate `.wasm`.

```sh
unset DISPLAY WAYLAND_DISPLAY XAUTHORITY NODE_OPTIONS PYTHONPATH
unshare --user --map-current-user --net -- python3 -IB Tests/test_page.py \
  --page ../Built/Harbour.html --shots ../BrowserChecks
unshare --user --map-current-user --net -- python3 -IB Tests/test_clock.py ../Built/Harbour.html
unshare --user --map-current-user --net -- python3 -IB Tests/test_narrow.py ../Built/Harbour.html
unshare --user --map-current-user --net -- python3 -IB Tests/test_live_cycle.py ../Built/Harbour.html
```

`test_narrow` collapses a sandboxed iframe, restores it, reads the river pixels and advances once. `test_live_cycle` uses two local headless Chromium configurations (SwiftShader, then GPU disabled) and the real animation clock. It checks startup latency, all 300 elapsed ticks and a 301-row export. Its generous elapsed-time limits catch long drawing stalls; they are not a benchmark. SwiftShader is used only for the trusted offline demo in an isolated test process.

## Installed Unreal kits

The UE checks require Linux, bubblewrap, a licensed UE 5.9 installation and its matching toolchain. Set `UE_ROOT` to the directory containing `Engine`. They create a disposable game, mount only the installed files during the build, cook `/Engine/Maps/Entry`, then run the packaged Development build headlessly. No player or editable project is installed on your desktop. This is logic verification, not visual QA. A run with `--install-only` verifies only the file transitions. The test deliberately accepts **only the two specific plugin ZIPs** whose hashes are pinned in `test_ue.py`. For a later release, review the new installer, interfaces and version expectations before changing the pins.

```sh
python3 -IB Tests/test_ue.py --kit-zip "$CURRENT" --case channel --evidence ../River
python3 -IB Tests/test_ue.py --kit-zip "$CURRENT" --case both --evidence ../Coupled
python3 -IB Tests/test_ue.py --kit-zip "$CURRENT" --prior-zip "$PREVIOUS" \
  --case upgrade --evidence ../Upgrade
node Tests/test_wasm.mjs ../Built/Harbour.wasm ../Coupled/proof.json ../Upgrade/proof.json
unshare --user --map-current-user --net -- python3 -IB Tests/test_page.py \
  --page ../Built/Harbour.html --proof ../Coupled/proof.json --shots ../Paired
```

`upgrade` builds three cold revisions with **DockGear alone**: published 0.8.0 → preview 0.9.0 → 0.8.0. MillRace requires the new water interface; use `channel` or `both`. `--case dock` checks just the current rack. The installers run on copies and preserve game code, project settings, plugin and descriptor bytes. Rollback must restore the original receipt as well. The same binary hash is not required across builds. The actual checks compare **ten half-second checkpoints** of moisture and load for both materials, and independently check the CSV’s 300 steps against the closed form. The signed water load is tested separately. The game maps both a fully dry bank and a dry probe in air to zero immersion; missing data is not treated as a bank.

Do not distribute raw engine logs, temporary directories or project installation records; they can contain workstation paths. The optional `Evidence` directory in the companion ZIP contains only portable summaries, not the engine logs.
