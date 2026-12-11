import tracemalloc
import weakref


def check_semantics():
    src = [1, 2]

    def grow(x):
        if x == 1:
            src.append(3)
        return x

    assert [grow(x) for x in src] == [1, 2, 3]

    class Special(list):
        def __iter__(self):
            return iter((3, 2, 1))

        def __len__(self):
            raise AssertionError("unexpected length lookup")

    assert [x for x in Special([0])] == [3, 2, 1]
    assert [[i, j] for i in [1, 2] for j in [3, 4] if j == 3] == [
        [1, 3],
        [2, 3],
    ]

    class Token:
        pass

    refs = []

    def make(x):
        if x == 4:
            raise ValueError("stop")
        result = Token()
        refs.append(weakref.ref(result))
        return result

    try:
        [make(x) for x in list(range(20))]
    except ValueError as exc:
        assert exc.args == ("stop",)
    else:
        raise AssertionError("exception missing")
    assert all(ref() is None for ref in refs)
    src = list(range(4096))

    def truncate(x):
        src.clear()
        return x

    out = [truncate(x) for x in src]
    assert out == [0]
    print("shrinking source: final list bytes", out.__sizeof__())


def memory():
    src = list(range(1000))
    for name, build in [
        ("identity", lambda: [x for x in src]),
        ("half", lambda: [x for x in src if x & 1]),
        ("none", lambda: [x for x in src if x < 0]),
    ]:
        tracemalloc.start()
        out = build()
        current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        print(
            name,
            len(out),
            "list bytes",
            out.__sizeof__(),
            "traced current/peak",
            current,
            peak,
        )


check_semantics()
memory()
