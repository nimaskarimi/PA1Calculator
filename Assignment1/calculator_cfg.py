"""Calculator built with a Lark-generated parser.

Usage:
    python calculator_cfg.py "1+2*3"

Program flow:
    input string --parser.parse--> parse tree
                 --CalculateTree.transform--> AST (nested tuples)
                 --evaluate--> number
                 --format_result--> printed output
"""

import math
import os
import sys

from lark import Lark, Transformer

GRAMMAR_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "grammar.lark")

with open(GRAMMAR_PATH) as f:
    grammar = f.read()

parser = Lark(grammar, start="start", parser="lalr")


class CalculateTree(Transformer):
    """Turns the Lark parse tree into an AST.

    Each method is named after a rule alias in grammar.lark and is called
    bottom-up with the already-transformed children of that node.
    The AST is a nested tuple: (operator, operand, ...) or ("num", value).
    """

    def num(self, args):
        token = args[0]
        text = str(token)
        if "." in text or "e" in text.lower():
            return ("num", float(text))
        return ("num", int(text))

    def plus(self, args):
        return ("plus", args[0], args[1])

    def minus(self, args):
        return ("minus", args[0], args[1])

    def times(self, args):
        return ("times", args[0], args[1])

    def power(self, args):
        return ("power", args[0], args[1])

    def neg(self, args):
        return ("neg", args[0])

    def log(self, args):
        return ("log", args[0], args[1])


def evaluate(ast):
    """Recursively computes the value of an AST node."""
    op = ast[0]
    if op == "num":
        return ast[1]
    if op == "plus":
        return evaluate(ast[1]) + evaluate(ast[2])
    if op == "minus":
        return evaluate(ast[1]) - evaluate(ast[2])
    if op == "times":
        return evaluate(ast[1]) * evaluate(ast[2])
    if op == "power":
        return evaluate(ast[1]) ** evaluate(ast[2])
    if op == "neg":
        return -evaluate(ast[1])
    if op == "log":
        return math.log(evaluate(ast[1]), evaluate(ast[2]))
    raise ValueError(f"Unknown AST node: {op}")


def format_result(value):
    """Prints whole numbers without a decimal point (3.0 -> 3).

    Values within 1e-9 of an integer are rounded, so that floating-point
    error from math.log (e.g. log 1000 base 10 = 2.9999999999999996)
    still prints as an integer.
    """
    if isinstance(value, float) and abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return str(value)


def main():
    if len(sys.argv) < 2:
        print('Usage: python calculator_cfg.py "<expression>"')
        sys.exit(1)
    tree = parser.parse(sys.argv[1])
    ast = CalculateTree().transform(tree)
    print(format_result(evaluate(ast)))


if __name__ == "__main__":
    main()
