/* Optional accelerator for ipaddress. */
#ifndef Py_BUILD_CORE_BUILTIN
#  define Py_BUILD_CORE_MODULE 1
#endif
#include "Python.h"
#include "pycore_long.h"  // _PyLong_DigitValue
#include "clinic/_ipaddress.c.h"

/*[clinic input]
module _ipaddress
[clinic start generated code]*/
/*[clinic end generated code: output=da39a3ee5e6b4b0d input=2f36d3b380f0e421]*/

/* Accept exactly four decimal octets, including in an IPv6 suffix.
   Leave diagnostics for invalid input to the Python parser. */
static int
parse_ipv4(const Py_UCS1 *p, const Py_UCS1 *end, unsigned char *out)
{
    for (int i = 0; i < 4; i++) {
        if (i && (p == end || *p++ != '.')) {
            return 0;
        }
        const Py_UCS1 *start = p;
        unsigned int value = 0;
        while (p < end && Py_ISDIGIT(*p)) {
            if (p - start == 3) {
                return 0;
            }
            value = value * 10 + (*p++ - '0');
        }
        if (p == start || value > 255 || (p - start > 1 && *start == '0')) {
            return 0;
        }
        out[i] = (unsigned char)value;
    }
    return p == end;
}

/*[clinic input]
_ipaddress.ipv4
    s: object
    /

Return an IPv4 integer or NotImplemented for the Python parser.
[clinic start generated code]*/

static PyObject *
_ipaddress_ipv4(PyObject *module, PyObject *s)
/*[clinic end generated code: output=58a06f0d95d7d3c3 input=911c9278d3d65c1c]*/
{
    if (!PyUnicode_CheckExact(s) || !PyUnicode_IS_ASCII(s)) {
        Py_RETURN_NOTIMPLEMENTED;
    }
    unsigned char address[4];
    const Py_UCS1 *p = PyUnicode_1BYTE_DATA(s);
    if (!parse_ipv4(p, p + PyUnicode_GET_LENGTH(s), address)) {
        Py_RETURN_NOTIMPLEMENTED;
    }
    return PyLong_FromUnsignedNativeBytes(address, sizeof(address),
                                          Py_ASNATIVEBYTES_BIG_ENDIAN);
}

/*[clinic input]
_ipaddress.ipv6
    s: object
    /

Return an IPv6 integer or NotImplemented for the Python parser.
[clinic start generated code]*/

static PyObject *
_ipaddress_ipv6(PyObject *module, PyObject *s)
/*[clinic end generated code: output=6cf2a94a36c51d2e input=304143f15a56b1a6]*/
{
    if (!PyUnicode_CheckExact(s) || !PyUnicode_IS_ASCII(s)
        || PyUnicode_GET_LENGTH(s) > 45) {
        Py_RETURN_NOTIMPLEMENTED;
    }
    const Py_UCS1 *p = PyUnicode_1BYTE_DATA(s);
    const Py_UCS1 *end = p + PyUnicode_GET_LENGTH(s);
    unsigned char address[16];
    int used = 0;
    int gap = -1;  /* Byte offset of the optional "::". */
    if (end - p >= 2 && p[0] == ':' && p[1] == ':') {
        gap = 0;
        p += 2;
    }
    while (p < end) {
        const Py_UCS1 *start = p;
        unsigned int value = 0;
        while (p < end && _PyLong_DigitValue[*p] < 16) {
            if (p - start == 4) {
                Py_RETURN_NOTIMPLEMENTED;
            }
            value = (value << 4) | _PyLong_DigitValue[*p++];
        }
        if (p == start || used == 16) {
            Py_RETURN_NOTIMPLEMENTED;
        }
        if (p < end && *p == '.') {
            if (used > 12 || !parse_ipv4(start, end, address + used)) {
                Py_RETURN_NOTIMPLEMENTED;
            }
            used += 4;
            break;
        }
        address[used++] = (unsigned char)(value >> 8);
        address[used++] = (unsigned char)value;
        if (p == end) {
            break;
        }
        if (*p++ != ':' || p == end) {
            Py_RETURN_NOTIMPLEMENTED;
        }
        if (*p == ':') {
            if (gap >= 0) {
                Py_RETURN_NOTIMPLEMENTED;
            }
            gap = used;
            p++;
        }
    }
    if (gap >= 0 && used < 16) {
        /* "::" must replace at least one 16-bit field. */
        int omitted = 16 - used;
        memmove(address + gap + omitted, address + gap, used - gap);
        memset(address + gap, 0, omitted);
    }
    else if (gap >= 0 || used != 16) {
        Py_RETURN_NOTIMPLEMENTED;
    }
    return PyLong_FromUnsignedNativeBytes(address, sizeof(address),
                                          Py_ASNATIVEBYTES_BIG_ENDIAN);
}

static PyMethodDef ipaddress_methods[] = {
    _IPADDRESS_IPV4_METHODDEF
    _IPADDRESS_IPV6_METHODDEF
    {NULL, NULL, 0, NULL}
};

static PyModuleDef_Slot ipaddress_slots[] = {
    _Py_ABI_SLOT,
    {Py_mod_multiple_interpreters, Py_MOD_PER_INTERPRETER_GIL_SUPPORTED},
    {Py_mod_gil, Py_MOD_GIL_NOT_USED},
    {0, NULL}
};

static struct PyModuleDef ipaddress_module = {
    PyModuleDef_HEAD_INIT,
    .m_name = "_ipaddress",
    .m_methods = ipaddress_methods,
    .m_slots = ipaddress_slots,
};

PyMODINIT_FUNC
PyInit__ipaddress(void)
{
    return PyModuleDef_Init(&ipaddress_module);
}
