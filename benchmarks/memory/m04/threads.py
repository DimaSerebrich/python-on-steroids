"""Exercise M04 with a shared bytearray on a free-threaded interpreter."""
import binascii
from concurrent.futures import ThreadPoolExecutor
import sys
from threading import Barrier
from urllib.parse import urlencode


def main():
    if sys._is_gil_enabled():
        raise SystemExit('Run with a free-threaded build and -X gil=0')
    size = 8192
    plain = b'a' * size
    escaped = b'\xff' * size
    shared = bytearray(plain)
    start = Barrier(4)
    forms = [(b'q', plain), (b'q', escaped)]
    query = forms[:1]
    expected = {urlencode([pair]) for pair in forms}

    def write():
        start.wait()
        for i in range(10000):
            query[0] = forms[i % 2]
            shared[:] = forms[i % 2][1]

    def read(source):
        start.wait()
        for _ in range(500):
            encoded = binascii.b2a_qp(source)
            decoded = binascii.a2b_qp(encoded)
            # A buffer snapshot may include bytes from either write.
            if len(decoded) != size or decoded.strip(b'a\xff'):
                raise AssertionError('unexpected quoted-printable round trip')
            if urlencode(query) not in expected:
                raise AssertionError('unexpected query')

    with ThreadPoolExecutor(max_workers=4) as pool:
        tasks = [pool.submit(write)]
        for source in (shared, memoryview(shared), memoryview(shared).toreadonly()):
            tasks.append(pool.submit(read, source))
        for task in tasks:
            task.result()
    print('OK: 10000 writes, 1500 round trips and 1500 URL encodings')


if __name__ == '__main__':
    main()
