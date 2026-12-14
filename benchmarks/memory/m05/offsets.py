"""Test both sides of the signed 32-bit regex offset boundary on a 64-bit host."""
import mmap
import re
import sys


def main():
    if sys.maxsize <= 2**31:
        raise SystemExit('A 64-bit interpreter is required')
    limit = 2**31
    pattern = re.compile(rb'(?<=(a))(?P<value>b)(c)?()')
    # Reserve virtual address space. Only touch the last few pages.
    with mmap.mmap(-1, limit + 4096) as subject:
        for end in (limit - 1, limit, limit + 1, limit + 4096):
            subject[end-2:end] = b'ab'
            match = pattern.match(subject, end-1, end)
            expected = ((end-1, end), (end-2, end-1), (end-1, end),
                        (-1, -1), (end, end))
            if match.regs != expected or match.groupdict() != {'value': b'b'}:
                raise AssertionError((end, match.regs))
            for i, span in enumerate(expected):
                if (match.start(i), match.end(i)) != span or match.span(i) != span:
                    raise AssertionError((end, i))
            print(end, sys.getsizeof(match), match)


if __name__ == '__main__':
    main()
