"""Measure Requests' Session.prepare_request on a GET query and a JSON POST."""

import argparse
import cProfile
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import pstats
from statistics import median
import subprocess
import sys
import tempfile
import timeit


def workloads():
    from requests import Request

    url = "https://api.example.test/v1/orders"
    return {
        "get_params": Request("GET", url, params={
            "status": ["new", "paid"], "q": "Kyiv & Lviv", "page": 2,
        }),
        "post_json": Request("POST", url, json={
            "customer": "Київ", "items": [{"sku": "A-17", "qty": 2}], "paid": True,
        }),
    }


def run_worker(args):
    if args.candidate:
        sys.path.insert(0, str(args.candidate.resolve()))
    import requests

    source = Path(requests.__file__).resolve()
    if args.candidate and not source.is_relative_to(args.candidate.resolve()):
        raise ValueError("Candidate directory must contain the requests package")

    cases = workloads()
    timings, prepared = {}, {}
    with tempfile.TemporaryDirectory() as empty, requests.Session() as session:
        # Keep the normal trust_env path, with a deterministic missing .netrc.
        os.environ["NETRC"] = str(Path(empty) / "absent")
        for name in reversed(cases) if args.reverse else cases:
            request = cases[name]
            sample = session.prepare_request(request)
            if name == "get_params":
                assert sample.url == request.url + "?status=new&status=paid&q=Kyiv+%26+Lviv&page=2"
                assert sample.body is None
            else:
                assert sample.url == request.url and json.loads(sample.body) == request.json
                assert sample.headers["Content-Type"] == "application/json"
                assert int(sample.headers["Content-Length"]) == len(sample.body)
            prepared[name] = {
                "method": sample.method, "url": sample.url,
                "headers": list(sample.headers.items()),
                "body_hex": None if sample.body is None else sample.body.hex(),
            }
            timer = timeit.Timer("prepare(request)", globals={
                "prepare": session.prepare_request, "request": request,
            })
            timer.timeit(250)
            if args.profile:
                profiler = cProfile.Profile()
                profiler.runcall(timer.timeit, args.loops)
                print(name, flush=True)
                pstats.Stats(profiler).strip_dirs().sort_stats("cumulative").print_stats(18)
            else:
                timings[name] = timer.timeit(args.loops) * 1e6 / args.loops

    if not args.profile:
        print(json.dumps({"us": timings, "prepared": prepared, "requests_path": requests.__file__}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, help="directory containing a patched requests package")
    parser.add_argument("--output", type=Path, help="save timings, samples and prepared requests as JSON")
    parser.add_argument("--rounds", type=int, default=12, help="fresh workers per version")
    parser.add_argument("--loops", type=int, default=2000, help="preparations per case per worker")
    parser.add_argument("--profile", action="store_true", help="print a separate cumulative time profile")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--reverse", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if min(args.loops, args.rounds) < 1:
        parser.error("rounds and loops must be positive")
    if args.worker or args.profile:
        run_worker(args)
        return

    labels = ["baseline", "candidate"] if args.candidate else ["baseline"]
    blocks = []
    expected = None
    sources = {}
    for i in range(args.rounds):
        block = {}
        for label in labels if i % 2 == 0 else reversed(labels):
            cmd = [sys.executable, __file__, "--worker", "--loops", str(args.loops)]
            if label == "candidate":
                cmd += ["--candidate", str(args.candidate)]
            if i % 4 in (1, 2):
                cmd.append("--reverse")
            data = json.loads(subprocess.check_output(cmd, env={**os.environ, "PYTHONHASHSEED": str(i + 1)}))
            if expected is None:
                expected = data["prepared"]
            if data["prepared"] != expected:
                raise RuntimeError(f"Prepared request differs in {label}, round {i + 1}")
            sources[label] = data["requests_path"]
            block[label] = data["us"]
        blocks.append(block)
    if len(labels) == 2 and Path(sources["baseline"]).samefile(sources["candidate"]):
        raise ValueError("Baseline and candidate use the same Requests source file")

    summary = {}
    for case in expected:
        metrics = {label + "_us": median(b[label][case] for b in blocks) for label in labels}
        if args.candidate:
            ratios = [b["candidate"][case] / b["baseline"][case] for b in blocks]
            metrics["paired_reduction_pct"] = 100 * (1 - median(ratios))
            metrics["faster_rounds"] = sum(r < 1 for r in ratios)
        summary[case] = metrics
    result = {
        "python": sys.version, "platform": platform.platform(),
        "source_sha256": {
            label: {
                module: hashlib.sha256(Path(source).with_name(module).read_bytes()).hexdigest()
                for module in ("models.py", "sessions.py")
            }
            for label, source in sources.items()
        },
        "dependencies": {p: metadata.version(p) for p in
                         ("requests", "urllib3", "certifi", "idna", "charset-normalizer")},
        "rounds": args.rounds, "loops_per_sample": args.loops, "warmup": 250,
        "summary": summary, "prepared": expected, "samples_us": blocks,
    }
    if args.output:
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
