"""
ast_nodes.py -- the Abstract Syntax Tree (AST)

The parser (phase 2) builds this tree, the semantic analyzer (phase 3) annotates it
(`etype` = type of an expression, `symbol` = symbol-table entry of a variable) and
the intermediate-code generator (phase 4) walks over it.

Parse tree vs AST (book, Chapter 3/5):
  * a parse tree shows EVERY grammar rule that was used (E, E', T, T', F ...),
  * an AST keeps only the meaningful nodes (BinaryOp, Assign, If ...).
"""
from dataclasses import dataclass, field
from typing import List, Optional


# ---------- Base classes ----------
@dataclass
class Node:
    line: int = 0
    col: int = 0


@dataclass
class Expr(Node):
    etype: str = ""          # filled in by the semantic analyzer: int/float/char/string/bool


# ---------- Program / statements ----------
@dataclass
class Program(Node):
    body: List[Node] = field(default_factory=list)


@dataclass
class VarDecl(Node):
    var_type: str = ""       # "int" | "float" | "char" | "string" | "bool"
    name: str = ""
    init: Optional[Node] = None
    symbol: object = None    # filled in by the semantic analyzer


@dataclass
class Assign(Node):
    name: str = ""
    value: Node = None
    symbol: object = None


@dataclass
class Print(Node):
    value: Node = None


@dataclass
class Block(Node):
    body: List[Node] = field(default_factory=list)


@dataclass
class If(Node):
    cond: Node = None
    then_block: Block = None
    else_block: Optional[Block] = None


@dataclass
class While(Node):
    cond: Node = None
    body: Block = None


# ---------- Expressions ----------
@dataclass
class BinaryOp(Expr):
    op: str = ""
    left: Node = None
    right: Node = None


@dataclass
class UnaryOp(Expr):
    op: str = ""
    operand: Node = None


@dataclass
class Literal(Expr):
    value: object = None
    lit_type: str = ""       # "int" | "float" | "char" | "string" | "bool"


@dataclass
class Variable(Expr):
    name: str = ""
    symbol: object = None


# ---------- Printing the tree in the terminal ----------
def fmt_value(value, lit_type):
    """How a literal is written in messages and in the tree."""
    if lit_type == "string":
        return f'"{value}"'
    if lit_type == "char":
        return f"'{value}'"
    if lit_type == "bool":
        return "true" if value else "false"
    return str(value)


def _label(n):
    """Text shown on a node."""
    if isinstance(n, Program):  return "Program"
    if isinstance(n, VarDecl):  return f"VarDecl: {n.var_type} {n.name}"
    if isinstance(n, Assign):   return f"Assign: {n.name}"
    if isinstance(n, Print):    return "Print"
    if isinstance(n, Block):    return "Block"
    if isinstance(n, If):       return "If"
    if isinstance(n, While):    return "While"
    if isinstance(n, BinaryOp): return f"BinaryOp: {n.op}"
    if isinstance(n, UnaryOp):  return f"UnaryOp: {n.op}"
    if isinstance(n, Literal):  return f"{fmt_value(n.value, n.lit_type)} ({n.lit_type})"
    if isinstance(n, Variable): return f"Variable: {n.name}"
    return "?"


def _children(n):
    """Children of a node: list of (branch-name, node)."""
    if isinstance(n, (Program, Block)):
        return [("", s) for s in n.body]
    if isinstance(n, VarDecl):
        return [("init", n.init)] if n.init else []
    if isinstance(n, (Assign, Print)):
        return [("", n.value)]
    if isinstance(n, If):
        kids = [("cond", n.cond), ("then", n.then_block)]
        if n.else_block:
            kids.append(("else", n.else_block))
        return kids
    if isinstance(n, While):
        return [("cond", n.cond), ("body", n.body)]
    if isinstance(n, BinaryOp):
        return [("left", n.left), ("right", n.right)]
    if isinstance(n, UnaryOp):
        return [("operand", n.operand)]
    return []


def draw_tree(node, prefix="", is_last=True, edge="", root=True):
    """Prints the tree with box-drawing lines in the terminal."""
    text = (edge + ": " if edge else "") + _label(node)
    if root:
        print(text)
        child_prefix = ""
    else:
        print(prefix + ("└── " if is_last else "├── ") + text)
        child_prefix = prefix + ("    " if is_last else "│   ")
    kids = _children(node)
    for i, (e, c) in enumerate(kids):
        draw_tree(c, child_prefix, i == len(kids) - 1, e, False)


def to_dot(root):
    """Converts the tree to Graphviz DOT text (so it can be drawn as a picture)."""
    lines = ["digraph AST {",
             '  node [shape=box, style="rounded,filled", fillcolor="#eef3ff"];']
    counter = [0]

    def visit(n):
        my = counter[0]
        counter[0] += 1
        lbl = _label(n).replace('"', '\\"')
        lines.append(f'  n{my} [label="{lbl}"];')
        for e, c in _children(n):
            cid = visit(c)
            attr = f' [label="{e}"]' if e else ""
            lines.append(f"  n{my} -> n{cid}{attr};")
        return my

    visit(root)
    lines.append("}")
    return "\n".join(lines)
