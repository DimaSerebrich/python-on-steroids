/* Optional accelerator for html. */
#ifndef Py_BUILD_CORE_BUILTIN
#  define Py_BUILD_CORE_MODULE 1
#endif
#include "Python.h"
#include "pycore_long.h"  // _PyLong_DigitValue
#include "clinic/_html.c.h"

/*[clinic input]
module _html
[clinic start generated code]*/
/*[clinic end generated code: output=da39a3ee5e6b4b0d input=95e66f9a73b6c8ba]*/

/* Replacements are ASCII, so the widest character in the input always
   determines the width of the output as well. */
static inline const char *
replacement(Py_UCS4 ch, int quote, int *size)
{
    switch (ch) {
        case '&': *size = 5; return "&amp;";
        case '<': *size = 4; return "&lt;";
        case '>': *size = 4; return "&gt;";
        case '"':
            if (quote) {
                *size = 6;
                return "&quot;";
            }
            break;
        case '\'':
            if (quote) {
                *size = 6;
                return "&#x27;";
            }
            break;
    }
    return NULL;
}

/* Merge the positions of the next special characters and copy long
   stretches of plain text in one operation. Switch to the dense scan if
   several replacements occur near the beginning. */
static PyObject *
escape_long(PyObject *s, int quotes)
{
    const char *chars = "&<>\"'";
    const int count = quotes ? 5 : 3;
    const Py_ssize_t n = PyUnicode_GET_LENGTH(s);
    Py_ssize_t next[5];
    for (int j = 0; j < count; j++) {
        next[j] = PyUnicode_FindChar(s, chars[j], 0, n, 1);
    }
    PyUnicodeWriter *writer = NULL;
    Py_ssize_t start = 0;
    for (Py_ssize_t i = 0; ; i++) {
        int first = -1;
        for (int j = 0; j < count; j++) {
            if (next[j] >= 0 && (first < 0 || next[j] < next[first])) {
                first = j;
            }
        }
        if (first < 0) {
            break;
        }
        Py_ssize_t pos = next[first];
        if (i >= 3 && i > pos / 32) {
            PyUnicodeWriter_Discard(writer);
            Py_RETURN_NOTIMPLEMENTED;
        }
        if (writer == NULL) {
            writer = PyUnicodeWriter_Create(0);
            if (writer == NULL) {
                return NULL;
            }
        }
        int size;
        const char *entity = replacement(chars[first], quotes, &size);
        assert(entity != NULL);
        if (PyUnicodeWriter_WriteSubstring(writer, s, start, pos) < 0 ||
            PyUnicodeWriter_WriteASCII(writer, entity, size) < 0) {
            goto error;
        }
        start = pos + 1;
        next[first] = PyUnicode_FindChar(s, chars[first], start, n, 1);
    }
    if (writer == NULL) {
        return Py_NewRef(s);
    }
    if (PyUnicodeWriter_WriteSubstring(writer, s, start, n) < 0) {
        goto error;
    }
    return PyUnicodeWriter_Finish(writer);

error:
    PyUnicodeWriter_Discard(writer);
    return NULL;
}

/*[clinic input]
_html.escape
    s: object
    quote: object
    /

Escape HTML characters in a plain string.
[clinic start generated code]*/

static PyObject *
_html_escape_impl(PyObject *module, PyObject *s, PyObject *quote)
/*[clinic end generated code: output=6d6ac54c5f1d36d5 input=b163c0660e6f8607]*/
{
    if (!PyUnicode_CheckExact(s) || !PyBool_Check(quote)) {
        Py_RETURN_NOTIMPLEMENTED;
    }
    const int kind = PyUnicode_KIND(s);
    const void *src = PyUnicode_DATA(s);
    const Py_ssize_t n = PyUnicode_GET_LENGTH(s);
    const int quotes = quote == Py_True;
    if (n >= 256) {
        PyObject *result = escape_long(s, quotes);
        if (result != Py_NotImplemented) {
            return result;
        }
        Py_DECREF(result);
    }
    Py_ssize_t length = n;
    for (Py_ssize_t i = 0; i < n; i++) {
        int size;
        if (replacement(PyUnicode_READ(kind, src, i), quotes, &size)) {
            if (length > PY_SSIZE_T_MAX - (size - 1)) {
                return PyErr_NoMemory();
            }
            length += size - 1;
        }
    }
    if (length == n) {
        return Py_NewRef(s);
    }
    PyObject *result = PyUnicode_New(length, PyUnicode_MAX_CHAR_VALUE(s));
    if (result == NULL) {
        return NULL;
    }
    void *dest = PyUnicode_DATA(result);
    Py_ssize_t pos = 0;
    for (Py_ssize_t i = 0; i < n; i++) {
        Py_UCS4 ch = PyUnicode_READ(kind, src, i);
        int size;
        const char *entity = replacement(ch, quotes, &size);
        if (entity == NULL) {
            PyUnicode_WRITE(kind, dest, pos, ch);
            pos++;
        }
        else {
            for (int j = 0; j < size; j++) {
                PyUnicode_WRITE(kind, dest, pos, entity[j]);
                pos++;
            }
        }
    }
    assert(pos == length);
    return result;
}

/* Match the named alternative of html._charref. Its 32-character limit
   excludes the optional trailing semicolon. */
static int
named_reference(PyObject *s, Py_ssize_t start, Py_ssize_t *end,
                PyObject *names, PyObject **value)
{
    Py_ssize_t n = PyUnicode_GET_LENGTH(s);
    int kind = PyUnicode_KIND(s);
    const void *data = PyUnicode_DATA(s);
    Py_ssize_t pos = start;
    while (pos < n && pos - start < 32) {
        Py_UCS4 c = PyUnicode_READ(kind, data, pos);
        if (c == '\t' || c == '\n' || c == '\f' || c == ' ' ||
            c == '<' || c == '&' || c == '#' || c == ';') {
            break;
        }
        pos++;
    }
    if (pos > start && pos < n && PyUnicode_READ(kind, data, pos) == ';') {
        pos++;
    }
    /* A legacy name can match a prefix of a longer, unknown name. */
    Py_ssize_t min_length = pos - start == 1 ? 1 : 2;
    while (pos - start >= min_length) {
        PyObject *key = PyUnicode_Substring(s, start, pos);
        if (key == NULL) {
            return -1;
        }
        int found = PyDict_GetItemRef(names, key, value);
        Py_DECREF(key);
        if (found != 0) {
            *end = pos;
            return found;
        }
        pos--;
    }
    return 0;
}

/* Handle ordinary Unicode scalars here. Python owns the HTML5 tables for
   control characters, invalid code points and very long numeric references. */
static int
numeric_reference(PyObject *s, Py_ssize_t pos, Py_ssize_t *end, Py_UCS4 *ch)
{
    const Py_ssize_t n = PyUnicode_GET_LENGTH(s);
    const int kind = PyUnicode_KIND(s);
    const void *data = PyUnicode_DATA(s);
    unsigned int base = 10;
    if (pos < n) {
        Py_UCS4 c = PyUnicode_READ(kind, data, pos);
        if (c == 'x' || c == 'X') {
            base = 16;
            pos++;
        }
    }
    Py_ssize_t first = pos;
    Py_UCS4 value = 0;
    while (pos < n) {
        Py_UCS4 c = PyUnicode_READ(kind, data, pos);
        if (c >= 128 || _PyLong_DigitValue[c] >= base) {
            break;
        }
        if (pos - first == 7) {
            return -1;
        }
        value = value * base + _PyLong_DigitValue[c];
        pos++;
    }
    if (pos == first) {
        return 0;
    }
    if (value < 32 || (value >= 127 && value < 160) ||
        (value >= 0xd800 && value <= 0xdfff) ||
        (value >= 0xfdd0 && value <= 0xfdef) ||
        (value & 0xffff) >= 0xfffe || value > 0x10ffff) {
        return -1;
    }
    *ch = value;
    *end = pos + (pos < n && PyUnicode_READ(kind, data, pos) == ';');
    return 1;
}

/*[clinic input]
_html.unescape
    s: object
    names: object
    /

Expand HTML character references without constructing regex matches.
[clinic start generated code]*/

static PyObject *
_html_unescape_impl(PyObject *module, PyObject *s, PyObject *names)
/*[clinic end generated code: output=24240d9c40402f49 input=8c354ba44be22908]*/
{
    if (!PyUnicode_CheckExact(s) || !PyDict_CheckExact(names)) {
        Py_RETURN_NOTIMPLEMENTED;
    }
    const Py_ssize_t n = PyUnicode_GET_LENGTH(s);
    PyUnicodeWriter *writer = PyUnicodeWriter_Create(0);
    if (writer == NULL) {
        return NULL;
    }
    Py_ssize_t start = 0;
    Py_ssize_t pos = 0;
    while (pos < n) {
        Py_ssize_t amp = PyUnicode_FindChar(s, '&', pos, n, 1);
        if (amp < 0 || amp == n - 1) {
            break;
        }
        pos = amp + 1;
        PyObject *name = NULL;
        Py_UCS4 ch = 0;
        if (PyUnicode_READ_CHAR(s, pos) == '#') {
            int found = numeric_reference(s, pos + 1, &pos, &ch);
            if (found < 0) {
                goto fallback;
            }
            if (!found) {
                continue;
            }
        }
        else {
            int found = named_reference(s, pos, &pos, names, &name);
            if (found < 0) {
                goto error;
            }
            if (!found) {
                continue;
            }
            if (!PyUnicode_CheckExact(name)) {
                Py_DECREF(name);
                goto fallback;
            }
        }
        int rc = PyUnicodeWriter_WriteSubstring(writer, s, start, amp);
        if (rc == 0) {
            rc = name ? PyUnicodeWriter_WriteStr(writer, name)
                      : PyUnicodeWriter_WriteChar(writer, ch);
        }
        Py_XDECREF(name);
        if (rc < 0) {
            goto error;
        }
        start = pos;
    }
    if (PyUnicodeWriter_WriteSubstring(writer, s, start, n) < 0) {
        goto error;
    }
    return PyUnicodeWriter_Finish(writer);

fallback:
    PyUnicodeWriter_Discard(writer);
    Py_RETURN_NOTIMPLEMENTED;
error:
    PyUnicodeWriter_Discard(writer);
    return NULL;
}

static PyMethodDef html_methods[] = {
    _HTML_ESCAPE_METHODDEF
    _HTML_UNESCAPE_METHODDEF
    {NULL, NULL, 0, NULL}
};

static PyModuleDef_Slot html_slots[] = {
    _Py_ABI_SLOT,
    {Py_mod_multiple_interpreters, Py_MOD_PER_INTERPRETER_GIL_SUPPORTED},
    {Py_mod_gil, Py_MOD_GIL_NOT_USED},
    {0, NULL}
};

static struct PyModuleDef html_module = {
    PyModuleDef_HEAD_INIT,
    .m_name = "_html",
    .m_methods = html_methods,
    .m_slots = html_slots,
};

PyMODINIT_FUNC
PyInit__html(void)
{
    return PyModuleDef_Init(&html_module);
}
