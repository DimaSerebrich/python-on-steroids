"""Measure public stdlib calls in pairs of fresh CPython processes."""

import argparse
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import timeit


def worker(reverse, scale):
    import base64
    import html
    from html.parser import HTMLParser
    import ipaddress as ip
    from itertools import cycle
    from urllib.parse import urlsplit

    class TextParser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.parts = []

        def handle_data(self, data):
            self.parts.append(data)

    def extract(source):
        parser = TextParser()
        parser.feed(source)
        parser.close()
        return ''.join(parser.parts)

    def invalid(value):
        try:
            ip.IPv4Address(value)
        except ip.AddressValueError as exc:
            return str(exc)
        raise AssertionError('Invalid address accepted')

    # Cycle through more URLs than the urlsplit cache can hold.
    urls = cycle([f'https://[2001:db8::{i:x}]/orders' for i in range(512)])
    markup = "<a title='Київ'>A & B</a>"
    sparse = 'a' * 1000 + '<test>'
    dense = "<a href='/'>&</a>" * 256
    plain = 'a' * 4096
    refs = 'AT&amp;T &lt;shop&gt;'
    numeric = '&#65;&#x1F680;&#xFF;'
    document = '<p>' + (refs + ' ' + numeric + ' ') * 16 + '</p>'
    token = base64.urlsafe_b64encode(bytes(range(224, 256)))
    bulk = base64.urlsafe_b64encode(bytes(range(256)) * 128)
    cases = [
        ('escape', 'html.escape(markup)', 80000),
        ('escape_plain', 'html.escape(plain)', 8000),
        ('escape_sparse', 'html.escape(sparse)', 25000),
        ('escape_dense', 'html.escape(dense)', 1000),
        ('unescape', 'html.unescape(refs)', 30000),
        ('unescape_numeric', 'html.unescape(numeric)', 20000),
        ('unescape_plain', 'html.unescape(plain)', 200000),
        ('decode_token', 'base64.urlsafe_b64decode(token)', 100000),
        ('decode_bulk', 'base64.urlsafe_b64decode(bulk)', 1000),
        ('ipv4', "ip.IPv4Address('192.0.2.1')", 30000),
        ('ipv6', "ip.IPv6Address('2001:db8::1')", 20000),
        ('ipv6_mapped', "ip.IPv6Address('::ffff:192.0.2.1')", 10000),
        ('ipv4_invalid', "invalid('192.0.2.256')", 8000),
        ('html_parser', 'extract(document)', 600),
        ('urlsplit_ipv6', 'urlsplit(next(urls))', 5000),
    ]
    scope = locals()
    results = {}
    times = {}
    for name, expr, loops in reversed(cases) if reverse else cases:
        result = eval(expr, scope)
        results[name] = repr(result)
        timer = timeit.Timer(expr, globals=scope)
        timer.timeit(200)
        times[name] = timer.timeit(loops * scale) * 1e6 / (loops * scale)
    import hashlib
    digest = hashlib.sha256(json.dumps(results, sort_keys=True).encode()).hexdigest()
    native = [bool(getattr(mod, attr, None)) for mod, attr in
              [(html, '_escape'), (html, '_unescape'), (ip, '_parse_ipv4'), (ip, '_parse_ipv6')]]
    print(json.dumps([sys.version.split()[0], native, digest, times]))


def compare(args):
    pairs = []
    reference = None
    for i in range(args.rounds):
        block = {}
        env = dict(os.environ, PYTHONHASHSEED=str(i + 1), PYTHONPATH='')
        reverse = ['--reverse'] if i % 4 in (1, 2) else []
        for label in (('base', 'opt') if i % 2 == 0 else ('opt', 'base')):
            cmd = [getattr(args, label).resolve(), '-S', '-P', __file__,
                   '--worker', '--scale', str(args.scale), *reverse]
            version, native, digest, times = json.loads(subprocess.check_output(cmd, env=env))
            if native != [label == 'opt'] * 4:
                raise ValueError(f'Unexpected accelerators in {label}')
            if reference is None:
                reference = version, digest
            if reference != (version, digest):
                raise ValueError('Different Python versions or workload outputs')
            block[label] = times
        pairs.append(block)

    summary = {}
    for name in pairs[0]['base']:
        before, after = [median(p[label][name] for p in pairs) for label in ('base', 'opt')]
        ratios = [p['opt'][name] / p['base'][name] for p in pairs]
        ratio = median(ratios)
        faster = sum(r < 1 for r in ratios)
        summary[name] = dict(base_us=before, opt_us=after, speedup=1/ratio,
                             reduction_pct=(1-ratio)*100, faster_pairs=faster)
        print(f'{name:20} {before:8.4f} {after:8.4f} {1/ratio:6.2f}x {(1-ratio)*100:6.2f}% {faster}')
    if args.output:
        args.output.write_text(json.dumps(dict(python=version, scale=args.scale,
            result_sha256=digest, summary=summary, pairs_us=pairs), indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--reverse', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--base', type=Path)
    parser.add_argument('--opt', type=Path)
    parser.add_argument('--rounds', type=int, default=12)
    parser.add_argument('--scale', type=int, default=1)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.worker:
        worker(args.reverse, args.scale)
    elif not (args.base and args.opt) or min(args.scale, args.rounds) < 1:
        parser.error('supply --base, --opt and positive rounds and scale')
    else:
        compare(args)
