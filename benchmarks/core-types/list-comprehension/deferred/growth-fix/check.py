"""Trace actual result capacities outside the timer and check iterator semantics."""

import dis
import gc
import json
import struct
import sys
import weakref


def build(source, transform):
    return [transform(x) for x in source]


def capacity_trace(source):
    marker = object()
    capacities = []

    def record(result):
        slots = (result.__sizeof__() - [].__sizeof__()) // struct.calcsize("P")
        if not capacities or slots != capacities[-1]:
            capacities.append(slots)

    def transform(x):
        if x:
            # Only the live result is a list holding the marker.
            (result,) = (
                r
                for r in gc.get_referrers(marker)
                if type(r) is list and r and r[0] is marker
            )
            record(result)
        return marker

    result = build(source, transform)
    assert len(result) == len(source)
    record(result)
    return capacities


def clear_on(n):
    src = list(range(4096))

    def clear(x):
        if x + 1 == n:
            src.clear()
        return x

    out = build(src, clear)
    assert out == list(range(n))
    return out.__sizeof__()


class CustomTuple(tuple):
    def __iter__(self):
        return iter(range(15))

    def __len__(self):
        raise AssertionError("unexpected length hook")


def check_exception():
    refs = []

    class Token:
        pass

    def fail(x):
        if x == 4:
            raise ValueError(x)
        token = Token()
        refs.append(weakref.ref(token))
        return token

    try:
        build(tuple(range(64)), fail)
    except ValueError as exc:
        assert exc.args == (4,)
    else:
        raise AssertionError("exception missing")
    assert all(ref() is None for ref in refs)


if "listcomp_growth" in sys._xoptions or "listcomp_range" in sys._xoptions:
    opcode = "LIST_APPEND_COMP_GROW"
elif "listcomp_deferred" in sys._xoptions:
    opcode = "LIST_APPEND_DEFERRED"
else:
    opcode = "LIST_APPEND"
assert opcode in {i.opname for i in dis.get_instructions(build)}
assert build(CustomTuple(), int) == list(range(15))
for n in (0, 1, 3, 5, 63, 64, 4095, 4096, 4097):
    assert build(tuple(range(n)), int) == list(range(n))
check_exception()
trace = {
    "list4": capacity_trace(list(range(4))),
    "tuple64": capacity_trace(tuple(range(64))),
    "list64": capacity_trace(list(range(64))),
}
assert trace["list4"] == [4]
old_growth = [4, 8, 16, 24, 32, 40, 52, 64]
assert trace["tuple64"] == (
    [64] if opcode == "LIST_APPEND_COMP_GROW" else old_growth
)
assert trace["list64"] == (old_growth if opcode == "LIST_APPEND" else [4, 64])
print(
    json.dumps(
        {
            "capacity_slots": trace,
            "clear_on_bytes": {n: clear_on(n) for n in (1, 5, 6)},
        }
    )
)
