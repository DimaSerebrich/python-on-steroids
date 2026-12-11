"""Compare Response.iter_lines on cached bodies and 512-byte chunks."""

import argparse
import hashlib
import json
import os
import platform
import statistics
import subprocess
import sys
import timeit
from pathlib import Path

# (total bytes, line width including terminator, delimiter, timed passes)
CASES = [
    (16384, 64, None, 600),
    (16384, 16384, None, 180),
    (65536, 64, None, 300),
    (65536, 65536, None, 80),
    (262144, 64, None, 140),
    (262144, 262144, None, 24),
    (262144, 63, None, 140),
    (262144, 262144, b"||", 24),
]
CHUNK_SIZE = 512


def case_name(size, width, delimiter):
    return f"{size}-{width}-{'custom' if delimiter else 'LF'}"


def worker(source, reverse):
    sys.path.insert(0, str(source.resolve()))
    import requests

    module = Path(requests.models.__file__).resolve()
    if module != (source / "requests/models.py").resolve():
        raise RuntimeError(f"Loaded unexpected Requests source {module}")
    times = {}
    for size, width, delimiter, passes in reversed(CASES) if reverse else CASES:
        terminator = delimiter or b"\n"
        line = b"a" * (width - len(terminator)) + terminator
        body = line * (size // width) + b"a" * (size % width)
        response = requests.Response()
        response._content = body
        response._content_consumed = True
        expected = body.split(delimiter) if delimiter else body.splitlines()
        options = {"chunk_size": CHUNK_SIZE, "delimiter": delimiter}
        if list(response.iter_lines(**options)) != expected:
            raise ValueError(f"Incorrect output for {size=}, {width=}, {delimiter=}")

        def consume(response=response, delimiter=delimiter):
            return sum(
                map(
                    len, response.iter_lines(chunk_size=CHUNK_SIZE, delimiter=delimiter)
                )
            )

        timer = timeit.Timer(consume)
        timer.timeit(max(3, passes // 12))
        name = case_name(size, width, delimiter)
        times[name] = timer.timeit(passes) * 1000 / passes
    return {
        "times": times,
        "models_sha256": hashlib.sha256(module.read_bytes()).hexdigest(),
        "requests_version": requests.__version__,
        "python_build": {
            "version": sys.version,
            "executable_sha256": hashlib.sha256(
                Path(sys.executable).read_bytes()
            ).hexdigest(),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "baseline", type=Path, help="parent of the baseline requests package"
    )
    parser.add_argument(
        "candidate",
        type=Path,
        nargs="?",
        help="parent of the candidate requests package",
    )
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--baseline-python",
        type=Path,
        help="run the baseline under this interpreter (use the same Requests source to isolate it)",
    )
    parser.add_argument("--rounds", type=int, default=12)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--reverse", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(worker(args.baseline, args.reverse)))
        return
    if not args.candidate or args.rounds < 1:
        parser.error("supply both source directories and a positive number of rounds")

    sources = {"baseline": args.baseline, "candidate": args.candidate}
    executables = {
        "baseline": args.baseline_python.absolute()
        if args.baseline_python
        else sys.executable,
        "candidate": sys.executable,
    }
    builds = {}
    hashes, blocks = {}, []
    version = None
    for i in range(args.rounds):
        block = {}
        for label in sources if i % 2 == 0 else reversed(sources):
            cmd = [executables[label], "-B", __file__, str(sources[label]), "--worker"]
            if i % 4 in (1, 2):
                cmd.append("--reverse")
            obs = json.loads(
                subprocess.check_output(
                    cmd, env={**os.environ, "PYTHONHASHSEED": str(i + 1)}
                )
            )
            if version is None:
                version = obs["requests_version"]
            if version != obs["requests_version"]:
                raise ValueError("Requests version differs between workers")
            if hashes.setdefault(label, obs["models_sha256"]) != obs["models_sha256"]:
                raise ValueError(f"{label} source changed during timing")
            if builds.setdefault(label, obs["python_build"]) != obs["python_build"]:
                raise ValueError(f"{label} interpreter changed during timing")
            block[label] = obs["times"]
        blocks.append(block)
    if (
        hashes["baseline"] == hashes["candidate"]
        and builds["baseline"] == builds["candidate"]
    ):
        raise ValueError("Both workers used the same models.py and interpreter")

    summary = {}
    for size, width, delim, passes in CASES:
        name = case_name(size, width, delim)
        ratios = [b["candidate"][name] / b["baseline"][name] for b in blocks]
        summary[name] = {
            "passes_per_sample": passes,
            "baseline_ms": statistics.median(b["baseline"][name] for b in blocks),
            "candidate_ms": statistics.median(b["candidate"][name] for b in blocks),
            "speedup": statistics.median(1 / ratio for ratio in ratios),
            "time_change_pct": 100 * (statistics.median(ratios) - 1),
            "faster_pairs": sum(r < 1 for r in ratios),
        }
    result = {
        "python": sys.version,
        "python_builds": builds,
        "platform": platform.platform(),
        "requests": version,
        "chunk_bytes": CHUNK_SIZE,
        "models_sha256": hashes,
        "rounds": args.rounds,
        "summary": summary,
        "samples_ms": blocks,
    }
    if args.output:
        args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for name, row in summary.items():
        print(
            name,
            f"{row['baseline_ms']:.4f} -> {row['candidate_ms']:.4f} ms",
            f"{row['speedup']:.2f}x, {row['time_change_pct']:+.2f}%,",
            f"{row['faster_pairs']}/{args.rounds} faster",
        )


if __name__ == "__main__":
    main()
