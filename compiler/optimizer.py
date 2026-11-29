"""
optimizer.py -- PHASE 5: Code Optimization (machine-independent)

Input : three-address code
Output: shorter / faster three-address code (+ a log of what was done)

Book, Chapter 3 -- the optimizer "can deduce that the conversion of 60 from integer
to floating point can be done once and for all at compile time" and "t3 is used only
once to transmit its value to id1", so

        t1 = inttofloat(60)                         t1 = rate * 60.0
        t2 = rate * t1                              position = initial + t1
        t3 = initial + t2               ==>
        position = t3

Techniques implemented (repeated until nothing changes):
  1. CONSTANT FOLDING      5 + 3 -> 8,  inttofloat(60) -> 60.0   (done at compile time)
  2. CONSTANT PROPAGATION  a temporary that holds a constant is replaced by the constant
  3. COPY ELIMINATION      `t = a + b ; x = t`  ->  `x = a + b`   (t was used only once)
  4. DEAD TEMPORARY REMOVAL  a temporary that is never used is deleted

Division by the constant zero is NEVER folded: it is a run-time error (book, Chapter 4).
"""
from .icg import Const, Instr, TACProgram


def _trunc_div(x, y):
    q = abs(x) // abs(y)
    return -q if (x < 0) != (y < 0) else q


def fold_binop(op, x, y, typ):
    """Value of  x op y  or None if it cannot / must not be folded."""
    if op == "+": return x + y
    if op == "-": return x - y
    if op == "*": return x * y
    if op == "/":
        if y == 0:
            return None                         # run-time error: leave it to the program
        return _trunc_div(x, y) if typ == "int" else x / y
    if op == "<":  return x < y
    if op == ">":  return x > y
    if op == "<=": return x <= y
    if op == ">=": return x >= y
    if op == "==": return x == y
    if op == "!=": return x != y
    if op == "&&": return x and y
    if op == "||": return x or y
    return None


def _operands(ins):
    return [o for o in (ins.a, ins.b) if o is not None]


def _count_uses_and_defs(instrs):
    uses, defs = {}, {}
    for ins in instrs:
        for o in _operands(ins):
            if isinstance(o, str):
                uses[o] = uses.get(o, 0) + 1
        if ins.dst is not None:
            defs[ins.dst] = defs.get(ins.dst, 0) + 1
    return uses, defs


def optimize(tac):
    """Returns (optimized TACProgram, log) -- the input program is not modified."""
    instrs = [Instr(**vars(i)) for i in tac.instrs]
    temps = dict(tac.temps)
    log = []
    changed = True
    while changed:
        changed = False

        # 1 + 2: constant propagation of temporaries that hold a constant
        uses, defs = _count_uses_and_defs(instrs)
        consts = {i.dst: i.a for i in instrs
                  if i.op == "assign" and i.dst in temps and isinstance(i.a, Const) and defs[i.dst] == 1}
        for ins in instrs:
            for field in ("a", "b"):
                o = getattr(ins, field)
                if isinstance(o, str) and o in consts:
                    setattr(ins, field, consts[o])
                    log.append(f"constant propagation: {o} replaced by {consts[o]}")
                    changed = True

        # 1: constant folding
        for ins in instrs:
            before = str(ins)
            if ins.op == "i2f" and isinstance(ins.a, Const):
                ins.op, ins.a = "assign", Const(float(ins.a.value), "float")
            elif ins.op == "unop" and isinstance(ins.a, Const):
                v = -ins.a.value if ins.operator == "-" else (not ins.a.value)
                ins.op, ins.a = "assign", Const(v, ins.typ)
            elif ins.op == "binop" and isinstance(ins.a, Const) and isinstance(ins.b, Const):
                v = fold_binop(ins.operator, ins.a.value, ins.b.value, ins.typ)
                if v is None:
                    continue
                rtype = "bool" if ins.operator in ("<", ">", "<=", ">=", "==", "!=", "&&", "||") else ins.typ
                ins.op, ins.a, ins.b, ins.operator = "assign", Const(v, rtype), None, None
            else:
                continue
            log.append(f"constant folding: {before}   ->   {ins}")
            changed = True

        # 3: copy elimination  ( t = expr ; x = t  ->  x = expr )
        uses, defs = _count_uses_and_defs(instrs)
        k = 0
        while k < len(instrs) - 1:
            i, j = instrs[k], instrs[k + 1]
            if (i.op in ("assign", "binop", "unop", "i2f") and i.dst in temps
                    and j.op == "assign" and j.a == i.dst
                    and uses.get(i.dst) == 1 and defs.get(i.dst) == 1):
                merged_from = (str(i), str(j))
                i.dst = j.dst
                del instrs[k + 1]
                log.append(f"copy elimination: {merged_from[0]} ; {merged_from[1]}   ->   {i}")
                changed = True
                uses, defs = _count_uses_and_defs(instrs)
            k += 1

        # 4: dead temporaries (never used). Division is kept: it may raise a run-time error.
        uses, defs = _count_uses_and_defs(instrs)
        kept = []
        for ins in instrs:
            dead = (ins.dst in temps and uses.get(ins.dst, 0) == 0
                    and ins.op in ("assign", "i2f", "unop", "binop")
                    and not (ins.op == "binop" and ins.operator == "/"))
            if dead:
                log.append(f"dead code removal: {ins}")
                changed = True
            else:
                kept.append(ins)
        instrs = kept

    out = TACProgram()
    out.instrs = instrs
    used = {o for ins in instrs for o in _operands(ins) if isinstance(o, str)} | {i.dst for i in instrs if i.dst}
    out.temps = {t: ty for t, ty in temps.items() if t in used}
    out.types = {n: ty for n, ty in tac.types.items() if n not in temps or n in out.temps}
    return out, log
