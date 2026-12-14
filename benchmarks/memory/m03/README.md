# M03 · Reserving space for lists, dictionaries and sets

M03 changes the initial capacity of selected built-in containers. Measurements compare the same operations with [M02 at 244573f](https://github.com/DimaSerebrich/python-on-steroids/commit/244573f797d5a270c6ef088eb774e29308b7f884) on an Apple M4, macOS 27.2.1, arm64. Both release builds used CPython 3.15.3 and Clang 21 with the same configuration.

## What changed

- [Lists](../../../Objects/listobject.c) can start with four slots when converting a short built-in dictionary, its keys, values or items, or a set or frozenset. Two or three elements used to reserve eight slots. Four slots leave room for at least one append. An existing list with a buffer keeps the normal growth policy.
- [Dictionaries](../../../Objects/dictobject.c) skip allocating a table for an empty dictionary or set passed to `fromkeys`. When a set contains only exact strings, the new dictionary can use compact entries and reuse the hashes from the set. A scan under the set lock checks eligibility. Mixed types, string subclasses, very sparse tables and watched destinations use the general path. The change also covers `frozendict.fromkeys`.
- [Sets](../../../Objects/setobject.c) can reserve a table once when filling an empty inline table from a built-in `range`. This applies to both `set` and `frozenset` for 19–65,536 elements with a machine-sized range iterator. A smaller table is chosen only when it would be at most half full. On subsequent growth, clean small tables return to the usual sequence of sizes. The set constructor does not consult arbitrary length hints.

Only the container allocation is predictable from the element count. Memory for the objects themselves depends on the input. Set layout can change iteration order, so compare set contents independently of order.

## Per-container results

Sizes are shallow `sys.getsizeof` readings in bytes, including the container header and excluding referenced objects. Negative time changes mean less elapsed time. The repeat doubles the timing loop counts.

| Workload | M02 (B) | M03 (B) | Size change | Time change | Repeat |
| --- | ---: | ---: | ---: | ---: | ---: |
| List of three dictionary keys | 120 | 88 | -26.67% | -1.80% | -1.44% |
| List of three dictionary items | 120 | 88 | -26.67% | +2.16% | +2.19% |
| List from a three-string set | 120 | 88 | -26.67% | -4.73% | -4.68% |
| Three keys, then append once | 120 | 88 | -26.67% | -7.56% | -5.42% |
| Extend a nonempty list with three keys | 120 | 120 | 0.00% | +1.25% | +5.44% |
| Five keys, then extend by two | 120 | 120 | 0.00% | +2.23% | +0.23% |
| List from a three-item tuple | 88 | 88 | 0.00% | -0.20% | +3.16% |
| fromkeys on an empty set | 224 | 64 | -71.43% | -19.71% | -19.17% |
| fromkeys on 32 field names in a set | 1,168 | 832 | -28.77% | -18.10% | -17.95% |
| fromkeys on 1,024 strings in a set | 36,952 | 26,032 | -29.55% | -34.39% | -34.62% |
| fromkeys on 32 integers in a set | 1,168 | 1,168 | 0.00% | -9.57% | -8.92% |
| fromkeys on a set of strings, an integer and None | 1,168 | 1,168 | 0.00% | -1.49% | +0.22% |
| fromkeys on a set reduced from 1,024 strings to three | 224 | 224 | 0.00% | -0.81% | +0.11% |
| Set from range(5) | 728 | 728 | 0.00% | +0.82% | +2.53% |
| Set from range(32) | 2,264 | 1,240 | -45.23% | -9.78% | -7.65% |
| Set from range(100) | 8,408 | 4,312 | -48.72% | -19.93% | -19.76% |
| Frozenset from range(100) | 8,408 | 4,312 | -48.72% | -23.04% | -23.58% |
| Set from range(152) | 8,408 | 8,408 | 0.00% | -11.56% | -10.38% |
| Set from range(1000) | 32,984 | 32,984 | 0.00% | -8.11% | -8.04% |
| Set from range(0, 6400, 64) | 8,408 | 4,312 | -48.72% | -19.87% | -20.76% |
| Set from range(100), then add one element | 8,408 | 4,312 | -48.72% | -23.52% | -23.49% |
| Set from range(100), then extend to 160 | 8,408 | 8,408 | 0.00% | +2.43% | +3.75% |
| Set from an iterator over range(100) | 8,408 | 8,408 | 0.00% | -0.03% | -0.91% |
| Set from a list of 100 integers | 8,408 | 8,408 | 0.00% | -2.21% | -1.25% |

The largest time increase was 5.44% for extending an existing list with three keys, compared with 1.25% in the first run. Collecting three dictionary items took about 2% longer in both runs. Growing a set from 100 to 160 elements cost 2.43–3.75% more time and brought its final size back to 8,408 bytes in both builds. The temporary peak for 200 such sets increased by 2,048 bytes. A smaller initial buffer can bring forward a later resize.

## Memory with results held

The first table reports traced bytes for a whole batch. The last column counts allocator requests for one operation. Smaller allocations can save memory even when the number of requests stays the same.

| Workload | Results | Live bytes M02 → M03 | Peak bytes M02 → M03 | Requests M02 → M03 |
| --- | ---: | ---: | ---: | ---: |
| List of three dictionary keys | 2,000 | 256,336 → 192,336 | 256,382 → 192,382 | 2 → 2 |
| List of three dictionary items | 2,000 | 640,336 → 576,336 | 640,376 → 576,376 | 6 → 6 |
| fromkeys on 32 field names in a set | 1,000 | 1,177,016 → 841,016 | 1,177,016 → 841,016 | 3 → 3 |
| fromkeys on 1,024 strings in a set | 50 | 1,848,232 → 1,302,232 | 1,848,232 → 1,302,232 | 3 → 3 |
| Set from range(100) | 500 | 4,208,344 → 2,160,344 | 4,210,392 → 2,160,344 | 5 → 3 |
| Set from range(1000) | 50 | 1,649,800 → 1,649,800 | 1,657,992 → 1,649,800 | 6 → 3 |
| Set from range(100), then extend to 160 | 200 | 1,683,384 → 1,683,384 | 1,685,432 → 1,687,480 | 6 → 5 |

The second table shows whole-process resident memory in MiB for larger batches. Inputs were prepared before the initial sample. The last column compares RSS while all results are alive.

| Workload | Results | Initial M02 → M03 | Held M02 → M03 | After GC M02 → M03 | Held change |
| --- | ---: | ---: | ---: | ---: | ---: |
| List of three dictionary keys | 200,000 | 22.78 → 23.07 | 48.76 → 42.93 | 25.45 → 25.93 | -12.02% |
| fromkeys on 32 field names in a set | 40,000 | 22.75 → 23.01 | 77.74 → 55.56 | 75.79 → 53.58 | -28.56% |
| Set from range(100) | 5,000 | 23.12 → 22.88 | 63.37 → 43.50 | 63.37 → 43.52 | -31.17% |

## Measurement details

[compare.py](compare.py) runs matching release interpreters in fresh processes. Build order alternates, the hash seed changes between pairs, and half the runs reverse the workload order. Output digests must match within each pair. The runner sorts set results before hashing them. Values are medians. Percentage changes are medians of the paired ratios, so they can differ slightly from the ratios of the displayed values.

- Timing and tracing run separately. The elapsed time includes releasing the result. Input construction is outside the timed operation except where a view or iterator is part of the workload.
- The [M02 allocation counter](../m02/count.c) measures requests to the MEM and OBJ allocators during a single call in a disposable single-threaded release process. It counts malloc, calloc and realloc requests. The benchmark compiles the helper in a temporary directory.
- `tracemalloc` starts after preparing the inputs. The live and peak totals include an outer list holding the results. After dropping the batch and collecting garbage, measurements can include a few bytes of bookkeeping.
- RSS runs use separate processes without tracing or the allocator counter. The runner samples `ps` before the batch, while results are live and after collection. It records the high-water mark from `getrusage` immediately after creating the batch. The allocator can keep pages resident after objects are freed.

Raw data includes [12 timing and allocation pairs](samples.json), [12 longer pairs](repeat.json) and [six RSS pairs](rss.json).

## Verification

The release build ran 9,525 tests across 48 files with 131 skips. The free-threaded debug build ran 2,884 tests across 24 files with 80 skips. Seven suites passed the reference leak check. [check.py](check.py) matched 8,765 observations against M02 in each configuration. It covers empty inputs, deletions, collisions, string subclasses, mutable defaults, range boundaries, large integers, negative steps and subsequent changes to the collections.

## Reproduce

Build M02 and M03 separately using the same configure flags. Set `BASE` and `OPT` to the absolute paths to their GIL-enabled release executables. Set `BASE_FT` and `OPT_FT` to the corresponding debug interpreters configured with `--disable-gil --with-pydebug`. The allocation measurements need Python headers and a C compiler. RSS mode supports macOS and Linux with `ps`.

Run from the M03 repository root in Bash or Zsh.

```bash
M=benchmarks/memory/m03
"$OPT" "$M/compare.py" --base "$BASE" --opt "$OPT" --output samples.json
"$OPT" "$M/compare.py" --base "$BASE" --opt "$OPT" --scale 2 --output repeat.json
"$OPT" "$M/compare.py" --base "$BASE" --opt "$OPT" --rss --rounds 6 --output rss.json
"$OPT" "$M/check.py" --base "$BASE" --opt "$OPT"
"$OPT" "$M/check.py" --base "$BASE_FT" --opt "$OPT_FT"
core=(
  test_list test_dict test_set test_sys test_range test_listcomps test_dictcomps
  test_setcomps test_dictviews test_iter test_iterlen test_collections test_copy test_pickle
  test_builtin test_gc test_capi.test_set test_capi.test_dict test_capi.test_list
  test_capi.test_watchers
)
other=(
  test_json test_csv test_dataclasses test_functools test_itertools test_ordered_dict
  test_defaultdict test_userdict test_userlist test_weakset test_weakref test_sort test_hash
  test_tuple test_marshal test_statistics test_enum test_types test_descr test_abc test_ast
  test_patma test_tomllib test_zipfile test_configparser test_inspect test_html
  test_unittest
)
ft=(
  test_free_threading.test_list test_free_threading.test_dict test_free_threading.test_set
  test_free_threading.test_dict_watcher
)
"$OPT" -m test -j5 "${core[@]}" "${other[@]}"
"$OPT_FT" -X gil=0 -m test -j4 "${core[@]}" "${ft[@]}"
"$OPT_FT" -X gil=0 -m test -j4 -R 4:3 test_list test_dict test_set test_dictviews test_capi.test_set test_capi.test_list test_capi.test_dict
```
