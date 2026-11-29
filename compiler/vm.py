"""
vm.py -- a tiny virtual machine that EXECUTES the generated assembly.

It is only used to prove that the whole compiler works end to end
(source code -> ... -> assembly -> program output).

Run-time errors (book, Chapter 4: "RunTime Error") are reported here, e.g.
division by zero.
"""
from .codegen import Imm, Mem, Label

DEFAULTS = {"int": 0, "float": 0.0, "char": "\0", "string": "", "bool": False}


class VMError(Exception):
    pass


def _div(a, b):
    q = abs(a) // abs(b)
    return -q if (a < 0) != (b < 0) else q


def run(asm, max_steps=1_000_000, trace=None, out=None, trace_limit=5000):
    """Executes the program. Returns the list of printed lines.

    Optional (used by the web interface, harmless otherwise):
      trace -- a list; before every instruction one tuple (pc, registers, memory, n_printed) is appended
      out   -- a list that receives the printed lines (so they survive a run-time error)
    """
    mem = {name: DEFAULTS[typ] for name, _, typ, _ in asm.data}
    reg = {"R1": None, "R2": None}
    labels = {a.args[0]: i for i, a in enumerate(asm.code) if a.op == "LABEL"}
    out, pc, steps = ([] if out is None else out), 0, 0

    def val(x):
        if isinstance(x, Imm):
            return x.const.value
        if isinstance(x, Mem):
            return mem[x.name]
        return reg[x]

    while pc < len(asm.code):
        steps += 1
        if steps > max_steps:
            raise VMError("Runtime Error: step limit exceeded (infinite loop?)")
        ins = asm.code[pc]
        if trace is not None and ins.op != "LABEL" and len(trace) < trace_limit:
            trace.append((pc, dict(reg), dict(mem), len(out)))
        op, a = ins.op, ins.args
        pc += 1
        if op == "LABEL":
            continue
        if op in ("LD", "LDF"):
            reg[a[0]] = val(a[1])
        elif op in ("ST", "STF"):
            mem[a[0].name] = reg[a[1]]
        elif op in ("ADD", "ADDF"):
            reg[a[0]] = val(a[1]) + val(a[2])
        elif op in ("SUB", "SUBF"):
            reg[a[0]] = val(a[1]) - val(a[2])
        elif op in ("MUL", "MULF"):
            reg[a[0]] = val(a[1]) * val(a[2])
        elif op in ("DIV", "DIVF"):
            x, y = val(a[1]), val(a[2])
            if y == 0:
                raise VMError("Runtime Error: division by zero")
            reg[a[0]] = _div(x, y) if op == "DIV" else x / y
        elif op in ("NEG", "NEGF"):
            reg[a[0]] = -val(a[1])
        elif op == "NOT":
            reg[a[0]] = not val(a[1])
        elif op == "ITOF":
            reg[a[0]] = float(val(a[1]))
        elif op == "CMPLT": reg[a[0]] = val(a[1]) < val(a[2])
        elif op == "CMPGT": reg[a[0]] = val(a[1]) > val(a[2])
        elif op == "CMPLE": reg[a[0]] = val(a[1]) <= val(a[2])
        elif op == "CMPGE": reg[a[0]] = val(a[1]) >= val(a[2])
        elif op == "CMPEQ": reg[a[0]] = val(a[1]) == val(a[2])
        elif op == "CMPNE": reg[a[0]] = val(a[1]) != val(a[2])
        elif op == "AND":   reg[a[0]] = val(a[1]) and val(a[2])
        elif op == "OR":    reg[a[0]] = val(a[1]) or val(a[2])
        elif op == "JMP":
            pc = labels[a[0].name]
        elif op == "JZ":
            if not reg[a[0]]:
                pc = labels[a[1].name]
        elif op == "PRINT":
            v = reg[a[0]]
            out.append("true" if v is True else "false" if v is False else str(v))
        else:
            raise VMError(f"unknown instruction {op}")
    if trace is not None:
        trace.append((len(asm.code), dict(reg), dict(mem), len(out)))      # final state
    return out