![A cobalt-blue python curves around a metal processor on a yellow background.](.github/assets/python-on-steroids.jpg)

# Python on Steroids

An independent fork of **CPython 3.15.3** that experiments with the C implementations of Python’s built-in types. You can inspect each patch, repeat its benchmarks, or use the interpreter in a project virtual environment.

[Results](#results) · [Install the interpreter](#install-the-interpreter) · [Use it in your project](#use-it-in-your-project) · [Repeat the benchmarks](#repeat-the-benchmarks)

## Results

[Jinja2 report](#jinja2-html-report) · [range](#range) · [bytes](#bytes) · [set](#set) · [int](#int) · [tuple](#tuple) · [str](#str) · [list](#list) · [dict](#dict) · [Full comparison](#full-comparison)

Measurements use release builds on an **Apple M4** with Clang 21, `-O3` and PGO disabled. The Jinja2 application comparison and the paired slowdown check use four-process blocks. The built-in type benchmarks below otherwise show medians across fresh processes, 20 per build for the list iterator experiment, 10 for the range, byte search, byte counting, list input and tuple input experiments, and 12 for the earlier three-build comparison. A speedup above 1× means the patched build took less time for that input.

### Jinja2 HTML report

#### Escaping the order report

![Before and after timings for converting the report’s integers, escaping its 401 values and rendering the full page twice.](benchmarks/applications/jinja2/escape/comparison.png)

Rendering the compiled template took **1.01% less time** than the previous fork with the attribute-lookup patch. A second run measured **1.45% less time**. For a fresh environment and template on every page, both intervals include zero.

The original 18.4% was the self time of MarkupSafe’s Python `escape` function. On the fork with faster attribute lookup, the wrapper accounted for 19.4% of profiled render time and the native `_escape_inner` helper accounted for 3.1%. [Profile before this patch](benchmarks/applications/jinja2/attribute-lookup/profile-after.json)

Each page passes `escape` 200 strings and 201 integers. Each order ID appears twice, followed by the final order count. MarkupSafe calls `str(value)` for the integers before passing their text to its native HTML escaper. CPython now writes the decimal digits of a compact integer into a small stack buffer and creates the result string directly. That saves a temporary Python integer allocation on each conversion.

| Work per report | Previous fork | Patched fork | Time change | Median interval |
| --- | ---: | ---: | ---: | ---: |
| Convert 201 integers to strings | 8.07 µs | 5.17 µs | -36.00% | -37.04% to -34.72% |
| Escape all 401 values | 88.53 µs | 85.92 µs | -3.05% | -4.63% to -1.65% |
| Render compiled template | 255.75 µs | 253.45 µs | -1.01% | -1.68% to -0.27% |
| Compile and render | 985.31 µs | 982.00 µs | -0.33% | -2.03% to +1.39% |
| Render compiled template · repeat | 259.46 µs | 256.16 µs | -1.45% | -1.97% to -0.53% |
| Compile and render · repeat | 1,006.19 µs | 1,003.57 µs | -0.46% | -1.38% to +1.89% |

The baseline is the published fork at `dd57856`, including the earlier `AttributeError` optimization. Each run used 20 balanced four-process blocks without a profiler. The isolated measurements replay the exact arguments captured during one render, in their original order. They include the loop over those arguments. Both full-report runs used the same template, packages, and native MarkupSafe extension. All workers produced the same 13,829 bytes of HTML as the original report, verified by SHA-256. [Isolated samples](benchmarks/applications/jinja2/escape/replay.json) · [First report run](benchmarks/applications/jinja2/escape/samples.json) · [Second report run](benchmarks/applications/jinja2/escape/repeat.json)

<details>
<summary>Reproduce the escape and full-report timings</summary>

Use the package directory from the Jinja2 installation instructions below. Run each command with the same two release builds.

```sh
python3 benchmarks/applications/jinja2/compare.py --baseline-label previous_fork /path/to/previous-fork/python /path/to/patched/python --packages ./build/jinja-packages --escape-only --output ./build/escape-replay.json
python3 benchmarks/applications/jinja2/compare.py --baseline-label previous_fork /path/to/previous-fork/python /path/to/patched/python --packages ./build/jinja-packages --output ./build/escape-report.json
```

</details>

#### Attribute lookup profile and follow-up

![Jinja2 report timing after optimizing AttributeError, compared with the previous fork and upstream.](benchmarks/applications/jinja2/attribute-lookup/comparison.png)

Jinja evaluates `order.id`, `order.customer`, `order.paid` and `order.cents` by trying attribute access on each dictionary before reading its key. The template reads `order.id` twice, giving 500 attribute misses per page. In a profile of 200 renders on the previous fork, MarkupSafe’s `escape` accounted for 18.4% of self time, the template body 17.5%, and built-in `getattr` 14.4%. Jinja’s lookup wrapper accounted for a further 11.1% of self time. Compiling a fresh template also brought in Python compilation and Jinja syntax-tree traversal. [Baseline profile](benchmarks/applications/jinja2/attribute-lookup/profile-before.json)

The CPython patch skips keyword parsing when constructing an `AttributeError` without keywords. For the exact built-in exception, CPython can fill the empty `name` and `obj` fields directly while retaining the original exception. Subclass setters still run. Built-in `getattr` took 22.43 ms before and 17.31 ms after for the same 100,000 calls under `cProfile`. [Patched profile](benchmarks/applications/jinja2/attribute-lookup/profile-after.json)

| Reference build | Work per page | Before | Patched fork | Paired time change | Interval for the median |
| --- | --- | ---: | ---: | ---: | ---: |
| Previous fork | Render compiled | 280.37 µs | 258.30 µs | -7.88% | -8.53% to -6.38% |
| Previous fork | Compile and render | 1,021.57 µs | 1,003.82 µs | -1.73% | -2.73% to -1.46% |
| Upstream 3.15.3 | Render compiled | 277.55 µs | 256.05 µs | -7.65% | -8.27% to -7.30% |
| Upstream 3.15.3 | Compile and render | 1,016.51 µs | 998.27 µs | -2.11% | -3.16% to -1.15% |

The unprofiled comparisons used the original template, 100 orders, wheels, warmup, timed repetitions and 20 balanced four-process blocks per comparison. The previous fork (`020380f`) and the patched fork (`c061bbb`) were rebuilt together with matching release flags. The upstream comparison used the archived `v3.15.3` executable. All workers produced the original HTML digest. [Previous fork samples](benchmarks/applications/jinja2/attribute-lookup/previous-fork.json) · [Upstream samples](benchmarks/applications/jinja2/attribute-lookup/upstream.json)

<details>
<summary>Repeat the profile and patched-fork comparison</summary>

Use the dependency directory from the installation instructions below. Each profile records the 20 functions with the most self time for 200 cached renders and 50 compile-and-render calls. Run the timing comparison separately with the profiler disabled.

```sh
/path/to/patched/python benchmarks/applications/jinja2/profile_report.py --packages ./build/jinja-packages --output ./build/profile.json
python3 benchmarks/applications/jinja2/compare.py --baseline-label previous_fork /path/to/previous-fork/python /path/to/patched/python --packages ./build/jinja-packages --output ./build/jinja-follow-up.json
```

</details>

#### Initial comparison

![Upstream and fork timings for compiling and rendering a Jinja2 report and reusing its compiled template.](benchmarks/applications/jinja2/comparison.png)

**The initial comparison showed no measurable speedup.** Both paired time intervals include zero. The application renders a 100-row order table with HTML escaping, payment status and formatted amounts. Both interpreters produced the same 13,829 bytes. The upstream executable was built from CPython `v3.15.3` (`3c3c05e`). The fork includes all core patches through `6f290e4`. Both are arm64 release builds from the same configuration on Apple M4 with Clang 21, `-O3`, and PGO disabled. They shared the upstream Python standard library and the same installed Jinja2 3.1.6 and native MarkupSafe 3.0.4 wheels. [Jinja2 on PyPI](https://pypi.org/project/Jinja2/3.1.6/)

| Work per page | Upstream | Fork | Paired time change | Interval for the median |
| --- | ---: | ---: | ---: | ---: |
| Compile and render | 1,010.77 µs | 1,011.66 µs | -0.08% | -1.14% to +2.58% |
| Render compiled template | 276.48 µs | 277.41 µs | +0.35% | -0.22% to +0.70% |

The first case creates a Jinja environment, compiles the template and renders one page on each timed call. The second renders the same page using an already compiled template. Imports, process startup, reading the template file and preparing the input data are outside both timers. [Template](benchmarks/applications/jinja2/orders.html) · [Workload and runner](benchmarks/applications/jinja2/compare.py) · [Raw samples and output digest](benchmarks/applications/jinja2/samples.json)

<details>
<summary>Repeat the Jinja2 comparison</summary>

Use the two release executables for the same Python version and ABI. From the fork root, install the dependencies once with a pip-enabled environment for that ABI, then pass their common installation directory to the runner.

```sh
python3.15 -m pip install --target ./build/jinja-packages --only-binary=:all: -r benchmarks/applications/jinja2/requirements.txt
python3 benchmarks/applications/jinja2/compare.py /path/to/upstream/python /path/to/fork/python --packages ./build/jinja-packages --output ./build/jinja-samples.json
```

Each of 20 blocks runs four fresh processes, alternating ABBA and BAAB build order. The hash seed is fixed within a block and varies across blocks. Each process warms both cases and times 40 compile-and-render calls and 200 cached-template renders. The time columns show the median block times (geometric means of each build’s two observations). The paired change uses the median fork/upstream ratio within blocks. The interval uses the 6th and 15th ordered block ratios out of 20, giving at least 95% nominal coverage for independent blocks.

</details>

### range

![Before-and-after timings for range membership, count, index lookup, subscripts and slices with iteration controls.](benchmarks/core-types/2026-12-11-range/range.png)

Integer membership checks use native comparisons and arithmetic when the value, bounds and step fit CPython’s compact integer representation. For steps of +1 and −1, the bounds alone determine membership, even for arbitrarily large integers. Both `r.count(x)` and `r.index(x)` reuse that check.

Indexing checks the sign directly. After normalizing a negative index, only the lower bound needs checking. In a zero-based range with step +1, the normalized index is already the result.

| Operation | Before (`4d6f4b0`) | Patched (`6f290e4`) | Speedup |
| --- | ---: | ---: | ---: |
| `5432 in range(10000)`, ascending | 31.17 ns | 6.45 ns | **4.83×** |
| `5432 in range(10000, 0, -1)`, descending | 31.11 ns | 7.17 ns | **4.34×** |
| Membership with step +3, value present | 31.10 ns | 6.79 ns | **4.58×** |
| Membership with step −3, value between two elements | 34.16 ns | 6.64 ns | **5.14×** |
| Membership with a 2,048-bit integer, step +1 | 59.88 ns | 14.20 ns | **4.22×** |
| Positive subscript into a zero-based range | 28.51 ns | 13.05 ns | **2.18×** |
| Negative subscript into a descending range | 39.92 ns | 26.74 ns | **1.49×** |
| `r[100:9000:2]` on a zero-based range | 53.91 ns | 44.00 ns | **1.23×** |

Ranges and lookup values were prepared outside the timer. The iteration control (`sum(range(100))` with the range prebuilt) measured 1.00×, and membership via float equality measured 0.99×. [All 14 timings](benchmarks/core-types/2026-12-11-range/timings.txt) · [Raw samples](benchmarks/core-types/2026-12-11-range/samples.json)

### bytes

![Before-and-after timings for finding and counting one byte in 12-byte and 64-KiB buffers.](benchmarks/core-types/2026-12-11-bytes/bytes.png)

For an exact one-byte needle such as `b'x'`, CPython can read the value directly and skip acquiring a buffer view. Forward search still uses the existing scan, including the platform’s `memchr` on long buffers. For counting, the loop accumulates at most 65,535 matches in a 16-bit partial total before adding it to the full-size result. Clang can use narrower vector lanes for this loop.

Times are nanoseconds per call, comparing `39fb83c` with `b06886a` on the same Apple M4. Each value is the median of 10 fresh processes per build, with alternating build order. The same prebuilt buffer is reused for every call.

| Method | Matches | 12 B · before → after | Speedup | 64 KiB · before → after | Speedup |
| --- | --- | ---: | ---: | ---: | ---: |
| `find` | First byte | 15.60 → 12.57 | 1.24× | 15.79 → 12.73 | 1.24× |
| `find` | Last byte | 16.03 → 13.14 | 1.22× | 1,061.00 → 1,061.34 | 1.00× |
| `find` | Absent | 16.09 → 13.23 | 1.22× | 1,058.10 → 1,059.61 | 1.00× |
| `count` | No matches | 16.61 → 13.14 | 1.26× | 7,963.03 → 1,800.64 | 4.42× |
| `count` | One match | 16.66 → 13.16 | 1.27× | 7,956.58 → 1,799.94 | 4.42× |
| `count` | Every other byte | 16.68 → 13.07 | 1.28× | 7,962.87 → 1,807.78 | 4.40× |
| `count` | Every byte | 16.66 → 13.06 | 1.28× | 7,963.11 → 1,809.27 | 4.40× |

The two-byte needle controls on a 12-byte buffer measured 1.14× for `find` and 1.17× for `count`. [All 16 timings](benchmarks/core-types/2026-12-11-bytes/timings.txt) · [Raw samples](benchmarks/core-types/2026-12-11-bytes/samples.json)

### set

#### Direct list slowdown check

![Paired timings and uncertainty intervals for direct lists and list iterators, including a same-binary control.](benchmarks/core-types/2026-12-11-set-control/comparison.png)

**The earlier 2% slowdown for `set(src)` did not recur.** With the same release executables and `src = list(range(64))`, the paired time change was −0.96%. Its interval includes zero and excludes a 2% slowdown. The iterator patch still reduced the time for `set(iter(src))` by 10.91% (1.12×). Both timings include building and discarding the set. The iterator case also includes creating the iterator.

| Expression | Before (`04300cb`) | Iterator patch (`96f8f06`) | Paired time change | Interval for the median |
| --- | ---: | ---: | ---: | ---: |
| `set(src)` | 425.16 ns | 419.45 ns | −0.96% | −2.66% to +0.27% |
| `set(iter(src))` | 491.10 ns | 437.31 ns | −10.91% | −12.63% to −10.33% |

In the earlier run, the direct-list median rose from 436.83 to 444.79 ns. Pairing those original samples by run gives a wide interval (−3.51% to +5.24%). The new same-binary control gave −0.47% for direct lists, with an interval of −1.08% to +1.17%. The earlier result is consistent with timing variability on this machine. [Original samples](benchmarks/core-types/2026-12-11-set-list-iter/samples.json) · [Paired samples](benchmarks/core-types/2026-12-11-set-control/samples.json) · [Same-binary samples](benchmarks/core-types/2026-12-11-set-control/same-build.json)

The direct-list branch returns before the iterator type check. In the arm64 disassembly, its loop moved 16 bytes and retained the same instructions and helper calls. The measurements support keeping the iterator patch as published.

<details>
<summary>Measurement method and reproduction</summary>

Each comparison used 32 blocks of four fresh processes, alternating ABBA and BAAB order. We also alternated which expression ran first across pairs of blocks. Each process prepared its input outside the timer, warmed each expression for 20,000 calls and timed 200,000 calls. In each block we took the geometric mean of the two times per build. The time columns show medians of these block means. The percentage is the median of the within-block B/A ratios minus one. The interval uses the 10th and 23rd ordered ratios out of 32 (at least 95% nominal coverage for independent blocks).

Run from the fork root with the two release executable paths. For the same-binary control, supply the baseline path twice. [Measurement script](benchmarks/core-types/2026-12-11-set-control/repeat.py)

```sh
python3 benchmarks/core-types/2026-12-11-set-control/repeat.py /path/to/before/python /path/to/patched/python --output comparison.json
```

</details>

#### List iterator input

![Before-and-after timings for set(iter(src)) with fresh and partially consumed list iterators, plus direct list and tuple iterator controls.](benchmarks/core-types/2026-12-11-set-list-iter/set-list-iter.png)

The previous list patch measured 1.00× for `set(iter(src))`. An explicit list iterator took the generic iterable path. The new loop calls the built-in list iterator’s next function directly and transfers each item reference to the set. Advancing the original iterator before hashing each item preserves its position if a callback consumes another item or an insertion raises an exception.

| Input to `set(iter(src))` | Before (`04300cb`) | Patched (`96f8f06`) | Speedup |
| --- | ---: | ---: | ---: |
| List of 4 distinct integers | 73.62 ns | 67.85 ns | **1.09×** |
| List of 64 distinct integers | 510.23 ns | 461.48 ns | **1.11×** |
| List of 1,024 distinct integers | 7185.36 ns | 6448.57 ns | **1.11×** |

We ran the nine-case suite twice and pooled the samples for 20 fresh processes per build. The timed expression creates a fresh iterator on every call. The list is prepared outside the timer. For 64 integers, the direct list input measured 0.98× and the tuple iterator measured 1.04×. [All nine timings](benchmarks/core-types/2026-12-11-set-list-iter/timings.txt) · [Raw samples](benchmarks/core-types/2026-12-11-set-list-iter/samples.json)

#### List input

![set(src) and set.update(src) from lists before and after the patch, with tuple and iterator controls.](benchmarks/core-types/2026-12-11-set-list/set-list.png)

For a built-in list, CPython now reads each item by index and transfers its reference directly to the set insertion routine. It checks the current list bounds on every read, so appends and deletions during hashing or equality follow normal list iteration. A list subclass can still supply its own iterator.

| Operation on a list of 64 distinct integers | Before (`15c80d4`) | Patched (`ab37b25`) | Speedup |
| --- | ---: | ---: | ---: |
| Build a set with `set(src)` | 484.14 ns | 411.94 ns | **1.18×** |
| Update a set that already contains every key | 362.39 ns | 303.80 ns | **1.19×** |
| Create an empty set and update it with 64 new keys | 485.74 ns | 430.78 ns | **1.13×** |
| Copy a 32-key set and update it with 32 existing and 32 new keys | 507.87 ns | 444.55 ns | **1.14×** |

The source list was prepared outside the timer. The last two rows include destination creation or copying on every iteration, so they measure inserting new keys each time. The tuple and explicit list iterator controls measured 0.99× and 1.00×, respectively. [All ten timings](benchmarks/core-types/2026-12-11-set-list/timings.txt) · [Raw samples](benchmarks/core-types/2026-12-11-set-list/samples.json)

#### Tuple input

![Before-and-after timings for set and frozenset construction and set.update with tuples, plus list, iterator and set controls.](benchmarks/core-types/2026-12-11-set/set.png)

When the input is a built-in tuple, `set`, `frozenset` and `set.update` can read its items directly by index. This saves an iterator allocation and a call to advance it for each item. Tuple subclasses still use their iteration protocol.

| Operation on a tuple of 64 distinct integers | Before (`1626b85`) | Patched (`02d61d0`) | Speedup |
| --- | ---: | ---: | ---: |
| Build a set | 490.20 ns | 394.76 ns | **1.24×** |
| Build a frozenset | 586.21 ns | 490.14 ns | **1.20×** |
| Update a set that already contains all 64 items | 354.18 ns | 259.78 ns | **1.36×** |

The input was prepared outside the timer. The two builds alternated which ran first. For the same 64 integers, the list input measured 0.99×, the explicit iterator 1.00× and the set input 1.02×. [All ten timings](benchmarks/core-types/2026-12-11-set/timings.txt) · [Raw samples](benchmarks/core-types/2026-12-11-set/samples.json)

### int

![Original before-and-after timings for 64-bit and 4,096-bit integers modulo 256 and 251.](benchmarks/core-types/2026-12-11/int.png)

For a power-of-two divisor such as 256, the remainder fits in the low bits. The shortcut saves the most work on large integers.

| Operation | CPython 3.15.3 | Patched | Speedup |
| --- | ---: | ---: | ---: |
| 4,096-bit integer % 256 | 388.43 ns | 9.97 ns | **38.97×** |
| 4,096-bit integer % 251 | 445.48 ns | 444.68 ns | 1.00× |

### tuple

![Original tuple comparison timings for shared objects, equal but distinct objects, and a mismatch at the first item.](benchmarks/core-types/2026-12-11/tuple.png)

Tuple comparison skips leading pairs that point to the same object. When the very first items differ, the latest run shows a small slowdown.

| Operation | CPython 3.15.3 | Patched | Speedup |
| --- | ---: | ---: | ---: |
| Compare tuples with 128 shared items | 171.29 ns | 47.10 ns | **3.64×** |
| Compare tuples that differ at the first item | 11.88 ns | 12.89 ns | 0.92× |

### str

![Original str.count timings for Ukrainian text, emoji and ASCII, with a two-character control.](benchmarks/core-types/2026-12-11/str.png)

**Space counting in seven languages**

![Space-counting timings for English, Spanish, French, Ukrainian, Arabic, Hindi and Chinese.](benchmarks/core-types/2026-12-11-multilingual/languages.png)

`str.count(" ")` reads the search character directly. The Ukrainian, Arabic, Hindi and Chinese samples use two bytes per character in CPython and gained 1.41–1.44×. The English, Spanish and French samples measured 1.00–1.01×.

| Operation | CPython 3.15.3 | Patched | Speedup |
| --- | ---: | ---: | ---: |
| Count spaces in short Ukrainian text | 19.33 ns | 13.73 ns | **1.41×** |
| Count spaces in short Chinese text | 19.36 ns | 13.49 ns | **1.44×** |
| Count spaces in short English text | 15.46 ns | 15.38 ns | 1.01× |

### list

![Original list timings for sorting short lists and comparing aliased or distinct lists.](benchmarks/core-types/2026-12-11-list-dict/list.png)

Equality returns immediately when both names refer to the same list. Sorting an empty or one-item list without a key function also skips sort setup.

| Operation | Before list patch (`7818e18`) | Patched | Speedup |
| --- | ---: | ---: | ---: |
| Compare a 1,024-item list with itself | 449.28 ns | 7.36 ns | **61.04×** |
| Sort a one-item list without a key | 11.86 ns | 9.59 ns | **1.24×** |
| Compare two distinct, equal 64-item lists | 34.58 ns | 34.57 ns | 1.00× |

### dict

![Original dictionary timings showing gains for tuple pairs and a slowdown when copying a mapping.](benchmarks/core-types/2026-12-11-list-dict/dict.png)

Dictionary construction inserts two-item tuples directly. Equality checks the live entry count, so a dictionary emptied by deletions can skip scanning its old table. The first run also caught a slowdown in `dict(src)` (37.28 → 41.33 ns). The follow-up patch lets the destination reuse a released dictionary object. [Dictionary copy investigation](benchmarks/core-types/2026-12-11-dict-copy/diagnosis.md)

| Operation | Before dict patches (`7818e18`) | Before copy fix (`55ec8cd`) | Patched | Speedup vs. first build |
| --- | ---: | ---: | ---: | ---: |
| Copy a one-key dictionary with `dict(src)` | 36.76 ns | 37.25 ns | 28.68 ns | **1.28×** |
| Build a dictionary from 64 tuple pairs | 936.25 ns | 868.91 ns | 854.30 ns | **1.10×** |
| Compare with `{}` after deleting all 4,096 keys | 2,255.90 ns | 8.57 ns | 8.53 ns | **264.41×** |

The copy fix alone improved the one-key case by **1.30×** (37.25 → 28.68 ns).

### Full comparison

The earlier three-build run covers 40 operations on patched revision `81aeae1`. Each screenshot includes both baselines and the control cases.

**Lists and dictionaries, including the copy fix** · [Timings as text](benchmarks/core-types/2026-12-11-dict-copy/dict-copy.txt)

![Three-build comparison of dictionary construction, list sorting and collection equality.](benchmarks/core-types/2026-12-11-dict-copy/dict-copy.png)

**Integers, tuples and strings** · [Timings as text](benchmarks/core-types/2026-12-11-dict-copy/core-types.txt)

![Three-build comparison of integers, tuples and character counts in seven languages.](benchmarks/core-types/2026-12-11-dict-copy/core-types.png)

[Original core-type samples](benchmarks/core-types/2026-12-11/) · [Seven-language samples](benchmarks/core-types/2026-12-11-multilingual/) · [List and dictionary samples](benchmarks/core-types/2026-12-11-list-dict/) · [Latest raw samples](benchmarks/core-types/2026-12-11-dict-copy/)

## Install the interpreter

Build the fork once, then use that installation to create an environment for each project. Start in a directory where you keep source checkouts.

```sh
git clone --depth 1 --branch codex/cpython-3.15.3 https://github.com/DimaSerebrich/python-on-steroids.git
cd python-on-steroids
```

### macOS and Linux

You need Git, a C compiler, Make and CPython’s build dependencies. On macOS, install the Xcode Command Line Tools and Homebrew’s `openssl@3`. On Linux, install the development headers for your distribution, including OpenSSL and zlib. [CPython build dependencies by platform](https://devguide.python.org/getting-started/setup-building/#build-dependencies)

Choose a user-owned installation directory and run the configure command for your OS.

```sh
prefix="$HOME/.local/opt/python-on-steroids/3.15.3"
```

**macOS**

```sh
./configure --prefix="$prefix" --with-openssl="$(brew --prefix openssl@3)"
```

**Linux**

```sh
./configure --prefix="$prefix"
```

Then build and install. The versioned executable lives under the prefix you chose.

```sh
make -j4
make altinstall COMPILEALL_OPTS=-j4
"$prefix/bin/python3.15" -VV
```

The macOS walkthrough was tested from a clean clone through virtual environment creation, including pip, SSL and SQLite. Check the optional-module summary at the end of `make` if your project uses extensions such as `dbm.gnu`, which needs GDBM headers and libraries.

<details>
<summary><strong>Windows x64 build</strong></summary>

Install the Visual Studio C++ build tools and the Windows SDK. From PowerShell in the cloned repository, build the release interpreter and save its absolute path for the project step. Keep this checkout in place while using environments created from it. [CPython Windows build guide](PCbuild/readme.txt)

```powershell
.\PCbuild\build.bat -p x64 -c Release
$forkPython = (Resolve-Path .\PCbuild\amd64\python.exe).Path
& $forkPython -VV
```

</details>

## Use it in your project

Open your project directory. Create a dedicated environment named `.venv-steroids` with the fork’s executable. On Windows, use the same PowerShell session where you set `$forkPython`.

**macOS and Linux**

```sh
"$HOME/.local/opt/python-on-steroids/3.15.3/bin/python3.15" -m venv .venv-steroids
. .venv-steroids/bin/activate
python -c "import sys; print(sys.executable); print(sys.base_prefix)"
python -m pip --version
```

**Windows PowerShell**

```powershell
& $forkPython -m venv .venv-steroids
.\.venv-steroids\Scripts\python.exe -c "import sys; print(sys.executable); print(sys.base_prefix)"
.\.venv-steroids\Scripts\python.exe -m pip --version
```

The first path should point inside your project’s `.venv-steroids`. The second identifies the fork installation that supplies the interpreter. In your IDE’s interpreter picker, choose `.venv-steroids/bin/python` on macOS or Linux, or `.venv-steroids\Scripts\python.exe` on Windows. Use that environment to install your project’s dependencies and run its tests.

## Repeat the benchmarks

Build the baseline and patched revisions with the same compiler and options. From the repository root, pass their executable paths to the runner in that order.

```sh
python3 benchmarks/core-types/compare.py --suite range /path/to/baseline/python /path/to/patched/python
```

Use `--suite bytes` for byte search and counting, `--suite set-list-iter` for list iterators, `--suite set-list` for direct list input or `--suite set` for tuple input. The runner prints median times and writes `samples.json` in the current directory. For the earlier integer, tuple, string, list and dictionary results, use the three-build procedure. [Exact inputs](benchmarks/core-types/compare.py) · [Three-build procedure](benchmarks/core-types/2026-12-11-dict-copy/diagnosis.md#repeating-the-timings) · [Upstream CPython README](README.rst) · [License](LICENSE)
