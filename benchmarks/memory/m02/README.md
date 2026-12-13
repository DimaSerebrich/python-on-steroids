# M02 · Reusing repeated JSON values

A 100,000-order document with sequential IDs, an amount of `1500` and a status of `"paid"` used **7.34 MiB less Python memory** while the decoded result was alive. Each repeated field went from 100,000 distinct objects to one. All 100,000 dictionaries and their IDs were verified.

| One call to json.loads | M01 | M02 | Change | Repeat change |
| --- | ---: | ---: | ---: | ---: |
| Peak traced memory | 28.68 MiB | 21.33 MiB | −25.61% | −25.61% |
| Traced memory with result held | 28.68 MiB | 21.33 MiB | −25.61% | −25.61% |
| Allocator requests | 799,057 | 299,059 | −62.57% | −62.57% |
| Elapsed time | 25.87 ms | 14.93 ms | −41.91% | −42.59% |
| Peak process RSS | 60.68 MiB | 53.34 MiB | −12.31% | −12.49% |

In the separate process measurement, median RSS started at 30.84 MiB for M01 and 31.15 MiB for M02 with the input already loaded. It reached 60.70 and 53.35 MiB with the output held, then fell to 33.70 and 33.35 MiB after dropping the result and running garbage collection. The peak is sampled using `getrusage` before the next `ps` call, so the later RSS reading can differ slightly.

## Other inputs

Arrays contain 4,096 elements. Time columns show the paired percentage change in the first run and a repeat with twice as many timing iterations. Negative percentages mean less time.

| Input | M01 peak (B) | M02 peak (B) | Peak change | Requests, M01 → M02 | Time change | Repeat |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Orders as above | 1,202,135 | 886,604 | -26.25% | 31,798 → 11,320 | -44.71% | -43.68% |
| Events with unique IDs and usernames, three statuses and four Ukrainian cities | 1,610,447 | 1,185,116 | -26.41% | 41,015 → 25,389 | -14.23% | -13.68% |
| Repeated `"paid"` | 218,870 | 34,531 | -84.22% | 4,148 → 52 | -29.47% | -29.41% |
| Repeated `"Київ"` encoded with Unicode escapes | 304,942 | 34,608 | -88.65% | 20,533 → 57 | -83.30% | -82.86% |
| Repeated `1500` | 165,622 | 34,518 | -79.16% | 4,148 → 52 | -28.10% | -26.69% |
| Unique ASCII usernames | 255,734 | 255,670 | -0.03% | 4,148 → 4,147 | +1.29% | +1.09% |
| Unique integers starting at 2,000 | 165,622 | 165,558 | -0.04% | 4,148 → 4,147 | +0.19% | +2.64% |
| Small integers from 0 to 99 | 34,550 | 34,486 | -0.19% | 52 → 51 | +1.59% | +1.54% |
| One small order | 1,988 | 1,804 | -9.26% | 18 → 16 | -1.47% | -2.77% |
| Two distinct key slots, `id` and `ok` | 886,692 | 886,508 | -0.02% | 19,510 → 11,318 | -35.76% | -36.11% |
| Two colliding keys, `id` and `item` | 886,694 | 886,694 | 0.00% | 19,510 → 19,510 | +0.94% | +2.52% |

The cost of checking for reuse shows up in arrays of unique values, small integers already shared by the interpreter and keys that repeatedly displace each other. The two runs measured up to 2.64% extra time on those inputs. For the repeated string array, live traced blocks fell from 4,104 to 8. For the smaller order array, 96 traced bytes remained after collection in both builds, including measurement overhead.

## How it works

The [C JSON decoder](../../../Modules/_json.c) keeps its tables in the current scanner call. A nested decode or another thread gets separate tables. References are released on both success and error. No global interning or new public option is involved.

- Plain object keys up to 64 characters can reuse a previously checked key directly from the input. An escape, long key or slot collision creates the usual key dictionary and transfers the existing entries. That dictionary preserves key identity across the document and can still grow with the number of distinct keys.
- The value cache holds up to 32 strings of 2–64 characters. It checks the complete contents before sharing, including characters after embedded nulls. Escapes are compared after decoding. One additional reference handles identical short escape spellings by comparing the validated input including its closing quote.
- Four slots hold built-in integers of up to 18 digits outside CPython’s small integer pool. Floats, larger integers and custom numeric parsers keep their existing behavior. Mutable lists and dictionaries remain independent.
- String and integer lookups each stop filling their table after 32 consecutive misses. A long run of unique values early in a document can therefore limit savings later in that document.

Object identity can change for equal strings and integers. Use `==` for value comparisons. The pure Python decoder is unchanged.

## Measurement details

The baseline is [M01](../m01/README.md) on top of `4ef6ebb`. Both builds used the same CPython 3.15.3 release interpreter configuration and Clang 21 on an Apple M4 with macOS 27.2.1. The only production code changed since M01 was `Modules/_json.c`. The M01 and M02 source SHA-256 digests are listed below.

| Version | SHA-256 |
| --- | --- |
| M01 | `16361b7b6caea73b42ab1872df642339e852260a8f9531e3381915e9a1d6722e` |
| M02 | `aa05272b3cfb075c83d63371e7190383d56d459f9c68dfb6f7cf529d9bab0437` |

[compare.py](compare.py) runs 12 pairs of fresh processes, alternating the order of builds, rotating hash seeds and reversing the order of the smaller cases for half of the pairs. Values are medians. Changes use the median of the paired ratios, so they can differ slightly from ratios of the displayed medians.

- Timing, allocation counting, tracing and process RSS run separately. Inputs are prepared before the measured call. Timing includes disposal of the result.
- [count.c](count.c) wraps the MEM and OBJ allocators during one call in a disposable single-threaded benchmark process. It counts malloc, calloc and realloc requests, including temporaries. It excludes the RAW domain. The benchmark compiles this helper in a temporary directory.
- `tracemalloc` measures additional Python allocations and excludes C stack storage. Snapshot block counts include measurement overhead and tell how many blocks were still live at the snapshot.
- RSS includes interpreter and input. The process measurement uses a fresh worker for each large document, without the counter or tracing.

The [first run](samples.json) and [longer run](repeat.json) include the raw pairs.

## Reproduce

Use [M01 at bd1a268](https://github.com/DimaSerebrich/python-on-steroids/commit/bd1a26834560cabda434c7d2937f88ea543a505d) as the baseline and build M02 in a separate directory. Run the comparison from the M02 repository root.

```sh
M=benchmarks/memory/m02
```

<details>
<summary>Reconstruct the M01 decoder if you only have the M02 tree and revision 4ef6ebb</summary>

Set `M01_SRC` to a separate disposable copy of the M02 sources. The [baseline patch](m01-json.patch) recreates the M01 decoder in that copy. Skip this step if you checked out `bd1a268`.

```sh
git show 4ef6ebb:Modules/_json.c > "${M01_SRC:?Set M01_SRC to the baseline copy}/Modules/_json.c" &&
  patch -s -p1 -d "$M01_SRC" < "$M/m01-json.patch"
```

</details>

Build both interpreters separately with identical flags. Set `BASE` and `OPT` to the M01 and M02 release executables. The measurement script expects matching GIL-enabled builds, a C compiler with Python headers, and macOS or Linux with `ps`. Use matching debug builds configured with `--disable-gil --with-pydebug` for `BASE_FT` and `OPT_FT`.

```sh
"$OPT" "$M/compare.py" --base "$BASE" --opt "$OPT" --output samples.json
"$OPT" "$M/compare.py" --base "$BASE" --opt "$OPT" --scale 2 --output repeat.json
"$OPT" "$M/check.py" --base "$BASE" --opt "$OPT"
"$OPT" "$M/check.py" --base "$BASE_FT" --opt "$OPT_FT"
"$OPT" -m test -j5 test_json test_csv test_io test_base64 test_binascii test_dataclasses \
  test_pickle test_decimal test_long test_float test_str test_unicodedata test_dict test_gc \
  test_marshal test_plistlib test_tomllib test_httpservers test_httplib test_urllib test_logging \
  test_configparser test_xmlrpc test_email test_argparse test_unittest test_sysconfig
"$OPT_FT" -X gil=0 -m test -j4 test_json test_pickle test_str test_unicodedata test_dict \
  test_long test_float test_gc test_dataclasses test_logging test_tomllib
"$OPT_FT" -X gil=0 -m test -j3 -R 4:3 test_json.test_decode test_json.test_unicode \
  test_json.test_fail test_json.test_scanstring test_json.test_speedups
```

[check.py](check.py) matched 12,790 observations per build, including invalid input, offsets and hooks. A decoder shared by eight workers passed 2,000 calls per build. The release suite reported 10,710 tests with 168 skips. The free-threaded debug suite reported 2,470 tests with 72 skips. Five JSON modules passed the reference leak check across 123 tests.
