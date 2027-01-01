# Afterform for browser games

The character, cloth and water simulation runs on the player's device. No Unreal Engine, account, CDN, backend or GPU compute required. Bring your own game, renderer and assets. This kit is **not** a browser port of the Unreal editor or its sample rooms.

## Start here

**Try a game first:** download [Tidewalk.html](https://github.com/Zeus-Deus/afterform/releases/download/v0.12.0/Tidewalk.html), open it in a current WebGL 2 browser and hold →. The scarf, hair, face, body and wakes are live. This single-file game is separate from the SDK; no character is installed into your project.

**With npm:** save [Afterform-0.12.0-Web.tgz](https://github.com/Zeus-Deus/afterform/releases/download/v0.12.0/Afterform-0.12.0-Web.tgz) in your game's `vendor/` folder. Verify the file against the [release checksums](https://github.com/Zeus-Deus/afterform/releases/download/v0.12.0/SHA256SUMS). From the project root, with Node 22 or newer:

```sh
npm install ./vendor/Afterform-0.12.0-Web.tgz
node node_modules/afterform/Quickstart.mjs
```

Expect 120 ticks and four landings. Use `import {createMotion} from 'afterform'` in your bundler. Keep the tarball at the same relative path alongside `package.json` and the lockfile, including on build machines.

**Seeing `EALLOWREMOTE`?** npm 12 blocks direct tarball URLs by default. Use the downloaded file as above. No change to your npm security settings is needed.

**Without npm:** the ZIP contains the same files.

1. Download [Web.zip](https://github.com/Zeus-Deus/afterform/releases/download/v0.12.0/Afterform-0.12.0-Web.zip) and extract `Afterform-Web/`. The `Web/` source tree is not a prebuilt package. For a first check, run `node Quickstart.mjs` with Node 22+. It walks a character through shallow water and reports landings, body motion and foam. Open **Station.html**, **Ballast.html** and **Keel.html** directly for interactive water examples; they work offline.
2. In your game, copy the folder to `vendor/afterform` and import from `./vendor/afterform/Afterform.mjs`. Or use `npm install ./vendor/afterform` and import `afterform` from your bundler. This is a local package, **not** a package to find by name on an online registry.
3. For smaller builds import a layer directly, for example `./vendor/afterform/AfterformMotion.mjs`. The `.mjs` files embed their WebAssembly. Their neighbouring `.d.mts` files give TypeScript completion. No second `.wasm` request. `station.wasm` is included for custom Shoal hosts and testing.

```js
import { createMotion, createClock } from './vendor/afterform/Afterform.mjs';
const actor = await createMotion();
const clock = createClock();
let pose;
function onFrame(elapsedSeconds, player) {
    clock.advance(elapsedSeconds, dt => {
        // Sample/interpolate your controller here, one target per simulation tick.
        pose = actor.step(dt, {position: player.floorPosition, yaw: player.yaw});
    });
    return pose; // May be undefined until the first simulation tick.
}
```

Serve module imports through your game server (JavaScript MIME type), not `file://`. Standalone HTML demos are the exception. Use a modern ES2022 browser with WebAssembly. A restrictive Content Security Policy can allow local scripts and Wasm with `script-src 'self' 'wasm-unsafe-eval'`; don't enable JavaScript string evaluation. No shared-memory or cross-origin isolation requirement. Module workers can import the same solvers. Workers need their own instances; send plain input and snapshot data. Don't transfer a buffer you still intend to reuse.

## Find the right module

| Guide · file prefix `Afterform` | What your game gets |
| --- | --- |
| [Steps](Steps/Guide.md) | First-person footfalls and water impacts from a Y-up game controller, no mesh required |
| [Motion](Motion/Guide.md) | Walking on sampled ground, learned styles, dance, foot plants, reaches, hands and grips |
| [Face](Face/Guide.md) | Live or recorded speech, text timing, gaze, blink and expression weights |
| [Dynamics](Dynamics/Guide.md) | Soft tissue, seat and limb response, touch, grabs and finger pressure (`createInteraction`) |
| [Cloth](Cloth/Guide.md) | Triangles or AFW1 + AFU1, wetness, collisions, seams, zipper, tear and ties. Test garment: `TideCape.afw` + `TideCape.afu` |
| [Hair](Hair/Guide.md) | Rooted guide chains, clumping, contacts and wetness |
| [Environment](Environment/Guide.md) | Seas, rivers, custom queries, shallow water, wakes, spray, buoyancy |
| [Water](../Examples/Water/Web/README.md) · [Keel](../Companions/Keel/README.md) | The original Shoal API and an optional multi-float boat companion |
| [Core](Core/Guide.md) | Budgets, quality tiers and water on materials |
| [Extensions](Extensions/Guide.md) | Fixed timestep and game-owned providers |
| [Render](Render/Guide.md) | Y-up coordinates, scaled worlds, packed vertices and water texture upload |
| [Three](Three/Guide.md) | Optional Three.js skeleton, morph and geometry binding |

Use a local origin, **metres, seconds, radians, +X forward, +Y right, +Z up**. A Y-up camera position is not the ground under a character. Map the floor point, not the eye, and use one simulation clock. Prefer 60 Hz (120 Hz for high-detail cloth). Motion, Steps and Environment also support a game-owned 90 Hz tick. The original Shoal and Keel APIs use 60 Hz: call once per 60 Hz tick, not once per body. Pause by skipping time. Rebase or recreate state on a portal jump. A stalled or unknown stream needs preflight, not a second step after other layers have committed.

The modules allocate independent state on creation. Load only what you use, reuse instances and buffers, and release references when a world ends. Each new solver instance has a separate linear memory starting at 4 MiB with a 128 MiB cap; Shoal and Keel use their original limits. Keep meshes and contact sets modest. Reject bad inputs before advancing your game. If WebAssembly traps (e.g. resource exhaustion), discard the instance. Physics here is for real-time animation, not anatomy, engineering or vessel safety.

## Updating

Keep project code outside the kit. Verify the release checksum. For npm, save the new versioned tarball alongside the old one and run `npm install` with the new file path. Keep the updated `package.json`, lockfile and tarball together. For manual installs, verify `sha256sum --strict -c SHA256SUMS` inside the extracted folder and replace the old folder as a unit. Either way, rebuild the bundle and refresh offline caches. Keep the previous files for rollback. The original `AfterformWater.mjs` API still works. No plugin installer or Unreal rebuild is involved. To remove an npm install, remove the imports and run `npm uninstall afterform`.

The third-party notices below cover those components, not Afterform’s own code. No separate open-source licence for Afterform is included. Check permission before redistributing it.

Keep the applicable credits with the code: [Wasm runtime notices](../Docs/Notices/WaterRuntime.txt), [walk data](../Content/Motion/WALKS.md) and [lip data](../Content/Face/LIPS.md). If your bundler strips comments, keep these files in your distribution. No original recordings are included.