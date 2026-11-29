# ======================================================================
# Demo of PHASE 1 (Lexer): prints the token table, or the lexical errors.
#
# Run from the project root folder (the one that contains `compiler` and `tests`):
#       python -m tests.test_lexer
#
# To add a test: add a code string to the `tests` list below and run it again.
# ======================================================================
from compiler.lexer import scan, print_token_table, print_book_notation

tests = [
    # ---- valid code ----
    "position = initial + rate * 60;",
    'int a = 1; float b = 2.5; char c = \'x\'; string s = "hi"; bool ok = true;',
    "if (a < 2 && a <= 3 || !(a == 1)) { print(a); }   // a comment",
    # ---- lexical errors (each one is reported, the scanner recovers in panic mode) ----
    "x = 5 @ 3;",
    "int 1x23 = 5;",
    "float f = 3.5.2;",
    "char c = 'AB';",
    'string s = "hello;',
]

for code in tests:
    print("\n" + "=" * 60)
    print("Code:", code)
    tokens, errors, _ = scan(code)
    if errors:
        for e in errors:
            print(e)
    else:
        print_token_table(tokens)
        print("\nBook notation:", end=" ")
        print_book_notation(tokens)
