# ======================================================================
# Demo of the THEORY part of the parser (Chapters 5 and 6 of the book):
#   left recursion removal, left factoring, FIRST/FOLLOW, LL(1) table, parser trace.
#
# Run from the project root folder:   python -m tests.test_grammar
# ======================================================================
import sys
sys.stdout.reconfigure(encoding="utf-8")

from compiler.grammar import (Grammar, mini_grammar, LEFT_RECURSIVE_EXPR_TEXT,
                              print_sets, print_table, print_trace)
from compiler.lexer import tokenize

print("=" * 70)
print("1) Eliminating LEFT RECURSION  (A -> A alpha | beta  =>  A -> beta A',  A' -> alpha A' | ε)")
print("=" * 70)
g = Grammar("Expr", LEFT_RECURSIVE_EXPR_TEXT)
print("Before:\n" + str(g))
print("\nAfter:\n" + str(g.eliminate_left_recursion()))

print("\n" + "=" * 70)
print("2) LEFT FACTORING   (S -> iEtS | iEtSeS | a)")
print("=" * 70)
g = Grammar("S", "S -> i E t S | i E t S e S | a\nE -> b")
print("Before:\n" + str(g))
print("\nAfter:\n" + str(g.left_factor()))

print("\n" + "=" * 70)
print("3) FIRST and FOLLOW of the classic expression grammar (book example)")
print("=" * 70)
g = Grammar("E", """
E  -> T E'
E' -> PLUS T E' | ε
T  -> F T'
T' -> MUL F T' | ε
F  -> LPAREN E RPAREN | ID
""")
print_sets(g)

print("\n" + "=" * 70)
print("4) The grammar of OUR language")
print("=" * 70)
g = mini_grammar()
print(g)
print()
print_sets(g)
print()
print_table(g)

print("\n" + "=" * 70)
print("5) The grammar of the book that is NOT LL(1)  (S -> iEtSS' | a ; S' -> eS | ε)")
print("=" * 70)
g2 = Grammar("S", "S -> i E t S S' | a\nS' -> e S | ε\nE -> b")
print_table(g2)

print("\n" + "=" * 70)
print("6) Predictive parser trace for:  int x = 5 + 3;")
print("=" * 70)
types = [t.type for t in tokenize("int x = 5 + 3;")[:-1]]
ok, steps, msg = mini_grammar().predictive_parse(types)
print_trace(steps)
print("Result:", msg)
