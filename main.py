"""
main.py -- runs the whole mini compiler on a source file.

    source code -> Lexer -> tokens -> Parser -> AST -> Semantic Analyzer
                -> Intermediate code -> Optimizer -> Code generator -> (VM) output

Usage:
    python main.py examples/valid.mc                  all phases + run the program
    python main.py examples/valid.mc --phase lexer    stop after one phase
    python main.py FILE --table tree                  symbol table organisation:
                                                      unordered | ordered | tree | hash (default)
    python main.py FILE --trace                       also show the LL(1) predictive-parser trace

Phases: lexer, parser, semantic, icg, opt, asm, run, all (default)
"""
import argparse
import sys

from compiler.lexer import scan, print_token_table, print_book_notation
from compiler.syntax_parser import parse_tokens, ParseError
from compiler.ast_nodes import draw_tree
from compiler.semantic import analyze
from compiler.icg import generate as gen_tac
from compiler.optimizer import optimize
from compiler.codegen import generate as gen_asm
from compiler.vm import run as run_vm, VMError
from compiler.grammar import mini_grammar, print_trace

PHASES = ["lexer", "parser", "semantic", "icg", "opt", "asm", "run"]


def banner(title):
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def compile_source(source, upto="run", table_kind="hash", trace=False):
    want = PHASES.index(upto) if upto != "all" else len(PHASES) - 1

    # ---------------- 1. lexical analysis ----------------
    banner("PHASE 1: LEXICAL ANALYSIS   (source code -> tokens)")
    tokens, errors, _ = scan(source)
    if errors:
        print("\n".join(errors))
        print(f"\n{len(errors)} lexical error(s). Compilation stopped.")
        return False
    print_token_table(tokens)
    print("\nIn the notation of the book:")
    print_book_notation(tokens)
    if want < 1:
        return True

    # ---------------- 2. syntax analysis -----------------
    banner("PHASE 2: SYNTAX ANALYSIS   (tokens -> abstract syntax tree)")
    try:
        program = parse_tokens(tokens)
    except ParseError as e:
        print("\n".join(e.errors))
        print(f"\n{len(e.errors)} syntax error(s). Compilation stopped.")
        return False
    draw_tree(program)
    if trace:
        print("\nLL(1) predictive parser trace:")
        ok, steps, msg = mini_grammar().predictive_parse([t.type for t in tokens[:-1]])
        print_trace(steps, limit=40)
        print("Result:", msg)
    if want < 2:
        return True

    # ---------------- 3. semantic analysis ---------------
    banner("PHASE 3: SEMANTIC ANALYSIS   (types, scopes, symbol table)")
    table, errors, warnings = analyze(program, table_kind)
    table.print_table()
    print()
    table.print_structure()
    for d in errors + warnings:
        print(d)
    if errors:
        print(f"\n{len(errors)} semantic error(s), {len(warnings)} warning(s). Compilation stopped.")
        return False
    print(f"\nNo semantic errors ({len(warnings)} warning(s)).")
    if want < 3:
        return True

    # ---------------- 4. intermediate code ---------------
    banner("PHASE 4: INTERMEDIATE CODE   (three-address code)")
    tac = gen_tac(program, table)
    tac.print_code()
    if want < 4:
        return True

    # ---------------- 5. optimization --------------------
    banner("PHASE 5: OPTIMIZATION   (constant folding, copy elimination ...)")
    opt, log = optimize(tac)
    opt.print_code()
    print(f"\n{len(tac.instrs)} instructions  ->  {len(opt.instrs)} instructions")
    for line in log:
        print("  *", line)
    if want < 5:
        return True

    # ---------------- 6. code generation -----------------
    banner("PHASE 6: CODE GENERATION   (assembly for a 2-register machine)")
    asm = gen_asm(opt, table)
    asm.print_code()
    if want < 6:
        return True

    # ---------------- run -----------------------------------
    banner("PROGRAM OUTPUT   (the assembly executed by the virtual machine)")
    try:
        for line in run_vm(asm):
            print(line)
    except VMError as e:
        print(e)
        return False
    return True


def main():
    ap = argparse.ArgumentParser(description="Mini compiler")
    ap.add_argument("file", help="source file (e.g. examples/valid.mc)")
    ap.add_argument("--phase", default="all", choices=PHASES + ["all"])
    ap.add_argument("--table", default="hash", choices=["unordered", "ordered", "tree", "hash"])
    ap.add_argument("--trace", action="store_true", help="show the LL(1) parser trace")
    args = ap.parse_args()
    with open(args.file, encoding="utf-8") as f:
        source = f.read()
    ok = compile_source(source, args.phase, args.table, args.trace)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
