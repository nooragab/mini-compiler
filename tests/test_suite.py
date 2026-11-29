# ======================================================================
# Automatic tests with ASSERTIONS (they pass or fail by themselves).
#
# Run from the project root folder:
#       python -m unittest tests.test_suite -v
# ======================================================================
import unittest

from compiler.lexer import scan, tokenize, LexerError
from compiler.syntax_parser import parse, ParseError
from compiler.semantic import analyze
from compiler.symbol_table import SymbolTable
from compiler.grammar import Grammar, mini_grammar, LEFT_RECURSIVE_EXPR_TEXT, EPS
from compiler.icg import generate as gen_tac
from compiler.optimizer import optimize
from compiler.codegen import generate as gen_asm
from compiler.vm import run, VMError
from compiler.ast_nodes import BinaryOp, VarDecl


def read_example(name):
    with open("examples/" + name, encoding="utf-8") as f:
        return f.read()


def execute(src, optimized=True):
    """Full pipeline: source -> output lines of the program."""
    program = parse(src)
    table, errors, _ = analyze(program)
    assert not errors, [str(e) for e in errors]
    tac = gen_tac(program, table)
    if optimized:
        tac, _ = optimize(tac)
    return run(gen_asm(tac, table))


class LexerTests(unittest.TestCase):
    def types(self, src):
        return [t.type for t in tokenize(src)]

    def test_all_token_kinds(self):
        self.assertEqual(self.types("int a = 5;"), ["INT", "ID", "ASSIGN", "INT_LIT", "SEMI", "EOF"])
        self.assertEqual(self.types("3.14"), ["FLOAT_LIT", "EOF"])
        self.assertEqual(self.types("'A'"), ["CHAR_LIT", "EOF"])
        self.assertEqual(self.types('"hi there"'), ["STRING_LIT", "EOF"])
        self.assertEqual(self.types("true false"), ["BOOL_LIT", "BOOL_LIT", "EOF"])

    def test_longest_match(self):
        self.assertEqual(self.types("== != <= >= && ||"), ["EQ", "NE", "LE", "GE", "AND", "OR", "EOF"])
        self.assertEqual(self.types("a=b"), ["ID", "ASSIGN", "ID", "EOF"])

    def test_comments_and_whitespace_are_dropped(self):
        self.assertEqual(self.types("a // comment\n  b"), ["ID", "ID", "EOF"])

    def test_line_and_column(self):
        toks = tokenize("a\n  b")
        self.assertEqual((toks[1].line, toks[1].col), (2, 3))

    def test_identifier_numbering(self):
        _, _, names = scan("x = y + x;")
        self.assertEqual(names, {"x": 1, "y": 2})

    def test_lexical_errors(self):
        for bad in ["@", "int 1x23;", "3.", "3.5.2", ".5", "'AB'", "''", "'A", '"abc', "a & b"]:
            _, errors, _ = scan(bad)
            self.assertTrue(errors, f"no error for {bad!r}")

    def test_panic_mode_reports_all_errors(self):
        _, errors, _ = scan("a @ b\nc $ d")
        self.assertEqual(len(errors), 2)
        with self.assertRaises(LexerError):
            tokenize("@")


class ParserTests(unittest.TestCase):
    def test_precedence(self):
        prog = parse("int x = 1 + 2 * 3;")
        e = prog.body[0].init
        self.assertEqual(e.op, "+")
        self.assertEqual(e.right.op, "*")

    def test_left_associativity(self):
        e = parse("int x = 8 - 3 - 2;").body[0].init
        self.assertEqual(e.op, "-")
        self.assertIsInstance(e.left, BinaryOp)      # (8 - 3) - 2

    def test_declaration_without_initializer(self):
        d = parse("int x;").body[0]
        self.assertIsInstance(d, VarDecl)
        self.assertIsNone(d.init)

    def test_syntax_errors(self):
        for bad in ["int x = 5", "x = (3 + 4;", "if x > 3 { }", "print x;", "int = 5;", "while (1) print(1);"]:
            with self.assertRaises(ParseError, msg=bad):
                parse(bad)

    def test_several_syntax_errors_at_once(self):
        with self.assertRaises(ParseError) as cm:
            parse("int a = ; int b = 2; c = ;")
        self.assertEqual(len(cm.exception.errors), 2)


class GrammarTests(unittest.TestCase):
    def test_our_grammar_is_ll1(self):
        _, conflicts = mini_grammar().ll1_table()
        self.assertEqual(conflicts, {})

    def test_left_recursion_removed(self):
        g = Grammar("Expr", LEFT_RECURSIVE_EXPR_TEXT).eliminate_left_recursion()
        self.assertEqual(g.prods["Expr"], [["Term", "Expr'"]])
        self.assertIn([], g.prods["Expr'"])                      # the ε rule

    def test_left_factoring(self):
        g = Grammar("S", "S -> i E t S | i E t S e S | a\nE -> b").left_factor()
        self.assertIn(["i", "E", "t", "S", "S'"], g.prods["S"])

    def test_first_follow_book_example(self):
        g = Grammar("E", "E -> T E'\nE' -> PLUS T E' | ε\nT -> F T'\nT' -> MUL F T' | ε\nF -> LPAREN E RPAREN | ID")
        first, follow = g.first_sets(), g.follow_sets()
        self.assertEqual(first["E"], {"LPAREN", "ID"})
        self.assertEqual(first["E'"], {"PLUS", EPS})
        self.assertEqual(follow["E"], {"$", "RPAREN"})
        self.assertEqual(follow["T"], {"PLUS", "$", "RPAREN"})
        self.assertEqual(follow["F"], {"MUL", "PLUS", "$", "RPAREN"})

    def test_not_ll1_grammar_detected(self):
        _, conflicts = Grammar("S", "S -> i E t S S' | a\nS' -> e S | ε\nE -> b").ll1_table()
        self.assertEqual(list(conflicts), [("S'", "e")])

    def test_predictive_parser_accepts_and_rejects(self):
        g = mini_grammar()
        ok, _, _ = g.predictive_parse([t.type for t in tokenize("int x = 5 + 3;")[:-1]])
        self.assertTrue(ok)
        ok, _, _ = g.predictive_parse([t.type for t in tokenize("int x = ;")[:-1]])
        self.assertFalse(ok)


class SymbolTableTests(unittest.TestCase):
    def test_book_hash_example(self):
        st = SymbolTable("hash", hash_size=6)
        h = st.scopes[0].hash
        self.assertEqual([h(w) for w in ["frog", "tree", "hill", "bird", "bad", "cat"]], [4, 0, 0, 0, 5, 0])

    def test_all_four_organisations_work(self):
        for kind in ["unordered", "ordered", "tree", "hash"]:
            st = SymbolTable(kind)
            for w in ["frog", "tree", "hill", "bird", "bad", "cat"]:
                self.assertIsNotNone(st.declare(w, "int", 1, 1))
            self.assertIsNone(st.declare("cat", "int", 2, 1))            # redeclaration
            self.assertEqual(st.lookup("hill").name, "hill")
            self.assertIsNone(st.lookup("missing"))

    def test_scopes_shadowing(self):
        st = SymbolTable()
        st.declare("x", "int", 1, 1)
        st.enter_scope()
        inner = st.declare("x", "float", 2, 1)
        self.assertEqual(st.lookup("x").type, "float")
        self.assertNotEqual(inner.unique_name, "x")
        st.exit_scope()
        self.assertEqual(st.lookup("x").type, "int")

    def test_addresses_use_book_sizes(self):
        st = SymbolTable()
        a = st.declare("i", "int", 1, 1)
        b = st.declare("c", "char", 1, 1)
        f = st.declare("f", "float", 1, 1)
        self.assertEqual((a.address, b.address, f.address), (0, 2, 3))
        self.assertEqual((a.size, b.size, f.size), (2, 1, 4))


class SemanticTests(unittest.TestCase):
    def check(self, src):
        _, errors, warnings = analyze(parse(src))
        return [e.msg for e in errors], [w.msg for w in warnings]

    def test_valid_programs(self):
        errors, _ = self.check("int a = 1; float b = a; char c = 'x'; string s = \"s\"; bool t = a < 2;")
        self.assertEqual(errors, [])

    def test_errors(self):
        bad = ["x = 5;", "int a = b;", "int a = 1; int a = 2;", "int a = 2.5;", 'int a = "5";',
               "bool b = 5;", "{ int t = 1; } print(t);", "int x = 1; if (x) { }",
               'int n = "a" + 1;', "bool b = 1 && true;", 'bool b = 1 == "1";',
               'bool b = "a" < "b";', "char c = \"A\";", "string s = 'A';"]
        for src in bad:
            errors, _ = self.check(src)
            self.assertTrue(errors, f"no semantic error for: {src}")

    def test_warnings_like_the_book(self):
        errors, warnings = self.check(read_example("book_example.mc"))
        self.assertIn("Variable 'k' is not declared", errors)
        self.assertTrue(any("'j' is declared but never used" in w for w in warnings))
        self.assertTrue(any("'index' is declared but never used" in w for w in warnings))
        self.assertTrue(any("'f' is used before it is initialized" in w for w in warnings))

    def test_cross_reference(self):
        table, _, _ = analyze(parse(read_example("book_example.mc")))
        i = next(s for s in table.history if s.name == "i")
        self.assertEqual((i.line, i.ref_lines), (2, [8, 9, 10]))
        self.assertIn("k", table.undeclared)

    def test_division_by_zero_warning(self):
        _, warnings = self.check("int a = 1 / 0; print(a);")
        self.assertTrue(any("Division by the constant zero" in w for w in warnings))


class BackendTests(unittest.TestCase):
    def test_book_example_icg(self):
        program = parse("float position = 0.0; float initial = 1.5; float rate = 2.0; position = initial + rate * 60;")
        table, _, _ = analyze(program)
        text = [str(i) for i in gen_tac(program, table).instrs]
        self.assertIn("t1 = inttofloat(60)", text)
        self.assertIn("t2 = rate * t1", text)

    def test_book_example_optimization(self):
        program = parse("float position = 0.0; float initial = 1.5; float rate = 2.0; position = initial + rate * 60;")
        table, _, _ = analyze(program)
        opt, _ = optimize(gen_tac(program, table))
        text = [str(i) for i in opt.instrs][-2:]
        self.assertEqual(text[0].endswith("rate * 60.0"), True)
        self.assertTrue(text[1].startswith("position = initial + "))

    def test_constant_folding(self):
        program = parse("int x = 5 + 3 * 2; print(x);")
        table, _, _ = analyze(program)
        opt, _ = optimize(gen_tac(program, table))
        self.assertEqual([str(i) for i in opt.instrs], ["x = 11", "print x"])

    def test_programs_give_the_same_output_with_and_without_optimization(self):
        programs = [
            ('int a = 7; print(a / 2); print(0 - 7 / 2); print(a * 3 - 1);', ["3", "-3", "20"]),
            ('float f = 7 / 2.0; print(f); print(f * 2);', ["3.5", "7.0"]),
            ('int i = 0; int s = 0; while (i < 5) { i = i + 1; s = s + i; } print(s);', ["15"]),
            ('int x = 4; if (x > 3 && x < 5) { print("mid"); } else { print("out"); }', ["mid"]),
            ('bool b = !(1 > 2); print(b); print(b == false);', ["true", "false"]),
            ('char c = \'a\'; string s = "hi"; print(c); print(s); print(c < \'b\');', ["a", "hi", "true"]),
            ('int x = 1; { int x = 2; print(x); } print(x);', ["2", "1"]),
            ('float f = 5; print(f);', ["5.0"]),
            ('print(-3 + 5); print(!true || true);', ["2", "true"]),
        ]
        for src, expected in programs:
            self.assertEqual(execute(src, optimized=False), expected, src)
            self.assertEqual(execute(src, optimized=True), expected, src)

    def test_runtime_division_by_zero(self):
        with self.assertRaises(VMError):
            execute("int a = 10; int b = 0; print(a / b);")

    def test_optimizer_never_folds_division_by_zero(self):
        program = parse("int z = 10 / 0;")
        table, _, _ = analyze(program)
        opt, _ = optimize(gen_tac(program, table))
        self.assertEqual([str(i) for i in opt.instrs], ["z = 10 / 0"])


if __name__ == "__main__":
    unittest.main()
