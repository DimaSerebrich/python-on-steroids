"""Compare two CPython builds, including unchanged Requests in both."""

import argparse
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import timeit

REQUESTS = Path(__file__).resolve().parents[2] / 'applications/requests/prepare_request.py'


def worker(reverse):
    from urllib import parse as p, request

    path = 'https://example.test/orders/12?status=paid#total'
    query = 'status=new&status=paid&q=Kyiv+%26+Lviv&page=2'
    pairs = [('status', 'new'), ('status', 'paid'), ('q', 'Kyiv & Lviv'), ('page', 2)]
    header = 'text/html, text/plain; label="Kyiv, UA", application/json'
    # Reuse the public wrapper but cycle through more URLs than the LRU holds.
    from itertools import cycle
    urls = cycle([f'https://example.test/orders/{i}?p=1#top' for i in range(512)])
    cases = [
        ('quote_from_bytes', "p.quote_from_bytes(b'Kyiv & Lviv', '')", 200_000),
        ('unquote_to_bytes', "p.unquote_to_bytes(b'Kyiv%20%26%20Lviv')", 40_000),
        ('quote_plus', "p.quote_plus('Kyiv & Lviv')", 60_000),
        ('unquote_plus', "p.unquote_plus('Kyiv+%26+Lviv')", 15_000),
        ('urlencode', 'p.urlencode(pairs, doseq=True)', 12_000),
        ('parse_qsl', 'p.parse_qsl(query)', 6_000),
        ('parse_qs', 'p.parse_qs(query)', 6_000),
        ('urlsplit_miss', 'p.urlsplit(next(urls))', 15_000),
        ('urlsplit_hit', 'p.urlsplit(path)', 300_000),
        ('urljoin', "p.urljoin(path, '../archive/./13?x=2')", 8_000),
        ('parse_http_list', 'request.parse_http_list(header)', 10_000),
    ]
    times = {}
    for name, expr, loops in reversed(cases) if reverse else cases:
        timer = timeit.Timer(expr, globals=locals())
        timer.timeit(200)
        times[name] = timer.timeit(loops) * 1e6 / loops
    print(json.dumps([sys.version.split()[0], getattr(p, '_parse_query', None) is not None, times]))


def compare(args):
    pairs = []
    reference = None
    for i in range(args.rounds):
        block = {}
        env = dict(os.environ, PYTHONHASHSEED=str(i + 1), PYTHONPATH=str(args.packages.resolve()))
        reverse = ['--reverse'] if i % 4 in (1, 2) else []
        for label in (('base', 'opt') if i % 2 == 0 else ('opt', 'base')):
            cmd = [getattr(args, label), '-S', '-P']
            version, native, times = json.loads(subprocess.check_output(
                cmd + [__file__, '--worker', *reverse], env=env))
            if native != (label == 'opt'):
                raise ValueError(f'Unexpected accelerator in {label}')
            app = json.loads(subprocess.check_output(
                cmd + [REQUESTS, '--worker', '--loops', str(args.loops), *reverse], env=env))
            identity = version, app['requests_path'], app['prepared']
            if reference is None:
                reference = identity
            if reference != identity:
                raise ValueError('Versions, Requests sources or prepared requests differ')
            block[label] = times | app['us']
        pairs.append(block)

    summary = {}
    for case in pairs[0]['base']:
        before, after = [median(p[label][case] for p in pairs) for label in ('base', 'opt')]
        ratios = [p['opt'][case] / p['base'][case] for p in pairs]
        ratio = median(ratios)
        faster = sum(r < 1 for r in ratios)
        summary[case] = dict(base_us=before, opt_us=after, speedup=1/ratio,
                             reduction_pct=(1-ratio)*100, faster_pairs=faster)
        print(f'{case:20} {before:8.4f} {after:8.4f} {1/ratio:6.2f}x {(1-ratio)*100:6.2f}% {faster}')
    if args.output:
        args.output.write_text(json.dumps(dict(python=version, request_loops=args.loops,
            requests=app['prepared'], summary=summary, pairs_us=pairs), indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--reverse', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--base', type=Path)
    parser.add_argument('--opt', type=Path)
    parser.add_argument('--packages', type=Path)
    parser.add_argument('--rounds', type=int, default=12)
    parser.add_argument('--loops', type=int, default=4000)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.worker:
        worker(args.reverse)
    elif not all((args.base, args.opt, args.packages)) or min(args.loops, args.rounds) < 1:
        parser.error('supply --base, --opt, --packages and positive rounds and loops')
    else:
        compare(args)
