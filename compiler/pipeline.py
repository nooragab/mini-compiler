"""
pipeline.py -- runs ALL the phases on a source text and returns every intermediate result.

The command-line program (main.py) prints each phase; the web interface (app.py) needs the
results as data so it can draw them.  This file does not change any phase, it only calls them
in the same order as main.py and stops at the first phase that fails.
"""
import io
from contextlib import redirect_stdout
from dataclasses import dataclass, field

from .lexer import scan
from .syntax_parser import parse_tokens, ParseError
from .ast_nodes import (draw_tree, _label, _children, Program, VarDecl, Assign, Print,
                        Block, If, While, BinaryOp, UnaryOp, Literal, Variable)
from .semantic import analyze
from .icg import generate as gen_tac
from .optimizer import optimize
from .codegen import generate as gen_asm
from .vm import run as run_vm, VMError
from .grammar import mini_grammar

PHASES = [
    ("lexical",  "Lexical analysis"),
    ("syntax",   "Syntax analysis"),
    ("semantic", "Semantic analysis"),
    ("icg",      "Intermediate code"),
    ("opt",      "Optimization"),
    ("codegen",  "Code generation"),
    ("run",      "Execution"),
]


@dataclass
class Result:
    source: str
    table_kind: str = "hash"
    status: dict = field(default_factory=lambda: {k: "skipped" for k, _ in PHASES})
    # phase 1
    tokens: list = None
    lex_errors: list = field(default_factory=list)
    # phase 2
    program: object = None
    syntax_errors: list = field(default_factory=list)
    tree_text: str = ""
    tree_dot: str = ""
    ast_nodes: int = 0
    ast_depth: int = 0
    # phase 3
    table: object = None
    sem_errors: list = field(default_factory=list)
    sem_warnings: list = field(default_factory=list)
    structure_text: str = ""
    # phase 4-6
    tac: object = None
    tac_text: str = ""
    opt: object = None
    opt_text: str = ""
    opt_log: list = field(default_factory=list)
    asm: object = None
    asm_lines: list = field(default_factory=list)
    # execution
    output: list = field(default_factory=list)
    trace: list = field(default_factory=list)
    runtime_error: str = ""


def _capture(fn, *args):
    buf = io.StringIO()
    with redirect_stdout(buf):
        fn(*args)
    return buf.getvalue().rstrip("\n")


_STATEMENTS = (Program, VarDecl, Assign, Print, Block, If, While)
_OPERATORS = (BinaryOp, UnaryOp)


def ast_dot(root):
    """The AST as Graphviz DOT text: statements, operators and leaves are drawn differently."""
    out = ["digraph AST {",
           '  bgcolor="transparent"; rankdir=TB; nodesep=0.35; ranksep=0.45;',
           '  node [fontname="Helvetica", fontsize=11, color="#8794A6", fontcolor="#1B2A41"];',
           '  edge [fontname="Helvetica", fontsize=9, color="#8794A6", fontcolor="#5B6778", arrowsize=0.6];']
    counter = [0]

    def visit(n):
        me = counter[0]
        counter[0] += 1
        label = _label(n).replace('"', '\\"')
        if isinstance(n, _STATEMENTS):
            style = 'shape=box, style="rounded,filled", fillcolor="#DCE6F2", color="#1F4E79"'
        elif isinstance(n, _OPERATORS):
            style = 'shape=ellipse, style=filled, fillcolor="#ECE8F5", color="#6B5B9A"'
        elif isinstance(n, Literal):
            style = 'shape=box, style=filled, fillcolor="#FAF1DC", color="#B58A2B"'
        elif isinstance(n, Variable):
            style = 'shape=box, style=filled, fillcolor="#E4F0E8", color="#3E7D5B"'
        else:
            style = 'shape=box, style=filled, fillcolor="#F4F6F9"'
        out.append(f'  n{me} [label="{label}", {style}];')
        for edge, child in _children(n):
            cid = visit(child)
            attr = f' [label="{edge}"]' if edge else ""
            out.append(f"  n{me} -> n{cid}{attr};")
        return me

    visit(root)
    out.append("}")
    return "\n".join(out)


def ast_stats(root):
    """(number of nodes, depth) of the tree."""
    def walk(n):
        kids = [walk(c) for _, c in _children(n)]
        return (1 + sum(k[0] for k in kids), 1 + max((k[1] for k in kids), default=0))
    return walk(root)


def ll1_trace(tokens):
    """Trace of the table-driven LL(1) predictive parser (theory part, Chapter 6)."""
    ok, steps, msg = mini_grammar().predictive_parse([t.type for t in tokens[:-1]])
    return ok, steps, msg


def run_pipeline(source, table_kind="hash"):
    r = Result(source=source, table_kind=table_kind)

    # 1. lexical
    tokens, errors, _ = scan(source)
    r.tokens, r.lex_errors = tokens, errors
    if errors:
        r.status["lexical"] = "error"
        return r
    r.status["lexical"] = "ok"

    # 2. syntax
    try:
        r.program = parse_tokens(tokens)
    except ParseError as e:
        r.syntax_errors = list(e.errors)
        r.status["syntax"] = "error"
        return r
    r.tree_text = _capture(draw_tree, r.program)
    r.tree_dot = ast_dot(r.program)
    r.ast_nodes, r.ast_depth = ast_stats(r.program)
    r.status["syntax"] = "ok"

    # 3. semantic
    r.table, r.sem_errors, r.sem_warnings = analyze(r.program, table_kind)
    r.structure_text = _capture(r.table.print_structure)
    if r.sem_errors:
        r.status["semantic"] = "error"
        return r
    r.status["semantic"] = "ok"

    # 4. intermediate code
    r.tac = gen_tac(r.program, r.table)
    r.tac_text = _capture(r.tac.print_code)
    r.status["icg"] = "ok"

    # 5. optimization
    r.opt, r.opt_log = optimize(r.tac)
    r.opt_text = _capture(r.opt.print_code)
    r.status["opt"] = "ok"

    # 6. code generation
    r.asm = gen_asm(r.opt, r.table)
    r.asm_lines = [str(a) for a in r.asm.code]
    r.status["codegen"] = "ok"

    # 7. execution on the virtual machine
    try:
        run_vm(r.asm, trace=r.trace, out=r.output)
        r.status["run"] = "ok"
    except VMError as e:
        r.runtime_error = str(e)
        r.status["run"] = "error"
    return r