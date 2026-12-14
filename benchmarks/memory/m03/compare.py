"""Run M03 allocation, timing and RSS comparisons in fresh processes."""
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
import timeit
import tracemalloc


def cases():
    row = dict(id=1, status='paid', amount=1500)
    tags = set(row)
    five_fields = dict.fromkeys(range(5))
    fields = {f'field{i}' for i in range(32)}
    mixed = fields | {42, None}
    numbers = set(range(32))
    large = {f'k{i}' for i in range(1024)}
    sparse = large.copy()
    while len(sparse) > 3:
        sparse.pop()
    empty = set()
    seq = tuple(row)
    five = range(5)
    keys = list(range(100))
    r32, r100, r152, r1000 = map(range, (32, 100, 152, 1000))
    stepped = range(0, 6400, 64)

    def append():
        result = list(row)
        result.append('other')
        return result

    def extend():
        result = ['prefix']
        result.extend(row)
        return result

    def extend_five():
        result = list(five_fields)
        result.extend((5, 6))
        return result

    def grow():
        result = set(r100)
        result.add(-1)
        return result

    def grow_many():
        result = set(r100)
        result.update(range(100, 160))
        return result

    # Each row includes iterations for timing and number of live results for tracing.
    return {
        'list_dict': (lambda: list(row), 85000, 2000),
        'list_items': (lambda: list(row.items()), 42000, 2000),
        'list_set': (lambda: list(tags), 85000, 2000),
        'list_append': (append, 65000, 2000),
        'list_extend': (extend, 65000, 2000),
        'list_grow': (extend_five, 65000, 2000),
        'list_tuple': (lambda: list(seq), 85000, 2000),
        'dict_empty': (lambda: dict.fromkeys(empty), 70000, 1000),
        'dict_fields': (lambda: dict.fromkeys(fields), 15000, 1000),
        'dict_large': (lambda: dict.fromkeys(large), 500, 50),
        'dict_numbers': (lambda: dict.fromkeys(numbers), 15000, 1000),
        'dict_mixed': (lambda: dict.fromkeys(mixed), 12000, 1000),
        'dict_sparse': (lambda: dict.fromkeys(sparse), 5000, 100),
        'set_5': (lambda: set(five), 30000, 1000),
        'set_32': (lambda: set(r32), 15000, 1000),
        'set_100': (lambda: set(r100), 6000, 500),
        'frozen_100': (lambda: frozenset(r100), 6000, 500),
        'set_152': (lambda: set(r152), 4000, 500),
        'set_1000': (lambda: set(r1000), 600, 50),
        'set_stride': (lambda: set(stepped), 4500, 250),
        'set_add': (grow, 5500, 500),
        'set_grow': (grow_many, 3000, 200),
        'set_iter': (lambda: set(iter(r100)), 5000, 500),
        'set_list': (lambda: set(keys), 5000, 500),
    }


def measure(fn, n, count, counter):
    result = fn()
    size = sys.getsizeof(result)
    if isinstance(result, (set, frozenset)):
        result = sorted(result)
    digest = hashlib.sha256(repr(result).encode()).hexdigest()
    del result
    timer = timeit.Timer(fn)
    timer.timeit(12)
    us = timer.timeit(n) * 1e6 / n
    gc.collect()
    requests = counter.measure(lambda _: fn(), '')
    gc.collect()
    tracemalloc.start()
    results = [fn() for _ in range(count)]
    live, peak = tracemalloc.get_traced_memory()
    del results
    gc.collect()
    after_gc = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    return dict(digest=digest, us=us, size=size, requests=requests,
                count=count, live=live, peak=peak, after_gc=after_gc)


def worker(args):
    sys.path.insert(0, args.worker)
    import _m02count
    tasks = cases()
    rows = {}
    for key in reversed(tasks) if args.reverse else tasks:
        fn, n, count = tasks[key]
        rows[key] = measure(fn, n * args.scale, count, _m02count)
    print(json.dumps(rows))


RSS = {'list_dict': 200000, 'dict_fields': 40000, 'set_100': 5000}


def rss_worker(name):
    import resource
    if sys.platform not in ('darwin', 'linux'):
        raise SystemExit('RSS sampling supports macOS and Linux')

    def rss():
        cmd = ['ps', '-o', 'rss=', '-p', str(os.getpid())]
        return int(subprocess.check_output(cmd)) * 1024

    fn = cases()[name][0]
    gc.collect()
    before = rss()
    results = [fn() for _ in range(RSS[name])]
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    held = rss()
    del results
    gc.collect()
    print(json.dumps(dict(count=RSS[name], before=before, held=held, after_gc=rss(),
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
                pair[label] = {k: sample('--rss-case', k) for k in RSS}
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
                      for k, m in row.items() if k in ('us', 'size', 'held')))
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
