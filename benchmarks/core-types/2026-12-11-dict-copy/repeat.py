"""Repeat the two three-way comparisons and write raw JSON to the working directory."""

import argparse
import itertools
import json
from pathlib import Path
import subprocess

runner = Path(__file__).resolve().parents[1] / "compare.py"


def run_suite(suite, builds):
    samples = {name: [] for name in builds}
    for order in list(itertools.permutations(builds)) * 2:
        for name in order:
            output = subprocess.check_output(
                [builds[name], "-I", runner, "--worker", "--suite", suite]
            )
            samples[name].append(json.loads(output))
    Path(f"{suite}.json").write_text(json.dumps(samples, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("upstream", "pre_collections", "previous", "patched"):
        parser.add_argument(name, type=Path, help="path to the corresponding interpreter")
    args = parser.parse_args()
    latest = {"55ec8cd": args.previous.resolve(), "patched": args.patched.resolve()}
    run_suite("dict-copy", {"7818e18": args.pre_collections.resolve(), **latest})
    run_suite("core-types", {"v3.15.3": args.upstream.resolve(), **latest})
