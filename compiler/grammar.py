"""
grammar.py -- the theory tools of Chapters 5 and 6 of the book, as code.

A context-free grammar is a 4-tuple  G = (V, T, P, S)
    V = non-terminals,  T = terminals (= token names),  P = productions,  S = start symbol

The book's algorithm for a predictive (LL(1)) parser:
    Step 1: eliminate left recursion
    Step 2: left factoring
    Step 3: compute FIRST and FOLLOW
    Step 4: build the predictive parsing table  (a cell with 2 rules => NOT LL(1))

This file does all four steps and can also run the table-driven predictive parser
and print its trace (stack / input / action), exactly like the examples of the book.

Notation used in the grammar text:
    A -> alpha | beta        one line per non-terminal,  'ε' = the empty string
    Non-terminals are written in CamelCase (Expr, StmtList ...)
    Terminals are the token names produced by the lexer (ID, INT_LIT, PLUS, SEMI ...)
"""

EPS = "ε"      # the empty string (epsilon)
END = "$"      # end-of-input marker


class Grammar:
    def __init__(self, start, rules_text=""):
        self.start = start
        self.prods = {}       # non-terminal -> list of productions;  production = list of symbols ([] = ε)
        self.order = []       # non-terminals in the order they were written
        for raw in rules_text.strip().splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            lhs, rhs = (x.strip() for x in line.split("->", 1))
            if lhs not in self.prods:
                self.prods[lhs] = []
                self.order.append(lhs)
            for alt in rhs.split("|"):
                symbols = alt.split()
                self.prods[lhs].append([] if (not symbols or symbols == [EPS]) else symbols)

    # ------------------------------------------------------------------ basics
    def copy(self):
        g = Grammar(self.start)
        g.order = list(self.order)
        g.prods = {a: [list(p) for p in ps] for a, ps in self.prods.items()}
        return g

    def nonterminals(self):
        return list(self.order)

    def terminals(self):
        seen = []
        for a in self.order:
            for p in self.prods[a]:
                for s in p:
                    if s not in self.prods and s not in seen:
                        seen.append(s)
        return seen

    def is_terminal(self, s):
        return s not in self.prods

    def _fresh(self, name):
        new = name + "'"
        while new in self.prods:
            new += "'"
        return new

    @staticmethod
    def fmt(production):
        return " ".join(production) if production else EPS

    def __str__(self):
        out = []
        for a in self.order:
            out.append(f"{a:<12} -> " + "  |  ".join(self.fmt(p) for p in self.prods[a]))
        return "\n".join(out)

    # --------------------------------------------- STEP 1: left recursion removal
    def eliminate_left_recursion(self):
        """
        Direct rule of the book:      A -> A alpha | beta      becomes
                                      A  -> beta A'
                                      A' -> alpha A' | ε
        Indirect left recursion is removed first by substituting the earlier
        non-terminals (the algorithm used in the book's indirect examples).
        """
        g = self.copy()
        nts = list(g.order)
        for i, Ai in enumerate(nts):
            for Aj in nts[:i]:
                new = []
                for p in g.prods[Ai]:
                    if p and p[0] == Aj:
                        for q in g.prods[Aj]:
                            new.append(q + p[1:])
                    else:
                        new.append(p)
                g.prods[Ai] = new
            recursive = [p[1:] for p in g.prods[Ai] if p and p[0] == Ai]
            others = [p for p in g.prods[Ai] if not (p and p[0] == Ai)]
            if recursive:
                Ap = g._fresh(Ai)
                g.prods[Ai] = [p + [Ap] for p in others]
                g.prods[Ap] = [alpha + [Ap] for alpha in recursive] + [[]]
                g.order.insert(g.order.index(Ai) + 1, Ap)
        return g

    # ------------------------------------------------------ STEP 2: left factoring
    def left_factor(self):
        """  A -> a b1 | a b2   becomes   A -> a A'   and   A' -> b1 | b2  """
        g = self.copy()
        changed = True
        while changed:
            changed = False
            for A in list(g.order):
                groups = {}
                for p in g.prods[A]:
                    if p:
                        groups.setdefault(p[0], []).append(p)
                for _, ps in groups.items():
                    if len(ps) > 1:
                        prefix = list(ps[0])
                        for p in ps[1:]:
                            k = 0
                            while k < len(prefix) and k < len(p) and prefix[k] == p[k]:
                                k += 1
                            prefix = prefix[:k]
                        Ap = g._fresh(A)
                        rest = [p[len(prefix):] for p in ps]
                        g.prods[A] = [p for p in g.prods[A] if p not in ps] + [prefix + [Ap]]
                        g.prods[Ap] = rest
                        g.order.insert(g.order.index(A) + 1, Ap)
                        changed = True
                        break
                if changed:
                    break
        return g

    # ------------------------------------------------------- STEP 3: FIRST / FOLLOW
    def first_of_sequence(self, seq, first):
        """FIRST of a string of symbols  X1 X2 ... Xn  (ε is in the result if all can vanish)."""
        result = set()
        for s in seq:
            if self.is_terminal(s):
                result.add(s)
                return result
            result |= first[s] - {EPS}
            if EPS not in first[s]:
                return result
        result.add(EPS)
        return result

    def first_sets(self):
        first = {a: set() for a in self.order}
        changed = True
        while changed:
            changed = False
            for a in self.order:
                for p in self.prods[a]:
                    f = self.first_of_sequence(p, first)
                    if not f <= first[a]:
                        first[a] |= f
                        changed = True
        return first

    def follow_sets(self):
        first = self.first_sets()
        follow = {a: set() for a in self.order}
        follow[self.start].add(END)                       # rule 1: $ is in FOLLOW(start)
        changed = True
        while changed:
            changed = False
            for a in self.order:
                for p in self.prods[a]:
                    for i, b in enumerate(p):
                        if self.is_terminal(b):
                            continue
                        fb = self.first_of_sequence(p[i + 1:], first)
                        add = fb - {EPS}                  # rule 3: FIRST(beta) - ε
                        if EPS in fb:
                            add |= follow[a]              # rule 2: A -> alpha B  or  beta can vanish
                        if not add <= follow[b]:
                            follow[b] |= add
                            changed = True
        return follow

    # ------------------------------------------------ STEP 4: predictive parse table
    def ll1_table(self):
        """
        Returns (table, conflicts).
        table[(A, a)] = list of productions that fit.  More than one => not LL(1).
        """
        first, follow = self.first_sets(), self.follow_sets()
        table = {}
        for a in self.order:
            for p in self.prods[a]:
                f = self.first_of_sequence(p, first)
                for t in f - {EPS}:
                    table.setdefault((a, t), []).append(p)
                if EPS in f:
                    for t in follow[a]:
                        table.setdefault((a, t), []).append(p)
        conflicts = {k: v for k, v in table.items() if len(v) > 1}
        return table, conflicts

    # ------------------------------------------- the table-driven predictive parser
    def predictive_parse(self, token_types):
        """
        Runs the non-recursive predictive parser of the book on a list of token names.
        Returns (accepted, steps, message); steps = list of (stack, input, action).
        The stack is printed with its TOP on the LEFT.
        """
        table, conflicts = self.ll1_table()
        if conflicts:
            return False, [], "The grammar is not LL(1) (see ll1_table conflicts)."
        inp = list(token_types) + [END]
        stack = [END, self.start]                         # top of stack = end of the list
        steps, i = [], 0
        while True:
            top, a = stack[-1], inp[i]
            show = lambda act: steps.append((" ".join(reversed(stack)), " ".join(inp[i:]), act))
            if top == END and a == END:
                show("ACCEPT")
                return True, steps, "accepted"
            if self.is_terminal(top):
                if top == a:
                    show(f"match {a}")
                    stack.pop()
                    i += 1
                else:
                    show(f"ERROR: expected {top}, found {a}")
                    return False, steps, f"expected {top}, found {a}"
            else:
                rules = table.get((top, a))
                if not rules:
                    show(f"ERROR: no rule for M[{top}, {a}]")
                    return False, steps, f"no rule for M[{top}, {a}]"
                p = rules[0]
                show(f"{top} -> {self.fmt(p)}")
                stack.pop()
                stack.extend(reversed(p))


# ======================================================================
#  The grammar of OUR language  (already LL(1): no left recursion, left-factored)
# ======================================================================
MINI_GRAMMAR_TEXT = """
Program    -> StmtList
StmtList   -> Stmt StmtList | ε
Stmt       -> Decl | Assign | PrintStmt | IfStmt | WhileStmt | Block
Type       -> INT | FLOAT | CHAR | STRING | BOOL
Decl       -> Type ID DeclTail
DeclTail   -> ASSIGN Expr SEMI | SEMI
Assign     -> ID ASSIGN Expr SEMI
PrintStmt  -> PRINT LPAREN Expr RPAREN SEMI
IfStmt     -> IF LPAREN Expr RPAREN Block ElsePart
ElsePart   -> ELSE Block | ε
WhileStmt  -> WHILE LPAREN Expr RPAREN Block
Block      -> LBRACE StmtList RBRACE
Expr       -> OrExpr
OrExpr     -> AndExpr OrTail
OrTail     -> OR AndExpr OrTail | ε
AndExpr    -> EqExpr AndTail
AndTail    -> AND EqExpr AndTail | ε
EqExpr     -> RelExpr EqTail
EqTail     -> EqOp RelExpr EqTail | ε
EqOp       -> EQ | NE
RelExpr    -> AddExpr RelTail
RelTail    -> RelOp AddExpr RelTail | ε
RelOp      -> LT | GT | LE | GE
AddExpr    -> Term AddTail
AddTail    -> PLUS Term AddTail | MINUS Term AddTail | ε
Term       -> Unary TermTail
TermTail   -> MUL Unary TermTail | DIV Unary TermTail | ε
Unary      -> MINUS Unary | NOT Unary | Primary
Primary    -> INT_LIT | FLOAT_LIT | CHAR_LIT | STRING_LIT | BOOL_LIT | ID | LPAREN Expr RPAREN
"""

# The same expression part BEFORE removing the left recursion (this is how you would
# naturally write it, and how the book's examples look).
LEFT_RECURSIVE_EXPR_TEXT = """
Expr    -> Expr PLUS Term | Expr MINUS Term | Term
Term    -> Term MUL Factor | Term DIV Factor | Factor
Factor  -> LPAREN Expr RPAREN | ID | INT_LIT
"""


def mini_grammar():
    return Grammar("Program", MINI_GRAMMAR_TEXT)


def print_sets(g):
    first, follow = g.first_sets(), g.follow_sets()
    rows = [(a, ", ".join(sorted(first[a])), ", ".join(sorted(follow[a]))) for a in g.order]
    w1 = max(len(r[1]) for r in rows) + 4
    print(f"{'NON-TERMINAL':<14}{'FIRST':<{w1}}FOLLOW")
    print("-" * (14 + w1 + 40))
    for a, f, fo in rows:
        print(f"{a:<14}{'{' + f + '}':<{w1}}{{{fo}}}")


def print_table(g):
    table, conflicts = g.ll1_table()
    print("Predictive parsing table  M[non-terminal, terminal] = production")
    for a in g.order:
        cells = sorted((t, ps) for (x, t), ps in table.items() if x == a)
        for t, ps in cells:
            for p in ps:
                print(f"  M[{a}, {t}] = {a} -> {g.fmt(p)}")
    if conflicts:
        print("\nCONFLICTS (the grammar is NOT LL(1)):")
        for (a, t), ps in conflicts.items():
            print(f"  M[{a}, {t}] = " + "   /   ".join(f"{a} -> {g.fmt(p)}" for p in ps))
    else:
        print("\nNo cell has more than one production  =>  the grammar IS LL(1).")


def print_trace(steps, limit=None, max_stack=60, max_input=50):
    def cut(text, width):
        return text if len(text) <= width else text[:width - 1] + "…"

    shown = steps[:limit] if limit else steps
    w1 = min(max(len(r[0]) for r in shown), max_stack) + 3
    w1 = max(w1, len('STACK (top on the left)') + 3)
    w2 = min(max(len(r[1]) for r in shown), max_input) + 3
    w2 = max(w2, len('INPUT') + 3)
    print(f"{'STACK (top on the left)':<{w1}}{'INPUT':<{w2}}ACTION")
    print("-" * (w1 + w2 + 30))
    for stack, inp, act in shown:
        print(f"{cut(stack, w1 - 3):<{w1}}{cut(inp, w2 - 3):<{w2}}{act}")
    if limit and len(steps) > limit:
        print(f"... ({len(steps) - limit} more steps)")


if __name__ == "__main__":
    g = mini_grammar()
    print(g)
    print()
    print_sets(g)
