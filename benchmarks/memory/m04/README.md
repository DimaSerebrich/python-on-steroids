# M04 · Fewer temporary copies

M04 reduces the extra memory needed to overwrite a buffer, convert quoted-printable data and encode query parameters. These measurements compare [M03 at 6685948](https://github.com/DimaSerebrich/python-on-steroids/commit/66859488796a2898d3fe53fc622ea5ac23c44c7d) with M04. Both release builds used CPython 3.15.3 and Clang 21 on the same Apple M4 running macOS 27.2.1 arm64.

## What changed

- [Bytearray slice assignment](../../../Objects/bytearrayobject.c) reads directly from an exact `bytes` source. The destination can still allocate when it changes size. Self-assignment, a view of the destination, subclasses and custom slice indices keep their existing behavior.
- [Quoted-printable](../../../Modules/binascii.c) writes into the result of `b2a_qp` and `a2b_qp`, then shrinks it if needed. Decoding a body without an equals sign can copy the input in one operation. Header decoding still handles underscores. In free-threaded builds, encoding takes a snapshot of inputs other than exact `bytes` so the sizing and writing passes see the same data.
- [URL encoding](../../../Modules/_urlparse.c) builds one table of allowed characters per query. Short fields and compact integers use small stack buffers. Long fields go directly into the query writer. Larger integers use the standard decimal formatter. The writer stops reserving extra space for the last value. The C path keeps its snapshots of mutable containers and defers unsupported inputs to Python.

## Per-call measurements

The table shows peak bytes traced during one call and the number of allocator requests. Arrows go from M03 to M04. Negative time changes mean less elapsed time. The repeat doubles the timing loop counts. Large inputs are 256 KiB unless specified. The destination and source of each slice assignment already exist when tracing begins.

| Workload | Peak bytes | Requests | Time change | Repeat |
| --- | ---: | ---: | ---: | ---: |
| Assign 11 bytes to an existing bytearray | 220 → 56 | 4 → 1 | -57.91% | -58.90% |
| Replace a full bytearray slice | 262,353 → 56 | 4 → 1 | -55.48% | -53.48% |
| Replace every other byte in a 512 KiB bytearray | 262,353 → 56 | 4 → 1 | -6.13% | -6.14% |
| Full slice from a memoryview | 262,353 → 262,353 | 4 → 4 | -0.97% | -1.53% |
| Full slice from another bytearray | 56 → 56 | 1 → 1 | -1.72% | -1.85% |
| Encode an 11-byte header | 63 → 48 | 2 → 1 | -11.56% | -10.63% |
| Decode an 11-byte header | 55 → 44 | 2 → 1 | -12.40% | -9.20% |
| Encode plain text | 538,301 → 269,167 | 2 → 1 | -0.95% | -0.56% |
| Decode plain text without escapes | 524,321 → 262,177 | 2 → 1 | -97.02% | -96.95% |
| Encode bytes with spaces, equals signs and 0xFF | 1,076,693 → 538,363 | 2 → 1 | -1.22% | -1.27% |
| Decode text with hex escapes | 393,249 → 262,177 | 2 → 2 | -30.42% | -26.67% |
| Encode a three-field query | 578 → 456 | 20 → 13 | -29.51% | -30.37% |
| Encode 256 string pairs | 5,665 → 5,615 | 539 → 27 | -54.74% | -53.87% |
| Encode 256 integer pairs | 2,542 → 2,497 | 532 → 31 | -72.25% | -71.65% |
| Encode a single plain query value | 589,964 → 262,243 | 7 → 4 | -14.77% | -14.64% |
| Encode a single query value with escapes | 1,179,788 → 524,387 | 7 → 4 | -8.42% | -8.41% |
| quote_plus on bytes with escapes | 524,329 → 524,329 | 1 → 1 | -1.84% | -1.85% |
| quote_from_bytes on plain text | 262,185 → 262,185 | 1 → 1 | -0.21% | -1.84% |
| Encode a sequence via the Python fallback | 364 → 364 | 13 → 13 | -0.60% | -2.30% |

For short query fields, only one temporary field string used to be live at a time. Removing those strings has a larger effect on the number of allocations than on peak memory. Decoding with hex escapes can still make two requests because the result shrinks to its final size. A slice assignment from a memoryview retains its copy to handle overlapping buffers.

## Process memory

Each row uses an 8 MiB plain input in a fresh process. Figures are medians in MiB across six pairs. We sample resident memory with `ps` before the operation, with the result held and after garbage collection. The peak is the process high-water mark from `getrusage` after the operation. It includes interpreter startup and input creation. The slice destination stays alive for all three samples.

| Workload | Before | Peak | Held | After GC |
| --- | ---: | ---: | ---: | ---: |
| Replace a full bytearray slice | 39.66 → 39.50 | 47.69 → 39.50 | 47.69 → 39.50 | 47.69 → 39.50 |
| Encode plain text | 31.61 → 31.35 | 48.08 → 39.59 | 48.08 → 39.59 | 48.08 → 39.59 |
| Decode plain text without escapes | 31.62 → 31.34 | 47.66 → 39.38 | 47.66 → 39.38 | 47.66 → 39.38 |
| Encode a single plain query value | 31.59 → 31.20 | 47.68 → 39.23 | 47.66 → 39.23 | 47.66 → 39.23 |

## Method and verification

[compare.py](compare.py) alternates build order across 12 pairs of fresh processes, changes the hash seed for each pair and reverses workload order in half of the pairs. The script checks output digests. Times include releasing the result. Each percentage is the median of the paired percentage changes. Small timing differences can vary with system load.

Timing, tracing and allocation counting run separately. The [M02 counter](../m02/count.c) counts malloc, calloc and realloc requests to the MEM and OBJ allocators during one call. The script compiles the helper in a temporary directory. `tracemalloc` excludes inputs prepared before the call and C stack storage. RSS runs use neither tracing nor the counter.

Raw measurements are in [samples.json](samples.json), [repeat.json](repeat.json) and [rss.json](rss.json).

[check.py](check.py) matched M03 in 18,500 cases per build. These cover 3,500 slice operations, 8,000 encodes, 4,000 decodes and 3,000 queries, including malformed input and Python fallback behavior. [threads.py](threads.py) ran 10,000 writes alongside 1,500 quoted-printable round trips and 1,500 query encodings with the GIL disabled.

The targeted CPython suite reported success in release (7,001 tests, 116 skipped) and free-threaded debug (7,011 tests, 111 skipped). Seven modules also passed a reference leak check. Linux and Windows remain untested.

## Reproduce

Build M03 and M04 with matching configure flags. Set `BASE` and `OPT` to the absolute paths of their GIL-enabled release interpreters. Set `BASE_FT` and `OPT_FT` to debug interpreters built with `--disable-gil --with-pydebug`. Use Bash or Zsh from the M04 repository root with Python headers and a C compiler available. RSS sampling requires macOS or Linux with `ps`.

```bash
M=benchmarks/memory/m04
"$OPT" "$M/compare.py" --base "$BASE" --opt "$OPT" --output samples.json
"$OPT" "$M/compare.py" --base "$BASE" --opt "$OPT" --scale 2 --output repeat.json
"$OPT" "$M/compare.py" --base "$BASE" --opt "$OPT" --rss --rounds 6 --output rss.json
"$OPT" "$M/check.py" --base "$BASE" --opt "$OPT"
"$OPT" "$M/check.py" --base "$BASE_FT" --opt "$OPT_FT"
"$OPT_FT" -X gil=0 "$M/threads.py"
tests=(
  test_bytes test_binascii test_quopri test_email test_urlparse test_urllib test_urllib2
  test_base64 test_memoryview test_buffer test_codecs test_free_threading.test_bytes_object
  test_capi.test_bytearray test_capi.test_bytes test_capi.test_unicode test_slice test_array
  test_struct test_urllib_response test_http_cookiejar test_http_cookies test_httplib
  test_wsgiref test_mimetypes test_mailbox test_html test_htmlparser test_gzip test_zipfile test_io
)
"$OPT" -m test -j4 "${tests[@]}"
"$OPT_FT" -X gil=0 -m test -j4 "${tests[@]}"
"$OPT_FT" -X gil=0 -m test -j4 -R 4:3 test_bytes test_binascii test_urlparse test_quopri test_capi.test_bytearray
"$OPT_FT" -X gil=0 -m test -j4 -R 4:3 test_urlparse test_urllib test_urllib2
```
