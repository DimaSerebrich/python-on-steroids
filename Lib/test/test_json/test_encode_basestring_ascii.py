from collections import OrderedDict
from test.test_json import PyTest, CTest
from test.support import bigaddrspacetest


# str subclass which returns a different string on str(obj)
class StrSubclass(str):
    def __str__(self):
        return "StrSubclass"

CASES = [
    ('/\\"\ucafe\ubabe\uab98\ufcde\ubcda\uef4a\x08\x0c\n\r\t`1~!@#$%^&*()_+-=[]{}|;:\',./<>?', '"/\\\\\\"\\ucafe\\ubabe\\uab98\\ufcde\\ubcda\\uef4a\\b\\f\\n\\r\\t`1~!@#$%^&*()_+-=[]{}|;:\',./<>?"'),
    ('\u0123\u4567\u89ab\ucdef\uabcd\uef4a', '"\\u0123\\u4567\\u89ab\\ucdef\\uabcd\\uef4a"'),
    ('controls', '"controls"'),
    ('\x08\x0c\n\r\t', '"\\b\\f\\n\\r\\t"'),
    ('\x00\x1f\x7f', '"\\u0000\\u001f\\u007f"'),
    ('{"object with 1 member":["array with 1 element"]}', '"{\\"object with 1 member\\":[\\"array with 1 element\\"]}"'),
    (' s p a c e d ', '" s p a c e d "'),
    ('\U0001d120', '"\\ud834\\udd20"'),
    ('\u03b1\u03a9', '"\\u03b1\\u03a9"'),
    ("`1~!@#$%^&*()_+-={':[,]}|;.</>?", '"`1~!@#$%^&*()_+-={\':[,]}|;.</>?"'),
    # Don't call obj.__str__() on str subclasses
    (StrSubclass('ascii'), '"ascii"'),
]

class TestEncodeBasestringAscii:
    def test_encode_basestring_ascii(self):
        fname = self.json.encoder.encode_basestring_ascii.__name__
        for input_string, expect in CASES:
            result = self.json.encoder.encode_basestring_ascii(input_string)
            self.assertEqual(result, expect,
                f'{result!r} != {expect!r} for {fname}({input_string!r})')

    def test_nested_escapes_and_writer_width(self):
        for ascii_only in (True, False):
            encode = (self.json.encoder.py_encode_basestring_ascii if ascii_only
                      else self.json.encoder.py_encode_basestring)
            for prefix in ('abc', 'é', '字', '🙂'):
                for sep in (':', '字', '🙂'):
                    for text in (''.join(map(chr, range(256))),
                                 '字\n\\\0' * 128, '🙂"\udfff\t' * 128):
                        value = {prefix: '', text: text}
                        expected = ('{' + encode(prefix) + sep + '"",' +
                                    encode(text) + sep + encode(text) + '}')
                        self.assertEqual(self.dumps(value, ensure_ascii=ascii_only,
                                                    separators=(',', sep)), expected)

    def test_string_boundaries(self):
        for i in range(18):
            for ch in ('\x00', '\x1f', ' ', '"', '\\', '~', '\x7f', 'é', '字', '🙂'):
                value = 'a' * i + ch + 'b' * 16
                expected = self.json.encoder.py_encode_basestring_ascii(value)
                self.assertEqual(self.dumps(value), expected)
                self.assertEqual(self.dumps({value: value}), '{' + expected + ': ' + expected + '}')

    def test_unicode_key_separator(self):
        self.assertEqual(self.dumps({'abc': 'é', '字': 'xy'}, ensure_ascii=False,
                                    separators=(',', '🙂')),
                         '{"abc"🙂"é","字"🙂"xy"}')

    def test_ordered_dict(self):
        # See issue 6105
        items = [('one', 1), ('two', 2), ('three', 3), ('four', 4), ('five', 5)]
        s = self.dumps(OrderedDict(items))
        self.assertEqual(s, '{"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}')

    def test_sorted_dict(self):
        items = [('one', 1), ('two', 2), ('three', 3), ('four', 4), ('five', 5)]
        s = self.dumps(dict(items), sort_keys=True)
        self.assertEqual(s, '{"five": 5, "four": 4, "one": 1, "three": 3, "two": 2}')


class TestPyEncodeBasestringAscii(TestEncodeBasestringAscii, PyTest): pass
class TestCEncodeBasestringAscii(TestEncodeBasestringAscii, CTest):
    @bigaddrspacetest
    def test_overflow(self):
        size = (2**32)//6 + 1
        s = "\x00"*size
        with self.assertRaises(OverflowError):
            self.json.encoder.encode_basestring_ascii(s)
