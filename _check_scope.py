"""Scope analyzer for esprima AST (objects, not dicts).

Detects references to `let`/`const`/`class` bindings used OUTSIDE their
declaring block (ReferenceError risk) and references to completely unknown
identifiers. esprima only validates syntax, not scope.

Usage: python _check_scope.py file1.js file2.js ...
Top-level declarations across all files are treated as globals.
"""
import sys
import esprima

BUILTINS = set("""
Math Date JSON Object Array String Number Boolean Function Symbol Map Set WeakMap
WeakSet Promise Proxy Reflect Intl Error TypeError RangeError SyntaxError EvalError
URIError AggregateError parseInt parseFloat isNaN isFinite decodeURI encodeURI
decodeURIComponent encodeURIComponent escape unescape console document window navigator
location history screen localStorage sessionStorage alert confirm prompt fetch
AbortController AbortSignal Headers Request Response Blob File FileReader FormData
setTimeout setInterval clearTimeout clearInterval requestAnimationFrame cancelAnimationFrame
queueMicrotask structuredClone globalThis undefined null NaN Infinity
BigInt Object chrome browser module exports require process
""".split())

SKIP_FIELDS = {'type', 'range', 'loc', 'start', 'end', 'raw', 'value', 'regex'}


def is_node(n):
    return not isinstance(n, (str, bytes, int, float, bool, list, dict, tuple)) \
        and hasattr(n, 'type') and isinstance(getattr(n, 'type', None), str)


def get_type(n):
    return getattr(n, 'type', None)


def fields(n):
    d = vars(n)
    return {k: v for k, v in d.items() if k not in SKIP_FIELDS}


def pat_names(pat, out):
    """Collect names bound by a destructuring/identifier pattern."""
    if pat is None:
        return
    t = get_type(pat)
    if t == 'Identifier':
        out.add(pat.name)
    elif t == 'ObjectPattern':
        for p in pat.properties:
            if get_type(p) == 'RestElement':
                pat_names(p.argument, out)
            else:
                pat_names(p.value, out)
    elif t == 'ArrayPattern':
        for el in pat.elements:
            if el is not None:
                pat_names(el, out)
    elif t == 'AssignmentPattern':
        pat_names(pat.left, out)
    elif t == 'RestElement':
        pat_names(pat.argument, out)


class Scope:
    __slots__ = ('is_fn', 'names')

    def __init__(self, is_fn):
        self.is_fn = is_fn
        self.names = set()


class Checker:
    def __init__(self, path, globals_):
        self.path = path
        self.globals = globals_
        self.errors = []
        self.scopes = [Scope(True)]  # module scope

    def declare(self, name, block):
        if block:
            self.scopes[-1].names.add(name)
        else:
            for s in reversed(self.scopes):
                if s.is_fn:
                    s.names.add(name)
                    return
            self.scopes[0].names.add(name)

    def resolve(self, name):
        for s in reversed(self.scopes):
            if name in s.names:
                return True
        return name in self.globals or name in BUILTINS

    def report(self, name, node):
        rng = getattr(node, 'range', None)
        pos = rng[0] if rng else -1
        self.errors.append((self.path, pos, name))

    # ---- generic traversal ----
    def walk(self, node, parent=None):
        if node is None or isinstance(node, (str, bytes, bool, int, float)):
            return
        if isinstance(node, (list, tuple)):
            for el in node:
                self.walk(el, parent)
            return
        if not is_node(node):
            return
        handler = getattr(self, 'n_' + get_type(node), None)
        if handler is not None:
            handler(node, parent)
        else:
            self.default_walk(node, parent)

    def default_walk(self, node, parent):
        for k, v in fields(node).items():
            self.walk(v, node)

    # ---- functions ----
    def _func(self, node):
        sc = Scope(True)
        for p in getattr(node, 'params', []) or []:
            pat_names(p, sc.names)
        body = getattr(node, 'body', None)
        self._hoist(body, sc)
        self.scopes.append(sc)
        self.walk(body, node)
        self.scopes.pop()

    def n_FunctionDeclaration(self, node, parent):
        if getattr(node, 'id', None) is not None:
            self.declare(node.id.name, block=True)
        self._func(node)

    def n_FunctionExpression(self, node, parent):
        self._func(node)

    def n_ArrowFunctionExpression(self, node, parent):
        self._func(node)

    def _hoist(self, body, sc):
        """Collect var + function-decl names in this function (no nested fns)."""
        stack = [body]
        while stack:
            n = stack.pop()
            if isinstance(n, (list, tuple)):
                stack.extend(x for x in n if x is not None)
                continue
            if not is_node(n):
                continue
            t = get_type(n)
            if t == 'VariableDeclaration' and getattr(n, 'kind', None) == 'var':
                for d in n.declarations:
                    pat_names(d.id, sc.names)
            elif t == 'FunctionDeclaration' and getattr(n, 'id', None) is not None:
                sc.names.add(n.id.name)
            if t in ('FunctionDeclaration', 'FunctionExpression',
                     'ArrowFunctionExpression', 'ClassDeclaration', 'ClassExpression'):
                continue  # don't descend into nested function scopes
            for v in fields(n).values():
                if isinstance(v, (list, tuple)) or is_node(v):
                    stack.append(v)

    # ---- declarations ----
    def n_VariableDeclaration(self, node, parent):
        block = getattr(node, 'kind', None) in ('let', 'const')
        for d in node.declarations:
            if block:
                pat_names(d.id, self.scopes[-1].names)
            self.walk(d.init, node)  # init exprs are references

    def n_ClassDeclaration(self, node, parent):
        if getattr(node, 'id', None) is not None:
            self.declare(node.id.name, block=True)
        self.default_walk(node, parent)

    def n_ClassExpression(self, node, parent):
        # named class expression: inner name visible only inside
        cid = getattr(node, 'id', None)
        if cid is not None:
            self.scopes.append(Scope(False))
            self.scopes[-1].names.add(cid.name)
            self.default_walk(node, parent)
            self.scopes.pop()
        else:
            self.default_walk(node, parent)

    # ---- blocks ----
    def n_BlockStatement(self, node, parent):
        self.scopes.append(Scope(False))
        for s in node.body:
            self.walk(s, node)
        self.scopes.pop()

    def n_SwitchStatement(self, node, parent):
        self.walk(node.discriminant, node)
        self.scopes.append(Scope(False))
        for case in node.cases:
            self.walk(case.test, node)
            for s in case.consequent:
                self.walk(s, node)
        self.scopes.pop()

    def n_ForStatement(self, node, parent):
        self.scopes.append(Scope(False))
        self.walk(node.init, node)
        self.walk(node.test, node)
        self.walk(node.update, node)
        self.walk(node.body, node)
        self.scopes.pop()

    def n_ForInStatement(self, node, parent):
        self.scopes.append(Scope(False))
        # `for (const x in obj)` — x bound in loop scope
        if is_node(node.left) and get_type(node.left) == 'VariableDeclaration':
            block = getattr(node.left, 'kind', None) in ('let', 'const')
            for d in node.left.declarations:
                if block:
                    pat_names(d.id, self.scopes[-1].names)
        else:
            self.walk(node.left, node)
        self.walk(node.right, node)
        self.walk(node.body, node)
        self.scopes.pop()

    def n_ForOfStatement(self, node, parent):
        self.n_ForInStatement(node, parent)

    def n_CatchClause(self, node, parent):
        self.scopes.append(Scope(False))
        if getattr(node, 'param', None) is not None:
            pat_names(node.param, self.scopes[-1].names)
        self.walk(node.body, node)
        self.scopes.pop()

    # ---- references ----
    def n_Identifier(self, node, parent):
        name = node.name
        pt = get_type(parent) if parent is not None else None
        # property access / declaration positions are not references
        if pt == 'MemberExpression' and parent.property is node and not getattr(parent, 'computed', False):
            return
        if pt == 'VariableDeclarator' and parent.id is node:
            return
        if pt in ('FunctionDeclaration', 'FunctionExpression',
                  'ArrowFunctionExpression', 'ClassDeclaration', 'ClassExpression'):
            if getattr(parent, 'id', None) is node:
                return
        if pt in ('Property', 'MethodDefinition') and parent.key is node \
                and not getattr(parent, 'computed', False):
            return
        if pt == 'LabeledStatement' and parent.label is node:
            return
        if pt in ('BreakStatement', 'ContinueStatement') and getattr(parent, 'label', None) is node:
            return
        if not self.resolve(name):
            self.report(name, node)

    # assignments: `x = 1` where x undeclared -> implicit global (sloppy mode).
    # We still resolve the target to catch typos of let/const.
    def n_AssignmentExpression(self, node, parent):
        self.walk(node.left, node)
        self.walk(node.right, node)


def collect_toplevel(tree):
    names = set()
    for node in tree.body:
        t = get_type(node)
        if t == 'FunctionDeclaration' and getattr(node, 'id', None) is not None:
            names.add(node.id.name)
        elif t == 'ClassDeclaration' and getattr(node, 'id', None) is not None:
            names.add(node.id.name)
        elif t == 'VariableDeclaration':
            for d in node.declarations:
                pat_names(d.id, names)
    return names


def main():
    paths = sys.argv[1:]
    trees = {}
    globals_ = set(BUILTINS)
    for p in paths:
        src = open(p, 'r', encoding='utf-8').read()
        tree = esprima.parseScript(src, {'tolerant': False, 'range': True})
        trees[p] = tree
        globals_ |= collect_toplevel(tree)
    total = 0
    for p in paths:
        c = Checker(p, globals_)
        c.walk(trees[p])
        for (path, pos, name) in c.errors:
            total += 1
            print('SCOPE_WARN %s @%d: unresolved reference %r' % (path, pos, name))
    if total == 0:
        print('SCOPE_OK (no unresolved references)')
    else:
        print('SCOPE_WARN total:', total)
        sys.exit(1)


if __name__ == '__main__':
    main()