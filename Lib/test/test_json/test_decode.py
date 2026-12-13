import decimal
import unittest.mock
from io import StringIO
from collections import OrderedDict
from test.test_json import PyTest, CTest
from test import support


class TestDecode:
    def test_integer_boundaries_and_hooks(self):
        for n in (0, 1, 10**18 - 1, 10**18, 2**63, 10**80):
            for sign in ('', '-'):
                token = sign + str(n)
                source = '{"字":' + token + '}'
                self.assertEqual(self.loads(source), {'字': int(token)})
                self.assertEqual(self.loads(source, parse_int=str), {'字': token})

    def test_decimal(self):
        rval = self.loads('1.1', parse_float=decimal.Decimal)
        self.assertIsInstance(rval, decimal.Decimal)
        self.assertEqual(rval, decimal.Decimal('1.1'))

    def test_float(self):
        rval = self.loads('1', parse_int=float)
        self.assertIsInstance(rval, float)
        self.assertEqual(rval, 1.0)

    def test_nonascii_digits_rejected(self):
        # JSON specifies only ascii digits, see gh-125687
        for num in ["1\uff10", "0.\uff10", "0e\uff10"]:
            with self.assertRaises(self.JSONDecodeError):
                self.loads(num)

    def test_bytes(self):
        self.assertEqual(self.loads(b"1"), 1)

    def test_parse_constant(self):
        for constant, expected in [
            ("Infinity", "INFINITY"),
            ("-Infinity", "-INFINITY"),
            ("NaN", "NAN"),
        ]:
            self.assertEqual(
                self.loads(constant, parse_constant=str.upper), expected
            )

    def test_constant_invalid_case(self):
        for constant in [
            "nan", "NAN", "naN", "infinity", "INFINITY", "inFiniTy"
        ]:
            with self.assertRaises(self.JSONDecodeError):
                self.loads(constant)

    def test_empty_objects(self):
        self.assertEqual(self.loads('{}'), {})
        self.assertEqual(self.loads('[]'), [])
        self.assertEqual(self.loads('""'), "")

    def test_object_hook(self):
        s = '{"a":{"b":{}}}'

        expected_result = {"a":{"b":{"x":1}, "x":1}, "x":1}
        expected_hook_arguments = [
            {}, {"b": {"x":1}}, {"a": {"b": {"x":1}, "x":1}}
        ]

        hook_arguments = []

        def hook(x):
            hook_arguments.append(x)
            return {**x, "x":1}

        result = self.loads(s, object_hook=hook)

        self.assertEqual(result, expected_result)
        self.assertEqual(hook_arguments, expected_hook_arguments)


    def test_object_pairs_hook(self):
        s = '{"xkd":1, "kcw":2, "art":3, "hxm":4, "qrt":5, "pad":6, "hoy":7}'
        p = [("xkd", 1), ("kcw", 2), ("art", 3), ("hxm", 4),
             ("qrt", 5), ("pad", 6), ("hoy", 7)]
        self.assertEqual(self.loads(s), eval(s))
        self.assertEqual(self.loads(s, object_pairs_hook=lambda x: x), p)
        self.assertEqual(self.json.load(StringIO(s),
                                        object_pairs_hook=lambda x: x), p)
        od = self.loads(s, object_pairs_hook=OrderedDict)
        self.assertEqual(od, OrderedDict(p))
        self.assertEqual(type(od), OrderedDict)
        # the object_pairs_hook takes priority over the object_hook
        self.assertEqual(self.loads(s, object_pairs_hook=OrderedDict,
                                    object_hook=lambda x: None),
                         OrderedDict(p))
        # check that empty object literals work (see #17368)
        self.assertEqual(self.loads('{}', object_pairs_hook=OrderedDict),
                         OrderedDict())
        self.assertEqual(self.loads('{"empty": {}}',
                                    object_pairs_hook=OrderedDict),
                         OrderedDict([('empty', OrderedDict())]))

    def test_array_hook(self):
        s = '[1, 2, 3]'
        t = self.loads(s, array_hook=tuple)
        self.assertEqual(t, (1, 2, 3))
        self.assertEqual(type(t), tuple)

        # Nested array in inner structure with object_hook
        s = '{"xkd": [[1], [2], [3]]}'
        p = frozendict(xkd=((1,), (2,), (3,)))
        data = self.loads(s, object_hook=frozendict, array_hook=tuple)
        self.assertEqual(data, p)
        self.assertEqual(type(data), frozendict)
        self.assertEqual(type(data["xkd"]), tuple)
        for item in data["xkd"]:
            self.assertEqual(type(item), tuple)

        self.assertEqual(self.loads('[]', array_hook=tuple), ())

    def test_load_array_hook(self):
        # json.load must forward array_hook to loads
        fp = StringIO('[10, 20, 30]')
        result = self.json.load(fp, array_hook=tuple)
        self.assertEqual(result, (10, 20, 30))
        self.assertEqual(type(result), tuple)

    def test_decoder_optimizations(self):
        # Several optimizations were made that skip over calls to
        # the whitespace regex, so this test is designed to try and
        # exercise the uncommon cases. The array cases are already covered.
        rval = self.loads('{   "key"    :    "value"    ,  "k":"v"    }')
        self.assertEqual(rval, {"key":"value", "k":"v"})

    def check_keys_reuse(self, source, loads):
        rval = loads(source)
        (a, b), (c, d) = sorted(rval[0]), sorted(rval[1])
        self.assertIs(a, c)
        self.assertIs(b, d)

    def test_keys_reuse(self):
        s = '[{"a_key": 1, "b_\xe9": 2}, {"a_key": 3, "b_\xe9": 4}]'
        self.check_keys_reuse(s, self.loads)
        decoder = self.json.decoder.JSONDecoder()
        self.check_keys_reuse(s, decoder.decode)
        self.assertFalse(decoder.memo)

    def test_extra_data(self):
        s = '[1, 2, 3]5'
        msg = 'Extra data'
        self.assertRaisesRegex(self.JSONDecodeError, msg, self.loads, s)

    def test_invalid_escape(self):
        s = '["abc\\y"]'
        msg = 'escape'
        self.assertRaisesRegex(self.JSONDecodeError, msg, self.loads, s)

    def test_invalid_input_type(self):
        msg = 'the JSON object must be str'
        for value in [1, 3.14, [], {}, None]:
            self.assertRaisesRegex(TypeError, msg, self.loads, value)

    def test_string_with_utf8_bom(self):
        # see #18958
        bom_json = "[1,2,3]".encode('utf-8-sig').decode('utf-8')
        with self.assertRaises(self.JSONDecodeError) as cm:
            self.loads(bom_json)
        self.assertIn('BOM', str(cm.exception))
        with self.assertRaises(self.JSONDecodeError) as cm:
            self.json.load(StringIO(bom_json))
        self.assertIn('BOM', str(cm.exception))
        # make sure that the BOM is not detected in the middle of a string
        bom = ''.encode('utf-8-sig').decode('utf-8')
        bom_in_str = f'"{bom}"'
        self.assertEqual(self.loads(bom_in_str), '\ufeff')
        self.assertEqual(self.json.load(StringIO(bom_in_str)), '\ufeff')

    def test_negative_index(self):
        d = self.json.JSONDecoder()
        self.assertRaises(ValueError, d.raw_decode, 'a'*42, -50000)

    def test_unterminated_string(self):
        d = self.json.JSONDecoder()
        self.assertRaises(self.JSONDecodeError, d.raw_decode, '"\\')

    def test_limit_int(self):
        maxdigits = 5000
        with support.adjust_int_max_str_digits(maxdigits):
            self.loads('1' * maxdigits)
            with self.assertRaises(ValueError):
                self.loads('1' * (maxdigits + 1))

    def test_explicit_cls_skips_json_decoder_default(self):
        class CustomDecoder:
            pass

        with unittest.mock.patch.object(
                CustomDecoder, 'decode', create=True) as mock_decode:
            self.loads('{}', cls=CustomDecoder)
        mock_decode.assert_called_once()


class TestPyDecode(TestDecode, PyTest): pass


class TestCDecode(TestDecode, CTest):
    def test_document_local_values(self):
        doc = self.dumps([dict(id=i, status='paid', amount=-1500)
                          for i in range(2000)])
        decoder = self.json.JSONDecoder()
        rows = decoder.decode(doc)
        for key in ('status', 'amount'):
            self.assertEqual(len({id(row[key]) for row in rows}), 1)
        self.assertEqual([row['id'] for row in rows], list(range(2000)))
        other = decoder.decode(doc)
        self.assertIsNot(rows[0]['status'], other[0]['status'])
        self.assertIsNot(rows[0]['amount'], other[0]['amount'])

    def test_value_width_and_collisions(self):
        # Equal lengths and endpoints select the same slot.
        values = ['a1z', 'a2z', 'a1z', 'a3z', 'a2z', 'a\0z', 'aéz',
                  'a字z', 'a🙂z', 'a\ud800z', 'a\udfffz']
        values += ['x' * n for n in (0, 1, 2, 63, 64, 65, 1024)]
        values += [str(i) for i in range(1000)] + [10**17, -10**17] * 20
        for ascii_only in (True, False):
            doc = self.dumps(values * 2, ensure_ascii=ascii_only)
            self.assertEqual(self.loads(doc), values * 2)

    def test_escape_spelling(self):
        for marker in ('', 'é', '字', '🙂'):
            doc = (r'["pa\u0069d","paid","pa\u0069d","pa\u0069da",'
                   r'"a\"b","a\"b","a\u0000b","a\u0000b","' + marker + '"]')
            a, b, c, d, e, f, g, h, tail = self.loads(doc)
            self.assertEqual((a, d, e, g, tail), ('paid', 'paida', 'a"b', 'a\0b', marker))
            self.assertIs(a, b)
            self.assertIs(a, c)
            self.assertIs(e, f)
            self.assertIs(g, h)
        for suffix in (r'"\u006', r'"\u0061', r'"\u0061\z"', r'"\u0061' + '\0"'):
            with self.assertRaises(self.JSONDecodeError):
                self.loads(r'["\u0061",' + suffix + ']')

    def test_key_spelling_and_boundaries(self):
        doc = (r'{"":0,"":1,"name":2,"na\u006de":3,"number":4,"name":5,'
               r'"a\"b":6,"a\\b":7,"a\u0000b":8,"a":9,"ab":10}')
        pairs = self.loads(doc, object_pairs_hook=list)
        self.assertEqual([k for k, v in pairs],
                         ['', '', 'name', 'name', 'number', 'name',
                          'a"b', 'a\\b', 'a\0b', 'a', 'ab'])
        self.assertIs(pairs[2][0], pairs[3][0])
        self.assertIs(pairs[2][0], pairs[5][0])
        for suffix in ('"', '"name', '"name"', '"name" 1', '"name\\x":1}'):
            with self.assertRaises(self.JSONDecodeError):
                self.loads('{"name":1,' + suffix)

    def test_key_identity_across_promotion(self):
        for middle in ('"number"', r'"na\u006de"', '"' + 'a' * 65 + '"'):
            doc = '[{"name":0,"id":1},{' + middle + ':2},{"name":3,"id":4}]'
            a, b, c = self.loads(doc, object_pairs_hook=list)
            self.assertIs(a[0][0], c[0][0])
            self.assertIs(a[1][0], c[1][0])
            if b[0][0] == 'name':
                self.assertIs(a[0][0], b[0][0])

    def test_hooks_reenter_and_fail(self):
        calls = []

        def parse_int(token):
            calls.append(token)
            return [token]

        def hook(obj):
            obj['nested'] = decoder.decode('["paid",1500]')
            return obj

        decoder = self.json.JSONDecoder(parse_int=parse_int, object_hook=hook)
        doc = '["paid",{"amount":1500},"paid",1500]'
        first, obj, last, number = decoder.decode(doc)
        self.assertIs(first, last)
        self.assertIsNot(first, obj['nested'][0])
        self.assertIsNot(number, obj['amount'])
        self.assertEqual(calls, ['1500'] * 3)

        def fail(obj):
            raise RuntimeError('hook failed')

        decoder = self.json.JSONDecoder(object_hook=fail)
        with self.assertRaisesRegex(RuntimeError, 'hook failed'):
            decoder.decode(doc)
        self.assertEqual(decoder.decode('["paid",1500]'), ['paid', 1500])
