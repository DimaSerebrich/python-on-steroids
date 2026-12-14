# Python on Steroids

**A CPython 3.15.3 fork that speeds up common Python operations and reduces memory use while keeping the same imports and public APIs.** Build the interpreter once, create a virtual environment with it, and run your existing code. The optimizations are written in C and Python. You need no Rust toolchain or extra runtime package.

![A cobalt-blue python curves around a metal processor on a yellow background.](.github/assets/python-on-steroids.jpg)

[Results](#results) · [Memory use](#memory-use) · [What changed](#what-changed) · [Install the interpreter](#install-the-interpreter) · [Optional libraries](#libraries) · [Verification](#verification)

## Results

**Unmodified Requests 2.34.2 took 22.78% less time to prepare a GET request with query parameters.** Requests calls Python’s URL utilities internally, so changing the interpreter was enough to improve this workload.

We compared the three standard library groups at [4ef6ebb](https://github.com/DimaSerebrich/python-on-steroids/commit/4ef6ebbea985c50d8b39ba2a9a1bf97d7ef26c02) with [1fc2f17](https://github.com/DimaSerebrich/python-on-steroids/commit/1fc2f1733ccc1d2779c3a6bfe88ac0ac1f31bf4a). Both builds ran on the same Apple M4 with macOS and the same dependencies. The HTTP tests run in memory and exclude network latency.

| Workload | Before | With all three groups | Less time |
| --- | ---: | ---: | ---: |
| Requests prepares a GET with repeated keys, spaces and `&` | 42.40 µs | 32.77 µs | **22.78%** |
| Requests prepares a JSON POST for one order | 37.70 µs | 34.22 µs | **8.94%** |
| Requests parses a JSON response with 32 orders | 18.92 µs | 17.04 µs | **10.18%** |
| `HTMLParser` extracts text from a paragraph with 96 character references | 27.33 µs | 6.29 µs | **77.45%** |
| `csv.DictReader` reads 32 records with a header | 22.63 µs | 18.12 µs | **20.04%** |
| `dataclasses.asdict` converts an order with a list and 16 nested tuples | 5.72 µs | 2.72 µs | **52.35%** |

Peak allocations tracked by `tracemalloc` for the CSV workload fell from **39,775 to 23,391 bytes**. Encoding one order as JSON used 26 more bytes at peak.

Times are medians from 12 pairs of fresh processes. Percentages come from the paired measurements. Your results depend on how much time your application spends in these operations. [All measurements, controls and reproduction steps](benchmarks/stdlib/combined/README.md)

## Memory use

The six memory updates target [temporary buffers](benchmarks/memory/m01/README.md), [repeated JSON values](benchmarks/memory/m02/README.md), [container capacity](benchmarks/memory/m03/README.md), [temporary copies](benchmarks/memory/m04/README.md), [object storage](benchmarks/memory/m05/README.md) and [garbage collection and tuple caches](benchmarks/memory/m06/README.md). Each comparison uses the previous build as its baseline on the same Apple M4.

### M06 · Garbage collection and tuple caches

In the GIL build, generation 1 collections now release idle tuple storage gradually, based on how many cached blocks the program reused. Both builds skip tracking more tuples that cannot participate in reference cycles.

The benchmark fills the caches with 2,000 tuples of each length from 1 to 20. The automatic GC workload then creates and drops 140,000 lists. The table shows additional memory measured by `tracemalloc` on the GIL build.

| Measurement | M05 | M06 | Change |
| --- | ---: | ---: | ---: |
| Peak with automatic GC | 13.60 MiB | 8.89 MiB | -34.66% |
| Retained after automatic GC | 5.04 MiB | 0.33 MiB | -93.52% |
| Retained after reusing 500 entries per size between collections | 5.04 MiB | 1.26 MiB | -74.99% |
| Retained after reusing all 2,000 per size between collections | 5.04 MiB | 5.04 MiB | 0.00% |

With automatic GC, peak process RSS fell from **37.98 to 33.07 MiB**. After the workload, RSS was similar. An immediate refill of the entire idle cache took 6.93–11.13% longer. Parsing rows of eight integers took 5.35–7.15% less time. [M06 timings, pauses and reproduction steps](benchmarks/memory/m06/README.md)

### M05 · Compact objects

Small instances can use spare space in the dictionary header to track attribute order. Regular expression matches store shorter offsets when the search end fits in a signed 32-bit integer. For `range(n)` with a nonnegative stop, the interpreter reuses `n` as the length.

The table shows **whole-process resident memory** while the results are alive. Each row uses six pairs of fresh processes on the same Apple M4.

| Workload | M04 | M05 | RSS change |
| --- | ---: | ---: | ---: |
| 300,000 instances with two attributes | 56.94 MiB | 52.53 MiB | **−7.67%** |
| 300,000 three-field dataclasses | 57.02 MiB | 57.15 MiB | +0.36% |
| 200,000 matches with four captures | 63.42 MiB | 51.35 MiB | **−18.95%** |
| 100,000 matches with 16 captures | 63.12 MiB | 47.71 MiB | **−24.34%** |
| 300,000 `range(10000)` objects | 52.20 MiB | 43.36 MiB | **−16.97%** |

The three-field dataclass used eight fewer bytes per allocation, with no measurable RSS saving. Creating `range(10000)` took 23.45–24.20% less time. Creating a match with 16 captures took 0.62–4.20% longer. [M05 measurements, trade-offs and reproduction steps](benchmarks/memory/m05/README.md)

### M04 · Fewer temporary copies

M04 removes intermediate copies when assigning `bytes` to a `bytearray` slice, converting quoted-printable email data and encoding URL queries. These numbers show **peak additional memory per call** measured by `tracemalloc` with a 256 KiB input. The input and the existing destination buffer are excluded.

| Workload | M03 | M04 | Peak reduction |
| --- | ---: | ---: | ---: |
| Overwrite an existing bytearray | 262,353 B | 56 B | **99.98%** |
| Encode plain text with `binascii.b2a_qp` | 538,301 B | 269,167 B | **50.00%** |
| Decode quoted-printable text with hex escapes | 393,249 B | 262,177 B | **33.33%** |
| Encode one query value with spaces, `=` and non-ASCII bytes | 1,179,788 B | 524,387 B | **55.55%** |

On an 8 MiB plain query value, peak process memory fell from **47.68 to 39.23 MiB**. For 256 short string pairs, `urlencode()` cut allocation requests **from 539 to 27** and took **54.74% less time**. For 256 integer pairs, requests fell **from 532 to 31** and elapsed time fell **72.25%**. Assigning a `memoryview` to a bytearray still needs a temporary copy. [M04 timings, process memory and reproduction steps](benchmarks/memory/m04/README.md)

### M03 · Container capacity

M03 uses the known input size to reserve less space in selected `list`, `dict` and `set` operations. The table shows the size of one container measured with `sys.getsizeof`. It excludes the objects stored inside.

| Workload | M02 | M03 | Reduction |
| --- | ---: | ---: | ---: |
| Convert a three-key dictionary to a list | 120 B | 88 B | 26.67% |
| Call `dict.fromkeys` on a set of 32 field names | 1,168 B | 832 B | 28.77% |
| Call `dict.fromkeys` on an empty set | 224 B | 64 B | 71.43% |
| Build `set(range(100))` or `frozenset(range(100))` | 8,408 B | 4,312 B | 48.72% |

With 5,000 results of `set(range(100))` held in memory, process RSS fell from 63.37 to 43.50 MiB. Building each set took about 20% less time.

Savings depend on the input and subsequent growth. Lists created from two or three dictionary keys keep room for at least one append. Extending a nonempty list with three keys took 1.25–5.44% longer. Growing a set from 100 to 160 elements took 2.43–3.75% longer and left both builds using the same amount of memory. [M03 timings, process memory and reproduction steps](benchmarks/memory/m03/README.md)

### M02 · Repeated JSON values

**Decoding 100,000 orders saved 7.34 MiB while the result was in use.** The same call took about 15 ms, down from 26 ms. Peak allocations come from `tracemalloc` after preparing the input. Peak resident memory (RSS) includes the interpreter, the input and the rest of the process.

The test used distinct order IDs with the same status and amount. You can try the workload with the standard library.

```python
import json

payload = "[" + ",".join(
    '{"id":%d,"amount":1500,"status":"paid"}' % i for i in range(100_000)
) + "]"
orders = json.loads(payload)
```

Each order is still a separate dictionary. In this test, all orders shared one `"paid"` string and one `1500` integer, down from 100,000 copies of each. The [C decoder](Modules/_json.c) releases its lookup tables after each call.

| 100,000 orders | M01 | M02 | Reduction |
| --- | ---: | ---: | ---: |
| Peak additional allocations | 28.68 MiB | 21.33 MiB | 25.61% |
| Peak process RSS | 60.68 MiB | 53.34 MiB | 12.31% |
| Allocation requests | 799,057 | 299,059 | 62.57% |
| Decode time | 25.87 ms | 14.93 ms | 41.91% |

**How much repetition matters.** An array of 4,096 events with unique IDs and usernames, three statuses and four Ukrainian cities used 26.41% less peak traced memory and took 14.23% less time. Arrays of unique integers or strings used almost the same memory and took up to 2.64% longer.

The decoder can reuse short strings and integers within one document. It keeps separate lists and dictionaries and still calls custom numeric parsers for every value. Use `==` to compare values because sharing is opportunistic. [M02 measurements, limits and reproduction steps](benchmarks/memory/m02/README.md)

### M01 · Smaller buffers

M01 reduces temporary copies and the space reserved for small CSV records. The table shows **peak additional bytes** tracked by `tracemalloc` after preparing the inputs, compared with `4ef6ebb`.

| Workload | Before | M01 | Reduction |
| --- | ---: | ---: | ---: |
| Keep 100 CSV writers open after one short row each | 13,134,266 | 52,666 | 99.60% |
| Keep 100 CSV readers open after one row with a quoted field each | 1,676,376 | 89,176 | 94.68% |
| Encode a JSON array containing 256 KiB of ASCII text with newlines | 664,631 | 369,676 | 44.38% |
| Read 128 characters from `StringIO` initialized with 256 KiB of ASCII text | 1,048,945 | 425 | 99.96% |
| Collect all 32,768 lines from the same text into a list | 2,931,744 | 1,883,224 | 35.76% |
| Decode 256 KiB of Base64 text into 192 KiB of data | 459,098 | 196,921 | 57.11% |

Whole-process savings depend on the workload. In a separate test, reading a prefix from an existing 8 MiB string reduced peak process memory from 62.8 to 30.8 MiB. Overwriting the start of the string still requires a full edit buffer. [M01 measurements, trade-offs and reproduction steps](benchmarks/memory/m01/README.md)

## What changed

The first three groups cover **22 standard library operations**. The table shows examples of the work each optimization saves. The speedups measure individual calls on the inputs shown.

| Area | What changed | Example | Speedup |
| --- | --- | --- | ---: |
| [URLs and HTTP](benchmarks/stdlib/urllib/README.md) | C helpers encode parameters, parse queries and split URLs with fewer temporary objects. | `urlencode` on four pairs with a repeated key | **9.24×** |
| [HTML](benchmarks/stdlib/html-base64-ip/README.md) | The encoder copies runs of plain text together. The decoder looks up named references directly. | `html.escape` on a short tag containing Ukrainian text | **3.05×** |
| [Base64](Lib/base64.py) | The C decoder reads the URL-safe alphabet directly, avoiding a translated copy. | `urlsafe_b64decode` on an encoded 32 KiB payload | **1.90×** |
| [IP addresses](Modules/_ipaddress.c) | The parser converts valid ASCII addresses directly to integers. | `IPv6Address("2001:db8::1")` | **4.25×** |
| [JSON](Modules/_json.c) | The scanner checks eight bytes at a time. The decoder parses common integers without a temporary byte string. | `json.loads` on 32 orders | **1.12×** |
| [CSV](Modules/_csv.c) | The reader extracts plain fields directly. The writer copies whole fields when escaping is unnecessary. | `writer.writerow` on six plain fields | **2.56×** |
| [Dataclasses](Modules/_dataclasses.c) | The default dictionary conversion copies common scalar values directly and preserves Python callbacks for custom types. | `asdict` on three integer fields | **1.16×** |

**Input matters.** Encoding a plain 1,024-character ASCII string as JSON was 11.00× faster. Encoding a string full of quotes and newlines took about the same time as before. Cached URL splits also showed little change. [Detailed JSON, CSV and dataclass benchmarks](benchmarks/stdlib/json-csv-dataclasses/README.md)

<details>
<summary><strong>Earlier changes to built-in types and template rendering</strong></summary>

These measurements compare individual earlier patches against their respective starting revisions. The [built-in type reports](benchmarks/core-types/README.md) include timings and control cases.

| Operation | Speedup |
| --- | ---: |
| Count spaces in short Ukrainian and Chinese strings | 1.41–1.44× |
| Count a byte in a 64 KiB buffer | 4.40–4.42× |
| Check `5432 in range(10000)` | 4.83× |
| Build a set from a list of 64 distinct integers | 1.18× |
| Copy a one-key dictionary with `dict(src)` | 1.28× |
| Compare two tuples sharing the same 128 item objects | 3.64× |
| Sort a one-item list without a key | 1.24× |
| Compute a 4,096-bit integer modulo 256 | 38.97× |

In a separate comparison against stock CPython 3.15.3, an earlier fork revision rendered a compiled 100-order Jinja2 template in **8.81% less time**. Both interpreters used the same Jinja2 and MarkupSafe packages and produced identical HTML. [Template benchmark](benchmarks/applications/jinja2/README.md#upstream-comparison)

</details>

## Install the interpreter

Clone the fork. The optional library submodules can be installed separately.

```sh
git clone --branch codex/cpython-3.15.3 https://github.com/DimaSerebrich/python-on-steroids.git
cd python-on-steroids
```

### macOS and Linux

Install Git, a C compiler, Make and the [CPython build dependencies](https://devguide.python.org/getting-started/setup-building/#build-dependencies). On macOS, the commands below assume Xcode Command Line Tools and Homebrew’s `openssl@3`. On Linux, include the OpenSSL and zlib development headers.

```sh
prefix="$HOME/.local/opt/python-on-steroids/3.15.3"
if [ "$(uname -s)" = Darwin ]; then
    ./configure --prefix="$prefix" --with-openssl="$(brew --prefix openssl@3)"
else
    ./configure --prefix="$prefix"
fi
make -j4
make altinstall COMPILEALL_OPTS=-j4
"$prefix/bin/python3.15" -VV
```

### Use it in your project

From your project directory, create a separate environment. This leaves your system Python and existing environments in place.

```sh
"$HOME/.local/opt/python-on-steroids/3.15.3/bin/python3.15" -m venv .venv-steroids
. .venv-steroids/bin/activate
python -c "import _urlparse, _html, _ipaddress, _dataclasses, _json, _csv"
python -m pip --version
```

The import check exits silently when all six C modules are available. Install your usual dependencies, select `.venv-steroids/bin/python` in your editor and run your tests.

<details>
<summary><strong>Windows x64 with PowerShell</strong></summary>

Install the Visual Studio C++ build tools and Windows SDK. From the checkout, run the [Windows build](PCbuild/readme.txt).

```powershell
.\PCbuild\build.bat -p x64 -c Release
$forkPython = (Resolve-Path .\PCbuild\amd64\python.exe).Path
& $forkPython -VV
```

In the same PowerShell session, switch to your project directory and run the following commands. Keep the interpreter checkout in place while using this environment.

```powershell
& $forkPython -m venv .venv-steroids
.\.venv-steroids\Scripts\python.exe -c "import _urlparse, _html, _ipaddress, _dataclasses, _json, _csv"
.\.venv-steroids\Scripts\python.exe -m pip --version
```

</details>

## Libraries

This repository also pins three **optional library forks**. You can install them on standard Python 3.10+ or use them with this interpreter. Applications keep using `import requests`, `import jinja2` and `import bs4`.

| Library | What the fork changes | Time saved on stock CPython 3.12.9 |
| --- | --- | ---: |
| [Requests 2.34.2](https://github.com/DimaSerebrich/requests-on-steroids) | Reduces work preparing cookies, query parameters and session settings. | 19.75% for GET preparation, 24.08% for JSON POST preparation |
| [Jinja2 3.1.6](https://github.com/DimaSerebrich/jinja2-on-steroids) | Resolves expressions like `order.id` on plain dictionaries without raising an exception for each key. | 39.70% for a compiled 100-order report |

These comparisons isolate the library changes on the same stock interpreter. Their percentages cannot be added to the interpreter results. [Library benchmarks and trade-offs](libraries/README.md)

[BS4 on Steroids](https://github.com/DimaSerebrich/bs4-on-steroids) speeds up tree construction, `find()` and `find_all()`. On standard CPython 3.15.3, collecting all 100 links with `find_all("a")` took **47.43% less time** than Beautiful Soup 4.15.0. Parsing and reading 100 products took **19.31% less time with `html.parser`** and **29.95% less with lxml HTML**. [Benchmarks](benchmarks/applications/bs4/README.md) · [Books to Scrape example and charts](https://github.com/DimaSerebrich/bs4-on-steroids#scrape-20-books)

With your chosen virtual environment active, run these commands from the fork checkout. To install only one library, pass just its directory to pip.

```sh
git submodule update --init --recursive
python -m pip install ./libraries/requests ./libraries/jinja2 ./libraries/bs4
```

## Verification

Both the release build and the free-threaded debug build passed the checks below on macOS arm64. The comparison counts apply to each build separately. Linux and Windows remain unverified for these changes.

| Changes | Baseline | Comparisons per build | What the checks cover |
| --- | --- | ---: | --- |
| [Standard library speedups](benchmarks/stdlib/combined/README.md#reproduce-the-comparison) | `1fc2f17` | 269,586 | Outputs, exceptions and edge cases across the three groups |
| [M01 buffers](benchmarks/memory/m01/README.md#reproduce) | `4ef6ebb` | 48,567 | CSV quoting, Unicode, stream state, Base64 errors and warnings |
| [M02 JSON decoding](benchmarks/memory/m02/README.md#reproduce) | [M01](https://github.com/DimaSerebrich/python-on-steroids/commit/bd1a26834560cabda434c7d2937f88ea543a505d) | 12,790 | Repeated values, hooks, offsets, malformed input and escape boundaries |
| [M03 container capacity](benchmarks/memory/m03/README.md#reproduce) | [M02](https://github.com/DimaSerebrich/python-on-steroids/commit/244573f797d5a270c6ef088eb774e29308b7f884) | 8,765 | Dictionary views, mixed keys, range boundaries and container mutations |
| [M04 temporary copies](benchmarks/memory/m04/README.md#reproduce) | [M03](https://github.com/DimaSerebrich/python-on-steroids/commit/66859488796a2898d3fe53fc622ea5ac23c44c7d) | 18,500 | Slice mutations, quoted-printable flags and malformed data, query fields and fallback behavior |
| [M05 compact objects](benchmarks/memory/m05/README.md#reproduce) | [M04](https://github.com/DimaSerebrich/python-on-steroids/commit/dcd73dc01605eec5ad0af459b4996d3989418004) | 15,800 | Attribute order and dictionary lifetime, regex captures and offsets, range slicing and large integers |
| [M06 GC and tuple caches](benchmarks/memory/m06/README.md#reproduce) | [M05](https://github.com/DimaSerebrich/python-on-steroids/commit/035e3e46f5fe2c3fbde2387cc60723c5cc1d8b60) | 12,917 | Tuple values, shared mutable elements, cached storage reuse and reference cycles |

All six memory updates passed targeted reference leak checks. For M02, eight workers also shared one JSON decoder across 2,000 calls per build. Each report links to the scripts, raw samples and commands for reproducing its measurements.

[Upstream CPython documentation](README.rst) · [License](LICENSE)
