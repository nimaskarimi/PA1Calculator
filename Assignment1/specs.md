# Calculator Specification

Programming Assignment 1, PL 2026
Group: Nima Karimi

## Overview

`calculator_cfg.py` evaluates arithmetic expressions given on the command line:

```
python calculator_cfg.py "1+2*3"
7
```

It supports `+`, binary `-`, `*`, `^`, unary `-`, `log x base b`, parentheses and numbers (Lark's `NUMBER`, so integers and decimals).

## Program flow

```
input string
   │  parser.parse            (Lark, using grammar.lark)
   ▼
parse tree
   │  CalculateTree().transform
   ▼
AST (nested tuples)
   │  evaluate                (recursive)
   ▼
number
   │  format_result
   ▼
printed output
```

1. `main()` reads the expression from `sys.argv[1]`.
2. The Lark parser turns the string into a parse tree. Because the grammar is unambiguous, there is exactly one tree for each input.
3. The `CalculateTree` transformer converts the parse tree into an abstract syntax tree (AST).
4. `evaluate()` walks the AST recursively and computes the result.
5. `format_result()` turns the result into the output string, and `main()` prints it.

## The grammar

### Starting point

The assignment gives this ambiguous grammar:

```
exp -> exp '+' exp
exp -> exp '*' exp
exp -> exp '^' exp
exp -> exp '-' exp
exp -> '-' exp
exp -> 'log' exp 'base' exp
exp -> '(' exp ')'
exp -> number
```

It is ambiguous because it says nothing about precedence or associativity. For example, `1+2*3` has two parse trees, `(1+2)*3` and `1+(2*3)`, and `2^3^2` has two, `(2^3)^2` and `2^(3^2)`.

### Modified grammar

We remove the ambiguity by giving each precedence level its own nonterminal. Lower levels can only contain higher levels unless parentheses are used.

```
exp  -> exp '+' exp1
exp  -> exp '-' exp1
exp  -> exp1

exp1 -> exp1 '*' exp2
exp1 -> exp2

exp2 -> '-' exp2
exp2 -> 'log' exp 'base' exp2
exp2 -> exp3

exp3 -> exp4 '^' exp2
exp3 -> exp4

exp4 -> number
exp4 -> '(' exp ')'
```

| Level  | Operators            | Associativity  | Binds    |
|--------|----------------------|----------------|----------|
| `exp`  | `+`, binary `-`      | left           | loosest  |
| `exp1` | `*`                  | left           |          |
| `exp2` | unary `-`, `log…base`| prefix         |          |
| `exp3` | `^`                  | right          |          |
| `exp4` | numbers, `( )`       | —              | tightest |

In `grammar.lark` each rule has an alias (`plus`, `minus`, `times`, `neg`, `log`, `power`, `num`). The `?` before each rule name tells Lark to inline a node when it has only one child, so the tree only contains nodes for actual operations.

### Why the language is unchanged

The new grammar accepts exactly the same strings as the original. It only removes alternative parse trees, not strings: every string the old grammar accepted is still accepted, now with exactly one tree, the one matching the intended order of operations. A different grouping can still be written with parentheses.

Some cases worth checking:

- `2*-3`, `2+-3`, `2--3`: the right operand of `*`, `+`, `-` can start with unary minus because `exp1` and `exp2` include `'-' exp2`.
- `2^-1`: the exponent is `exp2`, not `exp3`, so it can be negative or a `log`.
- `log 8 base -2`: the base is `exp2`, so it can start with unary minus.

### check

`calculator_cfg.py` builds the parser with `parser="lalr"`. Lark's LALR(1) construction fails with a conflict error if the grammar is ambiguous, so the fact that the parser builds at all shows the grammar has a unique parse tree for every input.

##  Operation Order

**`*` binds tighter than `+` and `-`.** A `*` lives in `exp1`, which is below `exp` in the hierarchy, so `1+2*3` can only parse as `1+(2*3)` = 7.

**`+`, `-`, `*` are left-associative.** The rules are left-recursive (`exp -> exp '-' exp1`), so the right operand cannot contain another operator of the same level without parentheses. `1-2-3` parses as `(1-2)-3` = -4, not `1-(2-3)` = 2.

**`^` binds tighter than `*`.** `2^3*2` parses as `(2^3)*2` = 16.

**`^` is right-associative.** The rule `exp3 -> exp4 '^' exp2` puts the recursion on the right and only allows an atom (`exp4`) on the left. So `2^3^2` parses as `2^(3^2)` = 512, the usual mathematical convention.

**`^` binds tighter than unary minus.** Unary minus is at level `exp2`, above `^`. So `-3^2` parses as `-(3^2)` = -9, which matches standard math notation. To square a negative number you write `(-3)^2` = 9.

**Unary minus can repeat.** `exp2 -> '-' exp2` is recursive, so `--1` parses as `-(-1)` = 1.

**`log … base …` binds tighter than `+`, `-`, `*`.** The argument between `log` and `base` can be any expression, because the keyword `base` marks where it ends. The base is an `exp2`, so it cannot extend past a `+`, `-` or `*`. That gives:

- `log 8 base 2 + 1` = `(log 8 base 2) + 1` = 4
- `log 8 base 2 * 3` = `(log 8 base 2) * 3` = 9

The base *can* contain `^`, because `^` binds tighter than `log`. So `log 64 base 2^2` = `log 64 base 4` = 3. This choice is also what keeps the grammar unambiguous: if `log …` were an atom, then `log 8 base 2^2` could mean either `(log 8 base 2)^2` or `log 8 base (2^2)`.

## Methods

### `grammar.lark`

Defines the grammar above in Lark syntax. Imports `NUMBER` and whitespace (`WS`) from Lark's `common` library and ignores whitespace, so `log 8 base 2` and `2 ^ 3` work.

### Module-level setup (`calculator_cfg.py`)

- `GRAMMAR_PATH`: the path to `grammar.lark`, built from the location of `calculator_cfg.py` so the program works from any working directory.
- `parser`: a `Lark` object built from the grammar with the LALR parser.

### `class CalculateTree(Transformer)`

A Lark `Transformer` that converts the parse tree into an AST. Lark calls the method whose name matches each node's alias, working bottom-up, so each method receives its children already transformed. The AST is a nested tuple whose first element names the operation.

| Method   | Input children       | Returns                    |
|----------|----------------------|----------------------------|
| `num`    | a `NUMBER` token     | `("num", value)`           |
| `plus`   | left, right          | `("plus", left, right)`    |
| `minus`  | left, right          | `("minus", left, right)`   |
| `times`  | left, right          | `("times", left, right)`   |
| `power`  | base, exponent       | `("power", base, exp)`     |
| `neg`    | operand              | `("neg", operand)`         |
| `log`    | argument, base       | `("log", argument, base)`  |

`num` converts the token to `int` if the text has no decimal point or exponent, and to `float` otherwise. Keeping integers as `int` means results like `2^3^2` stay exact.

Example: `1+2*3` becomes

```
("plus", ("num", 1), ("times", ("num", 2), ("num", 3)))
```

### `evaluate(ast)`

Computes the value of an AST node by recursion on its structure:

- `num`: returns the stored number (base case).
- `plus`, `minus`, `times`: evaluates both children and applies `+`, `-`, `*`.
- `power`: evaluates both children and applies Python's `**`.
- `neg`: evaluates the child and negates it.
- `log`: evaluates both children and returns `math.log(argument, base)`.
- Any other tag raises `ValueError`.

The grouping was already fixed by the parser, so `evaluate` does not need to know anything about precedence; it just follows the tree.

### `format_result(value)`

Turns the result into the string to print. `math.log` and float inputs give `float` results, and floating-point error can make an exact answer slightly off (`math.log(1000, 10)` is `2.9999999999999996`). So any float within `1e-9` of an integer is printed as that integer (`3.0` → `3`). Other values are printed with `str`.

### `main()`

Checks that an expression was given (prints a usage message and exits otherwise), then runs parse → transform → evaluate → format and prints the result.

## Testing

All tests from the assignment pass:

| Input              | Output |
|--------------------|--------|
| `1+2*3`            | 7      |
| `2-(4+2)`          | -4     |
| `(3+2)*2`          | 10     |
| `--1`              | 1      |
| `2^3^2`            | 512    |
| `2^3+1`            | 9      |
| `2^3*2`            | 16     |
| `log 8 base 2`     | 3      |
| `log 8 base 2 + 1` | 4      |
| `-3^2`             | -9     |

Additional cases we tested:

| Input                       | Output | Checks                          |
|-----------------------------|--------|---------------------------------|
| `1-2-3`                     | -4     | left-associative `-`            |
| `2*-3`                      | -6     | unary minus after `*`           |
| `3 - -2`                    | 5      | binary then unary minus         |
| `2^-1`                      | 0.5    | negative exponent               |
| `(-3)^2`                    | 9      | parentheses override precedence |
| `log 1000 base 10`          | 3      | float rounding in output        |
| `log 8 base 2 * 3`          | 9      | `log` binds tighter than `*`    |
| `2 * log 8 base 2`          | 6      | `log` as right operand          |
| `log 2^3 base 2`            | 3      | expression as `log` argument    |
| `log 64 base 2^2`           | 3      | `^` inside the base             |
| `- log 8 base 2`            | -3     | unary minus before `log`        |
| `2^log 4 base 2`            | 4      | `log` as exponent               |
| `log log 16 base 2 base 2`  | 2      | nested `log`                    |
| `1.5*2`                     | 3      | decimal input                   |
| `2.5+1`                     | 3.5    | non-integer output              |
