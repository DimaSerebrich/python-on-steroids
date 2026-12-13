/*[clinic input]
preserve
[clinic start generated code]*/

#include "pycore_modsupport.h"    // _PyArg_CheckPositional()

PyDoc_STRVAR(_dataclasses_asdict_inner__doc__,
"asdict_inner($module, obj, fields, recurse, /)\n"
"--\n"
"\n"
"Copy dataclass fields or a built-in container for asdict().");

#define _DATACLASSES_ASDICT_INNER_METHODDEF    \
    {"asdict_inner", _PyCFunction_CAST(_dataclasses_asdict_inner), METH_FASTCALL, _dataclasses_asdict_inner__doc__},

static PyObject *
_dataclasses_asdict_inner_impl(PyObject *module, PyObject *obj,
                               PyObject *fields, PyObject *recurse);

static PyObject *
_dataclasses_asdict_inner(PyObject *module, PyObject *const *args, Py_ssize_t nargs)
{
    PyObject *return_value = NULL;
    PyObject *obj;
    PyObject *fields;
    PyObject *recurse;

    if (!_PyArg_CheckPositional("asdict_inner", nargs, 3, 3)) {
        goto exit;
    }
    obj = args[0];
    fields = args[1];
    recurse = args[2];
    return_value = _dataclasses_asdict_inner_impl(module, obj, fields, recurse);

exit:
    return return_value;
}
/*[clinic end generated code: output=857ad3cf51603b3a input=a9049054013a1b77]*/
