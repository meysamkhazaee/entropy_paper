/* Ordered line-point tracer for CPython 3.6-3.8 (PyEval_SetTrace).
 * install(resolve): resolve(co_filename) -> bytes (int32 point per line, index = line) or None; called once per file name.
 * start(cap) begins a window, stop() -> (bytes of uint32 ids, truncated). attach() traces the calling thread too.
 * A point fires when execution reaches it; consecutive events of the same point in the same frame fire once. */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <frameobject.h>
#include <stdint.h>
#include <stdlib.h>

static PyObject *resolve, *tables;       /* file name -> bytes or None */
static uint32_t *buf;
static size_t n, room, cap;
static int on, cut;
static uint32_t last;
static PyFrameObject *last_frame;        /* compared, never dereferenced */

static int trace(PyObject *self, PyFrameObject *f, int what, PyObject *arg)
{
    if (!on) return 0;
    if (what == PyTrace_CALL) { if (last_frame == f) last_frame = NULL; return 0; }   /* a reused frame address */
    if (what != PyTrace_LINE) return 0;
    PyObject *name = f->f_code->co_filename;
    PyObject *t = PyDict_GetItem(tables, name);
    if (!t) {
        on = 0;                                             /* do not trace the resolver */
        t = PyObject_CallFunctionObjArgs(resolve, name, NULL);
        on = 1;
        if (!t || PyDict_SetItem(tables, name, t)) { Py_XDECREF(t); return -1; }
        Py_DECREF(t);
    }
    if (t == Py_None) return 0;
    Py_ssize_t line = f->f_lineno;
    if (line < 0 || line >= PyBytes_GET_SIZE(t) / 4) return 0;
    uint32_t p = ((const uint32_t *)PyBytes_AS_STRING(t))[line];
    if (!p || (p == last && f == last_frame)) return 0;
    last = p; last_frame = f;
    if (n >= cap) { cut = 1; return 0; }
    if (n == room) {
        size_t r = room ? room * 2 : 1 << 16;
        uint32_t *b = realloc(buf, r * 4);
        if (!b) { cut = 1; return 0; }
        buf = b; room = r;
    }
    buf[n++] = p;
    return 0;
}

static PyObject *install(PyObject *m, PyObject *a)
{
    Py_INCREF(a); Py_XSETREF(resolve, a);
    PyObject *d = PyDict_New(); if (!d) return NULL;
    Py_XSETREF(tables, d);
    Py_RETURN_NONE;
}
static PyObject *attach(PyObject *m, PyObject *a) { PyEval_SetTrace(trace, NULL); Py_RETURN_NONE; }
static PyObject *start(PyObject *m, PyObject *a)
{
    cap = PyLong_AsSize_t(a); if (PyErr_Occurred()) return NULL;
    n = 0; cut = 0; last = 0; last_frame = NULL; on = 1;
    PyEval_SetTrace(trace, NULL);
    Py_RETURN_NONE;
}
static PyObject *stop(PyObject *m, PyObject *a)
{
    on = 0; PyEval_SetTrace(NULL, NULL);
    PyObject *r = Py_BuildValue("(y#i)", buf ? (char *)buf : "", (Py_ssize_t)(n * 4), cut);
    if (room > (1u << 22)) { free(buf); buf = NULL; room = 0; }
    return r;
}
static PyMethodDef M[] = {{"install", install, METH_O, ""}, {"attach", attach, METH_NOARGS, ""},
                          {"start", start, METH_O, ""}, {"stop", stop, METH_NOARGS, ""}, {NULL, NULL, 0, NULL}};
static struct PyModuleDef D = {PyModuleDef_HEAD_INIT, "efltrace", NULL, -1, M};
PyMODINIT_FUNC PyInit_efltrace(void) { return PyModule_Create(&D); }
