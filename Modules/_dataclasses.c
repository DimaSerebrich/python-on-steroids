/* Optional accelerator for dataclasses.asdict(). */
#ifndef Py_BUILD_CORE_BUILTIN
#  define Py_BUILD_CORE_MODULE 1
#endif
#include "Python.h"
#include "pycore_runtime.h"  // _Py_ID
#include "clinic/_dataclasses.c.h"

/*[clinic input]
module _dataclasses
[clinic start generated code]*/
/*[clinic end generated code: output=da39a3ee5e6b4b0d input=69d51e9933887753]*/

static PyObject *convert(PyObject *, PyObject *);

/* Use real iterators. A nested conversion may call __deepcopy__ and
   mutate its parent, including during dictionary key conversion. */
static PyObject *
convert_container(PyObject *obj, PyObject *recurse)
{
    if (PyTuple_CheckExact(obj)) {
        Py_ssize_t n = PyTuple_GET_SIZE(obj);
        PyObject *result = PyTuple_New(n);
        if (result == NULL) {
            return NULL;
        }
        for (Py_ssize_t i = 0; i < n; i++) {
            PyObject *value = convert(PyTuple_GET_ITEM(obj, i), recurse);
            if (value == NULL) {
                Py_DECREF(result);
                return NULL;
            }
            PyTuple_SET_ITEM(result, i, value);
        }
        return result;
    }
    int mapping = PyDict_CheckExact(obj);
    PyObject *iter;
    if (mapping) {
        PyObject *items = PyObject_CallMethodNoArgs(obj, &_Py_ID(items));
        if (items == NULL) {
            return NULL;
        }
        iter = PyObject_GetIter(items);
        Py_DECREF(items);
    }
    else {
        iter = PyObject_GetIter(obj);
    }
    if (iter == NULL) {
        return NULL;
    }
    PyObject *result = mapping ? PyDict_New() : PyList_New(0);
    if (result == NULL) {
        Py_DECREF(iter);
        return NULL;
    }
    PyObject *item;
    int rc;
    while ((rc = PyIter_NextItem(iter, &item)) > 0) {
        if (mapping) {
            PyObject *key = convert(PyTuple_GET_ITEM(item, 0), recurse);
            PyObject *value = key ? convert(PyTuple_GET_ITEM(item, 1), recurse) : NULL;
            rc = value ? PyDict_SetItem(result, key, value) : -1;
            Py_XDECREF(key);
            Py_XDECREF(value);
        }
        else {
            PyObject *value = convert(item, recurse);
            rc = value ? PyList_Append(result, value) : -1;
            Py_XDECREF(value);
        }
        Py_DECREF(item);
        if (rc < 0) {
            break;
        }
    }
    Py_DECREF(iter);
    if (rc < 0) {
        Py_DECREF(result);
        return NULL;
    }
    return result;
}

static PyObject *
convert(PyObject *obj, PyObject *recurse)
{
    /* Only the most common exact types in dataclasses._ATOMIC_TYPES. */
    if (obj == Py_None || PyLong_CheckExact(obj) || PyBool_Check(obj) ||
        PyUnicode_CheckExact(obj) || PyFloat_CheckExact(obj) || PyBytes_CheckExact(obj)) {
        return Py_NewRef(obj);
    }
    /* Re-enter Python once per nested container. This retains the normal
       Python recursion limit, including for self-referential containers. */
    return PyObject_CallFunctionObjArgs(recurse, obj, (PyObject *)&PyDict_Type, NULL);
}

/*[clinic input]
_dataclasses.asdict_inner
    obj: object
    fields: object
    recurse: object
    /

Copy dataclass fields or a built-in container for asdict().
[clinic start generated code]*/

static PyObject *
_dataclasses_asdict_inner_impl(PyObject *module, PyObject *obj,
                               PyObject *fields, PyObject *recurse)
/*[clinic end generated code: output=b2c568ea35d8ed21 input=3e16527f475c336e]*/
{
    if (fields == Py_None && (PyList_CheckExact(obj) ||
                              PyTuple_CheckExact(obj) || PyDict_CheckExact(obj))) {
        return convert_container(obj, recurse);
    }
    if (!PyTuple_Check(fields)) {
        PyErr_SetString(PyExc_TypeError, "expected a tuple of fields");
        return NULL;
    }
    PyObject *result = PyDict_New();
    if (result == NULL) {
        return NULL;
    }
    for (Py_ssize_t i = 0; i < PyTuple_GET_SIZE(fields); i++) {
        PyObject *field = PyTuple_GET_ITEM(fields, i);
        PyObject *key = PyObject_GetAttr(field, &_Py_ID(name));
        if (key == NULL) {
            goto error;
        }
        /* Preserve both name lookups in the Python comprehension. */
        PyObject *name = PyObject_GetAttr(field, &_Py_ID(name));
        PyObject *attr = name ? PyObject_GetAttr(obj, name) : NULL;
        Py_XDECREF(name);
        PyObject *value = attr ? convert(attr, recurse) : NULL;
        Py_XDECREF(attr);
        int rc = value ? PyDict_SetItem(result, key, value) : -1;
        Py_DECREF(key);
        Py_XDECREF(value);
        if (rc < 0) {
            goto error;
        }
    }
    return result;

error:
    Py_DECREF(result);
    return NULL;
}

static PyMethodDef methods[] = {
    _DATACLASSES_ASDICT_INNER_METHODDEF
    {NULL, NULL, 0, NULL}
};

static PyModuleDef_Slot slots[] = {
    _Py_ABI_SLOT,
    {Py_mod_multiple_interpreters, Py_MOD_PER_INTERPRETER_GIL_SUPPORTED},
    {Py_mod_gil, Py_MOD_GIL_NOT_USED},
    {0, NULL}
};

static struct PyModuleDef definition = {
    PyModuleDef_HEAD_INIT,
    .m_name = "_dataclasses",
    .m_methods = methods,
    .m_slots = slots,
};

PyMODINIT_FUNC
PyInit__dataclasses(void)
{
    return PyModuleDef_Init(&definition);
}
