# Python on Steroids

This independent fork of CPython measures how changes to built-in types affect everyday operations. The experiments below compare upstream CPython 3.15.3 with the three patches through [`ceb1212`](https://github.com/DimaSerebrich/python-on-steroids/commit/ceb1212).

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

## Reproducing the measurements

Both runs took place on 11 December 2026 on an Apple M4 running macOS 27.2.1. Both interpreters used Clang 21.0.0 and `-O3`, with profile-guided optimization disabled. Each reported time is a median of ten fresh processes per build. The benchmark alternates which build runs first and creates inputs outside the timed statements. The patched interpreter passed 20 selected CPython test modules in the release build and eight in the debug build.

Build upstream `v3.15.3` and this fork at `ceb1212` with the same compiler and configure options. With this checkout's current benchmark script, pass the baseline and patched interpreter paths in that order.

```sh
python3 benchmarks/core-types/compare.py /path/to/baseline/python /path/to/patched/python
```

The runner prints median times in nanoseconds per operation and writes `samples.json` in the current directory. The first run covered 13 cases. The expanded run covered 18, including the seven language samples and two additional string controls. [Benchmark script and exact inputs](benchmarks/core-types/compare.py) · [First run](benchmarks/core-types/2026-12-11/) · [Expanded run](benchmarks/core-types/2026-12-11-multilingual/)

For CPython build instructions, licensing and upstream project resources, see the [upstream README](README.rst).
