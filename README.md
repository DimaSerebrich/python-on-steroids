# Python on Steroids

This independent fork of CPython 3.15.3 measures how changes to built-in types affect specific Python operations. Each experiment identifies the baseline, the patched code and the inputs used.

## Revisiting the dictionary copy regression

On the same Apple M4, copying a one-entry dictionary with `dict(src)` took **28.68 ns** after the fix, compared with **37.25 ns** in the published fork and **36.76 ns** before the list and dictionary changes. Each median covers 12 processes per build, with all six execution orders represented twice. Copying a 64-string-key dictionary also improved, from 133.56 ns to 123.86 ns. [Constructor patch and test](https://github.com/DimaSerebrich/python-on-steroids/commit/81aeae1)

The original 4.05 ns gap shrank to 0.49 ns when we reran the archived binaries. Both older builds took the same compact-table merge path. Relinking identical object files in a different order moved the published revision's median by 1.24 ns. A separate, measurable cost came from allocating the destination through the generic allocator. Exact dictionaries now use CPython's existing dictionary freelist. Creating and retaining 32 copies consumed 32 cached objects in the patched build and zero in either historical build. [Diagnosis, control experiment and reproduction instructions](benchmarks/core-types/2026-12-11-dict-copy/diagnosis.md)

![Three-build timings for dictionary construction, list sorting, list identity comparison and drained dictionary comparison.](benchmarks/core-types/2026-12-11-dict-copy/dict-copy.png)

The tables include all 22 collection cases and all 18 earlier core-type cases. The collection baseline is `7818e18`. The integer, tuple and string baseline is upstream `v3.15.3`. All measurements use release builds with Clang 21, `-O3` and PGO disabled. [Collection timings](benchmarks/core-types/2026-12-11-dict-copy/dict-copy.txt) · [Core-type timings](benchmarks/core-types/2026-12-11-dict-copy/core-types.txt) · [Raw samples](benchmarks/core-types/2026-12-11-dict-copy/)

![Three-build timings for integer remainder, tuple comparison and counting characters in seven languages.](benchmarks/core-types/2026-12-11-dict-copy/core-types.png)

Against their original baselines, the patched build retained a 61.04× gain for a 1,024-item list compared with itself, 264.41× for equality after draining a 4,096-entry dictionary, 38.97× for 4,096-bit remainder modulo 256 and 3.64× for tuples with 128 shared items. Space counts in the four two-byte language samples retained gains of 1.41–1.44×. Some controls remained slower than baseline, including tuples differing at their first item (11.88 ns at baseline, 12.60 ns before the fix and 12.89 ns after). The patched interpreter passed 19 selected test modules in release mode, ten in debug mode and six in a free-threaded debug build.

## Lists and dictionaries

On 11 December 2026 we compared the previous fork revision (`7818e18`) with the list and dictionary changes through `d7ebe6e`. Both release builds used the same Apple M4, Clang 21.0.0 and `-O3`, with PGO disabled. The screenshots show median nanoseconds per operation over ten processes per build, alternating which build ran first. [Baseline-to-patched diff](https://github.com/DimaSerebrich/python-on-steroids/compare/7818e18...d7ebe6e)

### List sorting and comparison

- `list.sort()` can return immediately for an empty list or a single item with no key function. Sorting a singleton took 9.55 ns, down from 11.91 ns. A singleton with a supplied key still calls it once and took 27.79 ns, up from 27.12 ns.
- When both operands refer to the same list, every corresponding item is identical. The comparison now returns immediately for all six comparison operators. Equality for a 1,024-item list and its alias fell from 446.90 ns to 7.34 ns. Two distinct, equal 64-item lists took 34.43 ns, compared with 34.41 ns before. [List patch and tests](https://github.com/DimaSerebrich/python-on-steroids/commit/ec0fce0)

![Eight list timings, including empty and singleton sorts, sorts with a key, equality with an alias, and comparisons of distinct lists.](benchmarks/core-types/2026-12-11-list-dict/list.png)

### Dictionary construction and equality

- When an input iterator yields an exact two-item tuple, the tuple keeps its key and value alive during insertion. The constructor and `update()` can insert the pair directly. Building a dictionary from 64 tuples went from 938.93 ns to 864.40 ns. Two controls took longer in the patched build. Construction from 64 list pairs rose from 973.53 ns to 1,009.46 ns, and copying a one-entry dictionary with `dict(src)` rose from 37.28 ns to 41.33 ns.
- Deleting keys one by one can leave a dictionary with a large table and zero live entries. When the left operand is empty, equality now checks the right operand's live count and returns. Comparing against `{}` after 4,096 individual deletions fell from 2,246.49 ns to 8.41 ns. Deletions took place outside the timer. Two freshly created empty dictionaries took 8.35 ns, up from 7.90 ns. [Dictionary patch and tests](https://github.com/DimaSerebrich/python-on-steroids/commit/d7ebe6e)

![Ten dictionary timings, including tuple and list pairs, zip, a dictionary input, and equality after deleting 16 or 4,096 keys.](benchmarks/core-types/2026-12-11-list-dict/dict.png)

To repeat these 18 cases, build `7818e18` and `d7ebe6e` with the same options and run the benchmark from the current checkout. The script writes raw samples into the current directory. [Exact inputs](benchmarks/core-types/compare.py) · [Timing table](benchmarks/core-types/2026-12-11-list-dict/timings.txt) · [All 360 samples](benchmarks/core-types/2026-12-11-list-dict/samples.json)

```sh
python3 benchmarks/core-types/compare.py --suite list-dict /path/to/baseline/python /path/to/patched/python
```

The patched interpreter passed 18 selected test modules in release mode, nine in debug mode and seven in a free-threaded debug build running with the GIL disabled. The last run included the dedicated concurrent list and dictionary tests.

## Counting spaces in seven languages

We timed `str.count(" ")` on seven short strings, each containing two U+0020 spaces. CPython stores the code points in a string at a fixed width determined by its widest character. When the search character has a narrower representation than the text, the patch reads its value directly and skips allocating a temporary buffer. [Unicode change and tests](https://github.com/DimaSerebrich/python-on-steroids/commit/ceb1212)

![Median times for counting two spaces in seven languages. Ukrainian, Arabic, Hindi and Chinese samples each measured 1.42×. The English, Spanish and French samples measured 0.99–1.02×.](benchmarks/core-types/2026-12-11-multilingual/languages.png)

The Ukrainian, Arabic, Hindi and Chinese samples each use two bytes per code point. Their median times fell from about 19 ns to 13–14 ns. The English sample uses ASCII. The accented letters in the Spanish and French samples fit in one byte. All three one-byte samples followed the existing path. The four-byte emoji control measured 1.43×. The measurements apply to the specific strings shown. [Full timing table](benchmarks/core-types/2026-12-11-multilingual/timings.txt) · [All 360 samples](benchmarks/core-types/2026-12-11-multilingual/samples.json)

## Integer remainder

For a power-of-two divisor that fits in one internal digit, the remainder depends only on the low bits of the dividend. The patch masks those bits and skips the scan over all digits. In the first run, `(2**4096 - 59) % 256` fell from 389.00 ns to 10.11 ns. The same operation with a 64-bit dividend fell from 10.61 ns to 10.20 ns. [Integer change and tests](https://github.com/DimaSerebrich/python-on-steroids/commit/034e1a1)

![Integer remainder timings for 64-bit and 4096-bit inputs and divisors 256 and 251.](benchmarks/core-types/2026-12-11/int.png)

## Tuple comparison

Tuple comparison skips leading positions where both tuples refer to the same object, then resumes normal comparison at the first distinct pair. In the first run, comparing two tuples with 128 shared items fell from 172.47 ns to 46.97 ns. For 128 equal integers stored as distinct objects, time rose from 568.39 ns to 578.46 ns. [Tuple change and tests](https://github.com/DimaSerebrich/python-on-steroids/commit/3ec3b00)

![Tuple equality timings for shared items, equal distinct items, and an early mismatch.](benchmarks/core-types/2026-12-11/tuple.png)

## Reproducing the string, integer and tuple measurements

Both runs took place on 11 December 2026 on an Apple M4 running macOS 27.2.1. Both interpreters used Clang 21.0.0 and `-O3`, with profile-guided optimization disabled. Each reported time is a median of ten fresh processes per build. The benchmark alternates which build runs first and creates inputs outside the timed statements. The patched interpreter passed 20 selected CPython test modules in the release build and eight in the debug build.

Build upstream `v3.15.3` and this fork at `ceb1212` with the same compiler and configure options. With this checkout's current benchmark script, pass the baseline and patched interpreter paths in that order.

```sh
python3 benchmarks/core-types/compare.py /path/to/baseline/python /path/to/patched/python
```

The runner prints median times in nanoseconds per operation and writes `samples.json` in the current directory. The first run covered 13 cases. The expanded run covered 18, including the seven language samples and two additional string controls. [Benchmark script and exact inputs](benchmarks/core-types/compare.py) · [First run](benchmarks/core-types/2026-12-11/) · [Expanded run](benchmarks/core-types/2026-12-11-multilingual/)

For CPython build instructions, licensing and upstream project resources, see the [upstream README](README.rst).
