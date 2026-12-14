"""Compare M04 outputs, exceptions and mutations with M03."""
import argparse
import binascii
from collections import Counter
import hashlib
import os
from pathlib import Path
import random
import subprocess
from urllib.parse import urlencode


class Field(str):
    def __str__(self):
        return 'custom str'


class Index:
    def __init__(self):
        self.calls = 0

    def __index__(self):
        self.calls += 1
        return self.calls


def attempt(fn, *args, **kwargs):
    try:
        value = fn(*args, **kwargs)
    except Exception as exc:
        return type(exc).__name__, str(exc)
    return type(value).__name__, value


def cases():
    rng = random.Random(42)
    sizes = (0, 1, 2, 3, 62, 63, 64, 65, 73, 74, 75, 76, 77, 511, 512, 513, 4096)
    for i in range(3500):
        b = bytearray(rng.randbytes(rng.choice(sizes)))
        obj = Index()
        bounds = [None, -10000, -1, 0, 1, len(b), 10000, obj]
        index = slice(rng.choice(bounds), rng.choice(bounds),
                      rng.choice((None, -3, -1, 0, 1, 2, obj)))
        src = rng.randbytes(rng.choice(sizes))
        if i % 7 == 0:
            src = memoryview(b)
        elif i % 7 == 1:
            src = b
        view = memoryview(b) if i % 5 == 0 else None
        status = attempt(b.__setitem__, index, src)
        yield 'slice', (status, bytes(b), obj.calls, bytes(view) if view else None)

    for i in range(1000):
        n = rng.choice(sizes)
        text = rng.randbytes(n) if i % 2 else bytes(rng.choices(b'.\n\r \t=_A\x00\xff', k=n))
        source = (bytes, bytearray, memoryview)[i % 3](text)
        for flags in range(8):
            yield 'encode', binascii.b2a_qp(source, bool(flags & 1),
                                             bool(flags & 2), bool(flags & 4))
        for header in (False, True):
            yield 'decode', binascii.a2b_qp(source, header)
            partial = b'=0A=ff==a_=G=\r\n' * (n // 16) + text + b'='
            yield 'decode', binascii.a2b_qp(partial, header)

    for i in range(3000):
        n = rng.choice(sizes)
        fields = ['', b'', 'a+b /', 'é ☺', -123, 10**75, b'\x00', 'a' * n,
                  ' ' * n, rng.randbytes(n), b'/' * n, '€' * n]
        if i % 3 == 0:
            fields.extend([None, True, Field('x'), '\ud800', (1, 2)])
        pairs = [(rng.choice(fields), rng.choice(fields)) for _ in range(i % 11)]
        query = (list, tuple, dict)[i % 3](pairs)
        safe = rng.choice(('', '/', b' =', '+\xff', b'\x00\xff'))
        yield 'url', attempt(urlencode, query, bool(i % 2), safe)

def run(exe):
    cmd = [exe.resolve(), '-P', '-S', __file__, '--worker']
    return subprocess.check_output(cmd, env=dict(os.environ, PYTHONHASHSEED='43',
                                                 PYTHONPATH='')).splitlines()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path)
    parser.add_argument('--opt', type=Path)
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        for group, item in cases():
            print(group, hashlib.sha256(ascii(item).encode()).hexdigest())
    elif args.base and args.opt:
        counts = Counter()
        for left, right in zip(run(args.base), run(args.opt), strict=True):
            group = left.split()[0].decode()
            counts[group] += 1
            if left != right:
                raise AssertionError((group, counts[group], left, right))
        print(dict(counts), 'total', counts.total())
    else:
        parser.error('supply --base and --opt')
