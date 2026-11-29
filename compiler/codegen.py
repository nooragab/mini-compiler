"""
codegen.py -- PHASE 6: Code Generation

Input : optimized three-address code + symbol table (addresses of the variables)
Output: assembly code for a small register machine (2 registers: R1, R2)

Book, Chapter 3: "The code generator takes as input an intermediate representation and
maps it into the target language ... registers or memory locations are selected for each
variable ... and the intermediate instructions are translated into sequences of machine
instructions". The book's example (F = floating point):

        t1 = id3 * 60.0                LDF  R2, id3
        id1 = id2 + t1       ==>       MULF R2, R2, #60.0
                                       LDF  R1, id2
                                       ADDF R1, R1, R2
                                       STF  id1, R1

Instruction set used here
    LD / LDF  reg, src         load  (src = memory name or #constant)
    ST / STF  dst, reg         store
    ADD SUB MUL DIV (+F)       reg = reg op operand        (F = floating point version)
    NEG / NEGF, NOT            unary operators
    CMPLT CMPGT CMPLE CMPGE CMPEQ CMPNE   comparison, result 0/1 (false/true)
    AND OR                     logical operators
    ITOF reg, reg              int -> float conversion
    JMP label / JZ reg, label  jump / jump if the register is false (zero)
    PRINT reg                  output
Every TAC instruction is translated on its own: operands are loaded into R1 (and R2),
the operation is done in a register, and the result is stored back to memory.
"""
from dataclasses import dataclass
from .icg import Const
from .symbol_table import TYPE_SIZES


@dataclass
class Mem:
    name: str
    def __str__(self): return self.name


@dataclass
class Imm:
    const: Const
    def __str__(self): return "#" + str(self.const)


@dataclass
class Label:
    name: str
    def __str__(self): return self.name


@dataclass
class Asm:
    op: str
    args: tuple = ()
    type: str = ""            # (for PRINT) nothing else needs it

    def __str__(self):
        if self.op == "LABEL":
            return f"{self.args[0]}:"
        return f"    {self.op:<6}" + ", ".join(str(a) for a in self.args)


ARITH = {"+": "ADD", "-": "SUB", "*": "MUL", "/": "DIV"}
CMP = {"<": "CMPLT", ">": "CMPGT", "<=": "CMPLE", ">=": "CMPGE", "==": "CMPEQ", "!=": "CMPNE"}
LOGIC = {"&&": "AND", "||": "OR"}


class AsmProgram:
    def __init__(self):
        self.code = []
        self.data = []       # (name, address, type, size)

    def print_code(self):
        print("; ---- data segment: name, address, type ----")
        for name, addr, typ, size in self.data:
            print(f";   {name:<8} @{addr:<4} {typ:<7} {size} B")
        print("; ---- code segment ----")
        for a in self.code:
            print(a)


def generate(tac, symbol_table):
    prog = AsmProgram()

    # ---- data segment: variables first (addresses come from the symbol table) ----
    next_addr = symbol_table.next_address
    for s in symbol_table.history:
        prog.data.append((s.unique_name, s.address, s.type, s.size))
    for name, typ in tac.temps.items():                 # then the temporaries
        size = TYPE_SIZES[typ]
        prog.data.append((name, next_addr, typ, size))
        next_addr += size

    def ty(o):
        return o.type if isinstance(o, Const) else tac.types[o]

    def src(o):
        return Imm(o) if isinstance(o, Const) else Mem(o)

    def ld(o):
        return "LDF" if ty(o) == "float" else "LD"

    def st(t):
        return "STF" if t == "float" else "ST"

    holds = [None]      # name of the variable whose value R1 currently holds (peephole)

    def emit(op, *args):
        # peephole: `ST x, R1` followed by `LD R1, x` -> the load is useless
        if (op in ("LD", "LDF") and args[0] == "R1" and isinstance(args[1], Mem)
                and args[1].name == holds[0]):
            return
        prog.code.append(Asm(op, args))
        holds[0] = args[0].name if op in ("ST", "STF") and args[1] == "R1" else None

    for ins in tac.instrs:
        if ins.op == "label":
            emit("LABEL", ins.target)
        elif ins.op == "goto":
            emit("JMP", Label(ins.target))
        elif ins.op == "iffalse":
            emit("LD", "R1", src(ins.a))
            emit("JZ", "R1", Label(ins.target))
        elif ins.op == "print":
            emit(ld(ins.a), "R1", src(ins.a))
            emit("PRINT", "R1")
        elif ins.op == "assign":
            emit(ld(ins.a), "R1", src(ins.a))
            emit(st(ins.typ), Mem(ins.dst), "R1")
        elif ins.op == "i2f":
            emit("LD", "R1", src(ins.a))
            emit("ITOF", "R1", "R1")
            emit("STF", Mem(ins.dst), "R1")
        elif ins.op == "unop":
            emit(ld(ins.a), "R1", src(ins.a))
            if ins.operator == "-":
                emit("NEGF" if ins.typ == "float" else "NEG", "R1", "R1")
            else:
                emit("NOT", "R1", "R1")
            emit(st(ins.typ), Mem(ins.dst), "R1")
        elif ins.op == "binop":
            f = "F" if ins.typ == "float" else ""
            emit(ld(ins.a), "R1", src(ins.a))
            if isinstance(ins.b, Const):                 # constants are used directly (#value)
                right = Imm(ins.b)
            else:
                emit(ld(ins.b), "R2", src(ins.b))
                right = "R2"
            if ins.operator in ARITH:
                emit(ARITH[ins.operator] + f, "R1", "R1", right)
                emit(st(ins.typ), Mem(ins.dst), "R1")
            elif ins.operator in CMP:
                emit(CMP[ins.operator], "R1", "R1", right)
                emit("ST", Mem(ins.dst), "R1")
            else:
                emit(LOGIC[ins.operator], "R1", "R1", right)
                emit("ST", Mem(ins.dst), "R1")
    return prog
