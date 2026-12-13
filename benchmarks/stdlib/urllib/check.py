"""Compare public urllib results with an earlier checkout of Lib/urllib."""

from collections import Counter
import importlib.util
from itertools import product
from pathlib import Path
import random
import sys
from urllib import parse, request


def load(directory, name):
    spec = importlib.util.spec_from_file_location('previous_' + name, directory / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def outcome(func, args, kwargs):
    try:
        result = func(*args, **kwargs)
        if isinstance(result, tuple) and hasattr(result, 'geturl'):
            result = (type(result).__name__, tuple(result), result.geturl())
        return type(result), result
    except Exception as exc:
        return type(exc), exc.args


def main(directory):
    original = load(directory, 'parse')
    headers = load(directory, 'request')
    if getattr(original, '_parse_query', None) or not parse._parse_query:
        raise RuntimeError('Use the new interpreter and an earlier Lib/urllib source directory')
    counts = Counter()

    def check(name, *args, **kwargs):
        before, after = (headers, request) if name == 'parse_http_list' else (original, parse)
        expected = outcome(getattr(before, name), args, kwargs)
        actual = outcome(getattr(after, name), args, kwargs)
        if actual != expected:
            raise AssertionError((name, args, kwargs, expected, actual))
        counts[name] += 1

    rng = random.Random(20261213)
    for i in range(65536):
        check('unquote_to_bytes', b'%' + i.to_bytes(2) + b'%2b%0')
    for i in range(3000):
        raw = rng.randbytes(rng.randrange(80))
        text = ''.join(rng.choices('ab%23+FF&== 0AZ/!?\0', k=rng.randrange(60)))
        if i % 4 == 0:
            text += 'Київ🚀%F0%9F'
        safe = rng.choice(['', '/+', b' %/', b'\xff', ' +🚀'])
        check('quote_from_bytes', raw, safe)
        check('unquote_to_bytes', bytearray(raw))
        check('unquote_to_bytes', text)
        check('unquote_plus', text)
        check('quote_plus', raw, safe)
        check('quote_plus', text, safe)
        items = [('a', raw), (b'k', text), ('a', -i)]
        for data in (items, tuple(items), dict(items)):
            check('urlencode', data, bool(i % 2), safe)
        for data in (raw, text):
            for fn in ('parse_qsl', 'parse_qs'):
                check(fn, data, keep_blank_values=bool(i % 2))
        header = ''.join(rng.choices('a ,\t"\\\r\n\0,ё🚀\u2000', k=rng.randrange(80)))
        check('parse_http_list', header)

    for length in range(6):
        for part in product(('a', '.', '..', ''), repeat=length):
            path = '/'.join(part)
            for base in ('a', '', '/', 'a/b', 'a//b/', 'a/.././b', 'https://e/a/b'):
                check('urljoin', base, path)
                check('urljoin', path, base)
    for i in range(8000):
        url = rng.choice(['', 'https://a/', '//', 'HTTP:', 'x+y:', 'http://[::1]/'])
        url += ''.join(rng.choices('ab0AZ+/.#?:[]@\x00\n ', k=rng.randrange(50)))
        for data in (url, url.encode()):
            check('urlsplit', data, allow_fragments=bool(i % 2), missing_as_none=bool(i % 3))
        check('urljoin', 'http://a/b/c', url, bool(i % 2))
        check('urlparse', url, allow_fragments=bool(i % 2))

    for data in ['%', '%F', 'a=%C3%A9&b=+%2B', '&&x', 'a=1&a=2', b'x=\xff', None, 1]:
        for fn in ('parse_qsl', 'parse_qs'):
            for opts in [dict(strict_parsing=True), dict(max_num_fields=1),
                         dict(separator=';'), dict(encoding='latin1'), dict(errors='strict')]:
                check(fn, data, **opts)
    for value in ['\ud800', b'\xff', None, [], ['+',' '], -9, False]:
        check('quote_plus', value)
        check('urlencode', {'key': value}, True)
        check('unquote_plus', value)
        check('unquote_to_bytes', value)
    print(dict(counts), sum(counts.values()), 'comparisons passed')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
