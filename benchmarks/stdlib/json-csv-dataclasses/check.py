"""Compare the same inputs in two separate CPython interpreters."""

import argparse
from collections import Counter, defaultdict, namedtuple
import csv
import dataclasses as dc
import io
import json
import os
from pathlib import Path
import random
import subprocess
import sys


def outcome(fn, *args, **kwargs):
    try:
        result = fn(*args, **kwargs)
    except Exception as exc:
        return 'error', type(exc).__name__, exc.args
    return 'ok', type(result).__name__, result


def json_cases(rng):
    encode = json.encoder.encode_basestring_ascii
    scan = json.decoder.scanstring
    for pos in range(16):
        for c in range(256):
            text = 'x' * pos + chr(c) + 'z' * 16
            yield 'encode', outcome(encode, text)
            for strict in (True, False):
                yield 'scan', outcome(scan, '"' + text + '"', 1, strict)
    for token in ['-0', '01', '1e', '1.2e-1', '+3', 'NaN', '1' * 5000,
                  *(sign + '9' * n for n in range(1, 25) for sign in ('', '-'))]:
        for parser in (int, str):
            yield 'loads', outcome(json.loads, '{"n":' + token + '}', parse_int=parser)
    chars = 'abc0123\\" \t\r\n\0\x1f\x7fÿ字💡\ud800'
    for _ in range(3000):
        text = ''.join(rng.choices(chars, k=rng.randrange(48)))
        obj = {text: [text, rng.randrange(-10**18, 10**18), True, None], 'a': 42}
        ascii_only = rng.choice((True, False))
        sep = rng.choice([(',', ':'), (', ', ': '), ('', ''), ('字', 'é'), (';', '💡')])
        yield 'dumps', outcome(json.dumps, obj, ensure_ascii=ascii_only,
                               separators=sep, indent=rng.choice((None, 2, '  ')))
        source = json.dumps(obj, ensure_ascii=ascii_only)
        yield 'loads', outcome(json.loads, source, object_pairs_hook=list)
        i = rng.randrange(len(source))
        yield 'loads', outcome(json.loads, source[:i] + source[i+1:])


def read(lines, dialect):
    reader = csv.reader(lines, **dialect)
    results = []
    for _ in range(len(lines) + 1):
        result = outcome(next, reader)
        results.append((reader.line_num, result))
        if result[:2] == ('error', 'StopIteration'):
            break
    return results


def write(row, dialect):
    stream = io.StringIO(newline='')
    count = csv.writer(stream, **dialect).writerow(row)
    return count, stream.getvalue()


def csv_cases(rng):
    alphabet = 'abc0123,;"\n\r\0 \t\\💡字é'
    limit = csv.field_size_limit()
    try:
        for _ in range(5000):
            dialect = dict(quoting=rng.randrange(6), delimiter=rng.choice(',;💡'),
                           escapechar=rng.choice((None, '\\')), strict=rng.choice((True, False)),
                           doublequote=rng.choice((True, False)),
                           skipinitialspace=rng.choice((True, False)),
                           lineterminator=rng.choice(('\r\n', '\n', '', 'é', 'xy')))
            row = [''.join(rng.choices(alphabet, k=rng.randrange(12)))
                   for _ in range(rng.randrange(1, 8))]
            lines = [','.join(row) + '\r\n', 'a,,"b",', 'x,y']
            csv.field_size_limit(rng.choice((-1, 0, 2, 5, 128)))
            yield 'reader', outcome(read, lines, dialect)
            yield 'reader', outcome(read, lines, {})
            yield 'writer', outcome(write, row + [None, 42], dialect)
            yield 'writer', outcome(write, row, {})
    finally:
        csv.field_size_limit(limit)


@dc.dataclass(slots=True)
class Box:
    data: object
    count: int = 1


class Special(int):
    def __deepcopy__(self, memo):
        return self + 100


def dataclass_cases(rng):
    Pair = namedtuple('Pair', 'x y')

    def tree(depth):
        if not depth:
            return rng.choice([None, 3.14, True, -42, Special(1), 'é', b'abc'])
        a, b = tree(depth - 1), tree(depth - 1)
        return rng.choice(([a, b], (a, b), {'x': a, 'y': b}, Box(a),
                           Pair(a, b), defaultdict(int, x=a, y=b)))

    for _ in range(2000):
        obj = Box(tree(3))
        for factory in (dict, list):
            yield 'asdict', outcome(dc.asdict, obj, dict_factory=factory)
    items = []
    items.append(items)
    yield 'asdict', outcome(dc.asdict, Box(items))


def worker():
    rng = random.Random(31503)
    for cases in (json_cases, csv_cases, dataclass_cases):
        for group, result in cases(rng):
            print(group, ascii(result))


def compare(base, opt):
    def run(python):
        cmd = [python.resolve(), '-S', '-P', __file__, '--worker']
        return subprocess.check_output(cmd, env=dict(os.environ, PYTHONHASHSEED='42',
                                                      PYTHONPATH='')).splitlines()

    counts = Counter()
    for i, (before, after) in enumerate(zip(run(base), run(opt), strict=True)):
        if before != after:
            raise AssertionError((i, before[:600], after[:600]))
        counts[before.split(b' ', 1)[0].decode()] += 1
    print(dict(counts), 'total', counts.total())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--base', type=Path)
    parser.add_argument('--opt', type=Path)
    args = parser.parse_args()
    if args.worker:
        worker()
    elif args.base and args.opt:
        compare(args.base, args.opt)
    else:
        parser.error('supply --base and --opt')
