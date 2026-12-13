# HTML, URL-safe Base64 and IP addresses in CPython 3.15.3

We compared two release builds of this fork on an Apple M4 running macOS 27.2.1. Both builds included the [ten urllib optimizations](../urllib/README.md). The baseline used the HTML, Base64 and IP address implementations from `1fc2f17`. All workloads called public Python APIs.

## Effects on callers

| Workload | Before, µs | After, µs | First run | Repeat |
| --- | ---: | ---: | ---: | ---: |
| Extract text with `HTMLParser` from one paragraph containing 96 character references | 27.6533 | 6.3462 | 4.37× | 4.34× |
| `urllib.parse.urlsplit` on 512 URLs with bracketed IPv6 hosts in rotation | 3.2467 | 2.3310 | 1.40× | 1.39× |

The HTML case includes constructing, feeding and closing the parser and joining the extracted text. It favors character reference conversion. The URL case exercises host validation on cache misses. Neither workload uses the network.

## Individual calls

| Function | Input | Before, µs | After, µs | First run | Repeat |
| --- | --- | ---: | ---: | ---: | ---: |
| `html.escape` | Short tag with Ukrainian text and quotes | 0.2973 | 0.0968 | 2.99× | 3.07× |
| `html.escape` | 4,096 plain characters | 2.5727 | 0.4576 | 5.56× | 5.59× |
| `html.escape` | 1,000 plain characters followed by `<test>` | 0.8199 | 0.2347 | 3.45× | 3.47× |
| `html.escape` | 256 repeated links | 21.6436 | 9.6293 | 2.22× | 2.22× |
| `html.unescape` | Three named references | 0.7038 | 0.2449 | 2.82× | 2.84× |
| `html.unescape` | Three numeric references | 0.9499 | 0.1146 | 8.24× | 8.24× |
| `html.unescape` | 4,096 plain characters | 0.1025 | 0.1024 | 1.00× | 0.99× |
| `base64.urlsafe_b64decode` | Encoded 32-byte token | 0.1916 | 0.1599 | 1.20× | 1.20× |
| `base64.urlsafe_b64decode` | Encoded 32 KiB payload | 17.8960 | 9.4742 | 1.89× | 1.90× |
| `ipaddress.IPv4Address` | `192.0.2.1` | 0.7373 | 0.1632 | 4.54× | 4.49× |
| `ipaddress.IPv6Address` | `2001:db8::1` | 1.0398 | 0.2454 | 4.27× | 4.23× |
| `ipaddress.IPv6Address` | `::ffff:192.0.2.1` | 2.1078 | 0.2505 | 8.50× | 8.50× |
| `ipaddress.IPv4Address` | Reject `192.0.2.256` and format the exception | 1.4015 | 1.4114 | 0.99× | 1.00× |

Each run used 12 pairs of fresh processes with alternating build order and the same hash seed within each pair. Workers checked output digests and warmed each case before timing. The repeat doubled the loop counts. Times are separate medians from the repeat. Speedups use the reciprocal of the median candidate-to-baseline ratio within pairs. Small differences in the two control cases are within roughly 1.5% in both series.

[First run](samples.json) · [Repeat](repeat.json) · [Benchmark code](compare.py)

## Implementation and checks

- [HTML](../../../Modules/_html.c) copies long stretches of plain text together. For short strings or dense markup it sizes the escaped output and fills one string. Decoding looks up named references in the live HTML5 dictionary. Exceptional numeric references use the existing Python tables and integer conversion rules.
- [Base64](../../../Lib/base64.py) passes ordinary URL-safe bytes to the existing C decoder in `binascii` with its URL-safe alphabet. This avoids allocating a translated copy. Mixed alphabets, mutable buffers and bytes subclasses keep the translation path and warning behavior.
- [IP parsing](../../../Modules/_ipaddress.c) converts valid ASCII address strings to integers. Python retains scope handling, validation messages, subclass hooks and the paths for integers and packed addresses.
- Both new C modules are optional. The HTML, HTML parser and IP address suites passed with their imports blocked.

The [differential check](check.py) passed 65,433 comparisons in each of the release and free-threaded debug builds. It compares return types and values, packed addresses and scopes, exception names and arguments, and Base64 warnings. Cases include every HTML5 entity name, Unicode and malformed references, mixed alphabets, IPv6 compression boundaries and embedded IPv4 addresses.

The release build passed 25 selected test suites. The free-threaded debug build passed eight suites with the GIL disabled and the three main suites passed reference leak checks.

## Reproduction

Use separate source trees with identical build options. For the baseline, use a copy of the fork with the urllib changes and the original `Lib/html/__init__.py`, `Lib/base64.py` and `Lib/ipaddress.py` from `1fc2f17`. Set `BASE_SRC` to that tree, and `BASE` and `OPT` to the corresponding baseline and candidate executables. Run from the candidate root.

```sh
bench=benchmarks/stdlib/html-base64-ip
"$OPT" -m test test_html test_htmlparser test_base64 test_binascii test_ipaddress test_urlparse
"$OPT" "$bench/check.py" "$BASE_SRC/Lib"
"$OPT" "$bench/compare.py" --base "$BASE" --opt "$OPT" --output /tmp/stdlib-first.json
"$OPT" "$bench/compare.py" --base "$BASE" --opt "$OPT" --scale 2 --output /tmp/stdlib-repeat.json
```
