"""Compare M01 timings, traced allocations and process memory on two builds."""
import argparse
import base64
import csv
import gc
import hashlib
import io
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import timeit
import tracemalloc


class Sink:
    def write(self, line):
        return line


def cases():
    sink = Sink()
    row = ('123', 'paid', '42')
    large = ('x' * 1024, 'x', 'c')
    cached = csv.writer(sink)
    cached.writerow(row)
    quoted = ('1,"a,b",3',)
    text = 'abc def\n' * 32768
    escaped = [text]
    unicode_text = ['Київ "🚀"\n' * 8192]
    small = {'id': 123, 'status': 'paid', 'items': [1, 2]}
    payload = bytes(range(256)) * 768
    encoded = base64.b64encode(payload)
    ascii_text = encoded.decode()
    url = base64.urlsafe_b64encode(payload)
    url_text = url.decode()

    def grow():
        writer = csv.writer(sink)
        writer.writerow(row)
        return writer.writerow(large)

    def partial_read():
        stream = io.StringIO()
        stream.write(text)
        stream.seek(0)
        return stream.read(128)

    def truncate():
        stream = io.StringIO(text)
        stream.truncate(128)
        return stream.getvalue()

    def edit():
        stream = io.StringIO(text)
        stream.write('abc')
        return stream.read(8)

    def reader():
        source = csv.reader(quoted)
        return source, next(source)

    return {
        'csv_first': (lambda: csv.writer(sink).writerow(row), 40000),
        'csv_reuse': (lambda: cached.writerow(row), 100000),
        'csv_grow': (grow, 8000),
        'csv_quoted': (reader, 40000),
        'json_ascii': (lambda: json.dumps(escaped), 40),
        'json_utf8': (lambda: json.dumps(unicode_text, ensure_ascii=False), 100),
        'json_small': (lambda: json.dumps(small), 12000),
        'io_prefix': (lambda: io.StringIO(text).read(128), 1200),
        'io_lines': (lambda: list(io.StringIO(text)), 20),
        'io_partial': (partial_read, 900),
        'io_truncate': (truncate, 900),
        'io_edit': (edit, 900),
        'base64_text': (lambda: base64.b64decode(ascii_text), 250),
        'base64_bytes': (lambda: base64.b64decode(encoded), 250),
        'base64_alt': (lambda: base64.b64decode(url, altchars=b'-_'), 160),
        'base64_url': (lambda: base64.urlsafe_b64decode(url_text), 240),
        'base64_token': (lambda: base64.urlsafe_b64decode(b'-_8='), 75000),
    }


def tracked(fn):
    gc.collect()
    tracemalloc.start()
    result = fn()
    live, peak = tracemalloc.get_traced_memory()
    blocks = len(tracemalloc.take_snapshot().traces)
    del result
    gc.collect()
    remaining = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    return dict(peak=peak, live=live, live_blocks=blocks, after_gc=remaining)


def worker(reverse, scale):
    results = {}
    samples = {}
    tasks = cases()
    for key in reversed(tasks) if reverse else tasks:
        fn, n = tasks[key]
        value = fn()
        if key == 'csv_quoted':
            value = value[1]
        results[key] = hashlib.sha256(repr(value).encode()).hexdigest()
        del value
        timer = timeit.Timer(fn)
        timer.timeit(10)
        elapsed = timer.timeit(n * scale)
        samples[key] = dict(us=elapsed * 1e6 / (n * scale), **tracked(fn))

    sink = Sink()

    def active_writers():
        writers = [csv.writer(sink) for _ in range(100)]
        for writer in writers:
            writer.writerow(('123', 'paid', '42'))
        return writers

    def active_readers():
        readers = [csv.reader(['1,"a,b",3']) for _ in range(100)]
        for reader in readers:
            next(reader)
        return readers

    for name, fn in [('writers_idle', lambda: [csv.writer(sink) for _ in range(100)]),
                     ('writers_active', active_writers), ('readers_active', active_readers)]:
        samples[name] = tracked(fn)
    print(json.dumps([sys.version.split()[0], results, samples]))


def rss_worker(name):
    import resource
    if sys.platform != 'darwin' and not sys.platform.startswith('linux'):
        raise SystemExit('RSS sampling supports macOS and Linux')
    if name in ('stringio', 'json'):
        text = 'abc def\n' * (1024 * 1024)
    if name == 'stringio':
        def run():
            stream = io.StringIO(text)
            stream.read(128)
            return stream
    elif name == 'json':
        def run():
            return json.dumps([text])
    elif name == 'base64':
        text = 'YWFh' * (2 * 1024 * 1024)

        def run():
            return base64.b64decode(text)
    elif name == 'csv':
        def run():
            writers = [csv.writer(Sink()) for _ in range(400)]
            for writer in writers:
                writer.writerow(('1', 'paid', '42'))
            return writers

    def rss():
        return int(subprocess.check_output(['ps', '-o', 'rss=', '-p', str(os.getpid())])) * 1024

    gc.collect()
    before = rss()
    usage = lambda: resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    previous = usage()
    value = run()
    high = usage()
    held = rss()
    del value
    gc.collect()
    print(json.dumps(dict(before=before, held=held, after_gc=rss(),
                          peak=high * (1 if sys.platform == 'darwin' else 1024),
                          peak_before=previous * (1 if sys.platform == 'darwin' else 1024))))


def compare(args):
    pairs = []
    identity = None
    for i in range(args.rounds):
        pair = {}
        for label in (('base', 'opt') if i % 2 == 0 else ('opt', 'base')):
            cmd = [getattr(args, label).resolve(), '-P', '-S', __file__, '--worker']
            env = dict(os.environ, PYTHONPATH='', PYTHONHASHSEED=str(i + 1))

            def sample(*options):
                return json.loads(subprocess.check_output(cmd + list(options), env=env))

            if args.rss:
                pair[label] = {k: sample('--rss-case', k)
                               for k in ('csv', 'json', 'stringio', 'base64')}
            else:
                reverse = ['--reverse'] if i % 4 in (1, 2) else []
                version, digest, pair[label] = sample('--scale', str(args.scale), *reverse)
                if identity is None:
                    identity = (version, digest)
                if identity != (version, digest):
                    raise ValueError('Version or workload output mismatch')
        pairs.append(pair)

    summary = {}
    for name, metrics in pairs[0]['base'].items():
        row = {}
        for metric in metrics:
            old, new = [[p[label][name][metric] for p in pairs] for label in ('base', 'opt')]
            row[metric] = dict(base=median(old), opt=median(new))
            if metric in ('us', 'peak', 'live'):
                row[metric]['change_pct'] = 100 * (median(y/x for x, y in zip(old, new)) - 1)
        summary[name] = row
        if args.rss:
            print(name, row)
        else:
            print(name, row['peak']['base'], row['peak']['opt'],
                  round(row['peak']['change_pct'], 2), round(row.get('us', {}).get('change_pct', 0), 2))
    args.output.write_text(json.dumps(dict(identity=identity, scale=args.scale, summary=summary,
                                           pairs=pairs), indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path)
    parser.add_argument('--opt', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--rounds', type=int, default=12)
    parser.add_argument('--scale', type=int, default=1)
    parser.add_argument('--rss', action='store_true')
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--reverse', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--rss-case', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.rss_case:
        rss_worker(args.rss_case)
    elif args.worker:
        worker(args.reverse, args.scale)
    elif not (args.base and args.opt and args.output) or min(args.rounds, args.scale) < 1:
        parser.error('supply --base, --opt, --output and positive rounds and scale')
    else:
        compare(args)
