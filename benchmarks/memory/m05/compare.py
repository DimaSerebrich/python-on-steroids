"""Run M05 allocation, timing and RSS comparisons in fresh processes."""
import argparse
from dataclasses import dataclass
import gc
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
import timeit
import tracemalloc
from urllib.parse import quote_from_bytes, quote_plus, urlencode


class Empty:
    pass


class Point:
    def __init__(self):
        self.x = 1
        self.y = 2


@dataclass
class Record:
    x: int = 1
    y: int = 2
    z: int = 3


@dataclass
class Larger:
    x: int = 1
    y: int = 2
    z: int = 3
    t: int = 4


@dataclass(slots=True)
class Slotted:
    x: int = 1
    y: int = 2
    z: int = 3


def cases():
    for cls in (Empty, Point, Record, Larger, Slotted):
        for _ in range(64):
            cls()
    point = Point()
    record = Record()
    plain = re.compile('abcd')
    four = re.compile('(a)(b)(c)(d)')
    sixteen = re.compile('(a)' * 16)
    text = 'a' * 16
    match = four.match('abcd')
    line = re.compile(r'(GET|POST) (\S+) (\d+) (\d+)')
    log = 'GET /orders/42 200 584\n' * 16
    n = 10000
    huge = 10**60

    def create_dict():
        return Point().__dict__

    def extend():
        obj = Record()
        obj.t = 4
        return obj

    def update():
        record.x = 4
        record.y = 5
        return record.x + record.y

    return {
        'empty': (Empty, 85000),
        'point': (Point, 60000),
        'record': (Record, 60000),
        'larger': (Larger, 50000),
        'slots': (Slotted, 60000),
        'materialize': (create_dict, 35000),
        'extend': (extend, 40000),
        'read': (lambda: point.x + point.y, 120000),
        'update': (update, 90000),
        'match_0': (lambda: plain.match('abcd'), 45000),
        'match_4': (lambda: four.match('abcd'), 36000),
        'match_16': (lambda: sixteen.match(text), 20000),
        'log_matches': (lambda: list(line.finditer(log)), 1300),
        'groups': (match.groups, 62000),
        'span': (lambda: match.span(2), 90000),
        'range_small': (lambda: range(10), 75000),
        'range': (lambda: range(n), 75000),
        'range_new_stop': (lambda: range(n + 1), 65000),
        'range_huge': (lambda: range(huge), 30000),
        'range_step': (lambda: range(1, n, 3), 65000),
        'range_iter': (lambda: sum(range(50)), 15000),
    }


def digest(result):
    if isinstance(result, (Empty, Point, Record, Larger)):
        result = vars(result)
    elif isinstance(result, re.Match):
        result = (result.regs, result.groups())
    return hashlib.sha256(repr(result).encode()).hexdigest()


def measure(fn, n, counter):
    checksum = digest(fn())
    timer = timeit.Timer(fn)
    timer.timeit(64)
    us = timer.timeit(n) * 1e6 / n
    gc.collect()
    requests = counter.measure(lambda _: fn(), '')
    batch = [None] * 2048
    gc.collect()
    tracemalloc.start()
    for i in range(len(batch)):
        batch[i] = fn()
    del i
    live, peak = tracemalloc.get_traced_memory()
    del batch
    gc.collect()
    after_gc = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    return dict(digest=checksum, us=us, requests=requests,
                live=live, peak=peak, after_gc=after_gc)


def worker(args):
    sys.path.insert(0, args.worker)
    import _m02count
    tasks = cases()
    rows = {}
    for key in reversed(tasks) if args.reverse else tasks:
        fn, n = tasks[key]
        rows[key] = measure(fn, n * args.scale, _m02count)
    print(json.dumps(rows))


RSS = {'point': 300000, 'record': 300000, 'match_4': 200000,
       'match_16': 100000, 'range': 300000}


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
    result = [fn() for _ in range(RSS[name])]
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    held = rss()
    del result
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
            if metric == 'digest':
                if old != new:
                    raise ValueError(f'Mismatch for {name}: {metric}')
                continue
            row[metric] = dict(base=median(old), opt=median(new))
            if min(old) > 0:
                row[metric]['change_pct'] = 100 * (median(y/x for x, y in zip(old, new)) - 1)
        summary[name] = row
        print(name, *(f"{k} {m['base']:g} -> {m['opt']:g} ({m['change_pct']:+.2f}%)"
                      for k, m in row.items() if k in ('us', 'live', 'held') and 'change_pct' in m))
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
