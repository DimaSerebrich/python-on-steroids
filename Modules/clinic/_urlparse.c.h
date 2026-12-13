/*[clinic input]
preserve
[clinic start generated code]*/

#include "pycore_modsupport.h"    // _PyArg_CheckPositional()

PyDoc_STRVAR(_urlparse_quote_from_bytes__doc__,
"quote_from_bytes($module, bs, safe, /)\n"
"--\n"
"\n"
"Percent-encode bytes or return NotImplemented for the Python fallback.");

#define _URLPARSE_QUOTE_FROM_BYTES_METHODDEF    \
    {"quote_from_bytes", _PyCFunction_CAST(_urlparse_quote_from_bytes), METH_FASTCALL, _urlparse_quote_from_bytes__doc__},

static PyObject *
_urlparse_quote_from_bytes_impl(PyObject *module, PyObject *bs,
                                PyObject *safe);

static PyObject *
_urlparse_quote_from_bytes(PyObject *module, PyObject *const *args, Py_ssize_t nargs)
{
    PyObject *return_value = NULL;
    PyObject *bs;
    PyObject *safe;

    if (!_PyArg_CheckPositional("quote_from_bytes", nargs, 2, 2)) {
        goto exit;
    }
    bs = args[0];
    safe = args[1];
    return_value = _urlparse_quote_from_bytes_impl(module, bs, safe);

exit:
    return return_value;
}

PyDoc_STRVAR(_urlparse_quote_plus__doc__,
"quote_plus($module, string, safe, /)\n"
"--\n"
"\n"
"Quote a form field, writing spaces as plus signs.");

#define _URLPARSE_QUOTE_PLUS_METHODDEF    \
    {"quote_plus", _PyCFunction_CAST(_urlparse_quote_plus), METH_FASTCALL, _urlparse_quote_plus__doc__},

static PyObject *
_urlparse_quote_plus_impl(PyObject *module, PyObject *string, PyObject *safe);

static PyObject *
_urlparse_quote_plus(PyObject *module, PyObject *const *args, Py_ssize_t nargs)
{
    PyObject *return_value = NULL;
    PyObject *string;
    PyObject *safe;

    if (!_PyArg_CheckPositional("quote_plus", nargs, 2, 2)) {
        goto exit;
    }
    string = args[0];
    safe = args[1];
    return_value = _urlparse_quote_plus_impl(module, string, safe);

exit:
    return return_value;
}

PyDoc_STRVAR(_urlparse_urlencode__doc__,
"urlencode($module, query, safe, /)\n"
"--\n"
"\n"
"Encode ordered pairs of scalar form fields.");

#define _URLPARSE_URLENCODE_METHODDEF    \
    {"urlencode", _PyCFunction_CAST(_urlparse_urlencode), METH_FASTCALL, _urlparse_urlencode__doc__},

static PyObject *
_urlparse_urlencode_impl(PyObject *module, PyObject *query, PyObject *safe);

static PyObject *
_urlparse_urlencode(PyObject *module, PyObject *const *args, Py_ssize_t nargs)
{
    PyObject *return_value = NULL;
    PyObject *query;
    PyObject *safe;

    if (!_PyArg_CheckPositional("urlencode", nargs, 2, 2)) {
        goto exit;
    }
    query = args[0];
    safe = args[1];
    return_value = _urlparse_urlencode_impl(module, query, safe);

exit:
    return return_value;
}

PyDoc_STRVAR(_urlparse_unquote_to_bytes__doc__,
"unquote_to_bytes($module, string, /)\n"
"--\n"
"\n"
"Decode percent escapes without splitting the input into substrings.");

#define _URLPARSE_UNQUOTE_TO_BYTES_METHODDEF    \
    {"unquote_to_bytes", (PyCFunction)_urlparse_unquote_to_bytes, METH_O, _urlparse_unquote_to_bytes__doc__},

PyDoc_STRVAR(_urlparse_unquote_plus__doc__,
"unquote_plus($module, string, encoding, errors, /)\n"
"--\n"
"\n"
"Decode an ASCII form field with the default UTF-8 settings.");

#define _URLPARSE_UNQUOTE_PLUS_METHODDEF    \
    {"unquote_plus", _PyCFunction_CAST(_urlparse_unquote_plus), METH_FASTCALL, _urlparse_unquote_plus__doc__},

static PyObject *
_urlparse_unquote_plus_impl(PyObject *module, PyObject *string,
                            PyObject *encoding, PyObject *errors);

static PyObject *
_urlparse_unquote_plus(PyObject *module, PyObject *const *args, Py_ssize_t nargs)
{
    PyObject *return_value = NULL;
    PyObject *string;
    PyObject *encoding;
    PyObject *errors;

    if (!_PyArg_CheckPositional("unquote_plus", nargs, 3, 3)) {
        goto exit;
    }
    string = args[0];
    encoding = args[1];
    errors = args[2];
    return_value = _urlparse_unquote_plus_impl(module, string, encoding, errors);

exit:
    return return_value;
}

PyDoc_STRVAR(_urlparse_parse_query__doc__,
"parse_query($module, qs, keep_blank, encoding, errors, separator,\n"
"            grouped, /)\n"
"--\n"
"\n"
"Parse simple query strings into pairs or directly into grouped values.");

#define _URLPARSE_PARSE_QUERY_METHODDEF    \
    {"parse_query", _PyCFunction_CAST(_urlparse_parse_query), METH_FASTCALL, _urlparse_parse_query__doc__},

static PyObject *
_urlparse_parse_query_impl(PyObject *module, PyObject *qs,
                           PyObject *keep_blank, PyObject *encoding,
                           PyObject *errors, PyObject *separator,
                           int grouped);

static PyObject *
_urlparse_parse_query(PyObject *module, PyObject *const *args, Py_ssize_t nargs)
{
    PyObject *return_value = NULL;
    PyObject *qs;
    PyObject *keep_blank;
    PyObject *encoding;
    PyObject *errors;
    PyObject *separator;
    int grouped;

    if (!_PyArg_CheckPositional("parse_query", nargs, 6, 6)) {
        goto exit;
    }
    qs = args[0];
    keep_blank = args[1];
    encoding = args[2];
    errors = args[3];
    separator = args[4];
    grouped = PyObject_IsTrue(args[5]);
    if (grouped < 0) {
        goto exit;
    }
    return_value = _urlparse_parse_query_impl(module, qs, keep_blank, encoding, errors, separator, grouped);

exit:
    return return_value;
}

PyDoc_STRVAR(_urlparse_split__doc__,
"split($module, url, scheme, allow_fragments, /)\n"
"--\n"
"\n"
"Split a simple ASCII URL while preserving absent and empty components.");

#define _URLPARSE_SPLIT_METHODDEF    \
    {"split", _PyCFunction_CAST(_urlparse_split), METH_FASTCALL, _urlparse_split__doc__},

static PyObject *
_urlparse_split_impl(PyObject *module, PyObject *url, PyObject *scheme,
                     PyObject *allow_fragments);

static PyObject *
_urlparse_split(PyObject *module, PyObject *const *args, Py_ssize_t nargs)
{
    PyObject *return_value = NULL;
    PyObject *url;
    PyObject *scheme;
    PyObject *allow_fragments;

    if (!_PyArg_CheckPositional("split", nargs, 3, 3)) {
        goto exit;
    }
    url = args[0];
    scheme = args[1];
    allow_fragments = args[2];
    return_value = _urlparse_split_impl(module, url, scheme, allow_fragments);

exit:
    return return_value;
}

PyDoc_STRVAR(_urlparse_join_path__doc__,
"join_path($module, base, path, /)\n"
"--\n"
"\n"
"Resolve ASCII path segments for urljoin after scheme and host handling.");

#define _URLPARSE_JOIN_PATH_METHODDEF    \
    {"join_path", _PyCFunction_CAST(_urlparse_join_path), METH_FASTCALL, _urlparse_join_path__doc__},

static PyObject *
_urlparse_join_path_impl(PyObject *module, PyObject *base, PyObject *path);

static PyObject *
_urlparse_join_path(PyObject *module, PyObject *const *args, Py_ssize_t nargs)
{
    PyObject *return_value = NULL;
    PyObject *base;
    PyObject *path;

    if (!_PyArg_CheckPositional("join_path", nargs, 2, 2)) {
        goto exit;
    }
    base = args[0];
    path = args[1];
    return_value = _urlparse_join_path_impl(module, base, path);

exit:
    return return_value;
}

PyDoc_STRVAR(_urlparse_parse_http_list__doc__,
"parse_http_list($module, s, /)\n"
"--\n"
"\n"
"Split a list of HTTP header values, respecting quoted commas.");

#define _URLPARSE_PARSE_HTTP_LIST_METHODDEF    \
    {"parse_http_list", (PyCFunction)_urlparse_parse_http_list, METH_O, _urlparse_parse_http_list__doc__},
/*[clinic end generated code: output=aeac926412fabfcf input=a9049054013a1b77]*/
