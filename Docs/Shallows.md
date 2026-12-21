# Shallows: a local CPU water patch

`AFShallows.h` is optional, header-only C++20. It needs no engine state, other water headers, exceptions or implicit clock. A patch solves for depth and horizontal discharge on a fixed bed. Use it for long waves, river currents and a shoreline that advances and recedes. It does not resolve overturning breakers, vertical jets, spray, sediment or water under overhangs.

## Launch a wave up a beach

All quantities are **SI**, including positions relative to the low corner of the patch. Bed and surface elevations share a vertical datum; positive is up. Convert world centimetres and transform into local axes **before** querying. The example uses a 1:10 slope, still shoreline at x = 9 m and a right-moving pulse. Remove the crest and initial velocity for a lake at rest.

```cpp
#include "AFShallows.h"
#include <cmath>

bool seedBeach(af::hydro::Shallows& sea)
{
    const af::hydro::ShallowsConfig cfg{128, 10, .125, 9.81, 16};
    if (!sea.reset(cfg))
        return false;
    for (int j = 0; j < cfg.ny; ++j)
        for (int i = 0; i < cfg.nx; ++i)
        {
            const double x = (i + .5) * cfg.cellM;
            const double bed = .1 * (x - 9);
            const double d = (x - 5) / .8;
            const double crest = .36 * std::exp(-d * d);
            if (!sea.setCell(i, j, bed, crest, 4 * crest, 0))
                return false;
        }
    return true;
}
```

Keep the patch alive and advance it **once per simulation tick**, not per contact, sample or render pass. For example:

```cpp
af::hydro::ShallowsStep tick(af::hydro::Shallows& sea, double& clockS)
{
    const auto step = sea.advance(1. / 120);
    clockS += step.advancedS;
    return step;
}
```

`step.valid == false` rejects the request without changing the state. `valid && !complete` means the CFL budget ran out **after** advancing by `advancedS`; choose whether to carry the remaining time on the caller's clock or accept slow simulation. Do not retry the whole interval or spin in an unbounded catch-up loop. Zero seconds pauses without changing the state. Repeat identical ticks, input order and drives for replay; different partitions of time need not give identical numerical results.

## Grid and sampling contract

- `reset(ShallowsConfig)` creates a flat dry grid. It allocates two arrays with nothrow new and preserves the previous state on failure. `config()` returns the settings. The owning object is move-only. There is no allocation inside `advance`, `cell`, `sample` or `volumeM3`. Serialize writes with reads, or publish a separate snapshot.
- `setCell(i, j, bedM, heightM, vxMS = 0, vyMS = 0, solid = false)` replaces one cell, including exposure. Pass **surface elevation**, not depth. `heightM <= bedM` seeds dry land. A solid is an impermeable, free-slip obstacle regardless of bed. Changing cells during play is an external edit to mass and momentum, not a conservative displacement operation.
- `cell(i, j)` and `sample(xMetres, yMetres)` return `ShallowsSample` by value. Indices start at zero. The domain is `[0, nx * cellM) × [0, ny * cellM)`. Sampling returns the containing cell, without blending across walls or dry shores. Exterior, invalid coordinates and an uninitialized patch return `valid == false`. **Dry land and solids are valid samples**, with `wet == false`; `solid` distinguishes them. Do not use a dry sample as a surface for buoyancy.
- `heightM = bedM + depthM`; `vxMS`, `vyMS` are signed depth-averaged velocities in m/s. `wet` means depth at least `Shallows::wetThresholdM` (1 mm). Thinner films retain depth and contribute to `volumeM3()` but carry no velocity. `recentWet01` is 1 while wet, then decays with a two-second simulation half-life at that bed location. This visual damp-sand signal is neither foam nor additional water.

## River or open coast

Walls enclose the patch by default. Pass `ShallowsDrive` as the second argument to `advance` to replace either x wall with a prescribed reservoir. For a steady channel, seed a flat bed at −0.25 m, surface at 0.55 m and velocity (−1.2, 0) m/s, then supply both `drive.xMin` and `drive.xMax` as `{true, .55, -1.2, 0}`. Negative x enters from the high-x end. For incoming swells, vary the low-x reservoir's height and velocity using the caller's clock. Values are held over all substeps of that call; omitting the drive restores walls. The exterior bed matches the adjacent interior bed. A solid at the edge blocks exchange. These are ghost states, **not** guaranteed discharges or perfectly absorbing boundaries. `step.boundaryM3` is the net volume admitted (negative for loss), so `V_after − V_before ≈ boundaryM3` absent cell edits.

## Limits and method

`ShallowsConfig` fields in declaration order:

| Field | Accepted values | Default |
| --- | --- | --- |
| `nx`, `ny` | 1–512 cells each | 0, must set |
| `cellM` | 0.01–1000 m, square cells | 0.25 |
| `gravityMS2` | 0.01–100 m/s², positive magnitude | 9.81 |
| `maxSubsteps` | 1–64 per call | 16 |
| `bedDrag` | 0–1, dimensionless quadratic drag | 0 |

Cell and reservoir inputs accept finite elevations within ±10,000 m and velocity components within ±100 m/s. `advance` accepts 0–1 s. Invalid indices, non-finite or out-of-range values are rejected, not silently clamped. These limits bound inputs, not accuracy or frame time. Start with a small patch and measure on the target CPU. Work is proportional to `nx * ny * substeps`.

Each unsplit first-order finite-volume step updates `(h, h u, h v)`. At each face both columns are reconstructed above the higher bed, using nonnegative depths no greater than the originals. A two-wave HLL flux transports mass and normal momentum; transverse velocity rides the signed mass flux from upstream. Subtracting each side's reconstructed hydrostatic pressure accounts for bed slope after opposite cell-centred pressures cancel. At rest the pressure difference vanishes even across uneven beds. A dry step above the waterline reflects until overtopped. Opposite cells share a single mass flux; thin films are not deleted. Optional bottom drag divides the transported velocity by `1 + dt * bedDrag * speed / h`.

For `c = sqrt(g h)`, each substep uses `dt * (max(|u| + c) + max(|v| + c)) / cellM <= 0.45`, including open reservoirs. This conservative bound limits outgoing mass across both faces of each axis and is recomputed as the front moves. First-order fluxes diffuse short waves and shocks. Coarse bed steps can pin shallow run-up; refine the grid and compare before interpreting distances. This is not a calibrated flood model.

## Portable checks

From the project root, with a writable scratch directory in `TMPDIR`:

```sh
clang++ -std=c++20 -O2 -Wall -Wextra -Werror -fno-exceptions \
  -IPlugins/AfterformEnvironment/Source/AfterformEnvironment/Public \
  -IPlugins/AfterformCore/Source/AfterformCore/Public \
  Tests/Shore/Shallows.cpp -o "$TMPDIR/af-shallows-test" && "$TMPDIR/af-shallows-test"
```

`Tests/Shore/Shallows.cpp` exercises a dam release, signed two-axis transport, still water on discontinuous terrain, reflected and driven flows, dry-to-wet-to-dry run-up, exposure, drag, clock limits and invalid inputs. In the example at 120 Hz, `sample(11, .4)` reached 0.0820 m depth, reversed from onshore to offshore flow and was below 1 mm by 13 s. The separate linear-wave check measured 1.975 m and 2.975 m of crest travel in one second for `g = 4` and `9` m/s², within one 0.05 m cell of the small-amplitude predictions. These are numerical regressions, not field measurements.
