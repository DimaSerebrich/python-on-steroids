"""Compare JSON results, parse errors, offsets and hook calls with M01."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import sys


def cases():
    rng = random.Random(402)
    names = ['', 'ab', 'a"b', 'a\\b', 'a\0b', 'é', '字', '🙂', '\udfff', 'paid']
    names += ['a' + chr(n) + 'z' for n in range(32)]
    names += ['x' * n for n in (1, 2, 63, 64, 65, 255)]
    values = names + [None, True, False, -0.0, 12.34, -1500, 1500, 10**18-1, 10**18,
                      10**100, -10**100, [1, 2, 1], {'ok': True}]
    for i in range(2500):
        def atom(options):
            return json.dumps(rng.choice(options), ensure_ascii=rng.choice((True, False)))

        pairs = [atom(names) + ':' + atom(values) for _ in range(rng.randrange(1, 10))]
        obj = '{' + ','.join(pairs + pairs[::-1]) + '}'
        token = atom(values)
        text = '[' + ','.join([token, obj, token, obj, token]) + ']'
        yield 'values', text
        yield 'hooks', text
        yield 'offsets', '---' + text + 'end'
        yield 'truncated', text[:rng.randrange(len(text))]
        p = rng.randrange(len(text))
        yield 'mutated', text[:p] + rng.choice(' \0\n"\\{}[]:!') + text[p+1:]
    for n in (0, 1, 2, 31, 32, 33, 64, 65, 256, 4096):
        for suffix in (['paid'] * 100, [1500] * 100):
            yield 'limits', json.dumps(list(range(10000, 10000+n)) +
                                       [f'item-{k}' for k in range(n)] + suffix)
    for token in [r'"\u0061"', r'"\""','"a\\nb"', r'"\ud800\udc00"', r'"\ud900"']:
        for n in range(len(token) + 1):
            for ending in ('', ']', '"', r'\uZZZZ"]', 'abc"]', '\0"]'):
                yield 'boundary', '[' + token + ',' + token[:n] + ending


def worker():
    for group, text in cases():
        log = []

        def parse_int(s):
            log.append(s)
            return ('integer', s)

        try:
            if group == 'hooks':
                value = json.loads(text, parse_int=parse_int, parse_float=Decimal,
                                   object_pairs_hook=tuple, array_hook=tuple)
            elif group == 'offsets':
                value = json.JSONDecoder().raw_decode(text, 3)
            else:
                value = json.loads(text, strict=group != 'mutated')
            result = 'ok', value, log
        except Exception as exc:
            result = 'error', type(exc).__name__, exc.args, getattr(exc, 'pos', None), log
        print(group, hashlib.sha256(ascii(result).encode()).hexdigest())


def concurrent():
    decoder = json.JSONDecoder()
    text = r'[{"key":"pa\u0069d","amount":1500},{"key":"paid","amount":1500}]'
    expected = [{'key': 'paid', 'amount': 1500}] * 2

    def decode(i):
        value = decoder.decode(text)
        if value != expected:
            raise AssertionError(value)
        return value[0]['key'], value[0]['amount']

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(decode, range(2000)))
    for column in zip(*results):
        if len(set(map(id, column))) != len(results):
            raise AssertionError('Shared across independent scans')


def compare(base, opt):
    def run(exe):
        return subprocess.check_output([exe, '-P', '-S', __file__, '--worker'],
                                       env=dict(os.environ, PYTHONPATH='', PYTHONHASHSEED='42')
                                       ).splitlines()

    counts = Counter()
    for old, new in zip(run(base), run(opt), strict=True):
        name = old.split()[0].decode()
        counts[name] += 1
        if old != new:
            raise AssertionError((name, counts[name], old, new))
    print(dict(counts), counts.total())
    subprocess.run([opt, '-P', '-S', __file__, '--concurrent'], check=True)
    print('Shared decoder passed 2,000 calls across eight workers')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path)
    parser.add_argument('--opt', type=Path)
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--concurrent', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker()
    elif args.concurrent:
        concurrent()
    elif args.base and args.opt:
        compare(args.base.resolve(), args.opt.resolve())
    else:
        parser.error('supply --base and --opt')
