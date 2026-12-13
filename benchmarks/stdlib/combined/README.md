# Standard library benchmarks with all three groups enabled

We compared the interpreter in this checkout with fork revision `1fc2f17` before the 22 standard library optimizations. Both builds already included the same earlier [built-in type changes](../../core-types/README.md). We used CPython 3.15.3, Clang 21, matching release build options and an Apple M4 running macOS 27.2.1.

Each table uses 12 pairs of fresh processes with alternating build order and matching hash seeds within each pair. Each worker warmed up the operations before timing. The times are independent medians in microseconds. We first divided the new time by the old time in each pair, then took the median ratio. Speedup is its reciprocal. A negative time saving means the new measurement took longer.

The earlier reports for [URLs](../urllib/README.md), [HTML and addresses](../html-base64-ip/README.md) and [data conversion](../json-csv-dataclasses/README.md) measured changes at different stages of development. The tables below use one baseline throughout.

## Workloads

Both interpreters loaded the same unmodified Requests 2.34.2 package. Request preparation checks the method, URL, ordered headers and body. The JSON body and response workloads use 32 orders. The HTTP cases run entirely in memory. The HTML case includes constructing and closing the parser and joining the extracted text.

| Operation and input | Before, µs | After, µs | Speedup | Time saved | Faster pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Requests prepares a GET with repeated query parameters | 42.4012 | 32.7689 | 1.30× | 22.78% | 12/12 |
| Requests prepares a POST with one JSON order | 37.7009 | 34.2248 | 1.10× | 8.94% | 12/12 |
| Requests prepares the JSON body for 32 orders | 16.6380 | 15.1258 | 1.10× | 9.47% | 12/12 |
| Requests parses 32 orders with `Response.json()` | 18.9224 | 17.0394 | 1.11× | 10.18% | 12/12 |
| `HTMLParser` extracts text containing 96 character references | 27.3321 | 6.2888 | 4.43× | 77.45% | 12/12 |
| `csv.DictReader` reads a header and 32 records | 22.6269 | 18.1195 | 1.25× | 20.04% | 12/12 |

## URL and HTTP calls

| Operation and input | Before, µs | After, µs | Speedup | Time saved | Faster pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| `quote_from_bytes` on bytes with spaces and an ampersand | 0.4050 | 0.0496 | 8.21× | 87.82% | 12/12 |
| `unquote_to_bytes` on three percent escapes | 0.5438 | 0.0463 | 11.58× | 91.36% | 12/12 |
| `quote_plus` on text with spaces and an ampersand | 0.5805 | 0.0587 | 9.81× | 89.81% | 12/12 |
| `unquote_plus` on two plus signs and `%26` | 0.8754 | 0.0729 | 11.86× | 91.57% | 12/12 |
| `urlencode` on four pairs including a repeated key | 3.0638 | 0.3319 | 9.24× | 89.18% | 12/12 |
| `parse_qsl` on four query fields | 2.4781 | 0.3022 | 8.23× | 87.85% | 12/12 |
| `parse_qs` on three keys with one repeated | 2.7264 | 0.3404 | 8.03× | 87.55% | 12/12 |
| `urlsplit` on 512 URLs in rotation | 1.2008 | 0.5256 | 2.31× | 56.77% | 12/12 |
| `urlsplit` on a cached URL | 0.0478 | 0.0469 | 1.00× | 0.48% | 6/12 |
| `urlsplit` on 512 URLs with IPv6 hosts in rotation | 3.1728 | 2.3074 | 1.37× | 27.16% | 12/12 |
| `urljoin` on a path containing `..` and `.` | 2.1068 | 0.7592 | 2.78× | 64.06% | 12/12 |
| `parse_http_list` on three fields including a quoted comma | 1.8999 | 0.1478 | 12.70× | 92.12% | 12/12 |

## HTML, URL-safe Base64 and IP addresses

| Operation and input | Before, µs | After, µs | Speedup | Time saved | Faster pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| `html.escape` on a short tag containing Ukrainian text and quotes | 0.2992 | 0.0984 | 3.05× | 67.22% | 12/12 |
| `html.escape` on 4,096 plain characters | 2.5759 | 0.4570 | 5.54× | 81.94% | 12/12 |
| `html.escape` on 1,000 plain characters followed by `<test>` | 0.8139 | 0.2334 | 3.46× | 71.08% | 12/12 |
| `html.escape` on 256 links | 21.2329 | 9.5048 | 2.25× | 55.63% | 12/12 |
| `html.unescape` on three named references | 0.7033 | 0.2446 | 2.87× | 65.20% | 12/12 |
| `html.unescape` on three numeric references | 0.9502 | 0.1147 | 8.27× | 87.90% | 12/12 |
| `html.unescape` on 4,096 plain characters | 0.1038 | 0.1040 | 0.99× | -0.94% | 3/12 |
| `urlsafe_b64decode` on an encoded 32-byte token | 0.1888 | 0.1596 | 1.19× | 15.79% | 12/12 |
| `urlsafe_b64decode` on an encoded 32 KiB payload | 18.0942 | 9.4606 | 1.90× | 47.25% | 12/12 |
| `IPv4Address("192.0.2.1")` | 0.7460 | 0.1646 | 4.49× | 77.71% | 12/12 |
| `IPv6Address("2001:db8::1")` | 1.0500 | 0.2471 | 4.25× | 76.46% | 12/12 |
| `IPv6Address("::ffff:192.0.2.1")` | 2.1260 | 0.2511 | 8.56× | 88.32% | 12/12 |
| Reject `192.0.2.256` and format the exception | 1.3776 | 1.4054 | 0.98× | -1.81% | 3/12 |

## JSON, CSV and dataclasses

| Operation and input | Before, µs | After, µs | Speedup | Time saved | Faster pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| `json.dumps` on 32 orders | 14.3691 | 12.7791 | 1.13× | 11.73% | 11/12 |
| `json.loads` on 32 orders | 18.5737 | 16.6998 | 1.12× | 10.64% | 12/12 |
| `json.dumps` on one order | 1.0827 | 1.0067 | 1.08× | 7.19% | 12/12 |
| `json.loads` on one order | 1.0144 | 0.9464 | 1.08× | 7.01% | 12/12 |
| `encode_basestring_ascii` on 1,024 plain characters | 1.3455 | 0.1222 | 11.00× | 90.91% | 12/12 |
| `encode_basestring_ascii` on repeated quotes and newlines | 0.3904 | 0.3895 | 1.00× | 0.35% | 7/12 |
| `scanstring` on 1,024 plain ASCII characters in quotes | 0.8156 | 0.1326 | 6.18× | 83.83% | 12/12 |
| `next(reader)` on six unquoted fields | 0.2915 | 0.1548 | 1.85× | 45.94% | 12/12 |
| `next(reader)` on a row starting with quoted fields | 0.1790 | 0.1770 | 1.01× | 1.08% | 8/12 |
| `writer.writerow` on six plain fields | 0.4424 | 0.1725 | 2.56× | 60.97% | 12/12 |
| `writer.writerow` on quotes, comma, emoji and newline | 0.1921 | 0.1287 | 1.50× | 33.40% | 12/12 |
| `asdict` on an order with a list and a dictionary of 16 tuples | 5.7226 | 2.7172 | 2.10× | 52.35% | 12/12 |
| `asdict` on a point with three integer fields | 0.6287 | 0.5419 | 1.16× | 14.09% | 12/12 |

## Memory and compatibility

We measured the median peak allocation tracked by `tracemalloc` for one warmed call in five additional process pairs. Reading 32 records with `DictReader` used 23,391 bytes, down from 39,775. JSON encoding grew from 707 to 733 bytes on a single order and from 5,697 to 5,701 bytes on 32 orders. Other measured peaks were unchanged. These figures exclude allocations made before tracing began.

Both the release and free-threaded debug builds passed 12 targeted test suites. Each also passed 158,754 URL and HTTP comparisons, 65,433 HTML, Base64 and IP comparisons, and 45,399 JSON, CSV and dataclass comparisons. The scripts compare results and errors, including malformed input, Unicode, warnings, custom hooks and recursion.

[URL and Requests samples](urllib.json) · [HTML, Base64 and IP samples](html-base64-ip.json) · [JSON, CSV and dataclass samples](json-csv-dataclasses.json) · [Allocation samples](memory.json)

## Reproduce the comparison

Build revision `1fc2f17` and the current checkout in separate source trees with identical configure flags. Set `BASE_SRC` to the baseline source tree and `BASE` and `OPT` to the absolute paths of the two executables. Run the commands below from the current checkout. Each interpreter must load its own standard library.

```sh
bench=benchmarks/stdlib
out=$(mktemp -d)
packages="$out/packages"
python3 -m pip install --target "$packages" -r benchmarks/applications/requests/requirements.txt

"$OPT" -m test -j4 test_urlparse test_urllib test_urllib2 test_urllib2_localnet \
    test_html test_htmlparser test_base64 test_ipaddress test_binascii \
    test_json test_csv test_dataclasses
"$OPT" "$bench/urllib/check.py" "$BASE_SRC/Lib/urllib"
"$OPT" "$bench/html-base64-ip/check.py" "$BASE_SRC/Lib"
"$OPT" "$bench/json-csv-dataclasses/check.py" --base "$BASE" --opt "$OPT"

"$OPT" "$bench/urllib/compare.py" --base "$BASE" --opt "$OPT" \
    --packages "$packages" --output "$out/urllib.json"
"$OPT" "$bench/html-base64-ip/compare.py" --base "$BASE" --opt "$OPT" \
    --output "$out/html-base64-ip.json"
"$OPT" "$bench/json-csv-dataclasses/compare.py" --base "$BASE" --opt "$OPT" \
    --packages "$packages" --output "$out/json-csv-dataclasses.json"
"$OPT" "$bench/json-csv-dataclasses/compare.py" --base "$BASE" --opt "$OPT" \
    --packages "$packages" --memory --rounds 5 --output "$out/memory.json"
```
