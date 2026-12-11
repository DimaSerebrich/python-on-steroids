# Reserving space for list comprehensions

An opt-in compiler prototype on the fork at `59d9d17` reserves up to 4,096 element pointers for a single synchronous, unfiltered list comprehension over an exact built-in list. The normal loop still visits the live input and appends one result at a time. List subclasses and other iterables use their ordinary iteration protocol. Filtered comprehensions, comprehensions with multiple for-clauses, and comprehensions that unpack each result keep their existing allocation strategy.

![Timings for list comprehension workloads and statistics.correlation, including the empty-list and filter controls.](comparison.png)

| Operation | Baseline (µs) | Reserve (µs) | Time change | Median interval |
| --- | ---: | ---: | ---: | ---: |
| Copy references · 0 items | 0.014 | 0.015 | +9.51% | +8.67% to +10.10% |
| Copy references · 64 | 0.309 | 0.281 | -9.32% | -10.19% to -8.63% |
| Copy references · 1,000 | 5.411 | 3.982 | -26.96% | -27.37% to -26.12% |
| Add one · 1,000 | 7.073 | 5.365 | -23.92% | -24.95% to -22.85% |
| Call Python function · 1,000 | 20.215 | 17.912 | -11.10% | -14.40% to -9.86% |
| Read record field · 1,000 | 13.705 | 11.701 | -14.85% | -15.25% to -14.17% |
| Keep half · 1,000 | 12.874 | 12.823 | -0.28% | -0.96% to +0.29% |
| statistics.correlation · 1,000 pairs | 48.454 | 43.853 | -9.63% | -10.38% to -9.21% |


The baseline grows an empty destination on demand. The prototype reads the length of an exact list once during initialization. With 1,000 input references, the final result occupies **8,040 bytes** compared with **8,840 bytes** at baseline (`list.__sizeof__()`, excluding element objects). A filter keeping 500 items uses 4,200 bytes in both modes. The standard-library `statistics.correlation` case runs the entire function on two lists of 1,000 floats, including the two comprehensions that center the data.

**Trade-off.** The extra setup costs time on empty inputs. If the first callback clears a 4,096-item source, iteration correctly returns a one-item result, but it retains **32,808 bytes** versus **72 bytes** at baseline. These costs motivate trying deferred reservation on a later growth step. The patch is an experiment stored alongside the data. The comprehension, list, statistics and compiler regression suites passed on the experimental build (725 tests run, 6 skipped).

[Follow-up experiment on reserving at the fifth append](deferred/README.md)

## Reproduce

Use a separate source checkout at `59d9d17`, starting with a clean build directory. Apply the patch from this report and build CPython using the fork’s usual release configuration. The patch adds a private bytecode magic number and the compiler switch `-X listcomp_reserve`. The runner uses an empty cache directory and disables bytecode writes so that each worker compiles its own workload and standard-library sources in the selected mode.

```sh
git apply /path/to/list-comprehension/reserve.patch
./configure
make -j4
python3 /path/to/list-comprehension/compare.py /path/to/built/python --out samples.json
```

The two modes share one executable. Each of 20 blocks starts four fresh processes in alternating ABBA and BAAB order. Inputs are prepared outside the timer. Each worker warms the case, measures building and dropping the result and checks its digest against the other workers. Time columns are medians of geometric means within blocks. The paired time change is the median of the 20 within-block ratios. Its distribution-free interval uses the sixth and fifteenth ordered ratios. Measurements used an Apple M4, Clang 21 and a release build without PGO. [All 16 cases and raw samples](samples.json) · [Benchmark runner](compare.py)

Run `check.py` under both modes for mutable list inputs, custom iteration, exceptions and allocation measurements. Use `-B -X pycache_prefix=/path/to/empty/directory` in both invocations. The snapshot reports the Python allocations traced during construction and the final container size. [Correctness and memory checks](check.py) · [Experimental patch](reserve.patch)
