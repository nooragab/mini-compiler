# ======================================================================
# Demo of PHASES 4-6: three-address code, optimization, assembly, execution.
# Run from the project root folder:   python -m tests.test_backend
# ======================================================================
import sys
sys.stdout.reconfigure(encoding="utf-8")

from compiler.syntax_parser import parse
from compiler.semantic import analyze
from compiler.icg import generate as gen_tac
from compiler.optimizer import optimize
from compiler.codegen import generate as gen_asm
from compiler.vm import run

# the example of the book (Chapter 3)
code = """
float position = 0.0;
float initial = 1.5;
float rate = 2.0;
position = initial + rate * 60;
print(position);
"""
print("Source:", code)
program = parse(code)
table, errors, warnings = analyze(program)

print("--- Intermediate code (the book:  t1 = inttofloat(60) ...) ---")
tac = gen_tac(program, table)
tac.print_code()

print("\n--- After optimization ---")
opt, log = optimize(tac)
opt.print_code()
for line in log:
    print("  *", line)

print("\n--- Assembly ---")
asm = gen_asm(opt, table)
asm.print_code()

print("\n--- Output ---")
print("\n".join(run(asm)))
