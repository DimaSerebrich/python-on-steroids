"""Run M04 allocation, timing and RSS comparisons in fresh processes."""
import argparse
import binascii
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
from urllib.parse import quote_from_bytes, quote_plus, urlencode


def overwrite(dst, src, step=1):
    def assign():
        dst[::step] = src
        return dst
    return assign


def cases():
    size = 256 * 1024
    tiny = b'user name=\xff'
    plain = b'a' * size
    binary = b'a =\xff' * (size // 4)
    encoded = b'ab=3D=FF' * (size // 8)
    view = memoryview(plain)
    mutable = bytearray(plain)
    form = {'id': 123, 'q': 'tea & cake', 'lang': 'українська'}
    fields = tuple((f'field{i}', f'value {i}') for i in range(256))
    numbers = tuple((i, -i) for i in range(256))
    single = ((b'q', plain),)
    escaped = ((b'q', binary),)
    fallback = (('a', [1, 2]),)
    return {
        'slice_small': (overwrite(bytearray(len(tiny)), tiny), 60000),
        'slice_full': (overwrite(bytearray(size), plain), 400),
        'slice_step': (overwrite(bytearray(size * 2), plain, 2), 45),
        'slice_view': (overwrite(bytearray(size), view), 350),
        'slice_mutable': (overwrite(bytearray(size), mutable), 650),
        'encode_small': (lambda: binascii.b2a_qp(tiny, header=True), 50000),
        'decode_small': (lambda: binascii.a2b_qp(tiny, header=True), 75000),
        'encode_plain': (lambda: binascii.b2a_qp(plain), 8),
        'decode_plain': (lambda: binascii.a2b_qp(plain), 28),
        'encode_binary': (lambda: binascii.b2a_qp(binary), 8),
        'decode_escapes': (lambda: binascii.a2b_qp(encoded), 24),
        'url_form': (lambda: urlencode(form), 15000),
        'url_fields': (lambda: urlencode(fields), 400),
        'url_ints': (lambda: urlencode(numbers), 300),
        'url_plain': (lambda: urlencode(single), 60),
        'url_escaped': (lambda: urlencode(escaped), 20),
        'quote_plus': (lambda: quote_plus(binary), 20),
        'quote_bytes': (lambda: quote_from_bytes(plain), 60),
        'url_doseq': (lambda: urlencode(fallback, doseq=True), 4500),
    }


def measure(fn, n, counter):
    result = fn()
    digest = hashlib.sha256(repr(result).encode()).hexdigest()
    del result
    timer = timeit.Timer(fn)
    timer.timeit(12)
    us = timer.timeit(n) * 1e6 / n
    gc.collect()
    requests = counter.measure(lambda _: fn(), '')
    gc.collect()
    tracemalloc.start()
    result = fn()
    live, peak = tracemalloc.get_traced_memory()
    del result
    gc.collect()
    after_gc = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    return dict(digest=digest, us=us, requests=requests,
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


RSS = ('slice_full', 'encode_plain', 'decode_plain', 'url_plain')


def rss_worker(name):
    import resource
    if sys.platform not in ('darwin', 'linux'):
        raise SystemExit('RSS sampling supports macOS and Linux')

    def rss():
        cmd = ['ps', '-o', 'rss=', '-p', str(os.getpid())]
        return int(subprocess.check_output(cmd)) * 1024

    data = b'a' * (8 * 1024 * 1024)
    if name == 'slice_full':
        fn = overwrite(bytearray(data), data)
    elif name == 'encode_plain':
        fn = lambda: binascii.b2a_qp(data)
    elif name == 'decode_plain':
        fn = lambda: binascii.a2b_qp(data)
    elif name == 'url_plain':
        query = ((b'q', data),)
        fn = lambda: urlencode(query)
    else:
        raise ValueError(name)
    gc.collect()
    before = rss()
    result = fn()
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
                      for k, m in row.items() if k in ('us', 'peak', 'held') and 'change_pct' in m))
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
