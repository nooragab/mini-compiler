"""
icg.py -- PHASE 4: Intermediate Code Generation (Three-Address Code)

Input : the annotated AST (after the semantic analysis succeeded)
Output: a list of three-address instructions

Book, Chapter 3: the intermediate representation "should be easy to produce and easy
to translate into the target machine". Every instruction has at most ONE operator on
the right-hand side, and temporaries (t1, t2 ...) hold the intermediate results:

        position = initial + rate * 60            becomes

        t1 = inttofloat(60)
        t2 = rate * t1
        t3 = initial + t2
        position = t3

Where the semantic phase allowed a COERCION (int used as float) this phase inserts the
explicit conversion  inttofloat(...).

Control flow uses labels and jumps:
        if (c) A else B       ifFalse c goto L1 ; A ; goto L2 ; L1: ; B ; L2:
        while (c) A           L1: ; ifFalse c goto L2 ; A ; goto L1 ; L2:
"""
from dataclasses import dataclass
from .ast_nodes import *


@dataclass
class Const:
    value: object
    type: str

    def __str__(self):
        if self.type == "string":
            return f'"{self.value}"'
        if self.type == "char":
            return f"'{self.value}'"
        if self.type == "bool":
            return "true" if self.value else "false"
        return str(self.value)


def fmt(o):
    return str(o)          # Const has __str__, names are already strings


@dataclass
class Instr:
    op: str                # assign | binop | unop | i2f | label | goto | iffalse | print
    a: object = None       # first operand  (a name string or a Const)
    b: object = None       # second operand
    dst: str = None        # destination (variable or temporary)
    operator: str = None   # + - * / < > ... (for binop / unop)
    typ: str = None        # type the operation works on (decides ADD vs ADDF later)
    target: str = None     # label name (label / goto / iffalse)

    def __str__(self):
        if self.op == "assign":  return f"{self.dst} = {fmt(self.a)}"
        if self.op == "binop":   return f"{self.dst} = {fmt(self.a)} {self.operator} {fmt(self.b)}"
        if self.op == "unop":    return f"{self.dst} = {self.operator}{fmt(self.a)}"
        if self.op == "i2f":     return f"{self.dst} = inttofloat({fmt(self.a)})"
        if self.op == "label":   return f"{self.target}:"
        if self.op == "goto":    return f"goto {self.target}"
        if self.op == "iffalse": return f"ifFalse {fmt(self.a)} goto {self.target}"
        if self.op == "print":   return f"print {fmt(self.a)}"
        return "?"


class TACProgram:
    def __init__(self):
        self.instrs = []
        self.temps = {}        # temporary name -> type
        self.types = {}        # every variable / temporary -> type

    def print_code(self):
        for ins in self.instrs:
            print(str(ins) if ins.op == "label" else "    " + str(ins))


class TACGenerator:
    def __init__(self, symbol_table):
        self.prog = TACProgram()
        self.taken = {s.unique_name for s in symbol_table.history}   # user names: temps must not clash
        self.t_count = 0
        self.l_count = 0
        for s in symbol_table.history:
            self.prog.types[s.unique_name] = s.type

    # ---------------------------------------------------------------- helpers
    def new_temp(self, typ):
        while True:
            self.t_count += 1
            name = f"t{self.t_count}"
            if name not in self.taken:
                break
        self.prog.temps[name] = typ
        self.prog.types[name] = typ
        return name

    def new_label(self):
        self.l_count += 1
        return f"L{self.l_count}"

    def emit(self, **kw):
        self.prog.instrs.append(Instr(**kw))

    def to_float(self, operand):
        t = self.new_temp("float")
        self.emit(op="i2f", a=operand, dst=t, typ="float")
        return t

    # ------------------------------------------------------------- entry point
    def generate(self, program):
        for stmt in program.body:
            self.gen_stmt(stmt)
        return self.prog

    # -------------------------------------------------------------- statements
    def gen_stmt(self, n):
        if isinstance(n, VarDecl):
            if n.init is not None:
                self.gen_store(n.symbol.unique_name, n.var_type, n.init)
        elif isinstance(n, Assign):
            self.gen_store(n.symbol.unique_name, n.symbol.type, n.value)
        elif isinstance(n, Print):
            v = self.gen_expr(n.value)
            self.emit(op="print", a=v, typ=n.value.etype)
        elif isinstance(n, Block):
            for s in n.body:
                self.gen_stmt(s)
        elif isinstance(n, If):
            c = self.gen_expr(n.cond)
            l_else = self.new_label()
            self.emit(op="iffalse", a=c, target=l_else)
            self.gen_stmt(n.then_block)
            if n.else_block:
                l_end = self.new_label()
                self.emit(op="goto", target=l_end)
                self.emit(op="label", target=l_else)
                self.gen_stmt(n.else_block)
                self.emit(op="label", target=l_end)
            else:
                self.emit(op="label", target=l_else)
        elif isinstance(n, While):
            l_start, l_end = self.new_label(), self.new_label()
            self.emit(op="label", target=l_start)
            c = self.gen_expr(n.cond)
            self.emit(op="iffalse", a=c, target=l_end)
            self.gen_stmt(n.body)
            self.emit(op="goto", target=l_start)
            self.emit(op="label", target=l_end)

    def gen_store(self, dst, dst_type, expr):
        v = self.gen_expr(expr)
        if dst_type == "float" and expr.etype == "int":      # coercion int -> float
            v = self.to_float(v)
        self.emit(op="assign", a=v, dst=dst, typ=dst_type)

    # ------------------------------------------------------------- expressions
    def gen_expr(self, n):
        """Generates the code of an expression and returns the operand that holds its value."""
        if isinstance(n, Literal):
            return Const(n.value, n.lit_type)
        if isinstance(n, Variable):
            return n.symbol.unique_name
        if isinstance(n, UnaryOp):
            a = self.gen_expr(n.operand)
            t = self.new_temp(n.etype)
            self.emit(op="unop", a=a, dst=t, operator=n.op, typ=n.etype)
            return t
        if isinstance(n, BinaryOp):
            a, b = self.gen_expr(n.left), self.gen_expr(n.right)
            lt, rt = n.left.etype, n.right.etype
            if {lt, rt} == {"int", "float"}:                  # mixed arithmetic / comparison
                if lt == "int":
                    a = self.to_float(a)
                else:
                    b = self.to_float(b)
                operand_type = "float"
            else:
                operand_type = lt
            t = self.new_temp(n.etype)
            self.emit(op="binop", a=a, b=b, dst=t, operator=n.op, typ=operand_type)
            return t
        raise TypeError(f"unknown expression node {n!r}")


def generate(program, symbol_table):
    return TACGenerator(symbol_table).generate(program)
