"""Compare both compilation modes of the same experimental interpreter."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess
import struct
import tempfile
import timeit

# Preparation is outside the timer. Each timed evaluation drops the result.
CASES = {
    "identity/0": ("src = []", "[x for x in src]", 180000),
    "identity/4": ("src = [1] * 4", "[x for x in src]", 90000),
    "identity/64": ("src = list(range(64))", "[x for x in src]", 18000),
    "identity/1000": ("src = list(range(1000))", "[x for x in src]", 1400),
    "identity/4096": ("src = list(range(4096))", "[x for x in src]", 400),
    "identity/10000": ("src = list(range(10000))", "[x for x in src]", 150),
    "add/64": ("src = list(range(64))", "[x + 1 for x in src]", 14000),
    "add/1000": ("src = list(range(1000))", "[x + 1 for x in src]", 1000),
    "call/1000": (
        "src = list(range(1000))\ndef f(x): return x + 1",
        "[f(x) for x in src]",
        420,
    ),
    "records/1000": (
        "src = [{'id': x} for x in range(1000)]",
        "[r['id'] for r in src]",
        1000,
    ),
    "half/1000": ("src = list(range(1000))", "[x for x in src if x & 1]", 700),
    "none/1000": (
        "src = list(range(1000))",
        "[x for x in src if x < 0]",
        1000,
    ),
    "tuple/64": ("src = tuple(range(64))", "[x for x in src]", 18000),
    "range/64": ("src = range(64)", "[x for x in src]", 15000),
    "correlation/1000": (
        "from statistics import correlation\nx = [float(i) for i in range(1000)]\ny = [i % 73.0 for i in x]",
        "correlation(x, y)",
        220,
    ),
    "explicit/64": (
        "src = list(range(64))\ndef build():\n out=[]\n for x in src: out.append(x)\n return out",
        "build()",
        13000,
    ),
}


def worker(reverse):
    # Five output slots distinguish reservation from the ordinary eight-slot list.
    import sys

    probe = list(range(5))
    slots = (
        [x for x in probe].__sizeof__() - [].__sizeof__()
    ) // struct.calcsize("P")
    assert slots == (5 if "listcomp_reserve" in sys._xoptions else 8)
    result = {}
    for name in reversed(CASES) if reverse else CASES:
        setup, stmt, loops = CASES[name]
        ns = {}
        exec(setup, ns)
        value = eval(stmt, ns)
        timer = timeit.Timer(stmt, globals=ns)
        timer.timeit(max(25, loops // 8))
        result[name] = [
            timer.timeit(loops) * 1e9 / loops,
            value.__sizeof__(),
            hashlib.sha256(repr(value).encode()).hexdigest(),
        ]
    return result


def compare(binary, n, cache):
    blocks, sizes, hashes = [], {}, {}
    for i in range(n):
        block = []
        for label in (
            ("A", "B", "B", "A") if i % 2 == 0 else ("B", "A", "A", "B")
        ):
            # Keep imports isolated from bytecode compiled in another mode.
            cmd = [binary, "-I", "-B", "-X", f"pycache_prefix={cache}"]
            if label == "B":
                cmd.extend(["-X", "listcomp_reserve"])
            cmd.extend([__file__, "--worker"])
            if (i // 2) % 2:
                cmd.append("--reverse")
            data = json.loads(subprocess.check_output(cmd))
            current = {k: v[2] for k, v in data.items()}
            assert not hashes or current == hashes
            hashes = current
            sizes[label] = {k: v[1] for k, v in data.items()}
            block.append([label, {k: v[0] for k, v in data.items()}])
        blocks.append(block)
    return {
        "executable_sha256": hashlib.sha256(
            Path(binary).read_bytes()
        ).hexdigest(),
        "blocks": blocks,
        "list_bytes": sizes,
        "result_digests": hashes,
    }


def report(data):
    n = len(data["blocks"])
    rank = max(
        k
        for k in range(1, n // 2 + 1)
        if 2 * sum(math.comb(n, j) for j in range(k)) / 2**n <= 0.05
    )
    for name in CASES:
        times = [[], []]
        ratios = []
        for block in data["blocks"]:
            for i, label in enumerate("AB"):
                times[i].append(
                    statistics.geometric_mean(
                        d[name] for l, d in block if l == label
                    )
                )
            ratios.append(times[1][-1] / times[0][-1])
        ratios.sort()
        old, new = map(statistics.median, times)
        print(
            f"{name:17} {old:8.1f} {new:8.1f} {statistics.median(ratios) - 1:+7.2%} "
            f"[{ratios[rank - 1] - 1:+.2%}, {ratios[-rank] - 1:+.2%}] "
            f"{data['list_bytes']['A'][name]} -> {data['list_bytes']['B'][name]} B"
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary", nargs="?")
    p.add_argument("--worker", action="store_true")
    p.add_argument("--reverse", action="store_true")
    p.add_argument("--blocks", type=int, default=20)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    if args.worker:
        print(json.dumps(worker(args.reverse)))
    elif args.out and args.binary and args.blocks >= 6:
        with tempfile.TemporaryDirectory() as cache:
            data = compare(args.binary, args.blocks, cache)
        args.out.write_text(json.dumps(data, indent=2) + "\n")
        report(data)
    else:
        p.error(
            "pass the experimental interpreter, --out samples.json and at least six blocks"
        )
