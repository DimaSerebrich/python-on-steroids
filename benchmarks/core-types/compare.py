"""Run from the checkout: python3 benchmarks/core-types/compare.py BEFORE AFTER."""

import json
import statistics
import subprocess
import sys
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


def measure():
    samples = {}
    for name, (setup, statement) in CASES.items():
        timer = timeit.Timer(statement, setup)
        number = 4096
        elapsed = timer.timeit(number)
        while elapsed < 0.005:
            number *= 4
            elapsed = timer.timeit(number)
        number = max(1, round(number * 0.08 / elapsed))
        samples[name] = timer.timeit(number) * 1e9 / number
    return samples


def compare(before, after):
    runs = {"before": [], "after": []}
    pair = [("before", before), ("after", after)]
    for _ in range(10):
        for label, binary in pair:
            output = subprocess.check_output([binary, "-I", __file__, "--worker"])
            runs[label].append(json.loads(output))
        pair.reverse()
    Path("samples.json").write_text(json.dumps(runs, indent=2))
    print(f"{'Case':40s} {'Before ns':>10s} {'After ns':>10s} {'Ratio':>8s}")
    for name in CASES:
        old, new = (statistics.median(run[name] for run in group) for group in runs.values())
        print(f"{name:40s} {old:10.2f} {new:10.2f} {old/new:7.2f}x")


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        print(json.dumps(measure()))
    elif len(sys.argv) == 3:
        compare(*sys.argv[1:])
    else:
        sys.exit(__doc__)
