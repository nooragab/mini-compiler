# ======================================================================
# Demo of PHASE 3 (Semantic analyzer): symbol table + errors + warnings.
# Run from the project root folder:   python -m tests.test_semantic
# ======================================================================
import sys
sys.stdout.reconfigure(encoding="utf-8")

from compiler.syntax_parser import parse, ParseError
from compiler.lexer import LexerError
from compiler.semantic import analyze

tests = [
    # ---- valid ----
    ("valid: a complete program", """
    int x = 10;
    float y = 2.5;
    while (x > 0) {
        float z = x * y;
        print(z);
        x = x - 3;
    }
    """),
    ("valid: int -> float coercion", "float f = 5; print(f);"),
    ("valid: all 5 types", 'int i = 1; float f = 1.5; char c = \'a\'; string s = "hi"; bool b = true; print(i); print(f); print(c); print(s); print(b);'),
    # ---- errors ----
    ("undeclared variable (assignment)", "x = 5;"),
    ("undeclared variable (use)", "int a = b + 1;"),
    ("redeclaration", "int a = 1; int a = 2;"),
    ("float -> int is forbidden", "int a = 2.5;"),
    ("string -> int", 'int a = "5";'),
    ("int -> bool", "bool b = 5;"),
    ("out of scope", "{ int t = 1; } print(t);"),
    ("condition must be bool", "int x = 1; if (x) { print(x); }"),
    ("bad operands", 'string s = "a"; int n = s + 1;'),
    ("&& needs bool", "int a = 1; bool b = a && true;"),
    ("compare different types", 'bool b = 1 == "1";'),
    # ---- warnings ----
    ("warning: unused variable", "int unused = 5;"),
    ("warning: used before initialization", "int x; int y = x + 1; print(y);"),
    ("warning: division by zero", "int a = 10 / 0; print(a);"),
    ("many errors together", "int a = 1; int a = 2; b = 3; int c = 1.5;"),
]

for title, code in tests:
    print("\n" + "=" * 60)
    print("Test:", title)
    print("Code:", code.strip())
    try:
        table, errors, warnings = analyze(parse(code))
    except (ParseError, LexerError) as e:
        print(e)
        continue
    for d in errors + warnings:
        print(d)
    if not errors:
        print("No semantic errors.")
        table.print_table()
