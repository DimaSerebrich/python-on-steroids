# M01 · Smaller buffers in CSV, JSON, StringIO and Base64

We compared this change with [4ef6ebb](https://github.com/DimaSerebrich/python-on-steroids/commit/4ef6ebbea985c50d8b39ba2a9a1bf97d7ef26c02), the previous Python on Steroids build. Both interpreters used CPython 3.15.3, Clang 21 and the same release configuration on an Apple M4 running macOS 27.2.1 (arm64).

## Where the memory goes

- [CSV](../../../Modules/_csv.c) allocates a record buffer on demand, starting at 64 code points for a short row. The writer allows some extra room for later fields and grows in 32,768-character increments for large records. The reader starts quoted fields at 128 code points. Both keep their buffers for reuse, so one unusually long row can still raise the memory held by a long-lived reader or writer.
- [JSON](../../../Modules/_json.c) writes escaped keys and string values directly into the output buffer. A byte lookup table counts extra characters for escapes. Custom Unicode separators can widen the output and require a temporary string in the ASCII encoder.
- [StringIO](../../../Modules/_io/stringio.c) can share a sufficiently long, exact `str` with the default newline setting. Partial reads, line iteration and truncation can use the compact Unicode data. Overwriting an existing character still creates a four-byte-per-character edit buffer. Small strings, subclasses and initial values that need newline handling keep their earlier path.
- [Base64](../../../Lib/base64.py) passes exact ASCII strings to the C decoder without making a `bytes` copy. For clean URL-safe data, `b64decode(..., altchars=b'-_')` can use the decoder’s native alphabet. Mixed alphabets retain their translation and warnings.

## Peak additional allocations

Inputs are prepared before starting `tracemalloc`. Peaks include output and temporary allocations for one operation. Each timing column gives the median percentage change in elapsed time across 12 pairs of fresh processes. Negative values mean less time. The second run doubled the timing loop counts. The measured peaks matched in both runs.

| Workload | Before (B) | M01 (B) | Peak change | Time change | Repeat |
| --- | ---: | ---: | ---: | ---: | ---: |
| Create a CSV writer and write three short fields | 131,489 | 673 | -99.49% | -21.68% | -21.14% |
| Reuse a warmed writer for the same row | 102 | 102 | 0.00% | +0.37% | -0.58% |
| Write a short row, then a 1,024-character field and two short fields | 132,506 | 6,074 | -95.42% | -1.86% | -2.77% |
| Read a record with a quoted comma | 16,951 | 1,079 | -93.63% | -9.96% | -8.70% |
| Keep 100 unused writers | 27,001 | 27,001 | 0.00% | — | — |
| Keep 100 writers after one short row each | 13,134,266 | 52,666 | -99.60% | — | — |
| Keep 100 readers after one quoted row each | 1,676,376 | 89,176 | -94.68% | — | — |
| Encode an array with 256 KiB of ASCII text containing newlines | 664,631 | 369,676 | -44.38% | -24.20% | -24.07% |
| Encode 8,192 repeats of Ukrainian text, quotes, emoji and LF with `ensure_ascii=False` | 886,174 | 492,890 | -44.38% | -10.22% | -8.74% |
| Encode a small dictionary with a two-item list | 1,145 | 1,145 | 0.00% | -0.33% | -0.09% |
| Open 256 KiB of text and read 128 characters | 1,048,945 | 425 | -99.96% | -99.20% | -99.19% |
| Open the same text and collect all 32,768 lines into a list | 2,931,744 | 1,883,224 | -35.76% | -5.87% | -4.43% |
| Write the text to an empty stream, rewind and read 128 characters | 1,376,529 | 328,122 | -76.16% | -80.94% | -79.99% |
| Open the text, truncate to 128 characters and get the value | 1,048,776 | 481 | -99.95% | -99.05% | -99.04% |
| Open the text, overwrite three characters and read eight | 1,048,825 | 1,048,881 | +0.01% | +0.81% | +2.36% |
| Decode 256 KiB of ASCII Base64 text | 459,098 | 196,921 | -57.11% | -7.03% | -6.86% |
| Decode the same input as bytes | 196,921 | 196,921 | 0.00% | -0.65% | +0.27% |
| Decode URL-safe bytes with `altchars=b'-_'` | 459,098 | 196,921 | -57.11% | -47.70% | -47.34% |
| Decode URL-safe text with `urlsafe_b64decode` | 459,098 | 196,921 | -57.11% | -5.80% | -6.04% |
| Decode a four-byte URL-safe token | 315 | 315 | 0.00% | -6.11% | -6.32% |

The CSV savings persist while the objects stay open. The 100 active writers held **13,134,212 → 52,612 B** in the same 509 traced blocks. The 100 readers held **1,676,244 → 89,044 B** in 788 blocks. The large ASCII JSON result held 295,549 B in both builds and the decoded Base64 result held 196,921 B in both. These two workloads save space while constructing the result.

The overwrite case used 56 extra bytes at peak and took 0.81–2.36% longer. A warmed CSV writer, a small JSON document and ordinary Base64 bytes showed unchanged peaks and small timing differences. No timings were taken for the groups of 100 CSV objects.

## Whole-process memory

Each workload ran in its own fresh process, five pairs per row. The first two columns show resident memory after preparing the input, sampled with `ps`. The last two show the process high-water mark from `getrusage` through the operation. All values are medians in MiB and include the interpreter.

| Workload | Initial RSS before | Initial RSS M01 | Peak before | Peak M01 |
| --- | ---: | ---: | ---: | ---: |
| 400 open CSV writers after one short row each | 22.75 | 22.80 | 29.30 | 23.09 |
| Encode an array containing 8 MiB of ASCII text with newlines | 30.78 | 31.11 | 48.86 | 40.16 |
| Open 8 MiB of ASCII text and read 128 characters | 30.78 | 30.77 | 62.80 | 30.77 |
| Decode 8 MiB of Base64 text | 30.77 | 30.83 | 44.83 | 36.86 |

An allocator can reserve space without touching every page. This matters for CSV, where a short record uses only the start of the buffer. RSS can also remain high after the result is dropped. The raw RSS samples include readings with the result held and after garbage collection.

## Verification

- Release test run across 40 test files, including consumers such as email, logging and HTTP. The runner reported 11,500 tests and 174 skips.
- Debug build with `--disable-gil --with-pydebug` and `-X gil=0`. The runner reported 4,985 tests and 109 skips, including a successful concurrent StringIO iteration test.
- The reference leak check passed for CSV, JSON, in-memory I/O, Base64 and binascii on the debug build with four warm-ups and three measured repetitions.
- [check.py](check.py) matched **48,567** observations per build against the corresponding baseline. These cover 31,000 StringIO observations, 1,959 CSV cases, 7,608 JSON outputs and 8,000 Base64 cases. The comparison includes exceptions, Base64 warnings, Unicode, newline modes, pickling and buffer boundaries.

## Reproduce

Build the baseline and the modified tree separately using the same compiler and configure arguments. Set `BASE` and `OPT` to absolute paths to their interpreter executables. Run from the modified repository root. Use matching free-threaded debug builds for the last three commands with `BASE_FT` and `OPT_FT`.

```sh
M=benchmarks/memory/m01
"$OPT" "$M/check.py" --base "$BASE" --opt "$OPT"
"$OPT" "$M/compare.py" --base "$BASE" --opt "$OPT" --output samples.json
"$OPT" "$M/compare.py" --base "$BASE" --opt "$OPT" --scale 2 --output repeat.json
"$OPT" "$M/compare.py" --base "$BASE" --opt "$OPT" --rss --rounds 5 --output rss.json
"$OPT" -m test -j5 test_csv test_json test_io test_base64 test_binascii \
  test_pickle test_codecs test_email test_httplib test_httpservers test_logging \
  test_plistlib test_xmlrpc test_configparser test_argparse test_unittest \
  test_marshal test_tempfile test_fileinput test_gzip test_zipfile test_tarfile \
  test_tomllib test_urllib test_dataclasses test_html test_htmlparser test_ipaddress test_urlparse
"$OPT_FT" -X gil=0 -m test -j4 test_io test_csv test_json test_base64 test_binascii \
  test_email test_pickle test_codecs
"$OPT" "$M/check.py" --base "$BASE_FT" --opt "$OPT_FT"
"$OPT_FT" -X gil=0 -m test -j4 -R 4:3 test_json test_csv test_io.test_memoryio \
  test_base64 test_binascii
```

[compare.py](compare.py) alternates build order, varies the hash seed between pairs and reverses workload order for half of the timing runs. It checks output digests before comparing timings. Timing and tracing run separately. The `live_blocks` field counts blocks retained at the snapshot, including bookkeeping. The `after_gc` field includes measurement overhead. Neither measures cumulative allocation traffic. RSS mode uses macOS or Linux units and requires `ps`.

Raw measurements are available for the [first run](samples.json), [longer repeat](repeat.json) and [RSS run](rss.json).
