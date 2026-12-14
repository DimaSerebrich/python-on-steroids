"""Compare M03 collection results and mutation behavior with M02."""
import argparse
from collections import Counter
import hashlib
import os
from pathlib import Path
import random
import subprocess


class Token(str):
    def __hash__(self):
        return 42


def cases():
    rng = random.Random(403)
    for i in range(1200):
        n = rng.randrange(12)
        d = {f'key{k}': (k, i) for k in range(n)}
        if i % 2 and d:
            d.pop('key0')
        for source in (d, d.keys(), d.values(), d.items(), set(d), frozenset(d)):
            result = list(source)
            result.append(None)
            extra = [i] if i % 3 else []
            extra.extend(source)
            extra.extend(result)
            yield 'list', (result, extra)

    for n in (0, 1, 2, 4, 5, 6, 10, 11, 21, 22, 32, 42, 43, 85, 86, 127,
              128, 255, 256, 1024):
        words = [f'field{i}é字🙂' for i in range(n)]
        for keys in (words, words + [42, None], words + [Token('custom')],
                     list(map(Token, words[:40])), list(range(n))):
            s = set(keys)
            for key in keys[::4]:
                s.discard(key)
            for source in (s, frozenset(s), dict.fromkeys(s), frozendict.fromkeys(s)):
                for cls in (dict, frozendict):
                    value = []
                    result = cls.fromkeys(source, value)
                    if list(result) != list(source) or not all(v is value for v in result.values()):
                        raise AssertionError((n, cls))
                    if cls is dict:
                        result['added'] = 1
                        result[12345] = 2
                    yield 'dict', [(type(k).__name__, k, v) for k, v in result.items()]

    for n in (0, 1, 4, 5, 8, 9, 18, 19, 20, 32, 33, 37, 38, 76, 77, 100,
              128, 129, 152, 153, 306, 307, 512, 513, 1228, 1229, 4096):
        for start, step in ((0, 1), (23, -3), (-13, 64), (10**50, -7)):
            src = range(start, start + n*step, step)
            result = set(src)
            frozen = frozenset(src)
            if result != frozen or result != set(iter(src)):
                raise AssertionError((n, start, step))
            yield 'set', sorted(result)
            for _ in range(6):
                lo = rng.randrange(-100, 100)
                batch = range(lo, lo + rng.randrange(100))
                method = rng.choice(('update', 'difference_update',
                                     'symmetric_difference_update', 'intersection_update'))
                getattr(result, method)(batch)
                yield 'edits', sorted(result)

    for n in (32768, 39321, 49999, 50000, 50001, 65535, 65536, 65537, 78643):
        s = set(range(n))
        s.update(range(n, n + 100))
        yield 'boundary', (len(s), sum(s), s == set(iter(range(n + 100))))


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
