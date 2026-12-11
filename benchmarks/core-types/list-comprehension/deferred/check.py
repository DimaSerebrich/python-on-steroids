"""Check which compiler path ran and measure retained capacity after mutation."""

import dis
import json
import struct
import sys


def copy(src):
    return [x for x in src]


def filtered(src):
    return [x for x in src if x]


def clear_on(when):
    src = list(range(4096))

    def f(x):
        if x + 1 == when:
            src.clear()
        return x

    result = [f(x) for x in src]
    assert result == list(range(when))
    return {"length": len(result), "list_bytes": result.__sizeof__()}


def capacity(values):
    return (values.__sizeof__() - [].__sizeof__()) // struct.calcsize("P")


mode = (
    "deferred"
    if "listcomp_deferred" in sys._xoptions
    else "eager"
    if "listcomp_reserve" in sys._xoptions
    else "ordinary"
)
ops = {i.opname for i in dis.get_instructions(copy)}
assert ("LIST_APPEND_DEFERRED" in ops) == (mode == "deferred")
assert ("CALL_INTRINSIC_1" in ops) == (mode == "eager")
assert "LIST_APPEND_DEFERRED" not in {
    i.opname for i in dis.get_instructions(filtered)
}

src = list(range(4096))


def shrink_on_fifth(x):
    if x == 4:
        del src[13:]
    return x


partial = [shrink_on_fifth(x) for x in src]
assert partial == list(range(13))
assert (
    capacity(partial) == {"ordinary": 16, "eager": 4096, "deferred": 13}[mode]
)

src = list(range(5))


def append_on_fifth(x):
    if x == 4:
        src.extend(range(5, 17))
    return x


assert [append_on_fifth(x) for x in src] == list(range(17))


class Custom(list):
    def __len__(self):
        raise AssertionError("unexpected length lookup")

    def __iter__(self):
        return iter(range(12))


assert copy(Custom()) == list(range(12))
assert [*pair for pair in [(1, 2), (3,)]] == [1, 2, 3]
print(
    json.dumps(
        {
            "clear_on_item": {n: clear_on(n) for n in (1, 4, 5, 6, 100)},
            "shrink_to_13_on_fifth": partial.__sizeof__(),
        }
    )
)
