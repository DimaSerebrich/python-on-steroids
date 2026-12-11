# Reserving the result of a range comprehension

The previous experiment measured a 3.60% slowdown for `[x for x in src]` with a prebuilt `src = range(64)`. The replay used the same Apple M4 and the same executable as that experiment (matching SHA-256). It also timed the literal expression, including range construction. [Earlier result](../README.md) · [Replay samples](replay.json)

| Expression | Deferred (ns) | List/tuple fix (ns) | Fix vs deferred |
| --- | ---: | ---: | ---: |
| Prebuilt range | 328.37 | 338.83 | +3.07% (+1.87% to +3.59%) |
| Inline range(64) | 348.62 | 356.46 | +2.63% (+1.78% to +3.31%) |

## Where the paths differ

After warm-up both policies use `FOR_ITER_RANGE`. The change was in the append path. The deferred helper tests for an exact list at output length four. The list/tuple fix also checks for an empty result and, on the first append, checks the tuple type before allocating four slots for this range. The arm64 disassembly of the original executable shows an additional zero-length branch on subsequent growth beyond four slots. Both helpers grow the range result through capacities 4, 8, 16, 24, 32, 40, 52 and 64. On the original binary, the list/tuple policy took 3.07% longer for the prebuilt range. After rebuilding with the new operand, the same two policies differed by +0.31% (−1.40% to +1.50%). The gap is sensitive to the compiled build. These measurements establish the growth sequence and the cost of the complete paths. Attributing the original 3.60% to a particular instruction would require a separate experiment.

The opt-in `-X listcomp_range` policy reads the remaining count from the exact built-in C-long range iterator on the first successful append. It adds one for the value already yielded and caps the reservation at 4,096 slots. This reads the count after the expression runs, so an expression that advances the iterator affects the reservation. In the 64-item case the trace records a single capacity of 64. Empty ranges skip the append, and arbitrary-precision range iterators use the existing fallback. A callback that consumes a shared iterator after the reservation can leave spare capacity. [Incremental CPython patch](range.patch) · [Capacity and iterator checks](check.py)

## Time per comprehension and correlation call

Each row compares four policies on the same rebuilt executable. The list/tuple and range policies use the same append instruction with the range option disabled or enabled. Times are medians. Percentage changes below use paired elapsed times, so negative values mean less time. Parentheses give distribution-free intervals for the median paired change (at least 95% nominal coverage). [Raw samples](samples.json)

![Comprehension and correlation times with the range reservation policy.](comparison.png)

| Input | Ordinary | Deferred | List/tuple fix | Range fix | Range vs ordinary | Range vs deferred | Range vs list/tuple fix |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Prebuilt range (ns) | 320.73 | 334.20 | 334.58 | 255.01 | -20.17% (-21.49% to -19.35%) | -23.44% (-24.16% to -22.90%) | -23.80% (-24.97% to -22.81%) |
| Inline range(64) (ns) | 346.03 | 358.96 | 358.25 | 279.89 | -19.45% (-20.27% to -18.74%) | -21.88% (-22.81% to -21.30%) | -22.37% (-22.85% to -21.44%) |
| List of 4 (ns) | 30.97 | 32.27 | 30.85 | 30.82 | -0.67% (-1.53% to +0.39%) | -4.78% (-5.10% to -4.04%) | +0.01% (-1.40% to +0.66%) |
| Tuple of 64 (ns) | 315.57 | 323.73 | 293.09 | 293.86 | -6.95% (-7.53% to -6.57%) | -9.08% (-9.71% to -8.47%) | +0.21% (-0.38% to +1.30%) |
| List of 1,000 (µs) | 5.46 | 3.97 | 3.98 | 3.98 | -26.83% (-27.77% to -26.22%) | +0.08% (-0.38% to +1.34%) | +0.10% (-0.65% to +0.61%) |
| List of 4,096 (µs) | 21.99 | 17.18 | 17.03 | 17.22 | -21.56% (-22.72% to -20.46%) | +1.33% (-1.90% to +2.30%) | -0.16% (-1.69% to +1.70%) |
| List of 10,000 (µs) | 47.73 | 43.18 | 43.37 | 43.21 | -9.74% (-11.07% to -8.92%) | -0.07% (-1.39% to +0.92%) | -0.19% (-1.55% to +0.71%) |
| Correlation, 1,000 pairs (µs) | 47.69 | 44.20 | 44.07 | 44.07 | -7.85% (-8.84% to -6.49%) | -0.36% (-1.64% to +0.64%) | -0.16% (-1.20% to +1.04%) |

The single reservation cut the time for the inline expression by 21.88% against the original deferred policy and by 22.37% against the list/tuple fix. The four-item list remained level with ordinary growth. The tuple, long lists and full correlation call retained their gains against ordinary growth, and every interval comparing those controls against the list/tuple fix included zero.

The range, list comprehension, list, tuple, statistics and compiler suites passed with the range policy enabled (794 tests).

## Reproduce

Use a clean checkout of this fork at `3f0e315`. Point `bench` at the benchmark directory containing this report. The earlier executable is built with the first three patches. Regenerate the bytecode cases after applying the fourth patch, which adds an operand to a private instruction.

```sh
bench=/absolute/path/to/benchmarks/core-types/list-comprehension
experiment="$bench/deferred/growth-fix/range"
git apply "$bench/reserve.patch" "$bench/deferred/deferred.patch" "$bench/deferred/growth-fix/growth.patch"
./configure
make regen-cases && make -j4
bin=./python  # Use ./python.exe for a macOS in-tree build.
python3 "$experiment/compare.py" "$bin" --replay --out replay.json
git apply "$experiment/range.patch"
make regen-cases && make -j4
python3 "$experiment/compare.py" "$bin" --out samples.json
```

Both builds used CPython 3.15.3 with the GIL, Clang 21 and release flags without PGO. Each run used 24 blocks of fresh interpreter processes. Each block timed a permutation of all modes followed by its reverse. The four-mode run covered all 24 permutations. Workers warmed each case, alternated case order across groups of six blocks, used an empty bytecode cache and checked result digests. The list and tuple cases copy references. Correlation times the full Pearson calculation on two 1,000-float lists. Inputs are prepared outside the timer except for the inline range expression. [Runner](compare.py) · [Shared workloads](../../../compare.py)
