# Tidewalk

[Download the standalone HTML game](https://github.com/Zeus-Deus/afterform/releases/download/v0.11.0/Tidewalk.html). Open the downloaded file locally. Hold ← or →, use **Splash**, change the walking style, and collect five paper boats. **Portrait** follows the face. **Voice clip** accepts a local audio file up to 30 seconds and 12 MiB. Escape pauses. No microphone, account or remote service is used. The file embeds the renderer, character, textures and Wasm. It needs a current browser with WebGL 2, WebAssembly, WebP and gzip `DecompressionStream` support. A GPU is recommended. It is not the Unreal sample.

![Walking in shallow water](../../Docs/Tidewalk.jpg)

## What to reuse

- [Game](Game.mjs) owns input, a single 60 Hz clock, wind provider, audio playback and camera. `face.speak` gets mono PCM. `face.step` gets the audio playhead, not a second estimate of elapsed frame time.
- [Runner](Runner.mjs) binds the loaded glTF skeleton once. The movement solver drives the joints. The face, ponytail and body use morph targets. The scarf is a simulated triangle grid; the fitted shirt and trousers are part of the skinned mesh, not separate cloth simulations. A detached hair guide does not render itself.
- [Lake](Lake.mjs) turns landings into wake impulses and draws the sampled water field. The boats are floating collectibles, not the multi-pontoon ferry. See `Keel.html` in the [Web SDK](../README.md) for a boat with passenger loads and torque.

Supply your own character, bind pose, controls, contacts and art. The demo mesh has no individual finger joints. Use Motion's hand solver on prepared hands. No avatar or renderer is a dependency of the SDK. [Build instructions](../../Tools/Web/README.md) · [Credits](../../Docs/Credits.md).
