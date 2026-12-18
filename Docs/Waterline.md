# Waterline · Afterform 0.7.0

The new studies share the same project and player as Movement Lab. The fitted racing suit underneath is **always opaque**. The outer garment has its own moving surface. Nothing is being cut out of the character mesh.

## Start here

**Linux x86-64 / Vulkan:** extract all of `Afterform-Linux`, open a terminal there and run one command. No Unreal Editor required for the Linux build.

```sh
bash Play.sh --fasteners               # start with the tie
bash Play.sh --cape                    # Blender-exported example on Mira
bash Play.sh --waterline               # climb the pool stairs
bash Play.sh --waterline --lite --compact
bash Play.sh --waterline --hero        # full-detail ceiling and Lumen
bash Play.sh                           # original Movement Lab
```

In the editor, build **AfterformEditor**, open `Afterform.uproject`, run `L_Gallery` as a standalone game and press **F10**. The default shortcut opens Fasteners with a zip. **Escape** or **F10** returns to the previous lab; Escape again quits the standalone player. Use the on-screen buttons when an editor or keyboard layout reserves a key.

## Try three different openings

1. Choose **Fasteners → Tie**. Hold the orange tip and drag sideways. The bow releases after a sufficient pull; the loose ends remain attached to their own eyelets. Grab the other end, then the lower cloth and release it. Try **P** to pause before picking a moving point. Starting a grab resumes motion.
2. Select **Zip** and drag the metal slider down partway. Reverse your drag. Watch the row of engaged stitches in the right panel. The slider can close them again.
3. Select **Tear**. Grab the top of the placket and hold it apart. A short tug may not break anything. Sustained separation breaks individual connections; changing detail does not sew them back. **Backspace** explicitly repairs. This is failure along a prepared seam, not arbitrary mesh cutting.

**Enter** repeats a demonstration using tool inputs, not recorded cloth positions. The orange clips in Tear show where the test pulls. **C** in Mira's Fasteners switches between the 29-pair vest and the 19-pair cape exported through the same authoring tools as a third-party garment. Switching studies or athletes returns to the fitted vest. The cape uses its own opaque material.

## Controls while in Waterline

| Input | Effect |
| --- | --- |
| 1 / 2 / 3 / 4 / 5 | Pool exit / Fasteners / Hair turn / Hand pressure / Stride |
| Tab | Mira or Theo. Only Mira has the long ponytail. |
| J / K / U | Zip / Tie / Tear. Selecting a closure resets it. |
| Left drag | Hold a cord, tab, seam or free fabric. In Pressure, reposition the probes. |
| Right drag · wheel | Orbit · zoom. During a cloth or cord grip the wheel changes depth. |
| B · R | Restart as animation-only or live · restart the current study |
| P or Space · F5 · T | Pause / play · step four 120 Hz ticks · slow motion |
| 8 · 9 | Underwater view during the exit, otherwise soak / drain · wind |
| X · O | Cotton / shell response · allow / suppress wet transmission on the vest |
| F1 / F2 / F3 / F4 | Cloth feedback / detail ceiling / cloth solver / long guides |
| V · F6 · G | Camera · light preset · inspect Mira's guide lines |
| H · F9 · E | Hide / restore controls · save a still · export the most recent 600 samples at most |

Layer buttons also control water and tissue. In **Pressure**, press Enter to move five probes over the outer layer. Toggle feedback to see what the cloth transfers to body motion. These are animation responses, not measured forces. Reset before comparing runs.

## What the comparison means

**Animation only** uses the same skeleton, timed ascent and camera. It is not a tuned Chaos Cloth comparison. The live side adds the selected solvers, water uptake, local waves and drips. The stair climb is authored; the secondary motion is solved at runtime. Wet knit over the dark race suit can transmit light. Hero uses an extra pass above water; lower tiers use dithered coverage. Shell holds less water and drains faster. These are art-directed presets, not measured fibre specifications.

The player writes stills and measurements under `$XDG_DATA_HOME/Afterform/Saved` or `~/.local/share/Afterform/Saved` by default. Override with `AF_USER_DIR` or `-UserDir=...`. `bash Play.sh --measurements` opens the folder. Study times restart on replay. CSV coordinates are viewport pixels and simulation distances are cm. The history is memory-only until you press **E**.

Open `Waterline.html` for a **recorded**, offline comparison. `Start.html` is the original Movement Lab inspector and its historical captures, not a live 3D player. The recorded clips do not measure display FPS.
