"""Tests for interpreter.py. Run with: python -m unittest -v interpreter_test.py"""
import unittest

from interpreter import run

# (program, expected output)
CASES = [
    # Lazy evaluation / lambda printing
    (r"\x.(\y.y)x", r"(\x.((\y.y) x))"),
    (r"(\x.a x) ((\x.x)b)", "(a ((\\x.x) b))"),
    (r"(\x.x) a", "a"),

    # Part 1: arithmetic
    (r"(\x.x) (1--2)", "3.0"),
    (r"(\x.x) (1---2)", "-1.0"),
    (r"(\x.x + 1) 5", "6.0"),
    (r"(\x.x * x) 3", "9.0"),
    (r"(\x.\y.x + y) 3 4", "7.0"),
    (r"1-2*3-4", "-9.0"),
    (r"(\x.x * x) 2 * 3", "12.0"),
    (r"(\x.x * x) (-2) * (-3)", "-12.0"),
    (r"((\x.x * x) (-2)) * (-3)", "-12.0"),
    (r"(\x.x) (---2)", "-2.0"),
    (r"(\x.x * x) -2 * -3", "((\\x.(x * x)) - -6.0)"),
    (r"((\x.x * x) -2) * -3", "(((\\x.(x * x)) - 2.0) * -3.0)"),
    (r"(\x.x) ---2", "((\\x.x) - 2.0)"),

    # Part 2: conditionals, bindings, fix
    (r"if 0 then 2 else 1", "1.0"),
    (r"if 1 then 2 else 2", "2.0"),
    (r"if 0 then 2 else if 1 then 3 else 4", "3.0"),
    (r"if 0 then 2 else if 0 then 3 else 4", "4.0"),
    (r"if 0 == 0 then 5 else 6", "5.0"),
    (r"if 0 <= 1 then 6 else 7", "6.0"),
    (r"if 1 <= 0 then 6 else 7", "7.0"),
    (r"let x = 1 in if x == 1 then 8 else 9", "8.0"),
    (r"let x = 0 in if x == 1 then 8 else 9", "9.0"),
    (r"let f = \x.x in f 10", "10.0"),
    (r"let f = \x.x+1 in f 10", "11.0"),
    (r"let f = \x.x*6 in let g = \x.x+1 in f (g 1)", "12.0"),
    (r"let f = \x.x*6 in let g = \x.x+1 in g (f 2)", "13.0"),
    (r"let f = \x.x*6 in let f = \x.x+1 in f (f 2) + 10", "14.0"),
    (r"letrec f = \n. if n==0 then 1 else n*f(n-1) in f 4", "24.0"),
    (r"letrec f = \n. if n==0 then 0 else 1 + 2*(n-1) + f(n-1) in f 6", "36.0"),
    (r"fix (\f.\n. if n == 0 then 1 else n * f (n - 1)) 3", "6.0"),

    # Part 3: sequencing and lists
    (r"1 ;; 2", "1.0 ;; 2.0"),
    (r"1 ;; 2 ;; 3", "1.0 ;; 2.0 ;; 3.0"),
    (r"1+1 ;; (\x.x)a ;; (\x.x+x)2", "2.0 ;; a ;; 4.0"),
    (r"#", "#"),
    (r"1:2:3:#", "(1.0 : (2.0 : (3.0 : #)))"),
    (r"(\x.x) #", "#"),
    (r"(\x.\y.x) 1:# a", "(1.0 : #)"),
    (r"(\x.\y.y) a 1:#", "(1.0 : #)"),
    (r"let f = \x.x+1 in (f 1) : (f 2) : (f 3) : #", "(2.0 : (3.0 : (4.0 : #)))"),
    (r"1:2 == 1:2", "1.0"),
    (r"1:2 == 1:3", "0.0"),
    (r"1:2:# == 1:2:#", "1.0"),
    (r"(1-2) : (2+2) : # == (-1):4:#", "1.0"),
    (r"hd (1:2:#)", "1.0"),
    (r"hd 1:2:#", "1.0"),
    (r"tl (1:2:#)", "(2.0 : #)"),
    (r"tl 1:2:#", "(2.0 : #)"),
    (r"letrec map = \f. \xs. if xs==# then # else (f (hd xs)) : (map f (tl xs)) "
     r"in (map (\x.x+1) (1:2:3:#))", "(2.0 : (3.0 : (4.0 : #)))"),

    # Precedence checks: operators outside and inside each other
    (r"1 + 2 * 3", "7.0"),
    (r"2 * 3 + 1", "7.0"),
    (r"1 - 2 - 3", "-4.0"),
    (r"8 - 4 * 2 - 1", "-1.0"),
    (r"if 1 == 1 then 2 else 3 + 4", "2.0"),
    (r"(if 0 then 2 else 3) * 2", "6.0"),
    (r"(\x.x) 2 + 1", "3.0"),
    (r"2 + (\x.x) 1", "3.0"),
    (r"1 == 1 == 1", "1.0"),
    (r"hd 1:2:# + 10", "11.0"),
    (r"(\x.x + 1) (hd 5:#)", "6.0"),
    (r"1 - -1", "2.0"),
    (r"-2 * 3", "-6.0"),
    (r"1 // comment here", "1.0"),
]


class InterpreterTests(unittest.TestCase):
    def test_cases(self):
        for src, expected in CASES:
            with self.subTest(src=src):
                self.assertEqual(run(src), expected)

    def test_laziness_unused_argument_not_evaluated(self):
        # 1:(hd #) would fail if evaluated eagerly; the tail is never forced here.
        self.assertEqual(run(r"(\x.\y.x) 1 (hd #)"), "1.0")

    def test_capture_avoidance(self):
        # (\x.\y.x) y must not capture the free y.
        self.assertEqual(run(r"((\x.\y.x) y) 1"), "y")

    def test_sample_program_file_contents(self):
        src = """
letrec f = \\x. if x==0 then 1 else x * f(x-1) in f 5
;;
letrec fib = \\ n.
    if n==0 then 0 else
        if n==1 then 1 else
            fib(n-2)+fib(n-1)
in
fib 10
;;
letrec insert = \\x.\\xs.
  if xs == # then
    x : #
  else if (x <= (hd xs)) then
    x : xs
  else
    (hd xs) : (insert x (tl xs))
in
letrec sort = \\xs.
  if xs == # then
    #
  else
    insert (hd xs) (sort (tl xs))
in
sort (5 : 3 : 4 : 3 : 1 : #)
"""
        self.assertEqual(run(src),
                         "120.0 ;; 55.0 ;; (1.0 : (3.0 : (3.0 : (4.0 : (5.0 : #)))))")


if __name__ == "__main__":
    unittest.main()
