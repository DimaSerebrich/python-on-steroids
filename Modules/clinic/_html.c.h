/*[clinic input]
preserve
[clinic start generated code]*/

#include "pycore_modsupport.h"    // _PyArg_CheckPositional()

PyDoc_STRVAR(_html_escape__doc__,
"escape($module, s, quote, /)\n"
"--\n"
"\n"
"Escape HTML characters in a plain string.");

#define _HTML_ESCAPE_METHODDEF    \
    {"escape", _PyCFunction_CAST(_html_escape), METH_FASTCALL, _html_escape__doc__},

static PyObject *
_html_escape_impl(PyObject *module, PyObject *s, PyObject *quote);

static PyObject *
_html_escape(PyObject *module, PyObject *const *args, Py_ssize_t nargs)
{
    PyObject *return_value = NULL;
    PyObject *s;
    PyObject *quote;

    if (!_PyArg_CheckPositional("escape", nargs, 2, 2)) {
        goto exit;
    }
    s = args[0];
    quote = args[1];
    return_value = _html_escape_impl(module, s, quote);

exit:
    return return_value;
}

PyDoc_STRVAR(_html_unescape__doc__,
"unescape($module, s, names, /)\n"
"--\n"
"\n"
"Expand HTML character references without constructing regex matches.");

#define _HTML_UNESCAPE_METHODDEF    \
    {"unescape", _PyCFunction_CAST(_html_unescape), METH_FASTCALL, _html_unescape__doc__},

static PyObject *
_html_unescape_impl(PyObject *module, PyObject *s, PyObject *names);

static PyObject *
_html_unescape(PyObject *module, PyObject *const *args, Py_ssize_t nargs)
{
    PyObject *return_value = NULL;
    PyObject *s;
    PyObject *names;

    if (!_PyArg_CheckPositional("unescape", nargs, 2, 2)) {
        goto exit;
    }
    s = args[0];
    names = args[1];
    return_value = _html_unescape_impl(module, s, names);

exit:
    return return_value;
}
/*[clinic end generated code: output=f32cced34d33ab58 input=a9049054013a1b77]*/
