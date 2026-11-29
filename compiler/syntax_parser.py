"""
syntax_parser.py -- PHASE 2: Syntax Analysis (the parser)

Input : list of tokens (from the lexer)
Output: Abstract Syntax Tree (AST)

Technique: RECURSIVE DESCENT (top-down, no backtracking, one token of look-ahead).
  * there is one method for every non-terminal of the grammar (see grammar.py);
  * the order of the expression methods (or -> and -> equality -> comparison ->
    addition -> term -> unary -> primary) gives the operator PRECEDENCE;
  * the `while` loops inside the binary-operator methods are the loop form of the
    A' rules that remain after eliminating left recursion (A -> beta A',
    A' -> op beta A' | ε), and they give LEFT ASSOCIATIVITY.

Error recovery (PANIC MODE): when a syntax error is found it is recorded, the parser
skips tokens until a synchronizing token (';', a '}' or the start of a new statement)
and goes on, so several syntax errors can be reported in one run.
"""
from .lexer import tokenize
from .ast_nodes import *

TYPE_TOKENS = ("INT", "FLOAT", "CHAR", "STRING", "BOOL")
STATEMENT_START = TYPE_TOKENS + ("IF", "WHILE", "PRINT")


class SyntaxFail(Exception):
    """One syntax error (used internally; carries the token where it was found)."""
    def __init__(self, msg, token):
        super().__init__(f"Syntax Error at line {token.line}, col {token.col}: {msg}")


class ParseError(Exception):
    """Raised at the end of parsing if at least one syntax error was found."""
    def __init__(self, errors):
        self.errors = errors
        super().__init__("\n".join(errors))


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0
        self.errors = []
        self.depth = 0            # how many '{' are currently open

    # ---------------------------------------------------------------- helpers
    def peek(self):
        return self.tokens[self.pos]

    def check(self, *types):
        return self.peek().type in types

    def advance(self):
        tok = self.tokens[self.pos]
        if tok.type != "EOF":
            self.pos += 1
        return tok

    def match(self, *types):
        if self.check(*types):
            return self.advance()
        return None

    def expect(self, ttype, msg):
        if self.check(ttype):
            return self.advance()
        tok = self.peek()
        found = tok.value if tok.type != "EOF" else "end of file"
        raise SyntaxFail(f"{msg} (found '{found}')", tok)

    # --------------------------------------------------------- error recovery
    def synchronize(self, start_pos):
        """Panic mode: skip tokens until the parser can safely continue."""
        if self.pos == start_pos and not self.check("EOF"):
            self.advance()                                   # always make progress
        while not self.check("EOF"):
            if self.tokens[self.pos - 1].type == "SEMI":     # just passed a ';'
                return
            if self.check("LBRACE"):                         # skip a whole { ... } block
                self.skip_block()
                return
            if self.check("RBRACE"):
                if self.depth == 0:                          # stray '}' -> throw it away
                    self.advance()
                    continue
                return
            if self.check(*STATEMENT_START):
                return
            self.advance()

    def skip_block(self):
        count = 0
        while not self.check("EOF"):
            if self.check("LBRACE"):
                count += 1
            elif self.check("RBRACE"):
                count -= 1
            self.advance()
            if count == 0:
                return

    def safe_statement(self):
        start = self.pos
        try:
            return self.declaration_or_statement()
        except SyntaxFail as e:
            self.errors.append(str(e))
            self.synchronize(start)
            return None

    # ---------------------------------------------------------------- program
    def parse(self):
        prog = Program(line=1, col=1)
        while not self.check("EOF"):
            stmt = self.safe_statement()
            if stmt is not None:
                prog.body.append(stmt)
        if self.errors:
            raise ParseError(self.errors)
        return prog

    def declaration_or_statement(self):
        if self.check(*TYPE_TOKENS):
            return self.var_decl()
        return self.statement()

    # ----------------------------------------------------------- declarations
    def var_decl(self):
        type_tok = self.advance()
        name_tok = self.expect("ID", "Expected a variable name")
        init = None
        if self.match("ASSIGN"):
            init = self.expression()
        self.expect("SEMI", "Expected ';' after declaration")
        return VarDecl(line=type_tok.line, col=type_tok.col,
                       var_type=type_tok.value, name=name_tok.value, init=init)

    # ------------------------------------------------------------- statements
    def statement(self):
        if self.check("PRINT"):
            return self.print_stmt()
        if self.check("IF"):
            return self.if_stmt()
        if self.check("WHILE"):
            return self.while_stmt()
        if self.check("LBRACE"):
            return self.block()
        if self.check("ID"):
            return self.assignment()
        tok = self.peek()
        found = tok.value if tok.type != "EOF" else "end of file"
        raise SyntaxFail(f"Unexpected token '{found}'", tok)

    def assignment(self):
        name_tok = self.advance()
        self.expect("ASSIGN", "Expected '=' after the variable name")
        value = self.expression()
        self.expect("SEMI", "Expected ';' after assignment")
        return Assign(line=name_tok.line, col=name_tok.col,
                      name=name_tok.value, value=value)

    def print_stmt(self):
        tok = self.advance()
        self.expect("LPAREN", "Expected '(' after 'print'")
        value = self.expression()
        self.expect("RPAREN", "Expected ')' after the print argument")
        self.expect("SEMI", "Expected ';' after print")
        return Print(line=tok.line, col=tok.col, value=value)

    def if_stmt(self):
        tok = self.advance()
        self.expect("LPAREN", "Expected '(' after 'if'")
        cond = self.expression()
        self.expect("RPAREN", "Expected ')' after the condition")
        then_b = self.block()
        else_b = None
        if self.match("ELSE"):
            else_b = self.block()
        return If(line=tok.line, col=tok.col,
                  cond=cond, then_block=then_b, else_block=else_b)

    def while_stmt(self):
        tok = self.advance()
        self.expect("LPAREN", "Expected '(' after 'while'")
        cond = self.expression()
        self.expect("RPAREN", "Expected ')' after the condition")
        body = self.block()
        return While(line=tok.line, col=tok.col, cond=cond, body=body)

    def block(self):
        tok = self.expect("LBRACE", "Expected '{'")
        blk = Block(line=tok.line, col=tok.col)
        self.depth += 1
        try:
            while not self.check("RBRACE", "EOF"):
                stmt = self.safe_statement()
                if stmt is not None:
                    blk.body.append(stmt)
            self.expect("RBRACE", "Expected '}' to close the block")
        finally:
            self.depth -= 1
        return blk

    # ------------------------------------------- expressions (lowest -> highest precedence)
    def expression(self):
        return self.logic_or()

    def _binary(self, next_rule, *op_types):
        left = next_rule()
        while self.check(*op_types):            # left associative: a - b - c = (a - b) - c
            op = self.advance()
            right = next_rule()
            left = BinaryOp(line=op.line, col=op.col,
                            op=op.value, left=left, right=right)
        return left

    def logic_or(self):   return self._binary(self.logic_and, "OR")
    def logic_and(self):  return self._binary(self.equality, "AND")
    def equality(self):   return self._binary(self.comparison, "EQ", "NE")
    def comparison(self): return self._binary(self.addition, "LT", "GT", "LE", "GE")
    def addition(self):   return self._binary(self.term, "PLUS", "MINUS")
    def term(self):       return self._binary(self.unary, "MUL", "DIV")

    def unary(self):
        if self.check("MINUS", "NOT"):
            op = self.advance()
            operand = self.unary()
            return UnaryOp(line=op.line, col=op.col, op=op.value, operand=operand)
        return self.primary()

    def primary(self):
        tok = self.peek()
        if self.match("INT_LIT"):
            return Literal(line=tok.line, col=tok.col, value=tok.attr, lit_type="int")
        if self.match("FLOAT_LIT"):
            return Literal(line=tok.line, col=tok.col, value=tok.attr, lit_type="float")
        if self.match("CHAR_LIT"):
            return Literal(line=tok.line, col=tok.col, value=tok.attr, lit_type="char")
        if self.match("STRING_LIT"):
            return Literal(line=tok.line, col=tok.col, value=tok.attr, lit_type="string")
        if self.match("BOOL_LIT"):
            return Literal(line=tok.line, col=tok.col, value=tok.attr, lit_type="bool")
        if self.match("ID"):
            return Variable(line=tok.line, col=tok.col, name=tok.value)
        if self.match("LPAREN"):
            expr = self.expression()
            self.expect("RPAREN", "Expected ')' after the expression")
            return expr
        found = tok.value if tok.type != "EOF" else "end of file"
        raise SyntaxFail(f"Expected an expression (found '{found}')", tok)


def parse(source):
    """source text -> AST   (raises LexerError / ParseError with all the errors found)"""
    return Parser(tokenize(source)).parse()


def parse_tokens(tokens):
    return Parser(tokens).parse()
