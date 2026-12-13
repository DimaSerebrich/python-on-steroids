"""Compare the public functions with their pre-change CPython sources."""

import base64
from collections import Counter
import html
import importlib.util
import ipaddress
from pathlib import Path
import random
import sys
import warnings

counts = Counter()
rng = random.Random(31503)


def previous(lib, name):
    spec = importlib.util.spec_from_file_location('_reference_' + name.stem, lib / name)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def outcome(fn, value, **kwargs):
    try:
        result = fn(value, **kwargs)
    except Exception as exc:
        return 'error', type(exc).__name__, exc.args
    if hasattr(result, 'packed'):
        return type(result).__name__, result.packed, getattr(result, 'scope_id', None)
    return type(result), result


def check(old, new, value, **kwargs):
    def run(fn):
        if new is not base64.urlsafe_b64decode:
            return outcome(fn, value, **kwargs)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            result = outcome(fn, value, **kwargs)
            return result, [(w.category, w.message.args) for w in caught]

    expected, actual = run(old), run(new)
    if expected != actual:
        raise AssertionError((new.__name__, value, kwargs, expected, actual))
    counts[new.__name__] += 1


def check_html(old):
    def unescape(s):
        check(old.unescape, html.unescape, s)

    for name in html.entities.html5:
        unescape('&' + name)
        unescape('&&' + name + 'xyz;&#65;')
    for n in [*range(256), *range(0xfdd0, 0xfdf1), 0xd7ff, 0xd800, 0xdfff,
              0xe000, 0x10ffff, 0x110000, *(i * 65536 - 2 for i in range(1, 18))]:
        for pattern in ('&#%d', '&#%08d;', '&#X%X;', '&#x%x'):
            unescape('&gt;' + pattern % n + '&lt;')
    unescape('&#' + '7' * 5000 + ';')
    fragments = ('&notit;', '&notin;', '&', '&&', '&#', '&#X;', '&#0;',
                 '&#x1f600', '💡', 'ї', '&amp', '\0', '\ud800', '&' + 'a' * 33,
                 ';', '&#1114112;', '\t', '\n', '\f', ' ', '<', '#', '123')
    for _ in range(5000):
        unescape(''.join(rng.choices(fragments, k=rng.randrange(1, 18))))
    for _ in range(3000):
        length = rng.choice([0, 1, 64, 255, 256, 257, 1024, 4096])
        text = rng.choice(['a', 'é', '字', '😀', '\udfff', '\0']) * length
        marks = ''.join(rng.choices('&<>"\'abc', k=rng.randrange(1, 64)))
        pos = rng.randrange(length + 1)
        for quote in (True, False):
            check(old.escape, html.escape, text[:pos] + marks + text[pos:], quote=quote)


def check_base64(old):
    def decode(data):
        for padded in (False, True):
            check(old.urlsafe_b64decode, base64.urlsafe_b64decode, data, padded=padded)

    for c in range(256):
        decode(b'-_' + bytes([c]) + b'8=')
    for data in ('ї', None, 42, [], memoryview(b'abcdef')[::2]):
        decode(data)
    for _ in range(2000):
        raw = rng.randbytes(rng.randrange(96))
        token = base64.urlsafe_b64encode(raw, padded=rng.choice([True, False]))
        decode(rng.choice((bytes, bytearray, memoryview, bytes.decode))(token))
        decode(raw)
        decode(bytes(rng.choices(b'AZaz09+/-_=! \n', k=rng.randrange(64))))


def check_ip(old):
    for _ in range(3000):
        v4 = str(old.IPv4Address(rng.getrandbits(32)))
        v6 = old.IPv6Address(rng.getrandbits(128))
        for version, values in [(4, (v4, '0' + v4)),
                                (6, (str(v6), v6.exploded.upper(), '::ffff:' + v4,
                                     f'fe80::{rng.randrange(65536):x}%eth0'))]:
            name = f'IPv{version}Address'
            for value in values:
                check(getattr(old, name), getattr(ipaddress, name), value)
                pos = rng.randrange(len(value) + 1)
                bad = value[:pos] + rng.choice([':', '::', '.', '0', 'g', '%', '９',
                                                '\0', ' ', 'a', '/8']) + value[pos:]
                check(getattr(old, name), getattr(ipaddress, name), bad)
    for left in range(10):
        for right in range(10):
            addr = ':'.join(['ffff'] * left) + '::' + ':'.join(['A'] * right)
            check(old.IPv6Address, ipaddress.IPv6Address, addr)
            addr += (':' if right else '') + '255.255.255.255'
            check(old.IPv6Address, ipaddress.IPv6Address, addr)


if __name__ == '__main__':
    lib = Path(sys.argv[1])
    if not (html._escape and html._unescape and ipaddress._parse_ipv4 and ipaddress._parse_ipv6):
        raise RuntimeError('Run with the accelerated interpreter')
    check_html(previous(lib, Path('html/__init__.py')))
    check_base64(previous(lib, Path('base64.py')))
    check_ip(previous(lib, Path('ipaddress.py')))
    print(dict(counts), 'total', counts.total())
