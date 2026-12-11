# Deferred reservation for list comprehensions

The follow-up measures a revised first allocation for short lists and exact tuples. [Growth policy and measurements](growth-fix/README.md)

This experiment compares three compilation modes of the same CPython 3.15.3 fork executable on an Apple M4. Ordinary growth is the default. Eager mode reserves output slots before the loop. Deferred mode uses ordinary growth for the first four outputs. On the fifth append, after the expression has run, it reads the current length of the exact source list. If that length exceeds eight, it reserves up to 4,096 slots. Further growth follows the normal list policy. The extra operation is in the body of the loop, so an empty source executes the ordinary initialization and exit sequence.

![Timings and retained memory for the three allocation strategies.](comparison.png)

## Long lists, correlation and short inputs

| Operation | Ordinary (µs) | Eager (µs) | Deferred (µs) | Deferred vs ordinary (interval) | Deferred vs eager |
| --- | ---: | ---: | ---: | ---: | ---: |
| Empty list | 0.0140 | 0.0153 | 0.0142 | +1.02% (-0.21% to +2.66%) | -7.62% |
| Copy 4 references | 0.0327 | 0.0322 | 0.0339 | +4.67% (+2.02% to +7.04%) | +6.00% |
| Copy 64 references | 0.3136 | 0.2848 | 0.2910 | -6.38% (-8.64% to -3.45%) | +1.25% |
| Copy 1,000 references | 5.5911 | 4.0466 | 4.0817 | -27.07% (-28.69% to -25.61%) | +0.86% |
| Copy 4,096 references | 22.4590 | 17.6763 | 17.8154 | -20.14% (-22.77% to -16.77%) | +0.31% |
| Copy 10,000 references | 49.3070 | 44.3617 | 45.5259 | -6.93% (-9.26% to -2.51%) | +2.62% |
| Add one to 1,000 integers | 7.2424 | 5.4508 | 5.5013 | -23.98% (-26.06% to -21.88%) | +0.60% |
| Call a Python function 1,000 times | 18.8941 | 17.0259 | 15.7932 | -16.04% (-18.94% to -14.61%) | -5.45% |
| Read 1,000 record fields | 13.8254 | 11.9022 | 11.7545 | -14.73% (-15.66% to -12.92%) | -0.74% |
| statistics.correlation, 1,000 pairs | 50.6966 | 46.7182 | 45.0927 | -10.75% (-11.96% to -10.03%) | -3.18% |

Deferred reservation preserved the gain on long lists. Copying 1,000, 4,096 and 10,000 references took 27.07%, 20.14% and 6.93% less time than ordinary growth. The complete correlation calculation took 10.75% less time.

The identity cases build a list of references. The Python function adds one to its argument. The standard-library case times the entire Pearson correlation calculation, including both comprehensions that center the input values. All 16 cases, including explicit append, filters, tuple and range controls, are in the [raw samples](samples.json).

## Empty and short inputs

An independent run increased the timed repetitions tenfold for the empty list, the four-item list and the 64-item tuple. It used the same executable and a fresh set of 24 blocks. The eager setup runs even for an empty list. The deferred append instruction is reached only if the iterator yields an item. [Short-input samples](short-inputs.json)

| Input | Ordinary (ns) | Eager (ns) | Deferred (ns) | Deferred vs ordinary (interval) | Eager vs ordinary (interval) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Empty list | 13.92 | 15.55 | 13.92 | +0.08% (-1.68% to +1.81%) | +11.77% (+10.45% to +13.20%) |
| List of four | 32.30 | 32.20 | 34.05 | +5.86% (+4.39% to +6.69%) | -0.28% (-1.19% to +0.56%) |
| Tuple of 64 | 320.86 | 324.08 | 335.55 | +4.63% (+4.21% to +6.07%) | +0.91% (-0.49% to +2.36%) |

The follow-up found no measurable empty-list slowdown for deferred reservation. Both the four-item list and tuple control were slower in both runs. The prototype remains an opt-in benchmark patch.

## Retained memory when the callback clears the source

The callback clears a 4,096-item list on the indicated call and returns the current value. All three modes return the same prefix. Sizes are bytes reported by the result’s `list.__sizeof__()`, excluding the element objects.

| Clear on call | Ordinary (B) | Eager (B) | Deferred (B) |
| --- | ---: | ---: | ---: |
| 1 | 72 | 32,808 | 72 |
| 4 | 72 | 32,808 | 72 |
| 5 | 104 | 32,808 | 104 |
| 6 | 104 | 32,808 | 32,808 |
| 100 | 904 | 32,808 | 32,808 |

Clearing the input through call five avoids the large reservation. Clearing it from call six onward can leave the entire buffer attached to the shortened result. A separate check trims the source to 13 items on call five, and the deferred result retains 13 slots. The checks also exercise extension of the source, a list subclass with custom iteration, and filtered and starred expressions. [Checks](check.py)

## Reproduce

Apply both patches in order to a separate clean checkout of the fork at `70dc983`. Regenerate the interpreter cases and build the experimental executable. The second patch adds a private opcode and bytecode magic number. The runner starts each worker with an empty bytecode-cache prefix and disables writes so that the selected compiler mode applies to the workload and imported standard-library code.

```sh
git apply benchmarks/core-types/list-comprehension/reserve.patch
git apply /path/to/deferred/deferred.patch
./configure
make regen-cases
make -j4
python3 /path/to/list-comprehension/deferred/compare.py /path/to/built/python --out samples.json
python3 /path/to/list-comprehension/deferred/compare.py /path/to/built/python --short-only --out short-inputs.json
```

Keep the benchmark scripts in their repository layout so the runner can reuse the original workload definitions. Each of the 24 blocks uses six fresh processes. The first three run one permutation of ordinary, eager and deferred modes, and the last three run in reverse order. All six permutations occur four times. Cases are warmed before timing. The comparisons alternate case order across groups of blocks and verify result digests. Times are medians of the geometric means of each mode’s two observations per block. Changes are median paired ratios. Intervals use the distribution-free order statistics for at least 95% nominal coverage. The reported times include releasing the result, and exclude input preparation, compilation and timing harness startup.

The release build used Clang 21 and no PGO. The `test_listcomps`, `test_list`, `test_statistics` and `test_compile` suites passed with deferred compilation enabled (725 tests). [Runner](compare.py) · [Incremental experimental patch](deferred.patch)
