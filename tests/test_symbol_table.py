# ======================================================================
# Demo of the SYMBOL TABLE (Chapter 4 of the book).
# Run from the project root folder:   python -m tests.test_symbol_table
# ======================================================================
import sys
sys.stdout.reconfigure(encoding="utf-8")

from compiler.symbol_table import SymbolTable
from compiler.syntax_parser import parse
from compiler.semantic import analyze

print("=" * 70)
print("1) The hash-table example of the book: frog, tree, hill, bird, bad, cat  (size 6)")
print("   Hash(name) = (length + ASCII of the first letter) % 6")
print("=" * 70)
for w in ["frog", "tree", "hill", "bird", "bad", "cat"]:
    st = SymbolTable("hash", hash_size=6)
    print(f"  hash({w}) = ({len(w)} + {ord(w[0])}) % 6 = {st.scopes[0].hash(w)}")
st = SymbolTable("hash", hash_size=6)
for w in ["frog", "tree", "hill", "bird", "bad", "cat"]:
    st.declare(w, "int", 1, 1)
st.print_structure()

print("\n" + "=" * 70)
print("2) The same names in the 4 organisations")
print("=" * 70)
for kind in ["unordered", "ordered", "tree", "hash"]:
    st = SymbolTable(kind)
    for w in ["frog", "tree", "hill", "bird", "bad", "cat", "z1", "och"]:
        st.declare(w, "int", 1, 1)
    for w in ["frog", "och", "cat"]:
        st.lookup(w)
    print()
    st.print_structure()

print("\n" + "=" * 70)
print("3) The CROSS-REFERENCE table of the book (Chapter 4 exercise)")
print("=" * 70)
code = open("examples/book_example.mc", encoding="utf-8").read()
table, errors, warnings = analyze(parse(code))
table.print_table()
print()
for d in errors + warnings:
    print(d)

print("\n" + "=" * 70)
print("4) SCOPES: the inner x hides the outer x, leaving the block restores it")
print("=" * 70)
code = """
int x = 1;
{
    float x = 2.5;
    print(x);
}
print(x);
"""
table, errors, warnings = analyze(parse(code))
table.print_table()
