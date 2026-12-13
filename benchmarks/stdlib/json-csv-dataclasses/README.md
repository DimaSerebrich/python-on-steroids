# JSON, CSV and dataclasses in CPython 3.15.3

Both release builds ran on an Apple M4 with macOS 27.2.1. The baseline included the [urllib](../urllib/README.md) and [HTML, Base64 and IP address](../html-base64-ip/README.md) changes. We measured seven optimization targets through the Python API and checked their effects on callers.

## Workloads

| Operation | Before, µs | After, µs | First run | Repeat |
| --- | ---: | ---: | ---: | ---: |
| Requests 2.34.2 prepares a JSON body for 32 orders | 16.7777 | 15.0092 | 1.10× | 1.11× |
| Requests 2.34.2 parses those orders with `Response.json()` | 19.0367 | 17.0420 | 1.10× | 1.11× |
| `csv.DictReader` reads 32 records with a header | 22.8641 | 18.3230 | 1.26× | 1.24× |

The Requests cases used the same unmodified distribution and ran entirely in memory. The first measures creating a prepared request object, initializing its headers and preparing its body. The second starts with response bytes and a known UTF-8 encoding. Neither time includes network activity.

## Individual calls

| Operation | Input | Before, µs | After, µs | First run | Repeat |
| --- | --- | ---: | ---: | ---: | ---: |
| `json.dumps` | 32 orders | 14.4968 | 12.7735 | 1.12× | 1.13× |
| `json.loads` | 32 orders | 18.4232 | 16.6275 | 1.11× | 1.11× |
| `json.dumps` | One order | 1.0796 | 1.0077 | 1.08× | 1.07× |
| `json.loads` | One order | 1.0261 | 0.9529 | 1.09× | 1.07× |
| `json.encoder.encode_basestring_ascii` | 1,024 plain ASCII characters | 1.3496 | 0.1231 | 10.96× | 10.87× |
| `json.encoder.encode_basestring_ascii` | Repeated quotes and newlines | 0.3880 | 0.3882 | 1.00× | 1.00× |
| `json.decoder.scanstring` | 1,024 plain ASCII characters in quotes | 0.7963 | 0.1319 | 6.10× | 6.00× |
| `next(reader)` | Six unquoted fields | 0.2882 | 0.1573 | 1.84× | 1.86× |
| `next(reader)` | Starts with quoted fields | 0.1795 | 0.1769 | 0.99× | 1.02× |
| `writer.writerow` | Six plain fields | 0.4457 | 0.1713 | 2.56× | 2.59× |
| `writer.writerow` | Quotes, comma, emoji and newline | 0.1924 | 0.1293 | 1.48× | 1.50× |
| `dataclasses.asdict` | List and dictionary of 16 tuples | 5.6976 | 2.7369 | 2.11× | 2.08× |
| `dataclasses.asdict` | Three integer fields | 0.6289 | 0.5404 | 1.16× | 1.16× |

The large string gains apply to long runs of ordinary ASCII. Escaping frequent special characters and reading rows that start with a quoted field showed no consistent gain. The CSV microbenchmarks reuse readers and writers. The writer returns each generated string through an in-memory sink.

The [benchmark](compare.py) alternates build order across 12 pairs of fresh processes per run. Paired workers share a hash seed and use the same case order. They verify matching output digests and warm up each operation before timing. The [repeat](repeat.json) doubles the [first run's](samples.json) loop counts. Times are independent medians from the repeat. Speedups use the reciprocal of the median within-pair time ratio.

## Memory

We measured the median peak allocation tracked by `tracemalloc` for a single warmed call in five additional process pairs. The `DictReader` workload fell from 39,775 to 23,391 bytes because plain rows avoid an initial 4,096-character, four-byte field buffer. JSON encoding grew from 707 to 733 bytes on a single order and from 5,697 to 5,701 bytes on 32 orders. Other measured peaks were unchanged. These figures exclude process startup and allocations that occurred before tracing started. [Memory samples](memory.json)

## Implementation and verification

- [JSON](../../../Modules/_json.c) checks eight bytes at a time for possible escapes, then handles exceptional bytes and the tail individually. Plain strings and their optional key separators share a writer reservation. The decoder converts validated integers of up to 18 digits directly when the default integer parser is active. Custom hooks and larger numbers retain their original conversion paths.
- [CSV](../../../Modules/_csv.c) reads ordinary fields directly from the input line, enforcing the field limit during the scan. Quoted fields and complex dialects retain the state machine. The writer checks custom line terminators only when needed and copies whole fields when no escape characters were added.
- [Dataclasses](../../../Lib/dataclasses.py) uses an [optional C helper](../../../Modules/_dataclasses.c) with the default dictionary factory. It copies common scalar values directly and uses Python recursion for nested containers and user objects. This keeps the interpreter recursion limit, custom copying hooks and iterator mutation checks.

The [differential check](check.py) passed 45,399 comparisons in each of the release and free-threaded debug builds. It compares values and errors for byte positions around eight-byte boundaries, malformed JSON, integer hooks, CSV dialects and field limits, reader recovery, nested dataclasses, custom factories and cyclic lists. All 25 selected release suites and eight free-threaded suites passed. The three main suites also passed reference leak checks. The dataclass suite passed with the accelerator blocked.

## Reproduction

Use separate builds with identical compiler and configure options. For the baseline, take the checkout after the first two blocks, with `Modules/_json.c`, `Modules/_csv.c` and `Lib/dataclasses.py` from `1fc2f17`. Set `BASE` and `OPT` to the baseline and candidate executables and run from the candidate checkout.

```sh
bench=benchmarks/stdlib/json-csv-dataclasses
packages=$(mktemp -d)
python3 -m pip install --target "$packages" -r benchmarks/applications/requests/requirements.txt
"$OPT" -m test test_json test_csv test_dataclasses
"$OPT" "$bench/check.py" --base "$BASE" --opt "$OPT"
"$OPT" "$bench/compare.py" --base "$BASE" --opt "$OPT" --packages "$packages" --output "$packages/first.json"
"$OPT" "$bench/compare.py" --base "$BASE" --opt "$OPT" --packages "$packages" --scale 2 --output "$packages/repeat.json"
"$OPT" "$bench/compare.py" --base "$BASE" --opt "$OPT" --packages "$packages" --memory --rounds 5 --output "$packages/memory.json"
```
