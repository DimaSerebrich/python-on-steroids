# URL quoting in CPython 3.15.3

The [C helper](../../../Modules/_urlparse.c) counts the bytes that need escaping and writes directly into one ASCII result. It accepts exact `bytes` and `bytearray` inputs with an exact `str` or `bytes` safe set. A mutable input costs one temporary copy so the size calculation and output pass see identical data. [urllib.parse](../../../Lib/urllib/parse.py) retains its Python implementation for subclasses, other argument types and builds without the extension.

## Measurements

Both release builds used the same configuration and Apple M4. The baseline was fork revision `1fc2f17`. Each series used 12 pairs of fresh processes, alternating which build ran first and matching the hash seed within each pair. Times below are medians from the longer repeat. Speedups and time reductions are medians of paired ratios.

| Input | Before, µs | After, µs | Speedup | First series |
| --- | ---: | ---: | ---: | ---: |
| Empty bytes | 0.038 | 0.032 | 1.19× | 1.20× |
| `orders/2026-12` | 0.156 | 0.049 | 3.21× | 3.18× |
| `Kyiv & Lviv`, empty safe set | 0.404 | 0.051 | 7.96× | 8.07× |
| `Київ/Львів` encoded as UTF-8 | 0.522 | 0.060 | 8.60× | 8.71× |
| `one+two/three?`, safe set `b"+/"` | 0.544 | 0.053 | 10.17× | 10.25× |
| `bytearray` of `Kyiv & Lviv` | 0.418 | 0.072 | 5.80× | 5.95× |
| All 256 byte values | 4.394 | 0.205 | 21.40× | 21.42× |
| 64 KiB of `abc/` | 157.74 | 13.08 | 11.99× | 11.92× |
| 256 KiB repeating all 256 values | 4,174.07 | 146.79 | 28.42× | 28.14× |

With unchanged Requests 2.34.2, preparing a GET with query parameters took **4.60% less time** in the first series and **4.56% less** in the repeat (43.36 to 41.25 µs). All 24 pairs improved. Preparing a JSON POST took 1.15% and 1.18% less time respectively. These [workloads](../../applications/requests/prepare_request.py) prepare requests in memory without sending them. The two builds produced identical URL, method, ordered headers and body bytes.

[First series](samples.json) · [Longer repeat](repeat.json) · [Timing script](compare.py) · [Differential checks](check.py)

## Reproduction

Use separate source trees for revision `1fc2f17` and the candidate. Configure and build both with the same flags. Each interpreter must load its own standard library. Run these commands from the candidate checkout with `BASE` and `OPT` set to the two executable paths, and `BASE_SRC` set to the original source directory. Use a fresh directory for the pinned Requests packages.

```sh
bench=benchmarks/stdlib/quote-from-bytes
packages=$(mktemp -d)
python3 -m pip install --target "$packages" -r benchmarks/applications/requests/requirements.txt
"$OPT" -m test test_urlparse test_urllib test_urllib2 test_pathlib
"$OPT" "$bench/check.py" "$BASE_SRC/Lib/urllib/parse.py"
python3 "$bench/compare.py" --base "$BASE" --opt "$OPT" --packages "$packages" --output "$packages/first.json"
python3 "$bench/compare.py" --base "$BASE" --opt "$OPT" --packages "$packages" --loops 8000 --output "$packages/repeat.json"
```

The differential check compared return types, values and exceptions for 20,156 cases, including random data, embedded nulls, non-ASCII safe characters and lengths around 200,000 bytes. It passed on the release build and on a debug build with the GIL disabled.
