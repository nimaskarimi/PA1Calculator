import sys
from lark import Lark, Transformer, Tree
import lark
import os

#print(f"Python version: {sys.version}")
#print(f"Lark version: {lark.__version__}")

#  run/execute/interpret source code
def interpret(source_code):
    cst = parser.parse(source_code)
    ast = LambdaCalculusTransformer().transform(cst)
    result_ast = evaluate(ast)
    result = linearize(result_ast)
    return result

# convert concrete syntax to CST
parser = Lark(open("grammar.lark").read(), parser='lalr')

# convert CST to AST
class LambdaCalculusTransformer(Transformer):
    def lam(self, args):
        name, body = args
        return ('lam', str(name), body)

    def app(self, args):
        return ('app', *args)

    def var(self, args):
        token, = args
        return ('var', str(token))

    def NAME(self, token):
        return str(token)

# reduce AST to normal form (normal-order: leftmost-outermost redex first)
def whnf(tree):
    # reduce the head until it is not a beta-redex (weak head normal form)
    while tree[0] == 'app':
        f = whnf(tree[1])
        if f[0] != 'lam':
            return ('app', f, tree[2])
        # beta reduction: (\name.body) arg --> body[arg/name]
        tree = substitute(f[2], f[1], tree[2])
    return tree

def evaluate(tree):
    # full normal form: also reduce under lambdas and in argument positions
    t = whnf(tree)
    if t[0] == 'lam':
        return ('lam', t[1], evaluate(t[2]))
    elif t[0] == 'app':
        return ('app', evaluate(t[1]), evaluate(t[2]))
    else:
        return t

# generate a fresh name 
# needed eg for \y.x [y/x] --> \z.y where z is a fresh name)
class NameGenerator:
    def __init__(self):
        self.counter = 0

    def generate(self):
        self.counter += 1
        # user defined names start with lower case (see the grammar), thus 'Var' is fresh
        return 'Var' + str(self.counter)

name_generator = NameGenerator()

# free variables of a tree
def free_vars(tree):
    if tree[0] == 'var':
        return {tree[1]}
    elif tree[0] == 'lam':
        return free_vars(tree[2]) - {tree[1]}
    elif tree[0] == 'app':
        return free_vars(tree[1]) | free_vars(tree[2])
    else:
        raise Exception('Unknown tree', tree)

# for beta reduction (capture-avoiding substitution)
# 'replacement' for 'name' in 'tree'
def substitute(tree, name, replacement):
    # tree [replacement/name] = tree with all instances of 'name' replaced by 'replacement'
    if tree[0] == 'var':
        if tree[1] == name:
            return replacement # n [r/n] --> r
        else:
            return tree # x [r/n] --> x
    elif tree[0] == 'lam':
        if tree[1] == name:
            return tree # \n.e [r/n] --> \n.e
        elif name not in free_vars(tree[2]):
            return tree # nothing to replace inside the lambda
        elif tree[1] in free_vars(replacement):
            # binder would capture a free variable of replacement: rename it first
            fresh_name = name_generator.generate()
            renamed = substitute(tree[2], tree[1], ('var', fresh_name))
            return ('lam', fresh_name, substitute(renamed, name, replacement))
            # \x.e [r/n] --> (\fresh.(e[fresh/x])) [r/n]
        else:
            return ('lam', tree[1], substitute(tree[2], name, replacement))
    elif tree[0] == 'app':
        return ('app', substitute(tree[1], name, replacement), substitute(tree[2], name, replacement))
    else:
        raise Exception('Unknown tree', tree)

def linearize(ast):
    if ast[0] == 'var':
        return ast[1]
    elif ast[0] == 'lam':
        return "(" + "\\" + ast[1] + "." + linearize(ast[2]) + ")"
    elif ast[0] == 'app':
        return "(" + linearize(ast[1]) + " " + linearize(ast[2]) + ")"
    else:
        return ast

def main():
    import sys
    if len(sys.argv) != 2:
        #print("Usage: python interpreter.py <filename or expression>", file=sys.stderr)
        sys.exit(1)

    input_arg = sys.argv[1]

    if os.path.isfile(input_arg):
        # If the input is a valid file path, read from the file
        with open(input_arg, 'r') as file:
            expression = file.read()
    else:
        # Otherwise, treat the input as a direct expression
        expression = input_arg

    result = interpret(expression)
    print(f"\033[95m{result}\033[0m")

if __name__ == "__main__":
    main()
