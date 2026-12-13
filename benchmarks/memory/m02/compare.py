"""Measure M02 in fresh paired release processes. See README.md."""
import argparse
import gc
import hashlib
import json
import os
from pathlib import Path
import shlex
from statistics import median
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory
import timeit
import tracemalloc


def order_text(n):
    return '[' + ','.join('{"id":%d,"amount":1500,"status":"paid"}' % i
                          for i in range(n)) + ']'


def inputs(n):
    return {
        'orders': order_text(n),
        'events': json.dumps([dict(id=2000+i, status=('open', 'paid', 'cancelled')[i%3],
                                   city=('Київ', 'Львів', 'Дніпро', 'Одеса')[i%4],
                                   username='user_%08d' % i) for i in range(n)], ensure_ascii=False),
        'strings': json.dumps(['paid'] * n),
        'escaped': json.dumps(['Київ'] * n),
        'numbers': json.dumps([1500] * n),
        'unique_strings': json.dumps(['user_%08d' % i for i in range(n)]),
        'unique_numbers': json.dumps(list(range(2000, 2000+n))),
        'small_numbers': json.dumps([i%100 for i in range(n)]),
        'small_doc': '{"id":123,"status":"paid","amount":1500}',
        'keys': json.dumps([{'id': i, 'ok': True} for i in range(n)]),
        'key_collisions': json.dumps([{'id': i, 'item': True} for i in range(n)]),
    }


def build_counter(folder):
    if sysconfig.get_config_var('Py_GIL_DISABLED'):
        raise SystemExit('Use matching GIL-enabled release builds for counters')
    filename = folder / ('_m02count' + sysconfig.get_config_var('EXT_SUFFIX'))
    cmd = shlex.split(sysconfig.get_config_var('LDSHARED'))
    for key in ('include', 'platinclude'):
        cmd.append('-I' + sysconfig.get_path(key))
    subprocess.run([*cmd, '-O2', '-fPIC', Path(__file__).with_name('count.c'),
                    '-o', filename], check=True)


def worker(folder, scale, reverse):
    sys.path.insert(0, folder)
    import _m02count
    samples = {}
    data = inputs(4096)
    for name in reversed(data) if reverse else data:
        text = data[name]
        digest = hashlib.sha256(repr(json.loads(text)).encode()).hexdigest()
        timer = timeit.Timer(lambda: json.loads(text))
        timer.timeit(4)
        n = max(8, min(20000, 1500000 // len(text))) * scale
        elapsed = timer.timeit(n) * 1e6 / n
        gc.collect()
        requests = _m02count.measure(json.loads, text)
        gc.collect()
        tracemalloc.start()
        value = json.loads(text)
        live, peak = tracemalloc.get_traced_memory()
        blocks = len(tracemalloc.take_snapshot().traces)
        del value
        gc.collect()
        after_gc = tracemalloc.get_traced_memory()[0]
        tracemalloc.stop()
        samples[name] = dict(us=elapsed, requests=requests, live=live, peak=peak,
                             live_blocks=blocks, after_gc=after_gc, digest=digest)
    print(json.dumps(samples))


def rss_worker(path):
    import resource
    if sys.platform not in ('darwin', 'linux'):
        raise SystemExit('RSS mode supports macOS and Linux')
    text = Path(path).read_text(encoding='ascii')
    json.loads('{"warm":0}')

    def rss():
        return int(subprocess.check_output(['ps', '-o', 'rss=', '-p', str(os.getpid())])) * 1024

    gc.collect()
    before = rss()
    data = json.loads(text)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    held = rss()
    del data
    gc.collect()
    print(json.dumps(dict(before=before, held=held, after_gc=rss(),
                          peak=peak * (1 if sys.platform == 'darwin' else 1024))))


def orders(path, scale):
    sys.path.insert(0, str(Path(path).parent))
    import _m02count
    text = Path(path).read_text(encoding='ascii')
    timer = timeit.Timer(lambda: json.loads(text))
    timer.timeit(1)
    us = timer.timeit(3 * scale) * 1e6 / (3 * scale)
    gc.collect()
    requests = _m02count.measure(json.loads, text)
    gc.collect()
    tracemalloc.start()
    data = json.loads(text)
    live, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    if len(data) != 100000 or any(row != dict(id=i, amount=1500, status='paid')
                                  for i, row in enumerate(data)):
        raise ValueError('Order mismatch')
    print(json.dumps(dict(us=us, requests=requests, live=live, peak=peak,
                          statuses=len({id(r['status']) for r in data}),
                          amounts=len({id(r['amount']) for r in data}))))


def compare(args, folder):
    pairs = []
    build_counter(folder)
    path = folder / 'orders.json'
    path.write_text(order_text(100000), encoding='ascii')
    for i in range(args.rounds):
        pair = {}
        for label in (('base', 'opt') if i % 2 == 0 else ('opt', 'base')):
            cmd = [getattr(args, label).resolve(), '-P', '-S', __file__]
            env = dict(os.environ, PYTHONPATH='', PYTHONHASHSEED=str(i+1))

            def sample(*opts):
                return json.loads(subprocess.check_output(cmd + list(opts), env=env))

            reverse = ['--reverse'] if i % 4 in (1, 2) else []
            rows = sample('--worker', folder, '--scale', str(args.scale), *reverse)
            rows['rss'] = sample('--rss', path)
            rows['orders_100k'] = sample('--orders', path, '--scale', str(args.scale))
            pair[label] = rows
        pairs.append(pair)

    summary = {}
    for name, metrics in pairs[0]['base'].items():
        row = {}
        for metric in metrics:
            old, new = [[p[label][name][metric] for p in pairs] for label in ('base', 'opt')]
            if metric == 'digest':
                if len(set(old + new)) != 1:
                    raise ValueError(f'Output mismatch for {name}')
                continue
            row[metric] = dict(base=median(old), opt=median(new))
            if min(old) > 0:
                row[metric]['change_pct'] = 100 * (median(y/x for x, y in zip(old, new)) - 1)
        summary[name] = row
        print(name, *(f"{k} {m['base']:g} -> {m['opt']:g} ({m['change_pct']:+.2f}%)"
                      for k, m in row.items() if k in ('us', 'peak', 'requests', 'held')))
    args.output.write_text(json.dumps(dict(scale=args.scale, summary=summary, pairs=pairs),
                                      indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path)
    parser.add_argument('--opt', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--rounds', type=int, default=12)
    parser.add_argument('--scale', type=int, default=1)
    parser.add_argument('--worker', help=argparse.SUPPRESS)
    parser.add_argument('--rss', help=argparse.SUPPRESS)
    parser.add_argument('--orders', help=argparse.SUPPRESS)
    parser.add_argument('--reverse', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(args.worker, args.scale, args.reverse)
    elif args.rss:
        rss_worker(args.rss)
    elif args.orders:
        orders(args.orders, args.scale)
    elif not (args.base and args.opt and args.output) or min(args.rounds, args.scale) < 1:
        parser.error('supply --base, --opt, --output and positive rounds and scale')
    else:
        with TemporaryDirectory() as folder:
            compare(args, Path(folder))
