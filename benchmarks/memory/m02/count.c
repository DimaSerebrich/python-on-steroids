/* Benchmark-only allocator wrappers. Run in a disposable, single-threaded
   release interpreter with the GIL. Never import this in application code. */
#include "Python.h"

typedef struct {
    PyMemAllocatorEx previous;
    size_t calls;
} Counter;

static void *
count_malloc(void *ctx, size_t size)
{
    Counter *c = ctx;
    c->calls++;
    return c->previous.malloc(c->previous.ctx, size);
}

static void *
count_calloc(void *ctx, size_t n, size_t size)
{
    Counter *c = ctx;
    c->calls++;
    return c->previous.calloc(c->previous.ctx, n, size);
}

static void *
count_realloc(void *ctx, void *p, size_t size)
{
    Counter *c = ctx;
    c->calls++;
    return c->previous.realloc(c->previous.ctx, p, size);
}

static void
count_free(void *ctx, void *p)
{
    Counter *c = ctx;
    c->previous.free(c->previous.ctx, p);
}

static PyObject *
measure(PyObject *module, PyObject *args)
{
    PyObject *loads, *text;
    if (!PyArg_ParseTuple(args, "OU", &loads, &text)) {
        return NULL;
    }
    Counter mem = {0}, obj = {0};
    PyMemAllocatorEx wrapper = {
        &mem, count_malloc, count_calloc, count_realloc, count_free
    };
    PyMem_GetAllocator(PYMEM_DOMAIN_MEM, &mem.previous);
    PyMem_GetAllocator(PYMEM_DOMAIN_OBJ, &obj.previous);
    PyMem_SetAllocator(PYMEM_DOMAIN_MEM, &wrapper);
    wrapper.ctx = &obj;
    PyMem_SetAllocator(PYMEM_DOMAIN_OBJ, &wrapper);
    PyObject *result = PyObject_CallOneArg(loads, text);
    PyMem_SetAllocator(PYMEM_DOMAIN_OBJ, &obj.previous);
    PyMem_SetAllocator(PYMEM_DOMAIN_MEM, &mem.previous);
    if (result == NULL) {
        return NULL;
    }
    Py_DECREF(result);
    return PyLong_FromSize_t(mem.calls + obj.calls);
}

static PyMethodDef methods[] = {
    {"measure", measure, METH_VARARGS, NULL},
    {NULL}
};

static struct PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_m02count", NULL, -1, methods
};

PyMODINIT_FUNC
PyInit__m02count(void)
{
    return PyModule_Create(&module);
}
