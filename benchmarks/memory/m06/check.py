"""Compare tuple contents, exceptions, cache reuse and cycles against M05."""
import argparse
from collections import Counter
import gc
import hashlib
import os
from pathlib import Path
import pickle
import random
import subprocess
import weakref


class Subtuple(tuple):
    pass


class Node:
    pass


def attempt(fn, *args):
    try:
        return fn(*args)
    except Exception as exc:
        return type(exc).__name__, str(exc)


def left(t):
    return (1,) + t


def right(t):
    return t + (2,)


def repeat(t):
    return t * 3


def stride(t):
    return t[::-1]


def from_iter(t):
    return tuple(iter(t))


def cases():
    rng = random.Random(42)
    sizes = (0, 1, 2, 7, 8, 9, 19, 20, 21, 22, 128)
    atoms = (None, 1, 5.5, 'word', '🧪', b'abc', (1, 2), (), frozenset())
    funcs = (left, right, repeat, stride, from_iter)
    for i in range(5000):
        items = [rng.choice(atoms) for _ in range(rng.choice(sizes))]
        if i % 3 == 1:
            items.insert(rng.randrange(len(items) + 1), [])
        t = (Subtuple if i % 4 == 0 else tuple)(items)
        result = funcs[i % len(funcs)](t)
        ix = slice(rng.randint(-40, 40), rng.randint(-40, 40),
                   rng.choice((-5, -2, -1, 0, 1, 2, 4)))
        yield 'derived', (type(result).__name__, result, attempt(hash, result),
                          attempt(result.__getitem__, ix), result == pickle.loads(pickle.dumps(result)))
        if i % 3 == 1:
            items[items.index([])].append(i)
            yield 'shared', result

    for i in range(250):
        n = rng.choice(sizes[1:])
        rows = [tuple([j] * n) for j in range(rng.choice((10, 130, 520, 2001)))]
        hashes = [hash(row) for row in rows]
        del rows
        gc.collect(1)
        fresh = [tuple([j + i] * n) for j in range(len(hashes))]
        yield 'reuse', (sum(hashes), sum(map(hash, fresh)), fresh[0], fresh[-1])
        del fresh

    for size in (1, 7, 8, 20, 21, 128):
        for fn in funcs:
            for cls in (tuple, Subtuple):
                refs = []
                for _ in range(100):
                    obj = Node()
                    refs.append(weakref.ref(obj))
                    obj.link = fn(cls([0] * (size - 1) + [obj]))
                    if not gc.is_tracked(obj.link):
                        raise AssertionError('cycle is invisible to GC')
                    del obj
                gc.collect()
                if any(ref() is not None for ref in refs):
                    raise AssertionError('uncollected cycle')
                for ref in refs:
                    yield 'cycle', ref() is None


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
