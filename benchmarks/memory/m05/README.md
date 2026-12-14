# M05 · Compact objects

M05 reduces the memory held by small class instances, regular expression matches and ranges. We compared [M04 at dcd73dc](https://github.com/DimaSerebrich/python-on-steroids/commit/dcd73dc01605eec5ad0af459b4996d3989418004) with M05 on an Apple M4 running macOS 27.2.1 arm64. Both CPython 3.15.3 release builds used Clang 21 and matching configure flags.

## What changed

### Small class instances

On a 64-bit build the [split dictionary header](../../../Include/internal/pycore_dict.h) has four bytes available before the first aligned value pointer. When the value array has capacity for at most four entries, those bytes store insertion order. This saves an eight-byte allocation suffix. [Standalone arrays](../../../Objects/dictobject.c) and arrays embedded in instances use the same size calculation. Larger capacities and 32-bit builds keep the trailing order array.

Capacity depends on the class and its allocation history. We created 64 instances of each class before measuring. In this test a two-attribute instance saved eight bytes, as did a regular three-field dataclass. A four-field dataclass and a slotted dataclass showed no change in traced bytes. The optimization preserves dynamic attributes and the order of keys exposed by `__dict__`.

### Regular expression matches

[Match objects](../../../Modules/_sre/sre.h) use the group count from the compiled pattern. Their variable-length storage starts at the first span. On 64-bit builds, [the engine](../../../Modules/_sre/sre.c) fits a pair of signed 32-bit offsets into one word when the original search end is at most 2,147,483,647. Larger search ends keep full-width offsets. Unmatched groups still return `(-1, -1)`.

On this build, `sys.getsizeof` fell from 120 to 96 bytes for a match without captures, from 184 to 128 with four captures and from 376 to 224 with 16. These sizes exclude the shared pattern, subject and any cached `regs` tuple.

### Ranges

For a zero start and unit step, [range](../../../Objects/rangeobject.c) reuses the nonnegative stop integer as its length. Negative stops give a length of zero. Other steps and starts use the existing calculation. The range object itself remains the same size. The saving comes from avoiding a second integer when the length would need one. Small cached integers such as 10 already share storage.

## Allocation and timing results

Arrows go from M04 to M05. Live and peak bytes cover 2,048 results held in a list allocated before tracing. Requests count calls to the allocator for one operation. Negative time changes mean less elapsed time. The repeat doubles the number of timed calls.

| Workload | Live bytes | Peak bytes | Requests | Time change | Repeat |
| --- | ---: | ---: | ---: | ---: | ---: |
| Empty instance | 147,608 → 131,224 | 147,608 → 131,224 | 1 → 1 | -0.55% | -0.79% |
| Two attributes | 180,376 → 163,992 | 180,376 → 163,992 | 1 → 1 | +2.29% | -1.26% |
| Three-field dataclass | 196,760 → 180,376 | 196,760 → 180,376 | 1 → 1 | +2.66% | +1.77% |
| Four-field dataclass | 213,144 → 213,144 | 213,144 → 213,144 | 1 → 1 | +0.75% | +5.93% |
| Three-field dataclass with slots | 114,840 → 114,840 | 114,840 → 114,840 | 1 → 1 | -4.03% | -5.59% |
| Keep the dictionary of a temporary Point | 213,144 → 196,760 | 213,232 → 196,840 | 3 → 3 | -1.71% | -1.16% |
| Add a fourth attribute to Record | 196,760 → 180,376 | 196,760 → 180,376 | 1 → 1 | +0.85% | +2.23% |
| Read two attributes and add them | 152 → 152 | 152 → 152 | 0 → 0 | +0.77% | -1.06% |
| Set two attributes and add them | 152 → 152 | 152 → 152 | 0 → 0 | +4.31% | +1.25% |
| Match without captures | 245,912 → 196,760 | 247,006 → 197,854 | 3 → 3 | -0.67% | -4.86% |
| Match with four captures | 376,984 → 262,296 | 378,142 → 263,454 | 3 → 3 | +0.67% | +2.30% |
| Match with 16 captures | 770,200 → 458,904 | 771,550 → 460,254 | 3 → 3 | +4.20% | +0.62% |
| Collect 16 matches from a request log | 6,406,634 → 4,572,050 | 6,408,120 → 4,573,536 | 40 → 40 | +0.76% | +0.28% |
| Read groups from an existing match | 163,992 → 163,992 | 163,992 → 163,992 | 1 → 1 | +5.63% | +1.96% |
| Read one span from an existing match | 131,224 → 131,224 | 131,224 → 131,224 | 1 → 1 | -1.48% | -4.29% |
| range(10) | 98,408 → 98,408 | 98,408 → 98,408 | 1 → 1 | -17.30% | -17.75% |
| range(10000) | 163,912 → 98,408 | 163,912 → 98,408 | 2 → 1 | -23.45% | -24.20% |
| range(n + 1) with n = 10000 | 229,448 → 163,912 | 229,448 → 163,912 | 3 → 2 | -21.91% | -23.64% |
| range(10**60) with a prepared stop | 213,096 → 98,408 | 213,204 → 98,408 | 5 → 1 | -74.71% | -75.31% |
| range(1, 10000, 3) | 163,912 → 163,912 | 163,912 → 163,912 | 2 → 2 | -3.28% | -4.61% |
| sum(range(50)) | 65,696 → 65,696 | 65,696 → 65,696 | 3 → 3 | -2.78% | -2.75% |

Collecting 16 matches from a request log used about 29% less traced memory and took 0.28–0.76% longer. Reading `groups()` on an existing match took 1.96–5.63% longer. Creating a four-field dataclass took 0.75–5.93% longer with no memory gain. The effect on short calls varied between runs. Creating `range(10000)` took 23.45–24.20% less time.

## Resident memory

Each row uses a separate process. The benchmark holds 300,000 instances or ranges, 200,000 matches with four captures or 100,000 matches with 16 captures. All sizes are in MiB and include the interpreter and the list of results.

| Workload | Before | Peak | Held | After GC | Held change |
| --- | ---: | ---: | ---: | ---: | ---: |
| Two attributes | 25.05 → 25.26 | 56.91 → 52.52 | 56.94 → 52.53 | 29.95 → 30.53 | -7.67% |
| Three-field dataclass | 25.16 → 25.30 | 57.01 → 57.15 | 57.02 → 57.15 | 30.03 → 30.15 | +0.36% |
| Match with four captures | 25.14 → 25.21 | 63.42 → 51.35 | 63.42 → 51.35 | 27.42 → 27.35 | -18.95% |
| Match with 16 captures | 25.16 → 25.24 | 63.12 → 47.71 | 63.12 → 47.71 | 26.12 → 26.71 | -24.34% |
| range(10000) | 24.93 → 25.30 | 52.20 → 43.36 | 52.20 → 43.36 | 31.20 → 30.36 | -16.97% |

The two-attribute class used 7.67% less resident memory with results held. The three-field dataclass showed no RSS improvement despite the reduction in requested bytes. Allocator size classes and page reuse can mask small changes. Dropping all results does not guarantee an immediate fall in RSS.

## Method and checks

[compare.py](compare.py) runs 12 pairs of fresh processes with alternating build order, a new hash seed per pair and reversed workload order in half the pairs. Output digests must match. Values are medians. Percentage changes are medians of paired changes and can differ from ratios of the displayed medians.

- Timing includes releasing each result. Inputs and compiled patterns are prepared ahead of time, except where the workload explicitly creates a new stop.
- The [M02 helper](../m02/count.c) counts MEM and OBJ malloc, calloc and realloc requests in a separate pass. `tracemalloc` measures live and peak allocations and records the remaining bytes after dropping the batch and collecting garbage. These readings include some bookkeeping.
- RSS uses six pairs per workload without tracing or allocator wrappers. The script reads `ps` before creating the batch, with results held and after collection. The peak comes from `getrusage` and includes startup.

See [samples.json](samples.json), [repeat.json](repeat.json) and [rss.json](rss.json) for the raw data.

[check.py](check.py) matched M04 on 4,800 instance dictionary cases, 5,000 regex cases and 6,000 range cases per build. [offsets.py](offsets.py) verified captures on both sides of the signed 32-bit limit using an anonymous mapping on a 64-bit host. It reserves a little over 2 GiB of virtual address space and touches only the end of the buffer.

The targeted suite passed in release (11,304 tests, 529 skipped) and free-threaded debug (11,342 tests, 527 skipped). Seven modules passed reference leak checks and ten passed with the debug allocator. Other platforms, including 32-bit systems, remain unverified.

## Reproduce

Build M04 and M05 using matching flags. Set `BASE` and `OPT` to the absolute paths of their GIL-enabled release interpreters. Set `BASE_FT` and `OPT_FT` to interpreters built with `--disable-gil --with-pydebug`. Run from the M05 root in Bash or Zsh with C headers and a compiler available. RSS sampling supports macOS and Linux with `ps`.

```bash
M=benchmarks/memory/m05
"$OPT" "$M/compare.py" --base "$BASE" --opt "$OPT" --output samples.json
"$OPT" "$M/compare.py" --base "$BASE" --opt "$OPT" --scale 2 --output repeat.json
"$OPT" "$M/compare.py" --base "$BASE" --opt "$OPT" --rss --rounds 6 --output rss.json
"$OPT" "$M/check.py" --base "$BASE" --opt "$OPT"
"$OPT" "$M/check.py" --base "$BASE_FT" --opt "$OPT_FT"
"$OPT" "$M/offsets.py"
"$OPT_FT" -X gil=0 "$M/offsets.py"
tests=(
  test_dict test_class test_dataclasses test_range test_re test_sys test_dictviews
  test_capi.test_dict test_capi.test_watchers test_descr test_descrtut test_typechecks
  test_types test_gc test_weakref test_pickle test_copy test_list test_set
  test_collections test_functools test_enum test_builtin test_iter test_iterlen
  test_itertools test_userdict test_ordered_dict test_defaultdict test_json test_csv
  test_urlparse test_urllib test_ipaddress test_email test_ast test_tokenize
  test_inspect test_patma test_struct test_dictcomps test_type_cache test_tracemalloc
  test_opcache test_opcodes test_weakset test_deque test_htmlparser test_string
  test_fnmatch test_glob test_pathlib test_pprint test_free_threading.test_dict
  test_free_threading.test_re test_free_threading.test_type
  test_free_threading.test_dict_watcher
)
"$OPT" -m test -j5 "${tests[@]}"
"$OPT_FT" -X gil=0 -m test -j5 "${tests[@]}"
"$OPT_FT" -X gil=0 -m test -j4 -R 4:3 test_dict test_class test_dataclasses test_range test_re test_capi.test_dict test_dictviews
PYTHONMALLOC=debug "$OPT" -X dev -m test -j4 test_dict test_class test_dataclasses test_re test_range test_capi.test_dict test_gc test_opcache test_dictviews test_tracemalloc
```
