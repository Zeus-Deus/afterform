# Learned solver: CPU cost and parity

The learned solver has two costs. `Coefficients::predict` runs the network on a material or
region change. `NeuralModel::step` advances nine modes on **every** positive step, including
frames when the network does not run. The two optimizations are independent:

- Evaluate two independent neurons together. Each dot product still reads the original
  weights in the original order. No repacking, new weights, reduced precision or fast math.
- Keep one set of damped sine/cosine terms per instance. Reuse requires **exactly** the
  previous positive `dt` and live damping ratio, and no new prediction. Any prediction
  invalidates the terms, even at the same rate and damping. The existing `0.00025` material
  threshold is unchanged; smaller support changes still affect damping and the travel limit.
  Acceleration, equilibrium, position, velocity and travel limits are evaluated every step.

`step`, `reset` and `predict` keep their signatures. Rebuild consumers: `sizeof(NeuralModel)`
went from **360 to 520 bytes** on the tested x86-64 ABI (18 cached doubles and two keys,
+160 bytes per instance). No heap allocation, shared mutable cache or locks. Reset clears
both motion and cache. Use `Params` to change the material, not direct writes to solver state.

## Reproduce from the project root

```sh
bash Tests/test.sh                              # original suite, including weight fixtures
bash Tools/Training/bench_neural.sh --check     # parity and state sizes only
bash Tools/Training/bench_neural.sh             # also run timings; CXX defaults to clang++
CXX=g++ bash Tools/Training/bench_neural.sh
```

The comparison needs local Git history containing `2777233`. The script reads that revision's
`AfterformNeural.h` into a temporary directory under `Saved/Shore/Neural`, then compiles
`Tests/NeuralPerf.cpp` with `-std=c++20 -O2 -Wall -Wextra -Werror`. Both solvers run in one
binary with the same `AfterformModel.h` and `AFNetwork.inl` (unchanged from that revision for
these results). It does not retrieve, train or replace any data.

**Parity:** 71,708 steps, maximum observed absolute difference **0** with both compilers.
The check compares outputs, saved surface, all modal positions and velocities, coefficients
and prediction state; non-finite differences or errors above `1e-12 * (1 + abs(reference))`
fail. It interleaves all five regions, tests fixed rates from 8 to 1,000 Hz, jitter, changing
controls, threshold crossings, high inputs, pauses, invalid inputs, time gaps and reset.
Damping inputs below 0 and above 1 exercise the existing clamps. The reference's effective
ratio is always 0.17–0.74, so **true critical or overdamped modes are not reachable**.

## Matched timings

Linux x86-64, Intel Core i7-13650HX, Clang 23.1.7. Median nanoseconds per call, original →
current. CPU 18 is an efficiency core; CPU 4 is a performance core on this host. Example:
`CXX=clang++ taskset -c 18 bash Tools/Training/bench_neural.sh`. Select a CPU available on
your machine or omit `taskset`.

| Workload | CPU 18 (ns) | Speedup | CPU 4 (ns) | Speedup |
|---|---:|---:|---:|---:|
| Fixed 60 Hz, changing excitation | 301.135 → 56.123 | 5.366× | 133.371 → 29.138 | 4.577× |
| Step jitter ±15% | 309.882 → 297.288 | 1.042× | 137.641 → 137.008 | 1.005× |
| Continuously varying damping | 308.806 → 295.968 | 1.043× | 139.869 → 139.897 | 1.000× |
| Continuously varying material, full step | 2847.133 → 1990.309 | 1.430× | 1112.438 → 1063.394 | 1.046× |
| Mixed rate, region and control edits | 579.060 → 318.212 | 1.820× | 240.825 → 164.927 | 1.460× |
| Prediction only, no integration | 2515.408 → 1688.865 | 1.489× | 966.259 → 915.861 | 1.055× |

Each trial uses the same precomputed 256-frame trace over 20 independent, primed instances.
A timed sample contains 245,760 calls for fixed steps, 10,240 for varying material or prediction
alone, and 122,880 otherwise. The harness sums and compares outputs, discards two warm-up
pairs, then alternates original-first and current-first for 12 pairs. Speedup is the ratio
of the two medians. Inputs, initialization and parity checks are outside the timer.

Changing `dt` or damping every frame normally means **no reuse**. Small timing differences
can reverse: with GCC 16.2.1 on CPU 18 the fixed step was 5.576× faster, but jitter and
varying damping took 0.877% and 0.519% longer respectively. These are isolated solver timings,
not frame rates or measurements on a mobile device. They omit engine, mesh and rendering work.
