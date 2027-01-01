# Afterform

Water, cloth, hair, contact and character motion for **browser games**, **Unreal Engine 5.9** and **C++20**. Use individual layers with your own renderer and characters. Walking and talking faces are previews.

[![A character collecting paper boats in Tidewalk, the offline browser game](Docs/Tidewalk.jpg)](https://github.com/Zeus-Deus/afterform/releases/download/v0.12.0/Tidewalk.html)

## Browser

[Download Tidewalk](https://github.com/Zeus-Deus/afterform/releases/download/v0.12.0/Tidewalk.html), open it offline in a WebGL 2 browser and hold **→**. Try **Splash** or **Portrait**.

Save [Afterform-0.12.0-Web.tgz](https://github.com/Zeus-Deus/afterform/releases/download/v0.12.0/Afterform-0.12.0-Web.tgz) in your game's `vendor/` folder. Check [SHA256SUMS](https://github.com/Zeus-Deus/afterform/releases/download/v0.12.0/SHA256SUMS). npm 12 blocks direct tarball URLs by default.

```sh
npm install ./vendor/Afterform-0.12.0-Web.tgz
node node_modules/afterform/Quickstart.mjs
```

Expect 120 ticks and four landings. Keep the tarball with your package files for reinstalls.

[JavaScript, TypeScript and manual installs](Web/README.md) · [First-person footsteps](Web/Steps/Guide.md) · [Three.js](Web/Three/Guide.md) · [Build from source](Tools/Web/README.md)

## Unreal Engine 5.9

![A runner on the indoor track in Afterform](Docs/Preview.jpg)

Install UE 5.9 and its C++ toolchain. Build **AfterformEditor** (Linux: `UE_ROOT=/path/to/UE_5.9 bash Tools/build.sh`). Open `Afterform.uproject`, then play `L_Gallery` standalone. Press **F7** for [Shoal](Docs/Shoal.md) or **F10** for [Waterline](Docs/Waterline.md).

[![A runner with a simulated cape](Docs/Cape.jpg)](https://github.com/Zeus-Deus/afterform/releases/download/v0.12.0/Afterform-Cloth.mp4)

Press **9** for a loose skirt or cape. For your own UE project, close the editor. Preview an install, then repeat with `--apply` and rebuild your Editor target:

```sh
python3 Tools/Shore/install.py /path/to/Game.uproject cloth
```

This selects `AfterformCloth` and `AfterformCore`. [Garments](Docs/Garments.md) · [AfterformDynamics](Plugins/AfterformDynamics/README.md) · [Other layers](Docs/Integration.md) · [Extensions](Docs/Extensions.md) · [Updates](Docs/Updates.md)

## Other engines

Link the [C++20 kit](Portable/README.md) through CMake. Bring your own engine bindings. [All downloads](https://github.com/Zeus-Deus/afterform/releases/tag/v0.12.0) · [Credits and asset terms](Docs/Credits.md)

The optional face tools and Tidewalk use [ICT-FaceKit](https://github.com/USC-ICT/ICT-FaceKit), © 2020 USC Institute for Creative Technologies ([MIT](Docs/Notices/ICT-FaceKit.txt)).
