"""Exercise buffer boundaries and compare results with an earlier interpreter."""
import argparse
import base64
from collections import Counter
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import pickle
import random
import subprocess
import warnings


def call(fn, *args, **kwargs):
    try:
        value = fn(*args, **kwargs)
    except Exception as exc:
        return 'error', type(exc).__name__, exc.args
    return 'ok', type(value).__name__, value


def streams(rng):
    for n in range(1000):
        unit = rng.choice(('a\0b', 'café', 'Київ', '字', '🙂', '\udfff'))
        text = (unit + rng.choice(('\r', '\r\n', '\n', ''))) * rng.randrange(1, 60)
        newline = rng.choice((None, '', '\n', '\r', '\r\n'))
        stream = io.StringIO(text if n % 2 else '', newline)
        if n % 2 == 0:
            stream.write(text)
            stream.seek(0)
        for _ in range(30):
            size = rng.choice((-1, 0, 1, 15, 16, 128, len(text), len(text) + 5))
            action = rng.choice(('read', 'readline', 'seek', 'truncate', 'write',
                                 'next', 'getvalue', 'pickle', 'init', 'readlines'))
            if action == 'write':
                result = call(stream.write, rng.choice((unit, text, 'x\n', '🙂', '')))
            elif action == 'next':
                result = call(next, stream)
            elif action == 'getvalue':
                result = call(stream.getvalue)
            elif action == 'pickle':
                stream = pickle.loads(pickle.dumps(stream))
                result = call(stream.getvalue)
            elif action == 'init':
                result = call(stream.__init__, text, newline)
            else:
                result = call(getattr(stream, action), size)
            yield 'StringIO', (result, stream.tell(), stream.newlines)
        yield 'StringIO', stream.getvalue()


def csv_rows(rng):
    class Sink:
        def write(self, data):
            return data

    for size in (0, 1, 61, 62, 63, 64, 65, 127, 128, 129, 255, 256, 257,
                 4095, 4096, 4097, 32767, 32768, 32769, 65536):
        for quoting in range(6):
            opts = dict(quoting=quoting, escapechar='\\')
            writer = csv.writer(Sink(), **opts)
            for row in (['a'], ['x' * size], ['é', '字' * size + ',"', '🙂'], ['', 'end']):
                result = call(writer.writerow, row)
                yield 'csv', result
                if result[0] == 'ok':
                    yield 'csv', call(next, csv.reader([result[2]], **opts))
    for _ in range(1000):
        row = [''.join(rng.choices('ab\0,\\\n"é\r🙂', k=rng.randrange(180)))
               for _ in range(rng.randrange(1, 9))]
        stream = io.StringIO(newline='')
        csv.writer(stream).writerow(row)
        stream.seek(0)
        yield 'csv', (stream.getvalue(), list(csv.reader(stream)))


def strings(rng):
    for i in range(256):
        for offset in range(9):
            s = 'a' * offset + chr(i) + 'b' * 18
            yield 'json', json.dumps([s, {s: s}])
            yield 'json', json.dumps([s, {s: s}], ensure_ascii=False)
    for _ in range(3000):
        s = ''.join(rng.choices('abc"\\\0\r\n\x7f\t\x1f🙂é字\udfff', k=rng.randrange(120)))
        marker = rng.choice(['abc', 'é', '字', '💡'])
        value = [marker, {s: marker, marker: s}, s]
        yield 'json', json.dumps(value, ensure_ascii=rng.choice([True, False]),
                                  indent=rng.choice([None, 2, '字']),
                                  separators=(',', rng.choice([': ', 'é', '🙂'])))


def decoding(rng):
    class Text(str):
        def encode(self, encoding):
            return b'YWJj'

    for i in range(4000):
        data = ''.join(rng.choices('Az0+/-_= !\t\n', k=rng.randrange(64)))
        bs = data.encode()
        value = rng.choice((bs, data, bytearray(bs), memoryview(bs),
                            memoryview(bs)[::2], Text(data), data + 'é'))
        opts = dict(padded=rng.choice([False, True]))
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            result = call(base64.urlsafe_b64decode, value, **opts)
            yield 'urlsafe', (result, [(w.category.__name__, w.message.args) for w in caught])
            caught.clear()
            if i % 4 == 0:
                opts['ignorechars'] = b' \t'
            result = call(base64.b64decode, value,
                          altchars=rng.choice([None, b'-_', '-_', b'!?', b'/+', b'?']),
                          validate=rng.choice([False, True]),
                          canonical=rng.choice([False, True]), **opts)
            yield 'base64', (result, [(w.category.__name__, w.message.args) for w in caught])


def worker():
    rng = random.Random(401)
    for fn in (streams, csv_rows, strings, decoding):
        for case, value in fn(rng):
            print(case, hashlib.sha256(ascii(value).encode()).hexdigest())


def compare(base, opt):
    def run(exe):
        env = dict(os.environ, PYTHONHASHSEED='42', PYTHONPATH='')
        return subprocess.check_output([exe.resolve(), '-P', '-S', __file__, '--worker'],
                                       env=env).splitlines()

    counts = Counter()
    for before, after in zip(run(base), run(opt), strict=True):
        group = before.split()[0].decode()
        counts[group] += 1
        if before != after:
            raise AssertionError((group, counts[group], before, after))
    print(dict(counts), 'total', counts.total())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path)
    parser.add_argument('--opt', type=Path)
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker()
    elif args.base and args.opt:
        compare(args.base, args.opt)
    else:
        parser.error('supply --base and --opt')
