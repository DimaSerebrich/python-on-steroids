"""Compare the accelerator with a previous checkout's Lib/urllib/parse.py."""

import importlib.util
import random
import sys
import urllib.parse

import _urlparse


def outcome(quote, data, safe):
    try:
        value = quote(data, safe)
    except Exception as exc:
        return type(exc), exc.args
    return type(value), value


def cases():
    rng = random.Random(345678)
    for i in range(10_000):
        data = rng.randbytes(rng.randrange(300))
        safe = rng.randbytes(rng.randrange(50))
        if i % 3 == 0:
            safe = safe.decode("latin1") + "\0\u1234\U0001f69c\udfff"
        elif i % 3 == 1:
            safe = safe.decode("latin1")
        yield data, safe
        yield bytearray(data), safe

    # Include both sides of the Python implementation's chunking threshold.
    for n in (0, 1, 15, 16, 31, 32, 127, 128, 255, 256, 199_999, 200_000, 200_001, 1_000_000):
        for data in (b"/" * n, b"\xff" * n, rng.randbytes(n)):
            yield data, "/"
            yield bytearray(data), "/"

    for data in (b"", bytearray(), b"x y", bytearray(b"x y"), 1, "abc", None, memoryview(b"a")):
        for safe in ([], [-1], [256], [12.5], ["A"], None, 128, memoryview(b" "), bytearray(b"/")):
            yield data, safe


def main(path):
    spec = importlib.util.spec_from_file_location("previous_parse", path)
    previous = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(previous)
    if urllib.parse._quote_from_bytes is not _urlparse.quote_from_bytes:
        raise RuntimeError("The accelerator is not active")
    if getattr(previous, "_quote_from_bytes", None) is not None:
        raise RuntimeError("Use parse.py from before the accelerator was added")

    for i, (data, safe) in enumerate(cases(), 1):
        expected = outcome(previous.quote_from_bytes, data, safe)
        actual = outcome(urllib.parse.quote_from_bytes, data, safe)
        if actual != expected:
            raise AssertionError(f"Mismatch in case {i} with {safe=}")
    print(f"{i} comparisons OK")


if __name__ == "__main__":
    main(sys.argv[1])
