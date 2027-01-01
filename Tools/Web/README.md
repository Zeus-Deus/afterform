# Build Afterform for the browser and C++20

For ready-to-use downloads, see the [Web SDK](../../Web/README.md) and [C++20 kit](../../Portable/README.md). These commands are for the complete source tree, including `Companions/Keel`, not the Unreal plugin kit. Use a clean checkout or the editable UE source archive. No Unreal build is needed for either library.

## Libraries

From the repository root, use Python 3.11+ and the [WASI SDK 35](https://github.com/WebAssembly/wasi-sdk/releases/tag/wasi-sdk-35) for your host. Set `WASI_SDK_PATH` to its extracted directory. The Linux x86-64 build uses `wasi-sdk-35.0-x86_64-linux.tar.gz` (SHA-256 `92848e3c1e3ba924d88489232ab916af7e7ff143ae9dd5f0e437ee0ba4e88d72`).

```sh
python3 -IB Tools/Web/build.py --sdk "$WASI_SDK_PATH" --out Saved/Web --bundle
python3 -IB Tools/Web/portable.py --out Saved/Web
```

Distribute the `-Web.zip` or equivalent `-Web.tgz`, not the build directory. `--layer Motion` without `--bundle` builds one solver for development. The WebAssembly reactors embed no file paths or rendering system. `Tools/Water/build_web.py --bundle` is the older, water-only build and writes `-Water.zip`.

## Verify

Use Node 22+, Clang, CMake 3.20+ for the tests, Python Playwright, Pillow and installed browser engines. `CHROMIUM`, `FIREFOX` and `WEBKIT` can select Playwright-compatible executables. Use a fresh directory for game dependencies, outside the project. Set `DEPS` to that directory. Run these commands from the source root:

```sh
npm install --prefix "$DEPS" --save-exact three@0.188.0 @types/three@0.188.0 esbuild@0.28.2 typescript@7.1.2
M="$DEPS/node_modules"
python3 -IB Tools/Web/test_source.py
python3 -IB Tools/Web/test_bundle.py --sdk "$WASI_SDK_PATH" --tsc "$M/.bin/tsc" --compare Saved/Web/Afterform-0.12.0-Web.zip
python3 -IB Tools/Web/test_install.py Saved/Web/Afterform-0.12.0-Web.tgz Saved/Web/Afterform-0.12.0-Web.zip "$M"
python3 -IB Tools/Web/test.py Saved/Web --browsers chromium firefox webkit
python3 -IB Tools/Web/test_render.py Saved/Web "$M"
python3 -IB Tools/Web/test_portable.py Saved/Web/Afterform-0.12.0-Portable.zip
```

`test.py --sanitize` also enables native address and undefined-behaviour checks. The browser tests compare page and module-worker results against Node, and the shared solver measurements against native C++20. They do not measure graphics performance. `test_render.py` tests an independent bundle and actual framebuffer readback. Add `--headed --webgpu` on a suitable private Linux X11 display for hardware GL and WebGPU texture readback. These test options enable experimental Chromium flags only for that process. The WebGPU test checks presentation, not GPU physics. It requires `--headed`: forcing a headless Vulkan adapter is not a reliable hardware check. `test_bundle.py --previous /path/to/Afterform-0.10.0-Web.zip` checks backward compatibility of the original Shoal module.

For release builds, run `python3 -IB Tools/Web/test_identity.py Dist/Afterform-0.12.0-Plugins.zip` after building the plugin kit. It checks that a mismatched layer is rejected even when its archive checksums match.

## Optional offline game

[Tidewalk](../../Web/Tidewalk/README.md) is a separate example. The SDK needs none of these art tools. To rebuild the game, use Blender 5.3, the dependencies above, [ICT-FaceKit](https://github.com/USC-ICT/ICT-FaceKit/tree/da5f95a607f5e6b37755b38d3385d7f2853732e5) and the [face tool prerequisites](../../Plugins/AfterformFace/README.md). Set `ICT` to your local kit and use a **new** work folder. Face landmark detection may download its tooling at build time. Keep the emitted MIT notice with any exported model.

```sh
mkdir Saved/Tidewalk
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P Tools/Face/add_shapes.py -- SourceArt/Lab/SK_Mira.blend --only SK_Mira --teeth --kit "$ICT" --out Saved/Tidewalk/Mira.blend
blender -b --factory-startup --disable-autoexec Saved/Tidewalk/Mira.blend --python-exit-code 1 -P Tools/Web/export_model.py -- Saved/Tidewalk/Mira.glb
python3 -IB Tools/Web/tidewalk.py Saved/Web "$M" Saved/Tidewalk/Mira.glb Saved/Tidewalk/Tidewalk.html
python3 -IB Tools/Web/test_game.py Saved/Tidewalk/Tidewalk.html Saved/Tidewalk/Captures --headed
```

The last command expects an isolated X11 display with working hardware WebGL 2. Add `--voice /path/to/short-speech.wav` to exercise local lip movement. Use only a trusted local test file. The game build does not use or distribute recordings. The asset exporter is specific to the prepared sample; it is not a converter for arbitrary rigs.
