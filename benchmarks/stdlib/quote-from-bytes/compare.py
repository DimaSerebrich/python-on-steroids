"""Compare two CPython builds with the same Requests installation."""

import argparse
import hashlib
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import timeit

REQUESTS = Path(__file__).resolve().parents[2] / "applications/requests/prepare_request.py"


def quote_worker(reverse):
    from urllib import parse

    cases = [
        ("empty", b"", "/", 400_000),
        ("ascii_path", b"orders/2026-12", "/", 200_000),
        ("query", b"Kyiv & Lviv", "", 80_000),
        ("utf8", "Київ/Львів".encode(), "/", 50_000),
        ("safe_bytes", b"one+two/three?", b"+/", 80_000),
        ("bytearray", bytearray(b"Kyiv & Lviv"), "", 60_000),
        ("all_bytes", bytes(range(256)), "/", 8_000),
        ("ascii_64k", b"abc/" * 16_384, "/", 200),
        ("binary_256k", bytes(range(256)) * 1_024, "/", 10),
    ]
    results = {}
    for name, data, safe, loops in reversed(cases) if reverse else cases:
        quote = parse.quote_from_bytes
        output = quote(data, safe)
        timer = timeit.Timer("quote(data, safe)", globals=locals())
        timer.timeit(min(loops, 200))
        results[name] = {
            "us": timer.timeit(loops) * 1e6 / loops,
            "sha256": hashlib.sha256(output.encode("ascii")).hexdigest(),
        }
    print(json.dumps({"native": getattr(parse, "_quote_from_bytes", None) is not None,
                      "version": sys.version, "cases": results}))


def compare(args):
    blocks = []
    reference = versions = None
    for i in range(args.rounds):
        block = {}
        env = dict(os.environ, PYTHONHASHSEED=str(i + 1), PYTHONPATH=str(args.packages.resolve()))
        reverse = ["--reverse"] if i % 4 in (1, 2) else []
        for label in (("base", "opt") if i % 2 == 0 else ("opt", "base")):
            cmd = [getattr(args, label), "-S", "-P"]
            micro = json.loads(subprocess.check_output(
                cmd + [__file__, "--worker", *reverse], env=env))
            if micro["native"] != (label == "opt"):
                raise RuntimeError(f"Unexpected accelerator status in {label}")
            app = json.loads(subprocess.check_output(
                cmd + [REQUESTS, "--worker", "--loops", str(args.loops), *reverse], env=env))
            outputs = {k: v["sha256"] for k, v in micro["cases"].items()}
            outputs["prepared"] = app["prepared"]
            identity = (micro["version"].split()[0], app["requests_path"])
            if reference is None:
                reference, versions = outputs, identity
            if outputs != reference or identity != versions:
                raise RuntimeError("Results, Python version or Requests source differ")
            block[label] = {k: v["us"] for k, v in micro["cases"].items()} | app["us"]
        blocks.append(block)

    summary = {}
    for name in blocks[0]["base"]:
        ratios = [b["opt"][name] / b["base"][name] for b in blocks]
        summary[name] = {
            "base_us": median(b["base"][name] for b in blocks),
            "opt_us": median(b["opt"][name] for b in blocks),
            "speedup": 1 / median(ratios),
            "reduction_pct": 100 * (1 - median(ratios)),
            "faster_pairs": sum(r < 1 for r in ratios),
        }
    print(json.dumps(summary, indent=2))
    if args.output:
        args.output.write_text(json.dumps({
            "python": versions[0], "request_loops": args.loops, "outputs": reference,
            "summary": summary, "pairs_us": blocks,
        }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--reverse", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--base", type=Path)
    parser.add_argument("--opt", type=Path)
    parser.add_argument("--packages", type=Path)
    parser.add_argument("--rounds", type=int, default=12)
    parser.add_argument("--loops", type=int, default=4000)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.worker:
        quote_worker(args.reverse)
    elif not all((args.base, args.opt, args.packages)) or min(args.rounds, args.loops) < 1:
        parser.error("supply --base, --opt, --packages and positive rounds and loops")
    else:
        compare(args)
