# ======================================================================
# Demo of PHASE 2 (Parser): draws the AST, or prints all the syntax errors.
#
# Run from the project root folder:   python -m tests.test_parser
# ======================================================================
import sys
sys.stdout.reconfigure(encoding="utf-8")    # so the tree lines show correctly on Windows

from compiler.syntax_parser import parse, ParseError
from compiler.lexer import LexerError
from compiler.ast_nodes import draw_tree

tests = [
    "int x = 5 + 3 * 2;",
    "x = a - b - c;",                        # left associativity:  (a - b) - c
    """
    int x = 10;
    string s = "hi";
    while (x > 0) {
        if (x < 5) { print(s); } else { print(x); }
        x = x - 3;
    }
    """,
    # ---- syntax errors ----
    "int x = 5",
    "x = (3 + 4;",
    "if x > 3 { print(x); }",
    "print x;",
    "int a = ; int b = 2; c = ;",           # two errors in one run (panic-mode recovery)
]

for code in tests:
    print("\n" + "=" * 50)
    print("Code:", code.strip())
    try:
        draw_tree(parse(code))
    except (ParseError, LexerError) as e:
        print(e)
