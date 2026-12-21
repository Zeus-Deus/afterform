# Build and test Keel

Use the root of this companion as the working directory. `KIT` is the extracted private 0.9.0 H `Afterform-Kit` folder, `WASI` the WASI SDK 35 root. `OUT` is a new path outside the source. No Unreal Editor, third-party renderer or game project is required. Keep the two stock layers unmodified. The demonstration uses the kit’s `FrameClock.js` and loader, not its Station game or simulation. Set `TMPDIR` to a private, writable scratch folder for tests.

```sh
python3 -IB build.py --kit "$KIT" --sdk "$WASI" --out "$OUT"
(cd "$OUT" && sha256sum --strict -c SHA256SUMS)
python3 -IB Tests/test_reactor.py --kit "$KIT"
CXX=g++ python3 -IB Tests/test_reactor.py --kit "$KIT"
python3 -IB Tests/test_reactor.py --kit "$KIT" --sanitize
node Tests/test_bundle.mjs "$OUT"
for check in probe methods footprint; do node "Tests/test_$check.mjs" "$OUT/AfterformKeel.mjs"; done
node Tests/test_tender.mjs "$OUT"
```

The native tests use a C++20 compiler and exercise the real Wasm entry points compiled natively. The JS tests use Node 22+ and the built module. TypeScript 5.9+ can additionally check the client after copying `Tests/Client.mts` and `AfterformKeel.d.mts` into a fresh folder next to a copy of the built module:

```sh
tsc --strict --module nodenext --target es2022 --noEmit Client.mts
```

For browser QA use Linux with an isolated headless Chromium and Python 3.12+ with Playwright, Node and Chromium on `PATH`. `PY` points to the Python interpreter. Use new evidence folders, enable user namespaces and keep networking disabled. No personal browser profile is used.

```sh
unset DISPLAY WAYLAND_DISPLAY NODE_OPTIONS XAUTHORITY PYTHONPATH
unshare --user --map-current-user --net -- "$PY" -IB Tests/test_ride.py "$OUT/Keel.html" ../Ride
unshare --user --map-current-user --net -- "$PY" -IB Tests/test_ride.py "$OUT/Keel.html" ../Software --gl
unshare --user --map-current-user --net -- "$PY" -IB Tests/test_cues.py "$OUT/Keel.html"
unshare --user --map-current-user --net -- "$PY" -IB Tests/test_exports.py "$OUT/Keel.html" ../Log
```

The first two runs use hardware acceleration disabled and software graphics, respectively, with pointer and emulated touch. Both draw through Canvas 2D. The geometry test measures the actual arrow paths and crate handle during motion. The export test controls **only** the schedule of display callbacks, not game state. It checks matching positions at six cadences, the catch-up cap, exact downloaded JavaScript, and a 240-step trace independently replayed in Node. These are control and numerical checks, not a mobile or frame-rate benchmark.
