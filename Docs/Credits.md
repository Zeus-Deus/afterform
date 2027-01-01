# Afterform · credits and terms

Afterform is an original Unreal Engine animation study. Mira and Theo are fictional adult athletes. The proportions, graphic identity, fitted athletic patterns, interaction and demonstration code were built for this project. The visual starting point was RESB’s public [temporally informed tissue demonstration](https://x.com/Ubaste_the_cat/status/2133129936957481287). No footage, model weights, training data or assets from that demonstration ship with this project.

## Browser game

Tidewalk uses the dressed Mira mesh and adapted maps below, the Shudu Lake panorama and the same motion and speech weights. The optional shape-transfer tool fitted the face and teeth using ICT-FaceKit. The game embeds the Three.js renderer and GLTFLoader (MIT), the ICT-FaceKit notice, the model credits and Wasm runtime notices under **? → Artwork, models and licences**. The Web SDK itself contains neither the character nor Three.js. It runs locally and does not include speech recordings.

## Character artwork

- Character bases and accessory sources: [MakeHuman](https://www.makehumancommunity.org/) / [MPFB](https://static.makehumancommunity.org/mpfb.html), standard CC0 assets. Included assets are derived, dressed game meshes, not a copy of the add-on. The authored rigs and clothing share a fitted surface. Eyes high-poly, eyebrow006 / eyebrow010, eyelashes02 / eyelashes01, ponytail01 / short02 and shoes05 were adapted from the standard packs. Hair, eyebrow, skin and eye maps have been altered for this project.
- The two additional face texture references were generated for the original characters from rendered head studies. Details were aligned in the offline toolchain with the MediaPipe Face Landmarker. They are synthetic references, not photographed or scanned performers. No face detection or image generation runs in the game.
- The optional swim caps and the five-pose display glove are fitted accessories created for Afterform. The glove uses a posed hand from the same standard MPFB character base, with a new cuff, remeshed shell and authored textile maps. The additional strand grooms, iris details, stitched bindings and UV-locked water film were generated for the fitted models with the supplied authoring scripts. The wardrobe, lighting, hair and fabric comparisons in the guide use captured Unreal frames, not generated substitutes.
- [Inter](https://rsms.me/inter/), copyright the Inter Project Authors. See the included `Notices/Inter-OFL.txt` for SIL Open Font License 1.1 terms. Font atlas and guide use Inter.

- The mannequin in the cowl study is a faceless body from the same CC0 MPFB base. Its dress, and the loose skirt and capes, were made for this project with the supplied scripts. A public [cowl simulation clip](https://x.com/mengyizhang10/status/2137807935019598166) prompted the study. No footage, mesh or code from it is included.

## Movement

The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.

- [Carnegie Mellon University Motion Capture Database](https://mocap.cs.cmu.edu/), subject 16, motions 02, 15 and 36. BVH conversion by Bruce Hahne / cgspeed, via the [CMU BVH mirror](https://github.com/konyshevgmbh/cmu-mocap). Retargeted, edited and resampled here. CMU allows inclusion in commercial products but prohibits direct resale of the motion data, even in converted form. No original BVH files are included in these downloads.

- Learned walks in `Content/Motion/Walks.afs` are trained on the [100STYLE dataset](https://zenodo.org/records/8127870) by Ian Mason, Sebastian Starke and Taku Komura, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), modified: converted to body directions per step and learned by a small network. The recordings are not included. The Casual walk and the two example dances in `Dances.afs` come from clips generated with Wan 2.2 and read with MediaPipe Pose. See [learned movement](../Content/Motion/WALKS.md).

## Faces

- **Face shapes and test head:** `Tools/Face/make_head.py` builds an optional talking test head from the face model and expression shapes of [ICT-FaceKit](https://github.com/USC-ICT/ICT-FaceKit), copyright (c) 2020 USC Institute for Creative Technologies, MIT License. Changes made here: turning eyeballs, tighter blinks, a small neck rig. The kit is not included in this project. A head built from it must keep the [license notice](Notices/ICT-FaceKit.txt), which the tool saves next to it. `Tools/Face/add_shapes.py` carries the expression shapes of the same kit over to a character that has none, fitted to its face, and on request the kit's teeth, gums and tongue, simplified and fitted to its mouth; a character with these must keep the same notice, which the tool also saves next to it. To find the face it runs the [MediaPipe Face Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker) by Google (Apache License 2.0) on the author's computer; it is downloaded when needed and is not included here. The AfterformFace component, its lip timing and its behaviour contain no ICT-FaceKit code or data and work with any head that has the usual shapes.
- **Lip timing:** `Content/Face/Lips.aff` is a small network trained for this project on speech in thirteen languages, all [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), modified: reduced to 16 mouth shapes. The recordings are not included. See [how it was made](../Content/Face/LIPS.md).
  - [LibriSpeech](https://www.openslr.org/12) by Vassil Panayotov, Guoguo Chen, Daniel Povey and Sanjeev Khudanpur, with the [LibriSpeech Alignments](https://zenodo.org/records/2619474) by Loren Lugosch.
  - [Multilingual LibriSpeech](https://www.openslr.org/94) by Vineel Pratap, Qiantong Xu, Anuroop Sriram, Gabriel Synnaeve and Ronan Collobert.
  - [FLEURS](https://huggingface.co/datasets/google/fleurs) by Alexis Conneau, Min Ma, Simran Khanuja, Yu Zhang, Vera Axelrod, Siddharth Dalmia, Jason Riesa, Clara Rivera and Ankur Bapna.
  - The sounds in the last two were written down by [wav2vec2-xlsr-53-espeak-cv-ft](https://huggingface.co/facebook/wav2vec2-xlsr-53-espeak-cv-ft) by Qiantong Xu, Alexei Baevski and Michael Auli, Apache License 2.0. It is not included.

## Light and materials

[Poly Haven, CC0](https://polyhaven.com/license): illumination and graded backgrounds use [Suburban Soccer Park](https://polyhaven.com/a/suburban_soccer_park), [Wrestling Gym](https://polyhaven.com/a/wrestling_gym), [Indoor Pool](https://polyhaven.com/a/indoor_pool) and [Studio Small 09](https://polyhaven.com/a/studio_small_09). Gallery material sources include [Oak Veneer 01](https://polyhaven.com/a/oak_veneer_01), [Concrete Floor 02](https://polyhaven.com/a/concrete_floor_02) and [Concrete Wall 004](https://polyhaven.com/a/concrete_wall_004). Geometry and lighting layouts are authored for this project. Daylight and pool perimeter views are panoramic backdrops, not fully navigable reconstructions of the photographed buildings.

Waterline uses a graded panorama from [Shudu Lake](https://polyhaven.com/a/shudu_lake) (Poly Haven, CC0). The pool hall, tiled stairway, caustic texture, knit, removable seam hardware, guide bundle and ascent are original work for this sample. Its extra vest is a separate surface; the race suit underneath remains opaque. The [drawcord reference](https://x.com/Ubaste_the_cat/status/2133891764637585587) informed the interaction study. No reference footage, character or third-party solver ships with it.

Shoal uses [Poly Haven CC0 assets](https://polyhaven.com/license): the upper sky and lighting from [Simon's Town Rocks](https://polyhaven.com/a/simons_town_rocks) and [Umhlanga Sunrise](https://polyhaven.com/a/umhlanga_sunrise), reduced and reoriented geometry and textures from [Coast Rocks 05](https://polyhaven.com/a/coast_rocks_05) and [Boulder 01](https://polyhaven.com/a/boulder_01), and blended shore detail from [Dry River Pebbles](https://polyhaven.com/a/dry_river_pebbles) and [Low Tide Rocks](https://polyhaven.com/a/low_tide_rocks). The cove layout is fictional. Its bed survey, lighting masks and optical contact contours derive from that layout. These assets belong to the demonstration, not the water runtime dependency graph.

## Runtime

Afterform uses Unreal® Engine. Unreal® is a trademark or registered trademark of Epic Games, Inc. in the United States of America and elsewhere. Unreal® Engine, Copyright 1998 – 2026, Epic Games, Inc. All rights reserved. The executable contains Unreal runtime components. The project requires your own licensed engine installation to edit or rebuild it. See [Epic’s Unreal Engine license](https://www.unrealengine.com/eula/unreal). The runtime’s notices are preserved with the Linux build. Check the applicable platform, content and engine terms before redistributing a product.

Afterform is an animation tool, not a body measurement, medical, safety or sports-injury predictor. The contact control is dimensionless and the learned model was validated using synthetic elastic patches.