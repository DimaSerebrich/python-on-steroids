"""Compare object behavior and errors with the M04 interpreter."""
import argparse
from collections import Counter
import copy
from dataclasses import make_dataclass
import hashlib
import os
from pathlib import Path
import pickle
import random
import re
import subprocess
import sys


def attempt(fn, *args):
    try:
        return fn(*args)
    except Exception as exc:
        return type(exc).__name__, str(exc)


def instances(rng):
    for n in range(8):
        fields = [f'field{i}' for i in range(n)]
        cls = make_dataclass('Record', fields)
        for _ in range(64):
            cls(*range(n))
        for i in range(600):
            obj = cls(*range(n))
            keys = fields + ['extra', 'other']
            for _ in range(8):
                key = rng.choice(keys)
                if rng.randrange(2):
                    setattr(obj, key, i)
                elif hasattr(obj, key):
                    delattr(obj, key)
            d = vars(obj)
            if i % 3 == 0:
                obj.__dict__ = {}
            elif i % 3 == 1:
                del obj
            else:
                obj.final = i
            clone = d.copy()
            if i % 2:
                d[42] = None
            yield 'attributes', (list(d.items()), list(reversed(d)), list(clone.items()),
                                 attempt(d.popitem), list(d))


def matches(rng):
    for i in range(5000):
        unit = ('x', 'é', '水', '🐍', 'a')[i % 5]
        pos = rng.randrange(1, 100)
        start = unit * pos
        text = start + 'a' * (i % 7) + 'b'
        pattern = r'(?<=(.))(?P<a>a*)(b)?(c)?()' + '()' * (i % 25)
        template = r'<\g<a>>\1\3\4'
        if i % 5 == 4:
            text = bytearray(text.encode())
            pattern = pattern.encode()
            template = template.encode()
        match = re.compile(pattern).match(text, pos, len(text) - i % 2)
        if isinstance(text, bytearray) and i % 2:
            text.clear()
        yield 'match', (match.pos, match.endpos, match.lastindex, match.lastgroup,
                        repr(match), match.group(), match.groups('missing'),
                        match.groupdict(), match.regs, match.expand(template),
                        [match.span(j) for j in range(match.re.groups + 1)],
                        match.start('a'), match.end('a'), attempt(match.group, 80),
                        copy.copy(match) is match, copy.deepcopy(match) is match)


def ranges(rng):
    for i in range(6000):
        n = rng.choice([0, 1, 255, 256, 257, 10000, sys.maxsize, 10**100])
        n += rng.randint(-2, 2)
        if i % 3 == 0:
            n = -n
        r = (range(n) if i % 2 else range(0, n, 1))
        if i % 5 == 0:
            r = range(4, n, rng.choice([-5, -1, 1, 3]))
        yield 'range', (r, bool(r), attempt(len, r), hash(r), r[-4:], r[::-3],
                        attempt(r.__getitem__, -1), attempt(r.__getitem__, 2),
                        next(iter(r), None), next(reversed(r), None),
                        r == pickle.loads(pickle.dumps(r)))


def cases():
    rng = random.Random(42)
    yield from instances(rng)
    yield from matches(rng)
    yield from ranges(rng)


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
