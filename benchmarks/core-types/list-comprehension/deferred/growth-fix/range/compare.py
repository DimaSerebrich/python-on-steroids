"""Replay the earlier range comparison or measure all four growth policies."""

import argparse
import json
from pathlib import Path
import runpy
import tempfile

HERE = Path(__file__).resolve().parent
DEFERRED = HERE.parent.parent
MODES = {
    "ordinary": [],
    "deferred": ["-X", "listcomp_deferred"],
    "revised": ["-X", "listcomp_growth"],
    "range": ["-X", "listcomp_range"],
}


def worker(reverse):
    suite = runpy.run_path(str(DEFERRED.parent / "compare.py"))
    cases = suite["CASES"]
    selected = {}
    for key in ("range/64", "identity/4", "tuple/64", "identity/1000",
                "identity/4096", "identity/10000", "correlation/1000"):
        setup, stmt, loops = cases[key]
        factor = 10 if key in ("range/64", "identity/4", "tuple/64") else 2
        selected[key] = (setup, stmt, loops * factor)
    selected["inline-range/64"] = ("", "[x for x in range(64)]", selected["range/64"][2])
    cases.clear()
    cases.update(selected)
    return suite["worker"](reverse)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", nargs="?")
    parser.add_argument("--replay", action="store_true",
                        help="run the two earlier policies on the growth.patch binary")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--reverse", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(worker(args.reverse)))
        raise SystemExit
    if not args.binary or not args.out:
        parser.error("supply the experimental interpreter and --out")
    runner = runpy.run_path(str(DEFERRED / "compare.py"))
    modes = {key: MODES[key] for key in ("deferred", "revised")} if args.replay else MODES
    with tempfile.TemporaryDirectory() as cache:
        data = runner["compare"](args.binary, cache, modes=modes, check=HERE / "check.py",
                                 worker_script=__file__)
    args.out.write_text(json.dumps(data, indent=2) + "\n")
