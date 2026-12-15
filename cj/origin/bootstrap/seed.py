#!/usr/bin/env python3
"""Stage zero. Translate the trusted Origin compiler on stdin to a C11 unit.

No parser generators or prebuilt compiler are needed. Collect signatures before
lowering bodies, so forward calls work. Emit an explicit sequence of temporaries
to keep Origin's left-to-right evaluation order independent of the host C compiler.
"""

import re
import sys

TOKEN = re.compile(
    r'//[^\n]*|\s+|[a-zA-Z_]\w*|[0-9]+|"(?:[^"\\\n\t]|\\["\\nrt])*"'
    r'|->|==|!=|<=|>=|&&|\|\||[{}():;,=<>!+*/%-]'
)
CTYPE = {"Int": "int64_t", "Bool": "bool", "Text": "OText", "List": "OList"}
RESERVED = set("fn let if else while return true false".split()) | CTYPE.keys()
PRECEDENCE = {op: n for n, group in enumerate(
    ["||", "&&", "== !=", "< > <= >=", "+ -", "* / %"], 1
) for op in group.split()}
ARITH = {"+": "add", "-": "sub", "*": "mul", "/": "div", "%": "mod"}

# Each signature gives the return type followed by the parameter types.
BUILTINS = {
    "print": ("Int", "Text"), "write": ("Int", "Text"), "fail": ("Int", "Text"),
    "read": ("Text",), "arg": ("Text", "Int"), "argc": ("Int",),
    "len": ("Int", "Text"), "at": ("Int", "Text", "Int"),
    "slice": ("Text", "Text", "Int", "Int"), "cat": ("Text", "Text", "Text"),
    "str": ("Text", "Int"), "chr": ("Text", "Int"), "list": ("List",),
    "push": ("Int", "List", "Int"), "get": ("Int", "List", "Int"),
    "set": ("Int", "List", "Int", "Int"), "size": ("Int", "List"),
}


def function(name):
    return ("o_" if name in BUILTINS or name == "main" else "u_") + name


class Seed:
    def __init__(self, source):
        self.source = source
        self.tokens = []
        self.i = 0
        self.signatures = BUILTINS.copy()
        self.code = ['#include "origin.h"']
        bad = re.search(r"[^\t\n -~]", source)
        if bad:
            self.error("invalid source byte", bad.start())
        pos = 0
        while pos < len(source):
            match = TOKEN.match(source, pos)
            if not match:
                self.error("invalid token", pos)
            token = match.group()
            if not (token.isspace() or token.startswith("//")):
                self.tokens.append((token, pos))
            pos = match.end()
        self.tokens.append(("", pos))

    def error(self, message, pos=None):
        if pos is None:
            pos = self.tokens[self.i][1]
        line = 1 + self.source.count("\n", 0, pos)
        col = pos - self.source.rfind("\n", 0, pos)
        sys.exit(f"seed:{line}:{col}: {message}")

    def peek(self):
        return self.tokens[self.i][0]

    def take(self, expected=None):
        value = self.peek()
        if expected is not None and value != expected:
            self.error(f"expected {expected!r}, found {value!r}")
        if not value:
            self.error("unexpected end of source")
        self.i += 1
        return value

    def accept(self, token):
        if self.peek() != token:
            return False
        self.take()
        return True

    def name(self):
        if self.peek() in RESERVED or not re.fullmatch(r"[a-zA-Z_]\w*", self.peek()):
            self.error("expected identifier")
        return self.take()

    def typename(self):
        if self.peek() not in CTYPE:
            self.error("expected type")
        return self.take()

    def compile(self):
        bodies = []
        while self.peek():
            self.take("fn")
            name = self.name()
            if name in self.signatures:
                self.error(f"duplicate function {name}")
            self.take("(")
            params = {}
            if self.peek() != ")":
                while True:
                    key = self.name()
                    if key in params:
                        self.error(f"duplicate parameter {key}")
                    self.take(":")
                    params[key] = self.typename()
                    if not self.accept(","):
                        break
            self.take(")")
            self.take("->")
            result = self.typename()
            self.signatures[name] = (result, *params.values())
            args = ", ".join(f"{CTYPE[t]} v_{k}" for k, t in params.items()) or "void"
            header = f"static {CTYPE[result]} {function(name)}({args})"
            self.code.append(header + ";")
            bodies.append((header, params, result, self.i))
            self.take("{")
            depth = 1
            while depth:
                token = self.take()
                depth += (token == "{") - (token == "}")

        if self.signatures.get("main") != ("Int",):
            self.error("expected fn main() -> Int")
        for header, self.locals, self.result, self.i in bodies:
            self.code.append(header)
            if self.block() != "return":
                self.error("function must end with return")
        return "\n".join(self.code)

    def block(self):
        self.take("{")
        self.code.append("{")
        outer = self.locals.copy()
        last = None
        while not self.accept("}"):
            last = self.peek()
            if last in ("if", "while"):
                self.take()
                if last == "while":
                    self.code.append("while (true) {")
                    test = self.require("Bool")
                    self.code.append(f"if (!{test}) break;")
                    self.block()
                    self.code.append("}")
                else:
                    self.code.append(f"if ({self.require('Bool')})")
                    self.block()
                    if self.accept("else"):
                        self.code.append("else")
                        self.block()
                continue
            if self.accept("let"):
                key = self.name()
                if key in self.locals:
                    self.error(f"duplicate local {key}")
                self.take(":")
                kind = self.typename()
                self.take("=")
                value = self.require(kind)
                self.locals[key] = kind
                self.code.append(f"{CTYPE[kind]} v_{key} = {value};")
            elif self.accept("return"):
                self.code.append(f"return {self.require(self.result)};")
            else:
                key = self.name()
                if self.accept("="):
                    if key not in self.locals:
                        self.error(f"unknown local {key}")
                    self.code.append(f"v_{key} = {self.require(self.locals[key])};")
                else:
                    _, temp = self.call(key)
                    self.code.append(f"(void){temp};")
            self.take(";")
        self.locals = outer
        self.code.append("}")
        return last

    def temp(self, kind, value):
        var = f"t_{len(self.code)}"
        self.code.append(f"{CTYPE[kind]} {var} = {value};")
        return kind, var

    def call(self, key):
        if key not in self.signatures:
            self.error(f"unknown function {key}")
        result, *params = self.signatures[key]
        self.take("(")
        args = []
        for kind in params:
            if args:
                self.take(",")
            args.append(self.require(kind))
        self.take(")")
        return self.temp(result, f"{function(key)}({', '.join(args)})")

    def require(self, expected, minimum=1):
        kind, value = self.expr(minimum)
        if kind != expected:
            self.error(f"expected {expected}, got {kind}")
        return value

    def primary(self):
        if self.accept("("):
            value = self.expr()
            self.take(")")
            return value
        if self.accept("-"):
            return self.temp("Int", f"o_neg({self.require('Int', 7)})")
        if self.accept("!"):
            return self.temp("Bool", f"!{self.require('Bool', 7)}")
        if self.peek() in ("true", "false"):
            return "Bool", self.take()
        if self.peek().isdigit():
            digits = self.take().lstrip("0") or "0"
            if len(digits) > 19 or int(digits) > 9223372036854775807:
                self.error("integer literal out of range")
            return "Int", f"INT64_C({digits})"
        if self.peek().startswith('"'):
            # Origin and C share these escapes. Protect C11 trigraphs as well.
            text = self.take().replace("?", r"\?")
            return self.temp("Text", f"o_text({text})")
        key = self.name()
        if self.peek() == "(":
            return self.call(key)
        if key not in self.locals:
            self.error(f"unknown local {key}")
        return self.locals[key], "v_" + key

    def expr(self, minimum=1):
        kind, left = self.primary()
        while PRECEDENCE.get(self.peek(), 0) >= minimum:
            op = self.take()
            tighter = PRECEDENCE[op] + 1
            if op in ("&&", "||"):
                if kind != "Bool":
                    self.error(f"{op} requires Bool")
                kind, left = self.temp("Bool", left)
                guard = left if op == "&&" else "!" + left
                self.code.append(f"if ({guard}) {{")
                right = self.require("Bool", tighter)
                self.code.append(f"{left} = {right};")
                self.code.append("}")
            elif op in ("==", "!="):
                right = self.require(kind, tighter)
                value = f"o_eqtext({left}, {right})" if kind == "Text" else f"({left} == {right})"
                kind, left = self.temp("Bool", ("!" if op == "!=" else "") + value)
            else:
                if kind != "Int":
                    self.error(f"{op} requires Int")
                right = self.require("Int", tighter)
                if op in ARITH:
                    kind, left = self.temp("Int", f"o_{ARITH[op]}({left}, {right})")
                else:
                    kind, left = self.temp("Bool", f"{left} {op} {right}")
        return kind, left


if __name__ == "__main__":
    source = sys.stdin.buffer.read().decode("latin1").replace("\r\n", "\n").replace("\r", "\n")
    try:
        sys.stdout.buffer.write((Seed(source).compile() + "\n").encode("ascii"))
    except RecursionError:
        sys.exit("seed: input exceeds bootstrap nesting limit")
