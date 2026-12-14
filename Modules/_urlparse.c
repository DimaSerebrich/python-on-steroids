/* Optional accelerator for urllib.parse. */
#ifndef Py_BUILD_CORE_BUILTIN
#  define Py_BUILD_CORE_MODULE 1
#endif
#include "Python.h"
#include "pycore_long.h"  // _PyLong_DigitValue
#include "clinic/_urlparse.c.h"

/*[clinic input]
module _urlparse
[clinic start generated code]*/
/*[clinic end generated code: output=da39a3ee5e6b4b0d input=98a5c4168b11cdbe]*/

static inline Py_ALWAYS_INLINE Py_UCS1 *
write_quoted(Py_UCS1 *out, const unsigned char *src, Py_ssize_t len,
             const unsigned char *allowed, int plus)
{
    static const unsigned char hex[] = "0123456789ABCDEF";
    for (Py_ssize_t i = 0; i < len; i++) {
        unsigned char ch = src[i];
        if (allowed[ch]) {
            *out++ = (plus && ch == ' ') ? '+' : ch;
        }
        else {
            *out++ = '%';
            *out++ = hex[ch >> 4];
            *out++ = hex[ch & 15];
        }
    }
    return out;
}

static inline void
init_allowed(unsigned char *allowed, PyObject *safe, int plus)
{
    /* RFC 3986 unreserved characters, plus ASCII members of safe. */
    memset(allowed, 0, 256);
    memset(&allowed['A'], 1, 26);
    memset(&allowed['a'], 1, 26);
    memset(&allowed['0'], 1, 10);
    allowed['-'] = allowed['.'] = allowed['_'] = allowed['~'] = 1;
    if (PyUnicode_CheckExact(safe)) {
        int kind = PyUnicode_KIND(safe);
        const void *data = PyUnicode_DATA(safe);
        Py_ssize_t n = PyUnicode_GET_LENGTH(safe);
        for (Py_ssize_t i = 0; i < n; i++) {
            Py_UCS4 ch = PyUnicode_READ(kind, data, i);
            if (ch < 128) {
                allowed[ch] = 1;
            }
        }
    }
    else {
        const unsigned char *data = (const unsigned char *)PyBytes_AS_STRING(safe);
        Py_ssize_t n = PyBytes_GET_SIZE(safe);
        for (Py_ssize_t i = 0; i < n; i++) {
            if (data[i] < 128) {
                allowed[data[i]] = 1;
            }
        }
    }

    if (plus) {
        allowed[' '] = 1;
    }
}

enum { SHORT_FIELD = 64 };

static inline Py_ssize_t
count_escapes(const unsigned char *src, Py_ssize_t len,
              const unsigned char *allowed)
{
    /* Each escape expands one byte to three ASCII characters. */
    Py_ssize_t unescaped = 0;
    for (Py_ssize_t i = 0; i < len; i++) {
        unescaped += allowed[src[i]];
    }
    return len - unescaped;
}

/* Specialize the output loop for each space policy. */
static inline Py_ALWAYS_INLINE PyObject *
quote_data(const unsigned char *src, Py_ssize_t len, PyObject *safe, int plus)
{
    if (len == 0) {
        return PyUnicode_New(0, 0);
    }

    unsigned char allowed[256];
    init_allowed(allowed, safe, plus);

    /* Short form fields fit on the stack even if every byte escapes. */
    if (len <= SHORT_FIELD) {
        Py_UCS1 buf[3 * SHORT_FIELD];
        Py_UCS1 *end = write_quoted(buf, src, len, allowed, plus);
        PyObject *short_result = PyUnicode_New(end - buf, 127);
        if (short_result != NULL) {
            memcpy(PyUnicode_1BYTE_DATA(short_result), buf, end - buf);
        }
        return short_result;
    }

    Py_ssize_t escaped = count_escapes(src, len, allowed);
    if (escaped == 0 && !(plus && memchr(src, ' ', len))) {
        return PyUnicode_DecodeASCII((const char *)src, len, NULL);
    }
    if (escaped > (PY_SSIZE_T_MAX - len) / 2) {
        return PyErr_NoMemory();
    }
    PyObject *result = PyUnicode_New(len + 2 * escaped, 127);
    if (result == NULL) {
        return NULL;
    }
    Py_UCS1 *out = write_quoted(PyUnicode_1BYTE_DATA(result), src, len,
                                allowed, plus);
    (void)out;
    assert(out == PyUnicode_1BYTE_DATA(result) + PyUnicode_GET_LENGTH(result));
    return result;
}

static PyObject *
quote_bytes(PyObject *bs, PyObject *safe)
{
    return quote_data((const unsigned char *)PyBytes_AS_STRING(bs),
                      PyBytes_GET_SIZE(bs), safe, 0);
}

/*[clinic input]
_urlparse.quote_from_bytes
    bs: object
    safe: object
    /

Percent-encode bytes or return NotImplemented for the Python fallback.
[clinic start generated code]*/

static PyObject *
_urlparse_quote_from_bytes_impl(PyObject *module, PyObject *bs,
                                PyObject *safe)
/*[clinic end generated code: output=3720c7b33a7c4b90 input=1b10a9fe36d51c2b]*/
{
    /* Let Python handle subclasses and arbitrary iterables of safe bytes. */
    if (!(PyUnicode_CheckExact(safe) || PyBytes_CheckExact(safe))) {
        Py_RETURN_NOTIMPLEMENTED;
    }
    if (PyBytes_CheckExact(bs)) {
        return quote_bytes(bs, safe);
    }
    if (PyByteArray_CheckExact(bs)) {
        /* Both passes must see the same bytes, even with concurrent writes. */
        PyObject *snapshot = PyBytes_FromObject(bs);
        if (snapshot == NULL) {
            return NULL;
        }
        PyObject *result = quote_bytes(snapshot, safe);
        Py_DECREF(snapshot);
        return result;
    }
    Py_RETURN_NOTIMPLEMENTED;
}

/* Exact strings are encoded with the default UTF-8 codec. Bytes are
   already encoded. Do not call arbitrary __str__ methods on a path that
   may still defer the whole operation to Python. */
static inline const unsigned char *
form_field_data(PyObject *field, Py_ssize_t *len)
{
    if (PyBytes_CheckExact(field)) {
        *len = PyBytes_GET_SIZE(field);
        return (const unsigned char *)PyBytes_AS_STRING(field);
    }
    if (PyUnicode_CheckExact(field)) {
        return (const unsigned char *)PyUnicode_AsUTF8AndSize(field, len);
    }
    return NULL;
}

/*[clinic input]
_urlparse.quote_plus
    string: object
    safe: object
    /

Quote a form field, writing spaces as plus signs.
[clinic start generated code]*/

static PyObject *
_urlparse_quote_plus_impl(PyObject *module, PyObject *string, PyObject *safe)
/*[clinic end generated code: output=850753cf11328e32 input=5ec6409481d83892]*/
{
    if (!PyUnicode_CheckExact(safe) && !PyBytes_CheckExact(safe)) {
        Py_RETURN_NOTIMPLEMENTED;
    }
    Py_ssize_t len;
    const unsigned char *src = form_field_data(string, &len);
    if (src == NULL) {
        return PyErr_Occurred() ? NULL : Py_NewRef(Py_NotImplemented);
    }
    return quote_data(src, len, safe, 1);
}

/* Append a field to the ASCII query without building a temporary str. */
static int
write_form_field(PyUnicodeWriter *writer, const unsigned char *src,
                 Py_ssize_t len, const unsigned char *allowed)
{
    if (len <= SHORT_FIELD) {
        Py_UCS1 buf[3 * SHORT_FIELD];
        Py_UCS1 *end = write_quoted(buf, src, len, allowed, 1);
        return PyUnicodeWriter_WriteASCII(writer, (const char *)buf, end - buf);
    }
    Py_ssize_t escaped = count_escapes(src, len, allowed);
    if (escaped == 0 && !memchr(src, ' ', len)) {
        return PyUnicodeWriter_WriteASCII(writer, (const char *)src, len);
    }
    if (escaped > (PY_SSIZE_T_MAX - len) / 2) {
        PyErr_NoMemory();
        return -1;
    }
    Py_ssize_t size = len + 2 * escaped;
    _PyUnicodeWriter *w = (_PyUnicodeWriter *)writer;
    if (_PyUnicodeWriter_Prepare(w, size, 127) < 0) {
        return -1;
    }
    assert(w->kind == PyUnicode_1BYTE_KIND);
    Py_UCS1 *out = (Py_UCS1 *)w->data + w->pos;
    Py_UCS1 *end = write_quoted(out, src, len, allowed, 1);
    (void)end;
    assert(end == out + size);
    w->pos += size;
    return 0;
}

/* Decimal digits and '-' are unreserved. Compact integers have a spare
   sign bit, so their magnitude fits even for the most negative value. */
static int
write_form_int(PyUnicodeWriter *writer, PyLongObject *field)
{
    if (!_PyLong_IsCompact(field)) {
        return PyUnicodeWriter_WriteStr(writer, (PyObject *)field);
    }
    Py_ssize_t value = _PyLong_CompactValue(field);
    size_t magnitude = value < 0 ? -value : value;
    char digits[3 * sizeof(value) + 1];
    char *end = digits + sizeof(digits);
    char *p = end;
    do {
        *--p = '0' + magnitude % 10;
        magnitude /= 10;
    } while (magnitude);
    if (value < 0) {
        *--p = '-';
    }
    return PyUnicodeWriter_WriteASCII(writer, p, end - p);
}

/*[clinic input]
_urlparse.urlencode
    query: object
    safe: object
    /

Encode ordered pairs of scalar form fields.
[clinic start generated code]*/

static PyObject *
_urlparse_urlencode_impl(PyObject *module, PyObject *query, PyObject *safe)
/*[clinic end generated code: output=cf3503d88d4121ea input=43135894a7e797d1]*/
{
    if (!PyUnicode_CheckExact(safe) && !PyBytes_CheckExact(safe)) {
        Py_RETURN_NOTIMPLEMENTED;
    }
    /* Never hold borrowed references into a caller-owned mutable container. */
    PyObject *pairs;
    if (PyList_CheckExact(query)) {
        pairs = PyList_AsTuple(query);
    }
    else if (PyTuple_CheckExact(query)) {
        pairs = Py_NewRef(query);
    }
    else if (PyDict_CheckExact(query)) {
        pairs = PyDict_Items(query);
    }
    else {
        Py_RETURN_NOTIMPLEMENTED;
    }
    if (pairs == NULL) {
        return NULL;
    }

    PyUnicodeWriter *writer = PyUnicodeWriter_Create(0);
    if (writer == NULL) {
        Py_DECREF(pairs);
        return NULL;
    }
    unsigned char allowed[256];
    init_allowed(allowed, safe, 1);
    PyObject *result = NULL;
    Py_ssize_t n = PySequence_Fast_GET_SIZE(pairs);
    for (Py_ssize_t i = 0; i < n; i++) {
        PyObject *pair = PySequence_Fast_GET_ITEM(pairs, i);
        if (!PyTuple_CheckExact(pair) || PyTuple_GET_SIZE(pair) != 2) {
            result = Py_NewRef(Py_NotImplemented);
            goto done;
        }
        for (int j = 0; j < 2; j++) {
            PyObject *field = PyTuple_GET_ITEM(pair, j);
            if ((i || j) && PyUnicodeWriter_WriteChar(writer, j ? '=' : '&') < 0) {
                goto done;
            }
            if (j && i == n - 1) {
                /* No further growth after the final value. */
                ((_PyUnicodeWriter *)writer)->overallocate = 0;
            }
            if (PyLong_CheckExact(field)) {
                if (write_form_int(writer, (PyLongObject *)field) < 0) {
                    goto done;
                }
                continue;
            }
            Py_ssize_t len;
            const unsigned char *src = form_field_data(field, &len);
            if (src == NULL) {
                if (!PyErr_Occurred()) {
                    result = Py_NewRef(Py_NotImplemented);
                }
                goto done;
            }
            if (write_form_field(writer, src, len, allowed) < 0) {
                goto done;
            }
        }
    }
    Py_DECREF(pairs);
    return PyUnicodeWriter_Finish(writer);

done:
    Py_DECREF(pairs);
    PyUnicodeWriter_Discard(writer);
    return result;
}

/* Decode only complete %HH triplets. In particular, a malformed escape
   must not consume a following '%' that starts a valid escape. */
static PyObject *
decode_escapes(const char *src, Py_ssize_t size, int plus, int text)
{
    PyBytesWriter *writer = PyBytesWriter_Create(size);
    if (writer == NULL) {
        return NULL;
    }
    char *start = PyBytesWriter_GetData(writer);
    char *out = start;
    for (Py_ssize_t i = 0; i < size; i++) {
        unsigned char c = src[i];
        if (c == '%' && size - i >= 3) {
            unsigned int hi = _PyLong_DigitValue[(unsigned char)src[i+1]];
            unsigned int lo = _PyLong_DigitValue[(unsigned char)src[i+2]];
            if ((hi | lo) < 16) {
                *out++ = (char)((hi << 4) | lo);
                i += 2;
                continue;
            }
        }
        *out++ = (plus && c == '+') ? ' ' : (char)c;
    }
    if (!text) {
        return PyBytesWriter_FinishWithPointer(writer, out);
    }
    PyObject *result = PyUnicode_DecodeUTF8(start, out - start, "replace");
    PyBytesWriter_Discard(writer);
    return result;
}

/*[clinic input]
_urlparse.unquote_to_bytes
    string: object
    /

Decode percent escapes without splitting the input into substrings.
[clinic start generated code]*/

static PyObject *
_urlparse_unquote_to_bytes(PyObject *module, PyObject *string)
/*[clinic end generated code: output=f445068a0c6cec3b input=80c279ed2706e0ee]*/
{
    PyObject *bytes;
    if (PyUnicode_CheckExact(string)) {
        bytes = PyUnicode_AsUTF8String(string);
    }
    else if (PyBytes_CheckExact(string)) {
        bytes = Py_NewRef(string);
    }
    else {
        Py_RETURN_NOTIMPLEMENTED;
    }
    if (bytes == NULL) {
        return NULL;
    }
    const char *src = PyBytes_AS_STRING(bytes);
    Py_ssize_t size = PyBytes_GET_SIZE(bytes);
    if (!memchr(src, '%', size)) {
        return bytes;
    }
    PyObject *result = decode_escapes(src, size, 0, 0);
    Py_DECREF(bytes);
    return result;
}

/* Unescaped non-ASCII runs must be kept separate from decoded bytes.
   Leave those strings and non-default codecs to urllib.parse. */
static int
default_decoding(PyObject *encoding, PyObject *errors)
{
    return PyUnicode_CheckExact(encoding) && PyUnicode_EqualToUTF8(encoding, "utf-8")
        && PyUnicode_CheckExact(errors) && PyUnicode_EqualToUTF8(errors, "replace");
}

/*[clinic input]
_urlparse.unquote_plus
    string: object
    encoding: object
    errors: object
    /

Decode an ASCII form field with the default UTF-8 settings.
[clinic start generated code]*/

static PyObject *
_urlparse_unquote_plus_impl(PyObject *module, PyObject *string,
                            PyObject *encoding, PyObject *errors)
/*[clinic end generated code: output=c3079dbf6f0818ea input=0891f771d182aace]*/
{
    if (!PyUnicode_CheckExact(string) || !PyUnicode_IS_ASCII(string) ||
        !default_decoding(encoding, errors)) {
        Py_RETURN_NOTIMPLEMENTED;
    }
    const char *src = (const char *)PyUnicode_1BYTE_DATA(string);
    Py_ssize_t size = PyUnicode_GET_LENGTH(string);
    if (!memchr(src, '%', size) && !memchr(src, '+', size)) {
        return Py_NewRef(string);
    }
    return decode_escapes(src, size, 1, 1);
}

static PyObject *
decode_field(const char *src, Py_ssize_t size, int text)
{
    if (memchr(src, '%', size) || memchr(src, '+', size)) {
        return decode_escapes(src, size, 1, text);
    }
    return text ? PyUnicode_DecodeASCII(src, size, NULL)
                : PyBytes_FromStringAndSize(src, size);
}

/* The output dict contains only exact str or bytes keys and private lists. */
static int
add_field(PyObject *result, PyObject *key, PyObject *value, int grouped)
{
    if (!grouped) {
        PyObject *pair = PyTuple_Pack(2, key, value);
        if (pair == NULL) {
            return -1;
        }
        int rc = PyList_Append(result, pair);
        Py_DECREF(pair);
        return rc;
    }
    PyObject *values;
    int found = PyDict_GetItemRef(result, key, &values);
    if (found < 0) {
        return -1;
    }
    if (!found) {
        values = PyList_New(0);
        if (values == NULL || PyDict_SetItem(result, key, values) < 0) {
            Py_XDECREF(values);
            return -1;
        }
    }
    int rc = PyList_Append(values, value);
    Py_DECREF(values);
    return rc;
}

/*[clinic input]
_urlparse.parse_query
    qs: object
    keep_blank: object
    encoding: object
    errors: object
    separator: object
    grouped: bool
    /

Parse simple query strings into pairs or directly into grouped values.
[clinic start generated code]*/

static PyObject *
_urlparse_parse_query_impl(PyObject *module, PyObject *qs,
                           PyObject *keep_blank, PyObject *encoding,
                           PyObject *errors, PyObject *separator,
                           int grouped)
/*[clinic end generated code: output=0669fe32dc927fe2 input=34d31bc56e9c3f1c]*/
{
    if (!PyBool_Check(keep_blank) || !PyUnicode_CheckExact(separator)
        || !PyUnicode_EqualToUTF8(separator, "&")) {
        Py_RETURN_NOTIMPLEMENTED;
    }
    const char *src;
    Py_ssize_t size;
    int text = PyUnicode_CheckExact(qs);
    if (text && PyUnicode_IS_ASCII(qs) && default_decoding(encoding, errors)) {
        src = (const char *)PyUnicode_1BYTE_DATA(qs);
        size = PyUnicode_GET_LENGTH(qs);
    }
    else if (PyBytes_CheckExact(qs)) {
        src = PyBytes_AS_STRING(qs);
        size = PyBytes_GET_SIZE(qs);
    }
    else {
        Py_RETURN_NOTIMPLEMENTED;
    }

    PyObject *result = grouped ? PyDict_New() : PyList_New(0);
    if (result == NULL) {
        return NULL;
    }
    const char *end = src + size;
    while (src < end) {
        const char *stop = memchr(src, '&', end - src);
        if (!stop) {
            stop = end;
        }
        const char *eq = memchr(src, '=', stop - src);
        const char *value_start = eq ? eq + 1 : stop;
        if (value_start < stop || (keep_blank == Py_True && src != stop)) {
            PyObject *key = decode_field(src, (eq ? eq : stop) - src, text);
            if (key == NULL) {
                Py_DECREF(result);
                return NULL;
            }
            PyObject *value = decode_field(value_start, stop - value_start, text);
            if (value == NULL || add_field(result, key, value, grouped) < 0) {
                Py_DECREF(key);
                Py_XDECREF(value);
                Py_DECREF(result);
                return NULL;
            }
            Py_DECREF(key);
            Py_DECREF(value);
        }
        if (stop == end) {
            break;
        }
        src = stop + 1;
    }
    return result;
}

/*[clinic input]
_urlparse.split
    url: object
    scheme: object
    allow_fragments: object
    /

Split a simple ASCII URL while preserving absent and empty components.
[clinic start generated code]*/

static PyObject *
_urlparse_split_impl(PyObject *module, PyObject *url, PyObject *scheme,
                     PyObject *allow_fragments)
/*[clinic end generated code: output=509279bf1233724e input=ed69bc3a8a21a936]*/
{
    /* Keep control removal, bracketed host validation and Unicode netloc
       checks in one place in urllib.parse. */
    if (!PyUnicode_CheckExact(url) || !PyUnicode_IS_ASCII(url)
        || !PyBool_Check(allow_fragments)
        || (scheme != Py_None &&
            (!PyUnicode_CheckExact(scheme) || PyUnicode_GET_LENGTH(scheme)))) {
        Py_RETURN_NOTIMPLEMENTED;
    }
    const Py_UCS1 *s = PyUnicode_1BYTE_DATA(url);
    Py_ssize_t n = PyUnicode_GET_LENGTH(url);
    if ((n && s[0] <= ' ') || memchr(s, '\t', n) || memchr(s, '\r', n)
        || memchr(s, '\n', n)) {
        Py_RETURN_NOTIMPLEMENTED;
    }

    Py_ssize_t pos = 0;
    int needs_lower = 0;
    if (n && Py_ISALPHA(s[0])) {
        Py_ssize_t i = 0;
        while (i < n && (Py_ISALNUM(s[i]) || s[i] == '+'
                         || s[i] == '-' || s[i] == '.')) {
            needs_lower |= Py_ISUPPER(s[i]);
            i++;
        }
        if (i < n && s[i] == ':') {
            pos = i + 1;
        }
    }
    Py_ssize_t scheme_end = pos - 1;
    Py_ssize_t host = -1;
    if (n - pos >= 2 && s[pos] == '/' && s[pos + 1] == '/') {
        pos += 2;
        host = pos;
        while (pos < n && s[pos] != '/' && s[pos] != '?' && s[pos] != '#') {
            if (s[pos] == '[' || s[pos] == ']') {
                Py_RETURN_NOTIMPLEMENTED;
            }
            pos++;
        }
    }

    const Py_UCS1 *fragment = allow_fragments == Py_True
        ? memchr(s + pos, '#', n - pos) : NULL;
    Py_ssize_t end = fragment ? fragment - s : n;
    const Py_UCS1 *query = memchr(s + pos, '?', end - pos);

    PyObject *scheme_obj = scheme_end < 0 ? Py_NewRef(scheme)
        : PyUnicode_Substring(url, 0, scheme_end);
    if (!scheme_obj) {
        return NULL;
    }
    if (scheme_end >= 0 && needs_lower) {
        Py_SETREF(scheme_obj, PyObject_CallMethod(scheme_obj, "lower", NULL));
        if (!scheme_obj) {
            return NULL;
        }
    }
    PyObject *result = PyTuple_New(5);
    if (!result) {
        Py_DECREF(scheme_obj);
        return NULL;
    }
    PyTuple_SET_ITEM(result, 0, scheme_obj);
    /* A negative start denotes a missing component, distinct from "". */
    Py_ssize_t starts[] = {host, pos, query ? query - s + 1 : -1,
                           fragment ? end + 1 : -1};
    Py_ssize_t ends[] = {pos, query ? query - s : end, end, n};
    for (int i = 0; i < 4; i++) {
        PyObject *part = starts[i] < 0 ? Py_NewRef(Py_None)
            : PyUnicode_Substring(url, starts[i], ends[i]);
        if (!part) {
            Py_DECREF(result);
            return NULL;
        }
        PyTuple_SET_ITEM(result, i + 1, part);
    }
    return result;
}

/* Use the output buffer as a stack of slash-terminated segments. Each
   byte can be removed at most once, even for long runs of "..". */
static char *
join_segments(char *start, char *out, const char *s, Py_ssize_t n,
              int base, int absolute)
{
    const char *end = s + n;
    int first = 1;
    for (;;) {
        const char *slash = memchr(s, '/', end - s);
        if (base && !slash && s != end) {
            return out;  /* Discard the base filename. */
        }
        Py_ssize_t len = slash ? slash - s : end - s;
        if (len == 2 && s[0] == '.' && s[1] == '.') {
            if (out > start) {
                out--;
                while (out > start && out[-1] != '/') {
                    out--;
                }
            }
        }
        else if (len == 1 && s[0] == '.') {
            /* Keep the previous segment's trailing slash. */
        }
        else if (len || absolute || (base && first) || (!base && !slash)) {
            /* Only relative joins filter empty interior segments. */
            memcpy(out, s, len);
            out += len;
            *out++ = '/';
            if (!base && !slash) {
                out--;  /* The last normal segment has no extra slash. */
            }
        }
        if (!slash) {
            return out;
        }
        s = slash + 1;
        first = 0;
    }
}

/*[clinic input]
_urlparse.join_path
    base: object
    path: object
    /

Resolve ASCII path segments for urljoin after scheme and host handling.
[clinic start generated code]*/

static PyObject *
_urlparse_join_path_impl(PyObject *module, PyObject *base, PyObject *path)
/*[clinic end generated code: output=3ed60e5b14822b7a input=831d45dc86ab666d]*/
{
    if (!PyUnicode_CheckExact(base) || !PyUnicode_IS_ASCII(base)
        || !PyUnicode_CheckExact(path) || !PyUnicode_IS_ASCII(path)
        || PyUnicode_GET_LENGTH(path) == 0) {
        Py_RETURN_NOTIMPLEMENTED;
    }
    const char *s = (const char *)PyUnicode_1BYTE_DATA(path);
    int absolute = s[0] == '/';
    Py_ssize_t m = absolute ? 0 : PyUnicode_GET_LENGTH(base);
    Py_ssize_t n = PyUnicode_GET_LENGTH(path);
    if (m > PY_SSIZE_T_MAX - n - 2) {
        return PyErr_NoMemory();
    }
    char *start = PyMem_Malloc(m + n + 2);
    if (!start) {
        return PyErr_NoMemory();
    }
    char *out = start;
    if (!absolute) {
        out = join_segments(start, out, (const char *)PyUnicode_1BYTE_DATA(base),
                            m, 1, 0);
    }
    out = join_segments(start, out, s, n, 0, absolute);
    if (out == start) {
        *out++ = '/';
    }
    PyObject *result = PyUnicode_DecodeASCII(start, out - start, NULL);
    PyMem_Free(start);
    return result;
}

/*[clinic input]
_urlparse.parse_http_list
    s: object
    /

Split a list of HTTP header values, respecting quoted commas.
[clinic start generated code]*/

static PyObject *
_urlparse_parse_http_list(PyObject *module, PyObject *s)
/*[clinic end generated code: output=f1688a94c830fdb7 input=41a60d4f3efa188d]*/
{
    if (!PyUnicode_CheckExact(s)) {
        Py_RETURN_NOTIMPLEMENTED;
    }
    PyObject *result = PyList_New(0);
    if (!result) {
        return NULL;
    }
    int kind = PyUnicode_KIND(s);
    const void *data = PyUnicode_DATA(s);
    Py_ssize_t n = PyUnicode_GET_LENGTH(s);
    Py_ssize_t start = 0;
    int quoted = 0;
    PyUnicodeWriter *writer = NULL;
    for (Py_ssize_t i = 0; i <= n; i++) {
        if (i < n) {
            Py_UCS4 c = PyUnicode_READ(kind, data, i);
            if (c == '"') {
                quoted = !quoted;
            }
            if (quoted && c == '\\') {
                /* Only allocate a writer for parts requiring unescaping. */
                if (!writer) {
                    writer = PyUnicodeWriter_Create(i - start);
                }
                if (!writer || PyUnicodeWriter_WriteSubstring(writer, s, start, i) < 0) {
                    goto error;
                }
                start = i + 1;
                if (start < n) {
                    i++;  /* The escaped character is part of the next span. */
                }
                continue;
            }
            if (quoted || c != ',') {
                continue;
            }
        }
        else if (start == n && !writer) {
            break;  /* A final comma adds no trailing field. */
        }
        PyObject *item;
        if (writer) {
            if (PyUnicodeWriter_WriteSubstring(writer, s, start, i) < 0) {
                goto error;
            }
            item = PyUnicodeWriter_Finish(writer);
            writer = NULL;
            if (item) {
                Py_SETREF(item, PyObject_CallMethod(item, "strip", NULL));
            }
        }
        else {
            Py_ssize_t stop = i;
            while (start < stop && Py_UNICODE_ISSPACE(PyUnicode_READ(kind, data, start))) {
                start++;
            }
            while (stop > start && Py_UNICODE_ISSPACE(PyUnicode_READ(kind, data, stop - 1))) {
                stop--;
            }
            item = PyUnicode_Substring(s, start, stop);
        }
        if (!item || PyList_Append(result, item) < 0) {
            Py_XDECREF(item);
            goto error;
        }
        Py_DECREF(item);
        start = i + 1;
    }
    return result;

error:
    if (writer) {
        PyUnicodeWriter_Discard(writer);
    }
    Py_DECREF(result);
    return NULL;
}

static PyMethodDef urlparse_methods[] = {
    _URLPARSE_QUOTE_FROM_BYTES_METHODDEF
    _URLPARSE_QUOTE_PLUS_METHODDEF
    _URLPARSE_URLENCODE_METHODDEF
    _URLPARSE_UNQUOTE_TO_BYTES_METHODDEF
    _URLPARSE_UNQUOTE_PLUS_METHODDEF
    _URLPARSE_PARSE_QUERY_METHODDEF
    _URLPARSE_SPLIT_METHODDEF
    _URLPARSE_JOIN_PATH_METHODDEF
    _URLPARSE_PARSE_HTTP_LIST_METHODDEF
    {NULL, NULL, 0, NULL}
};

static PyModuleDef_Slot urlparse_slots[] = {
    _Py_ABI_SLOT,
    {Py_mod_multiple_interpreters, Py_MOD_PER_INTERPRETER_GIL_SUPPORTED},
    {Py_mod_gil, Py_MOD_GIL_NOT_USED},
    {0, NULL}
};

static struct PyModuleDef urlparse_module = {
    PyModuleDef_HEAD_INIT,
    .m_name = "_urlparse",
    .m_methods = urlparse_methods,
    .m_slots = urlparse_slots,
};

PyMODINIT_FUNC
PyInit__urlparse(void)
{
    return PyModuleDef_Init(&urlparse_module);
}
