"""
semantic.py -- PHASE 3: Semantic Analysis

Input : AST (from the parser)
Output: * the symbol table (filled with the attributes of every variable)
        * a list of semantic ERRORS and WARNINGS
        * the AST annotated with types (`etype`) and symbol-table entries (`symbol`)

The parser only checks the SHAPE of the program (syntax). Here we check its MEANING
(book, Chapter 3): every name must be declared, every operator must receive matching
operands (type checking), conditions must be boolean, and so on.

TYPE RULES of the language
--------------------------
  + - * /                  int / float operands  -> float if one operand is float, else int
                           (int / int is an integer division)
  < > <= >=                both numeric (int/float) or both char          -> bool
  == !=                    both numeric, or both of the SAME type         -> bool
  && ||                    bool operands                                    -> bool
  unary -                  int or float                                     -> same type
  unary !                  bool                                             -> bool
  if / while condition     must be bool
  assignment / initializer same type; int -> float is allowed (COERCION / widening);
                           float -> int is NOT allowed (information would be lost)
  print                    accepts any type

ERRORS   : undeclared variable, redeclaration in the same scope, type mismatch, ...
WARNINGS : variable declared but never used, variable used before it was initialized,
           division by the constant zero (would be a RUN-TIME error)
"""
from .ast_nodes import *
from .symbol_table import SymbolTable

NUMERIC = ("int", "float")


class Diagnostic:
    """A semantic error or warning."""
    def __init__(self, kind, msg, line, col):
        self.kind, self.msg, self.line, self.col = kind, msg, line, col

    def __str__(self):
        return f"Semantic {self.kind} at line {self.line}, col {self.col}: {self.msg}"


class SemanticAnalyzer:
    def __init__(self, table_kind="hash"):
        self.table = SymbolTable(table_kind)
        self.errors = []
        self.warnings = []

    def error(self, msg, node):
        self.errors.append(Diagnostic("Error", msg, node.line, node.col))

    def warn(self, msg, node):
        self.warnings.append(Diagnostic("Warning", msg, node.line, node.col))

    # ---------------------------------------------------------------- entry point
    def analyze(self, program):
        for stmt in program.body:
            self.visit(stmt)
        # warnings that can only be decided at the end of the program
        for sym in self.table.history:
            if not sym.ref_lines:
                self.warnings.append(Diagnostic(
                    "Warning", f"Variable '{sym.name}' is declared but never used", sym.line, sym.col))
        self.warnings.sort(key=lambda d: (d.line, d.col))
        return self.errors

    def visit(self, node):
        return getattr(self, "visit_" + type(node).__name__)(node)

    # ------------------------------------------------------------------ statements
    def visit_VarDecl(self, node):
        # the initializer is analysed FIRST, so `int x = x + 1;` is an error when x is new
        init_type = self.visit(node.init) if node.init else None
        sym = self.table.declare(node.name, node.var_type, node.line, node.col)
        if sym is None:
            prev = self.table.lookup_current(node.name)
            self.error(f"Variable '{node.name}' is already declared in this scope "
                       f"(first declared at line {prev.line})", node)
            sym = prev
        node.symbol = sym
        if node.init is not None:
            if init_type != "error":
                self.check_assignable(node.var_type, init_type, node, node.name)
            sym.initialized = True

    def visit_Assign(self, node):
        value_type = self.visit(node.value)          # reads happen before the write
        sym = self.table.lookup(node.name)
        if sym is None:
            self.table.undeclared_use(node.name, node.line)
            self.error(f"Variable '{node.name}' is not declared", node)
            return
        node.symbol = sym
        self.table.reference(sym, node.line)          # an assignment is a reference too
        if value_type != "error":
            self.check_assignable(sym.type, value_type, node, node.name)
        sym.initialized = True

    def visit_Print(self, node):
        self.visit(node.value)                        # any type can be printed

    def visit_Block(self, node):
        self.table.enter_scope()
        for stmt in node.body:
            self.visit(stmt)
        self.table.exit_scope()

    def visit_If(self, node):
        self.check_condition(node.cond, "if")
        self.visit(node.then_block)
        if node.else_block:
            self.visit(node.else_block)

    def visit_While(self, node):
        self.check_condition(node.cond, "while")
        self.visit(node.body)

    # ----------------------------------------------- expressions (each returns its type)
    def visit_Literal(self, node):
        node.etype = node.lit_type
        return node.etype

    def visit_Variable(self, node):
        sym = self.table.lookup(node.name)
        if sym is None:
            self.table.undeclared_use(node.name, node.line)
            self.error(f"Variable '{node.name}' is not declared", node)
            node.etype = "error"
            return "error"
        node.symbol = sym
        self.table.reference(sym, node.line)
        if not sym.initialized:
            self.warn(f"Variable '{node.name}' is used before it is initialized", node)
            sym.initialized = True                    # warn only once per variable
        node.etype = sym.type
        return sym.type

    def visit_UnaryOp(self, node):
        t = self.visit(node.operand)
        node.etype = "error"
        if t == "error":
            return "error"
        if node.op == "-" and t in NUMERIC:
            node.etype = t
        elif node.op == "!" and t == "bool":
            node.etype = "bool"
        else:
            self.error(f"Operator '{node.op}' cannot be applied to type '{t}'", node)
        return node.etype

    def visit_BinaryOp(self, node):
        lt, rt = self.visit(node.left), self.visit(node.right)
        node.etype = "error"
        if lt == "error" or rt == "error":
            return "error"
        op = node.op

        if op in ("+", "-", "*", "/"):
            if lt in NUMERIC and rt in NUMERIC:
                node.etype = "float" if "float" in (lt, rt) else "int"
                if op == "/" and isinstance(node.right, Literal) and node.right.value == 0:
                    self.warn("Division by the constant zero will cause a run-time error", node)
            else:
                self.error(f"Operator '{op}' cannot be applied to '{lt}' and '{rt}'", node)
        elif op in ("<", ">", "<=", ">="):
            if (lt in NUMERIC and rt in NUMERIC) or (lt == rt == "char"):
                node.etype = "bool"
            else:
                self.error(f"Operator '{op}' cannot be applied to '{lt}' and '{rt}'", node)
        elif op in ("==", "!="):
            if (lt in NUMERIC and rt in NUMERIC) or lt == rt:
                node.etype = "bool"
            else:
                self.error(f"Cannot compare '{lt}' with '{rt}'", node)
        elif op in ("&&", "||"):
            if lt == rt == "bool":
                node.etype = "bool"
            else:
                self.error(f"Operator '{op}' needs two 'bool' operands, got '{lt}' and '{rt}'", node)
        return node.etype

    # ---------------------------------------------------------------------- helpers
    def check_condition(self, cond, keyword):
        t = self.visit(cond)
        if t not in ("bool", "error"):
            self.error(f"The condition of '{keyword}' must be 'bool', got '{t}'", cond)

    def check_assignable(self, target, source, node, name):
        if target == source or (target == "float" and source == "int"):
            return                                     # same type, or int -> float coercion
        self.error(f"Cannot assign '{source}' to variable '{name}' of type '{target}'", node)


def analyze(program, table_kind="hash"):
    """AST -> (symbol table, errors, warnings)"""
    a = SemanticAnalyzer(table_kind)
    a.analyze(program)
    return a.table, a.errors, a.warnings
