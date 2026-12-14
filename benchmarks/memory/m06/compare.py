"""Measure M06 tuple tracking, cache reuse and resident memory on GIL builds."""
import argparse
import gc
import hashlib
import json
import os
from pathlib import Path
import runpy
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import timeit
import tracemalloc


def cases():
    left = tuple([1, 2, 3, 4])
    right = tuple([5, 6, 7, 8])
    mixed = ([], 2, 3, 4)
    small = range(8)
    large = range(1000)
    return {
        'pair': (lambda: (left[0], right[0]), 130000),
        'concat': (lambda: left + right, 110000),
        'repeat': (lambda: left * 3, 100000),
        'stride': (lambda: left[::-1], 90000),
        'iterator': (lambda: tuple(iter(left)), 80000),
        'range8': (lambda: tuple(small), 65000),
        'range1000': (lambda: tuple(large), 800),
        'mixed_concat': (lambda: left + mixed, 100000),
        'mixed_repeat': (lambda: mixed * 3, 85000),
        'mixed_slice': (lambda: mixed[::-1], 75000),
    }


def measure(fn, n, count):
    digest = hashlib.sha256(repr(fn()).encode()).hexdigest()
    timer = timeit.Timer(fn)
    timer.timeit(100)
    ns = timer.timeit(n) / n * 1e9
    gc.collect()
    batch = [None] * count
    gc.collect(0)
    start = perf_counter_ns()
    for i in range(len(batch)):
        batch[i] = fn()
    build_us = (perf_counter_ns() - start) / 1000
    tracked = sum(map(gc.is_tracked, batch))
    start = perf_counter_ns()
    gc.collect(0)
    gc_us = (perf_counter_ns() - start) / 1000
    return dict(digest=digest, ns=ns, count=count, tracked=tracked,
                gc_us=gc_us, build_us=build_us, combined_us=build_us + gc_us)


def records(name, count):
    if name == 'parse':
        line = '1,2,3,4,5,6,7,8'
        def build():
            return [tuple(map(int, line.split(','))) for _ in range(count)]
    else:
        source = tuple(list(range(16)))
        def build():
            return [source[::2] for _ in range(count)]

    gc.collect()
    before = gc.get_stats()
    gc.enable()
    start = perf_counter_ns()
    result = build()
    total_us = (perf_counter_ns() - start) / 1000
    gc.disable()
    after = gc.get_stats()
    candidates = sum(b['candidates'] - a['candidates'] for a, b in zip(before, after))
    digest = hashlib.sha256(repr(result).encode()).hexdigest()
    return dict(total_us=total_us, candidates=candidates, digest=digest, count=count)


ROWS = [[None] * n for n in range(1, 21)]
SCENARIOS = ('idle', 'partial', 'busy', 'automatic')


def burst(count):
    for row in ROWS:
        batch = [tuple(row) for _ in range(count)]
        del batch


def counts():
    return [s['collections'] for s in gc.get_stats()]


def workload(name):
    if name == 'automatic':
        gc.enable()
    burst(2000)
    pauses = []
    if name == 'automatic':
        # Trigger normal collections with unrelated live lists.
        pressure = [[] for _ in range(140000)]
        del pressure
        gc.disable()
    else:
        reuse = {'idle': 0, 'partial': 500, 'busy': 2000}[name]
        for i in range(5):
            if i and reuse:
                burst(reuse)
            start = perf_counter_ns()
            gc.collect(1)
            pauses.append((perf_counter_ns() - start) / 1000)
    return pauses


def cache(name, counter):
    gc.collect()
    before = counts()
    start = perf_counter_ns()
    pauses = workload(name)
    elapsed_us = (perf_counter_ns() - start) / 1000
    collections = [b - a for a, b in zip(before, counts())]
    start = perf_counter_ns()
    burst(2000)
    refill_us = (perf_counter_ns() - start) / 1000

    gc.collect()
    workload(name)
    requests = counter.measure(lambda _: burst(2000), '')

    gc.collect()
    tracemalloc.start()
    workload(name)
    retained, peak = tracemalloc.get_traced_memory()
    gc.collect()
    after_full = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    return dict(retained=retained, peak=peak, after_full=after_full,
                gen0=collections[0], gen1=collections[1], gen2=collections[2],
                elapsed_us=elapsed_us, pause_max_us=max(pauses, default=0),
                refill_us=refill_us, refill_requests=requests)


def worker(args):
    sys.path.insert(0, args.worker)
    import _m02count
    gc.disable()
    tasks = cases()
    rows = {}
    for key in reversed(tasks) if args.reverse else tasks:
        fn, n = tasks[key]
        count = 256 if key == 'range1000' else 20000
        rows[key] = measure(fn, n * args.scale, count)
    for key in ('parse', 'columns'):
        rows[key] = records(key, 40000 * args.scale)
    for key in reversed(SCENARIOS) if args.reverse else SCENARIOS:
        rows[key] = cache(key, _m02count)
    print(json.dumps(rows))


def rss_worker(name):
    import resource
    if sys.platform not in ('darwin', 'linux'):
        raise SystemExit('RSS sampling supports macOS and Linux')

    def rss():
        cmd = ['ps', '-o', 'rss=', '-p', str(os.getpid())]
        return int(subprocess.check_output(cmd)) * 1024

    gc.disable()
    gc.collect()
    before = rss()
    gc.collect()
    workload(name)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    held = rss()
    gc.collect()
    print(json.dumps(dict(before=before, held=held, after_gc=rss(),
                          peak=peak * (1 if sys.platform == 'darwin' else 1024))))


def compare(args, folder):
    if not args.rss:
        # Reuse the allocator counter from M02 in a single-threaded subprocess.
        helper = Path(__file__).resolve().parents[1] / 'm02' / 'compare.py'
        runpy.run_path(str(helper))['build_counter'](folder)
    pairs = []
    for i in range(args.rounds):
        pair = {}
        for label in (('base', 'opt') if i % 2 == 0 else ('opt', 'base')):
            cmd = [getattr(args, label).resolve(), '-P', '-S', __file__]
            env = dict(os.environ, PYTHONPATH='', PYTHONHASHSEED=str(i+1))

            def sample(*options):
                return json.loads(subprocess.check_output(cmd + list(options), env=env))

            if args.rss:
                pair[label] = {k: sample('--rss-case', k) for k in SCENARIOS}
            else:
                reverse = ['--reverse'] if i % 4 in (1, 2) else []
                pair[label] = sample('--worker', folder, '--scale', str(args.scale), *reverse)
        pairs.append(pair)

    summary = {}
    for name, metrics in pairs[0]['base'].items():
        row = {}
        for metric in metrics:
            old, new = [[p[label][name][metric] for p in pairs] for label in ('base', 'opt')]
            if metric in ('digest', 'count'):
                if old != new:
                    raise ValueError(f'Mismatch for {name}: {metric}')
                continue
            row[metric] = dict(base=median(old), opt=median(new))
            if min(old) > 0:
                row[metric]['change_pct'] = 100 * (median(y/x for x, y in zip(old, new)) - 1)
        summary[name] = row
        print(name, *(f"{k} {m['base']:g} -> {m['opt']:g} ({m['change_pct']:+.2f}%)"
                      for k, m in row.items() if k in ('ns', 'total_us', 'combined_us', 'retained', 'held') and 'change_pct' in m))
    args.output.write_text(json.dumps(dict(scale=args.scale, summary=summary, pairs=pairs),
                                      indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path)
    parser.add_argument('--opt', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--rounds', type=int, default=12)
    parser.add_argument('--scale', type=int, default=1)
    parser.add_argument('--rss', action='store_true')
    parser.add_argument('--worker', help=argparse.SUPPRESS)
    parser.add_argument('--rss-case', help=argparse.SUPPRESS)
    parser.add_argument('--reverse', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(args)
    elif args.rss_case:
        rss_worker(args.rss_case)
    elif not (args.base and args.opt and args.output) or min(args.rounds, args.scale) < 1:
        parser.error('supply --base, --opt, --output and positive rounds and scale')
    else:
        with TemporaryDirectory() as folder:
            compare(args, Path(folder))
