"""Measure public stdlib calls in pairs of fresh CPython processes."""

import argparse
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import timeit


def worker(reverse, scale, memory):
    import csv
    import dataclasses as dc
    import hashlib
    import io
    from itertools import cycle
    import requests

    @dc.dataclass
    class Order:
        order_id: int
        customer: str
        active: bool
        tags: list
        items: dict

    @dc.dataclass
    class Point:
        x: int
        y: int
        z: int

    point = Point(1, 2, 3)
    order = Order(12345, 'Jane Smith', True, ['priority', 'paid'],
                  {f'item{i}': (i, i + 1, i * 25) for i in range(16)})
    rows = [dict(order_id=i, customer='Jane Smith', active=True, amount=1299,
                 city='San Francisco', tags=['paid', 'shipped']) for i in range(32)]
    row = rows[0]
    body = json.dumps(rows)
    single = json.dumps(row)
    text = 'abcdefgh01234567' * 64
    quoted = '"' + text + '"'
    escaped = 'abc"123\n' * 32
    scan = json.decoder.scanstring
    encode = json.encoder.encode_basestring_ascii
    response = requests.Response()
    response._content = body.encode()
    response.encoding = 'utf-8'
    def request_body():
        req = requests.PreparedRequest()
        req.prepare_headers({})
        req.prepare_body(None, None, rows)
        return req.body

    records = ['12345', 'Jane Smith', 'paid', '1299', 'San Francisco', 'US']
    source = ','.join(records) + '\r\n'
    complex_row = ['"hello"', 'a,b', '😀', 'a\nb']
    mixed = '"Jane, Smith","a""b",123,abc\n'
    reader = csv.reader(cycle([source]))
    quoted_reader = csv.reader(cycle([mixed]))
    class Sink:
        def write(self, line):
            return line
    writer = csv.writer(Sink())
    def dict_read():
        return list(csv.DictReader(io.StringIO('id,name,status,amount,city,country\n' + source * 32)))
    cases = [
        ('dumps', 'json.dumps(rows)', 1200),
        ('loads', 'json.loads(body)', 1200),
        ('dumps_small', 'json.dumps(row)', 14000),
        ('loads_small', 'json.loads(single)', 14000),
        ('encode', 'encode(text)', 8000),
        ('encode_escaped', 'encode(escaped)', 25000),
        ('scanstring', 'scan(quoted, 1)', 16000),
        ('reader', 'next(reader)', 60000),
        ('reader_quoted', 'next(quoted_reader)', 60000),
        ('writer', 'writer.writerow(records)', 26000),
        ('writer_quoted', 'writer.writerow(complex_row)', 50000),
        ('asdict', 'dc.asdict(order)', 1200),
        ('asdict_flat', 'dc.asdict(point)', 30000),
        ('requests_body', 'request_body()', 900),
        ('response_json', 'response.json()', 1000),
        ('dict_reader', 'dict_read()', 600),
    ]
    scope = dict(locals(), json=json)
    results = {}
    times = {}
    for name, expr, loops in reversed(cases) if reverse else cases:
        result = eval(expr, scope)
        results[name] = repr(result)
        timer = timeit.Timer(expr, globals=scope)
        timer.timeit(100)
        if memory:
            import tracemalloc
            tracemalloc.start()
            timer.timeit(1)
            times[name] = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
        else:
            times[name] = timer.timeit(loops * scale) * 1e6 / (loops * scale)
    digest = hashlib.sha256(json.dumps(results, sort_keys=True).encode()).hexdigest()
    native = bool(getattr(dc, '_asdict_fast', None))
    print(json.dumps([sys.version.split()[0], native, digest, times, requests.__version__]))


def compare(args):
    pairs = []
    reference = None
    for i in range(args.rounds):
        block = {}
        env = dict(os.environ, PYTHONHASHSEED=str(i + 1), PYTHONPATH=str(args.packages.resolve()))
        reverse = ['--reverse'] if i % 4 in (1, 2) else []
        for label in (('base', 'opt') if i % 2 == 0 else ('opt', 'base')):
            cmd = [getattr(args, label).resolve(), '-S', '-P', __file__,
                   '--worker', '--scale', str(args.scale), *reverse]
            if args.memory:
                cmd.append("--memory")
            version, native, digest, times, requests = json.loads(subprocess.check_output(cmd, env=env))
            if native != (label == 'opt'):
                raise ValueError(f'Unexpected accelerators in {label}')
            if reference is None:
                reference = version, digest, requests
            if reference != (version, digest, requests):
                raise ValueError('Different Python versions or workload outputs')
            block[label] = times
        pairs.append(block)

    if args.memory:
        peaks = {label: {k: median(p[label][k] for p in pairs) for k in pairs[0][label]}
                 for label in ('base', 'opt')}
        print(json.dumps(peaks, indent=2))
        if args.output:
            args.output.write_text(json.dumps(dict(peak_bytes=peaks, pairs_bytes=pairs), indent=2) + '\n')
        return
    summary = {}
    for name in pairs[0]['base']:
        before, after = [median(p[label][name] for p in pairs) for label in ('base', 'opt')]
        ratios = [p['opt'][name] / p['base'][name] for p in pairs]
        ratio = median(ratios)
        faster = sum(r < 1 for r in ratios)
        summary[name] = dict(base_us=before, opt_us=after, speedup=1/ratio,
                             reduction_pct=(1-ratio)*100, faster_pairs=faster)
        print(f'{name:20} {before:8.4f} {after:8.4f} {1/ratio:6.2f}x {(1-ratio)*100:6.2f}% {faster}')
    if args.output:
        args.output.write_text(json.dumps(dict(python=version, requests=requests, scale=args.scale,
            result_sha256=digest, summary=summary, pairs_us=pairs), indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--reverse', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--packages', type=Path)
    parser.add_argument('--memory', action='store_true')
    parser.add_argument('--base', type=Path)
    parser.add_argument('--opt', type=Path)
    parser.add_argument('--rounds', type=int, default=12)
    parser.add_argument('--scale', type=int, default=1)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.worker:
        worker(args.reverse, args.scale, args.memory)
    elif not (args.base and args.opt and args.packages) or min(args.scale, args.rounds) < 1:
        parser.error('supply --base, --opt, --packages and positive rounds and scale')
    else:
        compare(args)
