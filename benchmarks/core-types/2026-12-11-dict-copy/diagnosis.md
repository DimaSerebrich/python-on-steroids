# Investigating the one-entry dictionary copy

The original control timed `dict(src)` with `src = {1: 2}`. Its median rose from 37.28 ns at `7818e18` to 41.33 ns at `55ec8cd`. The input, key and value were created outside the timer. Each copy was discarded immediately.

## Constructor and merge paths

An exact dictionary argument takes the mapping path in both builds. It bypasses the tuple-pair insertion loop and dictionary equality. On this input the merge clones the compact keys table. Disassembly of the two archived arm64 release executables showed the same instruction sequence in `dict_vectorcall` and `dict_merge` after accounting for address operands. The layout of the binaries differed.

To test sensitivity to layout, we compiled the list and dict translation units from each revision with the same release flags. We linked them against the same remaining objects. For each revision we linked the **same object files** twice. One link used the default order. The other used an Apple linker order file with the following three symbols, one per line.

```text
_dict_vectorcall
_dict_merge
_clone_combined_dict_keys
```

Each of the four executables ran `timeit('dict(src)', setup='src={1:2}', number=2000000)` in 12 fresh processes, rotating which executable went first. The entries are median nanoseconds per operation.

| Source revision | Default link | Reordered link |
| --- | ---: | ---: |
| 7818e18 | 37.35 | 37.04 |
| 55ec8cd | 37.94 | 39.18 |

Changing link order alone moved the published version by 1.24 ns. The revision gap was 0.59 ns with the default relink and 2.14 ns with the reordered relink. This establishes sensitivity to binary layout. The experiment leaves the exact cause of the original 4.05 ns gap unresolved. [Layout samples](layout.json)

## Reuse of dictionary objects

Both historical versions called the generic type allocator to create the destination, even with reusable dictionary objects available. The patch routes the exact built-in type through `PyDict_New()`, which already initializes fresh dictionaries for literals and can reuse a released dictionary header. The merge still copies the contents independently. Subclasses use their type-specific allocation path.

We filled the dictionary freelist with 40 objects, then kept 32 new copies alive. Both historical builds still had 40 entries in the freelist. The patched build had eight. The following probe can be run with each release interpreter.

```sh
/path/to/python -IS -c 'import gc, sys
gc.collect()
src = {1: 2}
pool = [{} for _ in range(40)]
pool.clear()
sys._debugmallocstats()
hold = [dict(src) for _ in range(32)]
sys._debugmallocstats()' 2>&1 | grep 'free PyDictObjects'
```

## Repeating the timings

From a separate output directory, run `repeat.py` with absolute paths to four identically configured interpreters. It runs the current collection suite against the pre-collection baseline and the earlier core-type suite against upstream CPython. Both suites also include the published fork and the patched fork. Each suite uses the six possible build orders twice. Setup runs outside the timer.

```sh
python3 /path/to/experiment/repeat.py /path/to/v3.15.3/python /path/to/7818e18/python /path/to/55ec8cd/python /path/to/patched/python
```
