"""Program points of a Python file and the mapping of changed lines to points; standard library only, Python 3.6+.

A point is a line on which a statement inside a function starts (docstrings, nested def/class headers and global/nonlocal excluded).
Module-level and class-level code runs at import, outside every test, and has no point.
Runs in the container, so that the syntax of the bug's own Python version is accepted.
usage: points.py ROOT FILE_LIST OUT.json
"""
import ast
import json
import sys


class _P(ast.NodeVisitor):
    def __init__(self):
        self.pts = {}            # line -> function
        self.span = []           # (first, last, point, kind)
        self.fun = []            # (first, last, first point)

    def last(self, node):
        return max([getattr(n, "lineno", 0) for n in ast.walk(node)] + [getattr(n, "end_lineno", 0) or 0 for n in ast.walk(node)])

    def block(self, body, names, infun):
        for i, s in enumerate(body):
            if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)):
                nm = names + ["<init>" if s.name == "__init__" else s.name]
                first = min([s.lineno] + [d.lineno for d in s.decorator_list])
                k = len(self.span)
                self.block(s.body, nm, True)
                p = min([x[2] for x in self.span[k:]] or [0])
                self.fun.append((first, s.body[0].lineno - 1, p))
                continue
            if isinstance(s, ast.ClassDef):
                self.block(s.body, names + [s.name], infun)
                continue
            doc = isinstance(s, ast.Expr) and (isinstance(s.value, getattr(ast, "Str", ())) or isinstance(getattr(s.value, "value", None), str))
            if infun and not doc and not isinstance(s, (ast.Global, ast.Nonlocal)):
                self.pts.setdefault(s.lineno, ".".join(names))
                subs = [b for a in ("body", "orelse", "finalbody") for b in getattr(s, a, [])] + \
                       [b for h in getattr(s, "handlers", []) for b in h.body]
                inner = getattr(s, "body", None)
                # a compound statement owns its header only
                end = max(s.lineno, inner[0].lineno - 1) if inner else self.last(s)
                self.span.append((s.lineno, end, s.lineno, "header" if subs else "statement"))
            for a in ("body", "orelse", "finalbody"):
                if isinstance(getattr(s, a, None), list):
                    self.block(getattr(s, a), names, infun)
            for h in getattr(s, "handlers", []):
                self.block(h.body, names, infun)
                if infun:       # "except X:" is executed as a line of its own
                    self.pts.setdefault(h.lineno, ".".join(names))
                    self.span.append((h.lineno, max(h.lineno, h.body[0].lineno - 1), h.lineno, "header"))


def scan(text):
    """-> (points {line: function}, line table {line: point line}, spans, functions)"""
    v = _P()
    v.block(ast.parse(text).body, [], False)
    table = {}
    for a, b, p, _ in sorted(v.span, key=lambda x: x[0] - x[1]):     # the innermost (shortest) span wins
        for n in range(a, b + 1):
            table[n] = p
    for p in v.pts:
        table[p] = p
    return v.pts, table, v.span, v.fun


if __name__ == "__main__":
    root, lst, out = sys.argv[1:4]
    res = {}
    for f in json.load(open(lst)):
        try:
            pts, table, _, fun = scan(open(root + "/" + f, encoding="utf-8", errors="replace").read())
            res[f] = {"points": pts, "table": table, "functions": fun}
        except (SyntaxError, ValueError) as e:
            res[f] = {"error": str(e)}
    json.dump(res, open(out, "w"))
