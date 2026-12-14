# M06 · Garbage collection and tuple caches

M06 reduces idle tuple storage and the number of tuples examined by the cyclic garbage collector. The baseline is [M05 at 035e3e4](https://github.com/DimaSerebrich/python-on-steroids/commit/035e3e46f5fe2c3fbde2387cc60723c5cc1d8b60). Both release builds used CPython 3.15.3 and Clang 21 on the same Apple M4 running macOS 27.2.1 arm64.

## What changed

### Reuse and release of tuple storage

After a tuple dies, CPython can keep its storage for the next tuple of that length. The references to its elements have already been released. There are 20 free lists for lengths 1 through 20, each capped at 2,000 entries.

In the GIL build, [tuple allocation](../../../Objects/tupleobject.c) records the lowest free list depth for each length. The counters cost 40 bytes per interpreter. A [generation 1 collection](../../../Python/gc.c) establishes a baseline. Subsequent collections can [trim the unused capacity](../../../Objects/object.c) observed over the previous interval. A bucket that empties during the interval keeps its full refill. Two limits control the trade-off.

- **128 entries** per size remain available when trimming a larger bucket. Smaller buckets keep their existing entries.
- **512 entries** per size is the maximum released in one generation 1 collection. This spreads the cleanup work across collections.

Full collections still clear the free lists. The free-threaded build already clears per-thread free lists during collection and keeps its previous policy. M06 leaves the GC thresholds unchanged.

### Fewer tuples to scan

Both builds can skip tracking exact tuple results when repeating or slicing a tuple that GC already knows it can ignore. Short tuples built from iterators can also skip tracking if every element has a type that does not participate in cyclic GC. The array transfer for more than 20 items keeps bulk copying and normal tracking. Concatenation retains the M05 tracking policy.

The tuple values and types stay the same. For these cases `gc.is_tracked()` can return false immediately, so GC inspection tools can see fewer objects before a collection. Tuples containing mutable containers that can form cycles still need tracking.

## Cache experiment

The benchmark creates and drops 2,000 tuples at each of the 20 lengths in turn. This deliberately fills the caches. The first three scenarios disable automatic GC and call `gc.collect(1)` five times. Between collections they reuse zero, 500 or 2,000 entries per length. The last scenario uses the default thresholds and creates 140,000 empty lists after the tuple burst. That workload triggered generation 1 collections without an explicit call to collect those caches.

Arrows go from M05 to M06. The figures below are bytes tracked by `tracemalloc`, including measurement overhead. Retained memory is sampled after the workload has dropped its results and before a final full collection. The same peak during the manual scenarios reflects the initial cost of filling the cache.

| Scenario | Retained bytes | Change | Peak bytes | After full GC |
| --- | ---: | ---: | ---: | ---: |
| Idle | 5,280,512 → 338,432 | -93.59% | 5,296,336 → 5,296,336 | 64 → 64 |
| Reuse 500 per size | 5,280,608 → 1,320,608 | -74.99% | 5,296,336 → 5,296,336 | 64 → 64 |
| Reuse 2,000 per size | 5,280,608 → 5,280,608 | +0.00% | 5,296,776 → 5,296,776 | 64 → 64 |
| Automatic GC | 5,284,632 → 342,552 | -93.52% | 14,260,776 → 9,318,696 | 64 → 64 |

### Time and reuse costs

The first timing includes the initial burst, reuse and collections. The last column is the median of each worker's longest explicit generation 1 collection. It measures wall time around the call. The automatic scenario has no explicit pause sample.

| Scenario | Time (ms) | Change | Repeat | Longest pause (µs) |
| --- | ---: | ---: | ---: | ---: |
| Idle | 2.97 → 3.08 | +14.76% | +10.73% | 4.0 → 138.8 |
| Reuse 500 per size | 4.92 → 5.75 | +11.63% | +20.26% | 3.8 → 147.0 |
| Reuse 2,000 per size | 11.18 → 11.19 | +2.60% | +1.86% | 4.1 → 4.2 |
| Automatic GC | 12.07 → 11.85 | +0.41% | -3.64% | — |

To measure the cost of a sudden return to the original demand, each worker runs one more full burst. When GC has released blocks, CPython has to request more storage from the allocator. These requests can be served from existing pools.

| Prior scenario | Refill requests | Refill time (ms) | Change | Repeat |
| --- | ---: | ---: | ---: | ---: |
| Idle | 661 → 38,101 | 2.25 → 2.53 | +11.13% | +6.93% |
| Reuse 500 per size | 661 → 30,661 | 2.17 → 2.26 | +8.70% | +12.99% |
| Reuse 2,000 per size | 661 → 661 | 2.16 → 2.10 | -3.44% | +4.87% |
| Automatic GC | 661 → 38,101 | 2.13 → 2.30 | +9.81% | +15.11% |

The idle scenario illustrates the cost of trimming. The median longest generation 1 pause rose from 4.0 to 138.8 µs. Refilling all 40,000 blocks immediately took 6.93–11.13% longer. In the fully reused scenario, the refill request count stayed at 661. With default GC thresholds, total workload time varied from 3.64% lower to 0.41% higher.

### Resident memory

Each run starts a fresh process. Sizes in MiB include the interpreter. The peak is the high-water mark from `getrusage`. The other columns use `ps` before the workload, after dropping its results and after a full collection. The allocator can keep pages for reuse after a free list shrinks, so the fall in traced bytes does not imply an equal fall in RSS.

| Scenario | Before | Peak | After workload | After full GC | After workload change |
| --- | ---: | ---: | ---: | ---: | ---: |
| Idle | 23.15 → 22.98 | 28.30 → 28.13 | 28.30 → 28.14 | 24.34 → 24.17 | -0.66% |
| Reuse 500 per size | 23.20 → 22.97 | 28.36 → 28.12 | 28.36 → 28.12 | 24.39 → 24.16 | -1.02% |
| Reuse 2,000 per size | 23.22 → 22.70 | 28.38 → 27.86 | 28.38 → 27.86 | 24.41 → 23.89 | -1.82% |
| Automatic GC | 23.20 → 22.87 | 37.98 → 33.07 | 29.98 → 30.07 | 24.98 → 25.07 | +0.36% |

## Tuple workloads

For the automatic GC runs we parse comma-separated integers using `tuple(map(int, line.split(',')))` or select alternate columns from a 16-element tuple using `row[::2]`. Each workload builds 40,000 rows, then 80,000 in the repeat. Timings include automatic collections during construction. Candidate counts come from `gc.get_stats()` across all generations in the first set of runs.

| Workload | GC candidates | Time (ms) | Change | Repeat |
| --- | ---: | ---: | ---: | ---: |
| Parse integer rows | 38,090 → 82 | 24.91 → 21.34 | -7.15% | -5.35% |
| Select alternating columns | 38,024 → 10 | 4.60 → 2.06 | -49.50% | -51.80% |

The following microbenchmarks separate an isolated call from building a batch and collecting generation 0. Automatic GC is disabled. A preallocated list holds 20,000 results, except for `range(1000)` which uses 256 results. The tracked column counts the results visible to GC before collection. Batch time adds construction and one generation 0 collection, excluding the diagnostic count. The two percentage columns apply to batch time.

| Operation | Tracked | One call (ns) | Batch + GC (ms) | Change | Repeat |
| --- | ---: | ---: | ---: | ---: | ---: |
| Create a pair | 0 → 0 | 54.0 → 49.0 | 1.501 → 1.360 | -13.24% | -11.18% |
| Concatenate two tuples | 20,000 → 20,000 | 57.8 → 61.6 | 2.604 → 2.409 | -7.04% | -1.99% |
| Repeat four integers three times | 20,000 → 0 | 62.8 → 59.3 | 3.056 → 1.331 | -54.34% | -53.16% |
| Reverse four integers | 20,000 → 0 | 77.6 → 68.1 | 2.448 → 1.580 | -31.85% | -28.03% |
| Convert a four-item tuple iterator | 20,000 → 0 | 84.7 → 76.9 | 2.758 → 1.773 | -32.22% | -31.55% |
| Convert range(8) | 20,000 → 0 | 116.5 → 110.2 | 3.699 → 2.859 | -27.55% | -26.09% |
| Convert range(1000) | 256 → 256 | 6679.9 → 6209.2 | 3.082 → 2.854 | -2.95% | -7.57% |
| Concatenate with a list element | 20,000 → 20,000 | 56.8 → 57.7 | 2.589 → 2.381 | -7.71% | -6.34% |
| Repeat with a list element | 20,000 → 20,000 | 62.9 → 57.0 | 2.893 → 2.827 | -1.76% | +8.01% |
| Reverse with a list element | 20,000 → 20,000 | 72.1 → 74.5 | 2.716 → 2.340 | +0.44% | +4.18% |

## Method and verification

[compare.py](compare.py) alternates the build order in 12 pairs of fresh processes and reverses the workload order in half the pairs. The repeat doubles timing iterations for individual calls and row counts for the two automatic tuple workloads. The cache workload and explicit GC batch sizes stay fixed. RSS uses six pairs per scenario with no tracing. Tables give medians and median paired percentage changes. The host had other active workloads. Small timings varied across processes, including on unchanged control paths.

Timing, tracing and request counting run in separate passes. We reuse the [M02 allocator counter](../m02/count.c) to count MEM and OBJ malloc, calloc and realloc calls during the refill. All benchmarks use GIL-enabled release builds. See [samples.json](samples.json), [repeat.json](repeat.json) and [rss.json](rss.json) for the raw data.

[check.py](check.py) matched M05 in 12,917 cases per build, including 5,000 derived tuple results and errors, 1,667 shared mutable values, 250 batches of hash and storage reuse, and 6,000 cycles checked with weak references. Separate unit tests check the intended tracking changes, reuse of active free lists and clearance on a full collection.

The targeted CPython suite passed on release (6,275 tests, 141 skipped) and free-threaded debug (6,323 tests, 146 skipped). Six modules passed reference leak checks and eight passed with the debug allocator. Linux and Windows remain unverified.

## Reproduce

Build M05 and M06 with matching configure flags. Set `BASE` and `OPT` to absolute paths to the GIL-enabled release executables. Set `BASE_FT` and `OPT_FT` to corresponding debug interpreters configured with `--disable-gil --with-pydebug`. Run from the M06 root in Bash or Zsh. The counter needs Python headers and a C compiler. RSS sampling supports macOS and Linux with `ps`.

```bash
M=benchmarks/memory/m06
"$OPT" "$M/compare.py" --base "$BASE" --opt "$OPT" --output samples.json
"$OPT" "$M/compare.py" --base "$BASE" --opt "$OPT" --scale 2 --output repeat.json
"$OPT" "$M/compare.py" --base "$BASE" --opt "$OPT" --rss --rounds 6 --output rss.json
"$OPT" "$M/check.py" --base "$BASE" --opt "$OPT"
"$OPT" "$M/check.py" --base "$BASE_FT" --opt "$OPT_FT"
tests=(
  test_tuple test_gc test_gc_stats test_sys test_capi.test_tuple test_capi.test_object
  test_capi.test_mem test_weakref test_weakset test_finalization test_tracemalloc
  test_class test_list test_dict test_set test_range test_iter test_iterlen
  test_itertools test_functools test_marshal test_pickle test_copy test_collections
  test_dataclasses test_opcache test_opcodes test_descr test_types test_builtin test_re
  test_json test_urlparse test_csv test_context test_structseq test_frame
  test_generators test_unittest test_free_threading.test_gc
  test_free_threading.test_list test_free_threading.test_dict
  test_free_threading.test_type
)
"$OPT" -m test -j4 "${tests[@]}"
"$OPT_FT" -X gil=0 -m test -j4 "${tests[@]}"
"$OPT_FT" -X gil=0 -m test -j4 -R 4:3 test_gc test_gc_stats test_tuple test_capi.test_tuple test_finalization test_weakref
PYTHONMALLOC=debug "$OPT" -X dev -m test -j4 test_tuple test_gc test_gc_stats test_capi.test_tuple test_finalization test_weakref test_list test_tracemalloc
```
