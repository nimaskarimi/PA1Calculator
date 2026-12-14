#!/usr/bin/env python3
import itertools
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from lark import Lark, Transformer

sys.setrecursionlimit(20000)

# ---------------------------------------------------------------- AST

@dataclass(frozen=True)
class Num:
    v: float

@dataclass(frozen=True)
class Var:
    name: str

@dataclass(frozen=True)
class Lam:
    x: str
    body: object

@dataclass(frozen=True)
class App:
    f: object
    a: object

@dataclass(frozen=True)
class Bin:            # op is one of "+", "-", "*", "==", "<="
    op: str
    l: object
    r: object

@dataclass(frozen=True)
class Neg:
    e: object

@dataclass(frozen=True)
class If:
    c: object
    t: object
    e: object

@dataclass(frozen=True)
class Fix:
    e: object

@dataclass(frozen=True)
class Nil:
    pass

@dataclass(frozen=True)
class Cons:
    h: object
    t: object

@dataclass(frozen=True)
class Hd:
    e: object

@dataclass(frozen=True)
class Tl:
    e: object

# ---------------------------------------------------------------- parsing

class ToAST(Transformer):
    def start(self, c):
        return list(c)

    def num(self, c):
        return Num(float(c[0]))

    def var(self, c):
        return Var(str(c[0]))

    def nil(self, c):
        return Nil()

    def lam(self, c):
        return Lam(str(c[0]), c[1])

    def let_(self, c):                       # let x = e1 in e2  -->  (\x.e2) e1
        return App(Lam(str(c[0]), c[2]), c[1])

    def letrec_(self, c):                    # letrec f = e1 in e2 --> let f = fix(\f.e1) in e2
        f = str(c[0])
        return App(Lam(f, c[2]), Fix(Lam(f, c[1])))

    def if_(self, c):
        return If(c[0], c[1], c[2])

    def eq(self, c):
        return Bin("==", c[0], c[1])

    def leq(self, c):
        return Bin("<=", c[0], c[1])

    def plus(self, c):
        return Bin("+", c[0], c[1])

    def minus(self, c):
        return Bin("-", c[0], c[1])

    def times(self, c):
        return Bin("*", c[0], c[1])

    def neg(self, c):
        return Neg(c[0])

    def apply(self, c):
        return App(c[0], c[1])

    def cons(self, c):
        return Cons(c[0], c[1])

    def hd(self, c):
        return Hd(c[0])

    def tl(self, c):
        return Tl(c[0])

    def fix(self, c):
        return Fix(c[0])


GRAMMAR = Path(__file__).with_name("grammar.lark")
PARSER = Lark(GRAMMAR.read_text(encoding="utf-8"), parser="lalr")

# ---------------------------------------------------------------- substitution

_fresh = itertools.count(1)


def free_vars(t):
    if isinstance(t, Var):
        return {t.name}
    if isinstance(t, Lam):
        return free_vars(t.body) - {t.x}
    if isinstance(t, App):
        return free_vars(t.f) | free_vars(t.a)
    if isinstance(t, Bin):
        return free_vars(t.l) | free_vars(t.r)
    if isinstance(t, Cons):
        return free_vars(t.h) | free_vars(t.t)
    if isinstance(t, If):
        return free_vars(t.c) | free_vars(t.t) | free_vars(t.e)
    if isinstance(t, (Neg, Fix, Hd, Tl)):
        return free_vars(t.e)
    return set()


def subst(t, x, s):
    """Capture-avoiding substitution t[x := s]."""
    if isinstance(t, Var):
        return s if t.name == x else t
    if isinstance(t, Lam):
        if t.x == x:
            return t
        fvs = free_vars(s)
        if t.x in fvs:                       # rename binder to avoid capture
            avoid = fvs | free_vars(t.body) | {x}
            new = t.x
            while new in avoid:
                new = f"{t.x}_{next(_fresh)}"
            body = subst(t.body, t.x, Var(new))
            return Lam(new, subst(body, x, s))
        return Lam(t.x, subst(t.body, x, s))
    if isinstance(t, App):
        return App(subst(t.f, x, s), subst(t.a, x, s))
    if isinstance(t, Bin):
        return Bin(t.op, subst(t.l, x, s), subst(t.r, x, s))
    if isinstance(t, Cons):
        return Cons(subst(t.h, x, s), subst(t.t, x, s))
    if isinstance(t, If):
        return If(subst(t.c, x, s), subst(t.t, x, s), subst(t.e, x, s))
    if isinstance(t, Neg):
        return Neg(subst(t.e, x, s))
    if isinstance(t, Fix):
        return Fix(subst(t.e, x, s))
    if isinstance(t, Hd):
        return Hd(subst(t.e, x, s))
    if isinstance(t, Tl):
        return Tl(subst(t.e, x, s))
    return t                                  # Num, Nil

# ---------------------------------------------------------------- evaluation

VALUES = (Num, Nil, Cons, Lam)


def equal(a, b):
    """Deep equality of two terms. Returns True/False, or None if a stuck term decides nothing."""
    a, b = whnf(a), whnf(b)
    if isinstance(a, Num) and isinstance(b, Num):
        return a.v == b.v
    if isinstance(a, Nil) and isinstance(b, Nil):
        return True
    if isinstance(a, Cons) and isinstance(b, Cons):
        h = equal(a.h, b.h)
        if h is False:
            return False
        t = equal(a.t, b.t)
        if t is False:
            return False
        return None if (h is None or t is None) else True
    if isinstance(a, VALUES) and isinstance(b, VALUES):
        return False                          # different constructors
    return None


def whnf(t):
    """Reduce t to weak head normal form, call-by-name (no reduction under lambda)."""
    while True:
        if isinstance(t, App):
            f = whnf(t.f)
            if isinstance(f, Lam):            # beta: argument is substituted unevaluated
                t = subst(f.body, f.x, t.a)
                continue
            return App(f, t.a)                # stuck: free-variable head
        if isinstance(t, Bin):
            if t.op == "==":
                res = equal(t.l, t.r)
                if res is None:
                    return Bin(t.op, whnf(t.l), whnf(t.r))
                return Num(1.0 if res else 0.0)
            l, r = whnf(t.l), whnf(t.r)
            if isinstance(l, Num) and isinstance(r, Num):
                if t.op == "+":
                    return Num(l.v + r.v)
                if t.op == "-":
                    return Num(l.v - r.v)
                if t.op == "*":
                    return Num(l.v * r.v)
                if t.op == "<=":
                    return Num(1.0 if l.v <= r.v else 0.0)
            return Bin(t.op, l, r)
        if isinstance(t, Neg):
            e = whnf(t.e)
            return Num(-e.v) if isinstance(e, Num) else Neg(e)
        if isinstance(t, If):
            c = whnf(t.c)
            if isinstance(c, Num):
                t = t.t if c.v != 0 else t.e   # 0 is false, anything else is true
                continue
            return If(c, t.t, t.e)
        if isinstance(t, Fix):                 # fix F --> F (fix F)
            t = App(t.e, Fix(t.e))
            continue
        if isinstance(t, Hd):
            e = whnf(t.e)
            if isinstance(e, Cons):
                t = e.h
                continue
            return Hd(e)
        if isinstance(t, Tl):
            e = whnf(t.e)
            if isinstance(e, Cons):
                t = e.t
                continue
            return Tl(e)
        return t                               # Num, Nil, Cons, Lam, Var

# ---------------------------------------------------------------- printing

def fmt(v):
    return str(float(v))


def show_syntax(t):
    """Linearize a term without evaluating it (used for lambdas and stuck terms)."""
    if isinstance(t, Num):
        return fmt(t.v)
    if isinstance(t, Var):
        return t.name
    if isinstance(t, Nil):
        return "#"
    if isinstance(t, Lam):
        return f"(\\{t.x}.{show_syntax(t.body)})"
    if isinstance(t, App):
        return f"({show_syntax(t.f)} {show_syntax(t.a)})"
    if isinstance(t, Bin):
        return f"({show_syntax(t.l)} {t.op} {show_syntax(t.r)})"
    if isinstance(t, Neg):
        return f"(-{show_syntax(t.e)})"
    if isinstance(t, If):
        return f"(if {show_syntax(t.c)} then {show_syntax(t.t)} else {show_syntax(t.e)})"
    if isinstance(t, Fix):
        return f"(fix {show_syntax(t.e)})"
    if isinstance(t, Cons):
        return f"({show_syntax(t.h)} : {show_syntax(t.t)})"
    if isinstance(t, Hd):
        return f"(hd {show_syntax(t.e)})"
    if isinstance(t, Tl):
        return f"(tl {show_syntax(t.e)})"
    raise TypeError(f"cannot show {t!r}")


def show_value(t):
    """Evaluate t to a value and print it. List elements are evaluated; lambda bodies are not."""
    t = whnf(t)
    if isinstance(t, Num):
        return fmt(t.v)
    if isinstance(t, Nil):
        return "#"
    if isinstance(t, Cons):
        return f"({show_value(t.h)} : {show_value(t.t)})"
    return show_syntax(t)


def run(src):
    exprs = ToAST().transform(PARSER.parse(src))
    return " ;; ".join(show_value(e) for e in exprs)


def main(argv):
    if len(argv) != 2:
        print("usage: python interpreter.py 'PROGRAM' | FILE.lc", file=sys.stderr)
        return 2
    arg = argv[1]
    src = Path(arg).read_text(encoding="utf-8") if os.path.isfile(arg) else arg
    try:
        print(run(src))
    except Exception as err:                   # parse or runtime error
        print(f"error: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
