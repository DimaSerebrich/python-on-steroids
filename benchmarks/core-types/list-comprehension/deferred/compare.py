"""Compare three list growth policies on one experimental executable."""

import argparse
import hashlib
import itertools
import json
import math
import runpy
from pathlib import Path
import statistics
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
MODES = {
    "ordinary": [],
    "eager": ["-X", "listcomp_reserve"],
    "deferred": ["-X", "listcomp_deferred"],
}
GROWTH_MODES = {
    "ordinary": [],
    "deferred": ["-X", "listcomp_deferred"],
    "revised": ["-X", "listcomp_growth"],
}
BLOCKS = 24


def command(binary, cache, flags, script):
    return [
        binary,
        "-I",
        "-B",
        "-X",
        f"pycache_prefix={cache}",
        *flags,
        str(script),
    ]


def short_worker(reverse):
    # Repeat the original cases with longer timing windows.
    original = runpy.run_path(str(HERE.parent / "compare.py"))
    cases = original["CASES"]
    selected = {}
    for key in ("identity/0", "identity/4", "tuple/64"):
        setup, stmt, loops = cases[key]
        selected[key] = (setup, stmt, loops * 10)
    cases.clear()
    cases.update(selected)
    return original["worker"](reverse)


def compare(
    binary, cache, short_only=False, modes=MODES, check=HERE / "check.py",
    worker_script=HERE.parent / "compare.py",
):
    blocks = []
    sizes = {}
    digests = None
    orders = list(itertools.permutations(modes))
    for i in range(BLOCKS):
        first = orders[i % len(orders)]
        block = []
        for mode in (*first, *reversed(first)):
            if short_only:
                cmd = command(binary, cache, modes[mode], __file__) + [
                    "--short-worker"
                ]
            else:
                cmd = command(
                    binary, cache, modes[mode], worker_script
                ) + ["--worker"]
            if (i // 6) % 2:
                cmd.append("--reverse")
            data = json.loads(subprocess.check_output(cmd))
            current = {name: row[2] for name, row in data.items()}
            if digests is not None and current != digests:
                raise ValueError("Result digest mismatch")
            digests = current
            size = {name: row[1] for name, row in data.items()}
            if sizes.setdefault(mode, size) != size:
                raise ValueError("Result size changed between workers")
            block.append([mode, {name: row[0] for name, row in data.items()}])
        blocks.append(block)
    memory = {
        mode: json.loads(
            subprocess.check_output(command(binary, cache, modes[mode], check))
        )
        for mode in modes
    }
    return {
        "blocks": blocks,
        "result_bytes": sizes,
        "result_digests": digests,
        "memory": memory,
        "executable_sha256": hashlib.sha256(
            Path(binary).read_bytes()
        ).hexdigest(),
    }


def block_times(data, name):
    times = {mode: [] for mode in data["result_bytes"]}
    for block in data["blocks"]:
        for mode in times:
            times[mode].append(
                statistics.geometric_mean(
                    row[name] for label, row in block if label == mode
                )
            )
    return times


def paired_change(times, mode, baseline):
    n = len(times[baseline])
    rank = max(
        k
        for k in range(1, n // 2 + 1)
        if 2 * sum(math.comb(n, j) for j in range(k)) / 2**n <= 0.05
    )

    ratios = sorted(
        b / a - 1
        for a, b in zip(times[baseline], times[mode], strict=True)
    )
    return statistics.median(ratios), ratios[rank - 1], ratios[-rank]


def summarize(data, name):
    modes = GROWTH_MODES if "revised" in data["result_bytes"] else MODES
    ordinary, previous, candidate = modes
    times = block_times(data, name)
    return (
        {m: statistics.median(times[m]) for m in modes},
        paired_change(times, candidate, ordinary),
        paired_change(times, previous, ordinary),
        paired_change(times, candidate, previous),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary", nargs="?")
    p.add_argument(
        "--growth-fix",
        action="store_true",
        help="compare ordinary, deferred and revised growth",
    )
    p.add_argument("--short-only", action="store_true")
    p.add_argument(
        "--short-worker", action="store_true", help=argparse.SUPPRESS
    )
    p.add_argument("--reverse", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    if args.short_worker:
        print(json.dumps(short_worker(args.reverse)))
        raise SystemExit
    if not args.binary or not args.out:
        p.error("supply the experimental interpreter and --out")
    with tempfile.TemporaryDirectory() as cache:
        if args.growth_fix:
            data = compare(
                args.binary,
                cache,
                args.short_only,
                GROWTH_MODES,
                HERE / "growth-fix/check.py",
            )
        else:
            data = compare(args.binary, cache, args.short_only)
    args.out.write_text(json.dumps(data, indent=2) + "\n")
    for name in data["result_digests"]:
        times, (delta, lo, hi), _, _ = summarize(data, name)
        print(
            name,
            *(f"{t:.1f}" for t in times.values()),
            f"{delta:+.2%} [{lo:+.2%}, {hi:+.2%}]",
        )
