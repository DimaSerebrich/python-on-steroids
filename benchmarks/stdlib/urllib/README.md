# URL and HTTP processing in CPython 3.15.3

[The C module](../../../Modules/_urlparse.c) accelerates ten public functions in [urllib.parse](../../../Lib/urllib/parse.py) and [urllib.request](../../../Lib/urllib/request.py). Applications keep their existing imports. Each measurement below uses the public Python API.

## Requests 2.34.2

The [Requests workload](../../applications/requests/prepare_request.py) prepares requests without sending them. The Python builds used the same unmodified Requests distribution. Both builds produced identical methods, URLs, ordered headers and bodies.

| Workload | Before all changes, µs | After, µs | Full time change | Last nine, first run | Last nine, repeat |
| --- | ---: | ---: | ---: | ---: | ---: |
| GET with query parameters | 43.53 | 33.39 | -23.17% | -18.31% | -18.45% |
| POST with JSON | 38.15 | 34.79 | -8.75% | -7.47% | -7.14% |

The **full** comparison uses fork revision `1fc2f17` as its baseline. The **last nine** comparisons use the local intermediate build that already accelerated [quote_from_bytes](../quote-from-bytes/README.md). Their percentages use different baselines and should not be added.

## Function timings

| Function | Input | Before all changes, µs | After, µs | Full speedup | Last nine, repeat |
| --- | --- | ---: | ---: | ---: | ---: |
| `quote_from_bytes` | Bytes with spaces and & | 0.4082 | 0.0497 | 8.12× | 1.01× |
| `unquote_to_bytes` | Three % escapes | 0.5469 | 0.0465 | 11.80× | 11.64× |
| `quote_plus` | Spaces and & | 0.5822 | 0.0584 | 10.01× | 3.72× |
| `unquote_plus` | Two plus signs and %26 | 0.8774 | 0.0730 | 11.98× | 12.42× |
| `urlencode` | Four pairs including a repeated key | 3.0540 | 0.3348 | 9.17× | 6.23× |
| `parse_qsl` | Four query fields | 2.4847 | 0.3062 | 8.16× | 8.11× |
| `parse_qs` | Three keys, one repeated | 2.7660 | 0.3423 | 8.06× | 8.08× |
| `urlsplit` | 512 URLs in rotation | 1.2193 | 0.5315 | 2.30× | 2.29× |
| `urlsplit` | One cached URL | 0.0473 | 0.0485 | 0.99× | 1.00× |
| `urljoin` | Relative path with .. and . | 2.1371 | 0.7696 | 2.79× | 2.73× |
| `parse_http_list` | Three fields including a quoted comma | 1.9370 | 0.1481 | 13.03× | 12.60× |

Each series alternated which build ran first across 12 pairs of fresh processes on an Apple M4 running macOS. Workers shared the same hash seed within a pair. Times are medians. Ratios and percentage changes are calculated within pairs before taking the median. The full and first incremental runs used 4,000 preparations per case and worker. The repeat used 8,000. Cache hits in `urlsplit` return before reaching the new C code. They took 1.38% longer in the full comparison, with no consistent difference across the three series.

[Full comparison](full.json) · [First incremental run](samples.json) · [Incremental repeat](repeat.json) · [Benchmark](compare.py)

## Scope and compatibility

- Quoting writes escaped bytes and form spaces directly. Fields up to 64 bytes use a bounded scratch buffer. Longer inputs use a sizing pass. The bytearray quoting path takes a snapshot.
- Decoding preserves malformed percent escapes. The query parser decodes names and values separately and groups repeated keys directly for `parse_qs`. Strict parsing, field limits, custom separators and non-default text codecs retain Python's validation.
- `urlencode` handles simple ordered pairs with scalar string, byte or integer fields. Nested sequences, custom mappings and custom quote functions keep the Python implementation.
- The ASCII splitter delegates control cleanup, Unicode host checks and bracket validation to the existing Python code. `urljoin` uses a stack of slash-separated segments for ASCII paths. The HTTP list parser respects quoted commas and backslash escapes.
- If the extension is unavailable, all ten functions retain their Python implementations.

## Reproduction

Build the original fork at `1fc2f17` and the candidate in separate source trees with identical configure flags. Set `BASE` and `OPT` to the executables and `BASE_SRC` to the original checkout. Use a directory containing the [pinned Requests dependencies](../../applications/requests/requirements.txt). Run from the candidate root.

```sh
bench=benchmarks/stdlib/urllib
packages=$(mktemp -d)
python3 -m pip install --target "$packages" -r benchmarks/applications/requests/requirements.txt
"$OPT" -m test test_urlparse test_urllib test_urllib2 test_urllib2_localnet
"$OPT" "$bench/check.py" "$BASE_SRC/Lib/urllib"
python3 "$bench/compare.py" --base "$BASE" --opt "$OPT" --packages "$packages" --output "$packages/full.json"
```

[The differential check](check.py) compares values, result types, exception types and arguments. Coverage includes every two-byte suffix after a percent sign, malformed escapes, Unicode, repeated keys, relative paths, empty URL components and quoted HTTP fields. The release and free-threaded debug builds each passed 158,754 comparisons. The release build passed 24 selected test suites, the free-threaded debug build passed seven, and the three main urllib suites passed with the extension blocked.
