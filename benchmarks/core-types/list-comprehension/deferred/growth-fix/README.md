# First allocation in list comprehensions

A four-item list and a 64-item tuple both paid for a reservation check in the previous prototype. This follow-up compares ordinary growth in the fork, the previous deferred policy and the revised policy on one CPython 3.15.3 release executable.

![Elapsed time for short inputs, long lists and Pearson correlation under all three policies.](comparison.png)

## List of four

For `[x for x in src]`, the result first grows on append one. The old deferred helper checked the output length and fell through to the general resize routine. On arm64 the compiled helper saved and restored registers around this path. A four-item input fills that first allocation and ends before the fifth append can reserve anything. The revised helper allocates the first four slots directly. The output has the same capacity in all three modes.

## Tuple of 64

The old helper considered reservation only for an exact list, so a tuple took the fallback path each time the result was full. The capacity trace recorded 4, 8, 16, 24, 32, 40, 52 and 64 slots. The revised helper uses the length of an exact tuple on the first successful output and allocates 64 slots once. The reservation is capped at 4,096 slots and the allocator rounds odd capacities up to an even number. Tuple subclasses keep their own iteration behavior.

For a mutable source list the large reservation still happens on append five, after the expression runs, using the current length. An empty source executes no append. The private opcode applies only to eligible single-loop, unfiltered comprehensions. [Patch](growth.patch) · [Capacity and behavior checks](check.py)

## Short inputs

The dedicated short-input run used ten times as many timed evaluations per worker as the full suite. Changes are paired differences in elapsed time. Negative values mean faster execution. Parentheses give distribution-free intervals for the median paired change, with at least 95% nominal coverage. [Short-input samples](short-inputs.json)

| Input | Ordinary (ns) | Deferred (ns) | Revised (ns) | Revised vs ordinary | Revised vs deferred |
| --- | ---: | ---: | ---: | ---: | ---: |
| List of 4 | 30.98 | 31.73 | 30.95 | -0.80% (-1.65% to -0.11%) | -2.99% (-3.50% to -2.09%) |
| Tuple of 64 | 313.62 | 321.56 | 292.40 | -6.77% (-7.35% to -6.06%) | -9.04% (-9.67% to -8.41%) |
| Empty list | 13.77 | 13.63 | 13.66 | -1.04% (-1.24% to +0.17%) | +0.26% (-1.06% to +0.83%) |

The previous mode reproduced both slowdowns in this build (+2.67% for the list and +2.64% for the tuple against ordinary growth). With the revision, the four-item list was effectively level with ordinary growth. The independent full-suite run gave −0.63% for that list (−1.86% to +1.46%) and −8.09% for the tuple (−8.51% to −7.07%).

## Long lists and statistics.correlation

The list cases time copying references with `[x for x in src]`. The correlation case times the complete standard-library Pearson correlation on two lists of 1,000 floats, with input preparation outside the timer. [All 16 workloads](samples.json) · [Workload definitions](../../compare.py)

| Input | Ordinary (µs) | Deferred (µs) | Revised (µs) | Revised vs ordinary | Revised vs deferred |
| --- | ---: | ---: | ---: | ---: | ---: |
| List of 1,000 | 5.49 | 3.93 | 3.93 | -28.46% (-28.92% to -27.71%) | -0.17% (-0.54% to +0.28%) |
| List of 4,096 | 21.70 | 16.93 | 16.94 | -21.58% (-22.15% to -20.51%) | -0.19% (-1.30% to +1.03%) |
| List of 10,000 | 47.41 | 43.01 | 42.94 | -9.43% (-10.02% to -8.12%) | -0.06% (-0.70% to +0.58%) |
| Correlation, 1,000 pairs | 48.39 | 43.53 | 43.82 | -8.80% (-10.40% to -7.58%) | +0.50% (-0.45% to +1.72%) |

The revised policy preserved the long-list and correlation gains. For all four rows, the interval comparing revised and previous deferred growth included zero. One control lost a previous advantage. Copying from a 64-element range took 3.60% longer than with the previous policy (+2.98% to +4.58%). Its change against ordinary growth was +0.98% (−1.02% to +3.09%).

The follow-up repeats the range control on this executable and tests bounded reservation for range iterators. [Range measurements and patch](range/README.md)

## Retained memory

When the callback cleared a 4,096-item source on call one, five or six, both deferred modes retained 72, 104 and 32,808 bytes respectively. Ordinary growth retained 72, 104 and 104 bytes. These are the result list’s own bytes, measured with `list.__sizeof__()`. Clearing the source after the fifth append can leave the reserved buffer attached to a short result.

## Reproduce

Use a clean checkout of the fork at `6eb70b3` and point `bench` at the benchmark directory from this report’s revision. Apply the three patches in order. The revised policy is opt-in with `-X listcomp_growth`.

```sh
bench=/absolute/path/to/benchmarks/core-types/list-comprehension
git apply "$bench/reserve.patch"
git apply "$bench/deferred/deferred.patch"
git apply "$bench/deferred/growth-fix/growth.patch"
./configure
make regen-cases
make -j4
# For a macOS in-tree build, use ./python.exe.
bin=./python
python3 "$bench/deferred/compare.py" "$bin" --growth-fix --short-only --out short-inputs.json
python3 "$bench/deferred/compare.py" "$bin" --growth-fix --out samples.json
```

The measurements used an Apple M4, Clang 21, the GIL and a release build without PGO. Each run used 24 blocks of six fresh workers. Each block timed all three modes twice in mirrored order, rotating all six permutations. Workers warmed each case and checked result digests. The times shown are medians of the within-block geometric means. Percentage comparisons use the median of within-block ratios. The empty bytecode-cache prefix and disabled writes keep the compilation modes isolated. The list comprehension, list, tuple, statistics and compiler suites passed with the revised opcode enabled (764 tests). [Runner](../compare.py)
