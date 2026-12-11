"""Verify the reservation, iterator boundaries and source-specific growth."""

from contextlib import redirect_stdout
import dis
import gc
import io
import json
from pathlib import Path
import runpy
import struct
import sys


def copy(source):
    return [x for x in source]


def inline():
    return [x for x in range(64)]


def advance(source):
    def skip(x):
        next(source, None)
        return x
    return [skip(x) for x in source]


candidate = "listcomp_range" in sys._xoptions
# Also run the list and tuple checks from the preceding experiment.
with redirect_stdout(io.StringIO()) as captured:
    probe = runpy.run_path(str(Path(__file__).resolve().parents[1] / "check.py"))
checks = json.loads(captured.getvalue())
assert inline() == list(range(64))
if candidate:
    for fn in (inline, copy):
        op, = (i for i in dis.get_instructions(fn) if i.opname == "LIST_APPEND_COMP_GROW")
        assert op.arg == 1
for source in (range(0), range(1), range(21, -20, -3), range(0, 260, 4),
               range(2**100, 2**100 + 64)):
    assert copy(source) == list(source)
assert copy(reversed(range(64))) == list(range(63, -1, -1))
iterator = iter(range(64))
next(iterator)
assert copy(iterator) == list(range(1, 64))
assert advance(iter(range(64))) == list(range(0, 64, 2))

# Stop after the first append, even for a range too large to exhaust in a test.
def inspect_first(source, skip=0):
    marker = object()

    source = iter(source)

    def value(x):
        if x == 0:
            for _ in range(skip):
                next(source)
        else:
            result, = (r for r in gc.get_referrers(marker)
                       if type(r) is list and r and r[0] is marker)
            slots = (result.__sizeof__() - [].__sizeof__()) // struct.calcsize("P")
            raise StopIteration(slots)
        return marker

    try:
        [value(x) for x in source]
    except StopIteration as done:
        return done.value
    raise AssertionError("expected a second item")


trace = probe["capacity_trace"](range(64))
assert trace == ([64] if candidate else [4, 8, 16, 24, 32, 40, 52, 64])
c_long_max = (1 << (8 * struct.calcsize("l") - 1)) - 1
assert inspect_first(range(c_long_max)) == (4096 if candidate else 4)
assert inspect_first(range(64), skip=40) == (24 if candidate else 4)
assert inspect_first(range(2**100)) == 4  # Separate arbitrary-precision iterator.
checks.update(range_slots=trace)
print(json.dumps(checks))
