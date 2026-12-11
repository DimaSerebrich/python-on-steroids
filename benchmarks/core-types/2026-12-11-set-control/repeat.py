"""Compare direct list and list iterator inputs in balanced four-process blocks."""

import argparse
import hashlib
import json
import math
import statistics
import subprocess
import timeit
from pathlib import Path

CASES = {"list": "set(src)", "iterator": "set(iter(src))"}
BLOCKS = 32
LOOPS = 200_000


def worker(reverse):
    cases = list(CASES.items())
    if reverse:
        cases.reverse()
    result = {}
    for name, stmt in cases:
        timer = timeit.Timer(stmt, "src = list(range(64))")
        timer.timeit(20_000)
        result[name] = timer.timeit(LOOPS) * 1e9 / LOOPS
    return result


def compare(paths):
    blocks = []
    for i in range(BLOCKS):
        order = ("before", "after", "after", "before")
        if i % 2:
            order = ("after", "before", "before", "after")
        reverse = (i // 2) % 2 == 1
        block = []
        for label in order:
            cmd = [paths[label], "-I", __file__, "--worker"]
            if reverse:
                cmd.append("--reverse")
            times = json.loads(subprocess.check_output(cmd))
            block.append({"build": label, "ns": times})
        blocks.append(block)
    return {
        "sha256": {k: hashlib.sha256(Path(p).read_bytes()).hexdigest() for k, p in paths.items()},
        "loops": LOOPS,
        "blocks": blocks,
    }


def summarize(blocks):
    # Two-sided distribution-free interval for the population median.
    n = len(blocks)
    rank = max(k for k in range(1, n // 2 + 1)
               if 2 * sum(math.comb(n, j) for j in range(k)) / 2**n <= 0.05)
    for case in CASES:
        times = {label: [] for label in ("before", "after")}
        ratios = []
        for block in blocks:
            for label in times:
                pair = [r["ns"][case] for r in block if r["build"] == label]
                times[label].append(statistics.geometric_mean(pair))
            ratios.append(times["after"][-1] / times["before"][-1])
        ratios.sort()
        before, after = (statistics.median(t) for t in times.values())
        yield (case, before, after, statistics.median(ratios), ratios[rank - 1], ratios[-rank])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", nargs="?")
    parser.add_argument("after", nargs="?")
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--reverse", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("samples.json"))
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(worker(args.reverse)))
    else:
        if not args.before or not args.after:
            parser.error("supply the baseline and comparison executable paths")
        data = compare({"before": args.before, "after": args.after})
        args.output.write_text(json.dumps(data, indent=2) + "\n")
        for case, before, after, ratio, lo, hi in summarize(data["blocks"]):
            print(f"{CASES[case]:15s} {before:.2f} -> {after:.2f} ns; "
                  f"paired time change {(ratio-1):+.2%} [{lo-1:+.2%}, {hi-1:+.2%}]")
