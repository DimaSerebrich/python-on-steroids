"""Compare two CPython builds on a selected suite of built-in type operations."""

import argparse
import json
import statistics
import subprocess
import timeit
from pathlib import Path


# Inputs are created outside the timed statements.
CASES = {
    "int, 64 bits % 256": ("x = 2**64 - 59; d = 256", "x % d"),
    "int, 4096 bits % 256": ("x = 2**4096 - 59; d = 256", "x % d"),
    "int, 4096 bits % 251": ("x = 2**4096 - 59; d = 251", "x % d"),
    "int, 64 bits % 251": ("x = 2**64 - 59; d = 251", "x % d"),
    "tuple, 4 shared items": ("a = tuple(range(4)); b = (*a,)", "a == b"),
    "tuple, 128 shared items": ("a = tuple(range(128)); b = (*a,)", "a == b"),
    "tuple, 3 shared then 1 different": (
        "prefix = ('api', 'users', 'active'); a = (*prefix, 1234); b = (*prefix, 5678)",
        "a == b"
    ),
    "tuple, 128 equal distinct items": (
        "a = tuple(range(10000, 10128)); b = tuple(range(10000, 10128))", "a == b"
    ),
    "tuple, first item differs": ("a = (0, 1, 2); b = (1, 2, 3)", "a == b"),
}

SPACE_SAMPLES = {
    "English": "A sunny morning",
    "Spanish": "Día muy soleado",
    "French": "Le ciel dégagé",
    "Ukrainian": "У Києві сонячно",
    "Arabic": "الجو مشمس اليوم",
    "Hindi": "आज मौसम सुहाना",
    "Chinese": "Python 支持 Unicode",
}

for language, sample in SPACE_SAMPLES.items():
    CASES[f"str.count, {language}"] = (f"s = {sample!r}; c = ' '", "s.count(c)")

CASES["str.count, emoji control"] = ("s = 'Сонце ☀️ і хмари 🌤'; c = ' '", "s.count(c)")
CASES["str.count, two-character control"] = ("s = 'У Києві сонячно'; c = 'но'", "s.count(c)")

LIST_DICT_CASES = {
    "list, sort empty": ("a = []", "a.sort()"),
    "list, sort one item": ("a = [1]", "a.sort()"),
    "list, sort one item with key": ("a = [1]", "a.sort(key=abs)"),
    "list, sort 32 ordered items": ("a = list(range(32))", "a.sort()"),
    "list, compare alias of 4 items": ("a = list(range(4)); b = a", "a == b"),
    "list, compare alias of 1024 items": ("a = list(range(1024)); b = a", "a == b"),
    "list, compare equal 64-item lists": ("a = list(range(64)); b = a.copy()", "a == b"),
    "list, first item differs": ("a = [1, 2, 3]; b = [0, 2, 3]", "a == b"),
    "dict, construct from 1-pair list": ("src = [(1, 2)]", "dict(src)"),
    "dict, update from 4-pair tuple": (
        "src = tuple(enumerate(range(4))); d = dict(src)", "d.update(src)"
    ),
    "dict, construct from 64 pairs": ("src = list(enumerate(range(64)))", "dict(src)"),
    "dict, construct from zip of 64": ("x = tuple(range(64))", "dict(zip(x, x))"),
    "dict, construct from 64 list pairs": (
        "src = [[i, i] for i in range(64)]", "dict(src)"
    ),
    "dict, construct from mapping": ("src = {1: 2}", "dict(src)"),
    "dict, compare after 16 deletions": (
        "d = dict.fromkeys(range(16)); e = {}\nfor k in range(16): del d[k]", "d == e"
    ),
    "dict, compare after 4096 deletions": (
        "d = dict.fromkeys(range(4096)); e = {}\nfor k in range(4096): del d[k]", "d == e"
    ),
    "dict, compare two fresh empty dicts": ("d = {}; e = {}", "d == e"),
    "dict, compare equal 64-item dicts": ("d = dict.fromkeys(range(64)); e = d.copy()", "d == e"),
}

DICT_COPY_CASES = {
    **LIST_DICT_CASES,
    "dict, empty constructor": ("", "dict()"),
    "dict, copy 64 string keys": ("d = {str(i): i for i in range(64)}", "dict(d)"),
    "dict, copy and retain 32 results": ("d = {1: 2}", "[dict(d) for _ in range(32)]"),
    "dict, copy with keyword override": ("d = {'x': 1}", "dict(d, x=2)"),
}

SET_CASES = {
    "set, empty tuple": ("src = ()", "set(src)"),
    "set, 4 integers in tuple": ("src = tuple(range(4))", "set(src)"),
    "set, 64 integers in tuple": ("src = tuple(range(64))", "set(src)"),
    "set, 1024 integers in tuple": ("src = tuple(range(1024))", "set(src)"),
    "set, 64 duplicate entries": ("src = (7,) * 64", "set(src)"),
    "frozenset, 64 integers in tuple": ("src = tuple(range(64))", "frozenset(src)"),
    "set.update, 64 existing tuple keys": (
        "src = tuple(range(64)); dest = set(src)", "dest.update(src)"
    ),
    "set, 64 integers in list": ("src = list(range(64))", "set(src)"),
    "set, iterator over 64 integers": ("src = tuple(range(64))", "set(iter(src))"),
    "set, copy 64-item set": ("src = set(range(64))", "set(src)"),
}

SET_LIST_CASES = {
    "set, empty list": ("src = []", "set(src)"),
    "set, 4 integers in list": ("src = list(range(4))", "set(src)"),
    "set, 64 integers in list": SET_CASES["set, 64 integers in list"],
    "set, 1024 integers in list": ("src = list(range(1024))", "set(src)"),
    "set, 64 references to one key": ("src = [10000] * 64", "set(src)"),
    "set.update, 64 existing list keys": (
        "src = list(range(64)); dest = set(src)", "dest.update(src)"
    ),
    "new set + update, 64 new list keys": ("src = list(range(64))", "set().update(src)"),
    "copy + update, 32 of 64 keys new": (
        "src = list(range(64)); seed = set(range(32))", "dest = seed.copy(); dest.update(src)"
    ),
    "set, 64 integers in tuple": SET_CASES["set, 64 integers in tuple"],
    "set, iterator over 64 list items": ("src = list(range(64))", "set(iter(src))"),
}

SET_LIST_ITER_CASES = {
    "set, iter over empty list": ("src = []", "set(iter(src))"),
    "set, iter over 4 integers": ("src = list(range(4))", "set(iter(src))"),
    "set, iter over 64 integers": SET_LIST_CASES["set, iterator over 64 list items"],
    "set, iter over 1024 integers": ("src = list(range(1024))", "set(iter(src))"),
    "set, iter over 64 equal keys": ("src = [10000] * 64", "set(iter(src))"),
    "set, iter over 64 strings": ("src = [str(i) for i in range(64)]", "set(iter(src))"),
    "set, consume one then build from 63": (
        "src = list(range(64))", "it = iter(src); next(it); set(it)"
    ),
    "set, direct list of 64 integers": SET_LIST_CASES["set, 64 integers in list"],
    "set, iter over 64-item tuple": ("src = tuple(range(64))", "set(iter(src))"),
}

BYTES_CASES = {}
for size in (12, 65536):
    for position, content in (
        ("first", "b'x' + b'a' * (n - 1)"),
        ("last", "b'a' * (n - 1) + b'x'"),
        ("absent", "b'a' * n"),
    ):
        BYTES_CASES[f"find, {size} B, {position}"] = (
            f"n = {size}; data = {content}", "data.find(b'x')"
        )
    for density, content in (
        ("none", "b'a' * n"),
        ("one", "b'a' * (n - 1) + b'x'"),
        ("half", "b'ax' * (n // 2)"),
        ("all", "b'x' * n"),
    ):
        BYTES_CASES[f"count, {size} B, {density}"] = (
            f"n = {size}; data = {content}", "data.count(b'x')"
        )

BYTES_CASES["find, 12 B, two-byte needle"] = ("data = b'a' * 10 + b'xy'", "data.find(b'xy')")
BYTES_CASES["count, 12 B, two-byte needle"] = ("data = b'xy' * 6", "data.count(b'xy')")

RANGE_CASES = {
    "in, step +1, hit": ("r = range(10000); x = 5432", "x in r"),
    "in, step -1, hit": ("r = range(10000, 0, -1); x = 5432", "x in r"),
    "in, step +3, hit": ("r = range(-10000, 10000, 3); x = 5000", "x in r"),
    "in, step -3, off stride": ("r = range(10000, -10000, -3); x = 5000", "x in r"),
    "in, excluded stop": ("r = range(10000); x = 10000", "x in r"),
    "in, 2048-bit value, step +1": ("x = 1 << 2047; r = range(2 * x)", "x in r"),
    "in, 2048-bit value, step -3": ("x = 1 << 2047; r = range(x + 3, 0, -3)", "x in r"),
    "count, step +3, hit": ("r = range(-10000, 10000, 3); x = 5000", "r.count(x)"),
    "index method, step +3, hit": ("r = range(-10000, 10000, 3); x = 5000", "r.index(x)"),
    "subscript, positive index": ("r = range(10000); i = 5432", "r[i]"),
    "subscript, negative index": ("r = range(10000, 0, -3); i = -23", "r[i]"),
    "slice, step +1": ("r = range(10000)", "r[100:9000:2]"),
    "in, float equality fallback": ("r = range(8); x = 3.0", "x in r"),
    "iteration, sum 100 integers": ("r = range(100)", "sum(r)"),
}

SUITES = {
    "bytes": BYTES_CASES,
    "range": RANGE_CASES,
    "core-types": CASES,
    "list-dict": LIST_DICT_CASES,
    "dict-copy": DICT_COPY_CASES,
    "set": SET_CASES,
    "set-list": SET_LIST_CASES,
    "set-list-iter": SET_LIST_ITER_CASES,
}


def measure(cases):
    samples = {}
    for name, (setup, statement) in cases.items():
        timer = timeit.Timer(statement, setup)
        number = 4096
        elapsed = timer.timeit(number)
        while elapsed < 0.005:
            number *= 4
            elapsed = timer.timeit(number)
        number = max(1, round(number * 0.08 / elapsed))
        samples[name] = timer.timeit(number) * 1e9 / number
    return samples


def compare(before, after, suite):
    runs = {"before": [], "after": []}
    pair = [("before", before), ("after", after)]
    for _ in range(10):
        for label, binary in pair:
            output = subprocess.check_output([binary, "-I", __file__, "--worker", "--suite", suite])
            runs[label].append(json.loads(output))
        pair.reverse()
    Path("samples.json").write_text(json.dumps(runs, indent=2))
    print(f"{'Case':40s} {'Before ns':>10s} {'After ns':>10s} {'Ratio':>8s}")
    for name in SUITES[suite]:
        old, new = (statistics.median(run[name] for run in group) for group in runs.values())
        print(f"{name:40s} {old:10.2f} {new:10.2f} {old/new:7.2f}x")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=SUITES, default="core-types")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("before", nargs="?")
    parser.add_argument("after", nargs="?")
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(measure(SUITES[args.suite])))
    elif args.before and args.after:
        compare(args.before, args.after, args.suite)
    else:
        parser.error("supply the paths to both the baseline and patched interpreters")
