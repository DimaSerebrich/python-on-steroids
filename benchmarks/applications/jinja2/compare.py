"""Compare one HTML report on two interpreters using the same installed packages."""

import argparse
import gc
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ORDERS = 100
BLOCKS = 20
REPEATS = {"compile_and_render": 40, "render_compiled": 200}


def make_workload():
    from jinja2 import Environment

    source = (HERE / "orders.html").read_text(encoding="utf-8")
    orders = [
        {"id": 1000 + i, "customer": f"Shop <{i}> & Co.",
         "paid": i % 3 != 0, "cents": 1250 + 37 * i}
        for i in range(ORDERS)
    ]
    template = Environment(autoescape=True).from_string(source)

    def compile_and_render():
        return Environment(autoescape=True).from_string(source).render(orders=orders)

    def render_compiled():
        return template.render(orders=orders)

    return compile_and_render, render_compiled


def worker(packages, reverse):
    sys.path.insert(0, str(packages))
    from importlib.metadata import version
    from markupsafe import _speedups

    compile_and_render, render_compiled = make_workload()
    page = render_compiled()
    if (page != compile_and_render() or page.count('<tr data-order=') != ORDERS
            or "Shop &lt;0&gt; &amp; Co." not in page):
        raise ValueError("Unexpected HTML report")
    jobs = [("compile_and_render", compile_and_render), ("render_compiled", render_compiled)]
    if reverse:
        jobs.reverse()
    timings = {}
    for name, render in jobs:
        for _ in range(5):
            render()
        gc.collect()
        start = time.perf_counter_ns()
        for _ in range(REPEATS[name]):
            render()
        timings[name] = (time.perf_counter_ns() - start) / REPEATS[name] / 1000

    output = page.encode("utf-8")
    return {
        "us": timings, "html_sha256": hashlib.sha256(output).hexdigest(),
        "html_bytes": len(output), "python": sys.version,
        "jinja2": version("Jinja2"), "markupsafe": version("MarkupSafe"),
        "accelerator": Path(_speedups.__file__).name,
    }


def summary(blocks, case, baseline="upstream"):
    times = {baseline: [], "fork": []}
    ratios = []
    for block in blocks:
        for label in times:
            pair = [sample["us"][case] for sample in block if sample["build"] == label]
            times[label].append(statistics.geometric_mean(pair))
        ratios.append(times["fork"][-1] / times[baseline][-1])
    ratios.sort()
    n = len(ratios)
    # Distribution-free interval for the median paired time ratio.
    rank = max(k for k in range(1, n // 2 + 1)
               if 2 * sum(math.comb(n, j) for j in range(k)) / 2**n <= .05)
    return (statistics.median(times[baseline]), statistics.median(times["fork"]),
            statistics.median(ratios), ratios[rank - 1], ratios[-rank])


def compare(binaries, packages, baseline):
    blocks = []
    common = None
    versions = {}
    for i in range(BLOCKS):
        order = (baseline, "fork", "fork", baseline)
        if i % 2:
            order = ("fork", baseline, baseline, "fork")
        block = []
        env = {**os.environ, "PYTHONHASHSEED": str(i + 1), "PYTHONPATH": ""}
        for label in order:
            cmd = [binaries[label], "-B", "-P", "-S", __file__, "--worker",
                   "--packages", str(packages)]
            if (i // 2) % 2:
                cmd.append("--reverse")
            result = json.loads(subprocess.check_output(cmd, env=env))
            block.append({"build": label, "us": result.pop("us")})
            versions[label] = result.pop("python")
            if common is not None and common != result:
                raise ValueError("HTML or dependency mismatch between workers")
            common = result
        blocks.append(block)
    return {"common": common, "python": versions, "repeats": REPEATS,
            "executable_sha256": {k: hashlib.sha256(Path(p).read_bytes()).hexdigest()
                                  for k, p in binaries.items()},
            "blocks": blocks}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", required=True, type=Path)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--reverse", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--output", type=Path, default=Path("samples.json"))
    parser.add_argument("--baseline-label", choices=("upstream", "previous_fork"), default="upstream")
    parser.add_argument("baseline", nargs="?")
    parser.add_argument("fork", nargs="?")
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(worker(args.packages.resolve(), args.reverse)))
    else:
        if not (args.baseline and args.fork):
            parser.error("supply both interpreter paths")
        label = args.baseline_label
        data = compare({label: args.baseline, "fork": args.fork}, args.packages.resolve(), label)
        args.output.write_text(json.dumps(data, indent=2) + "\n")
        for case in REPEATS:
            old, new, ratio, lo, hi = summary(data["blocks"], case, label)
            print(f"{case}: {old:.2f} -> {new:.2f} us. "
                  f"Paired time change {ratio-1:+.2%} [{lo-1:+.2%}, {hi-1:+.2%}]")
