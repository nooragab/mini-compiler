# Mini Compiler

A small compiler written in Python **from scratch** (no PLY / ANTLR) for the *Compiler Design* course
(Dr. Heba El Hadidi). It follows the phases of the course book:

```
source code
   │
   ▼  PHASE 1  Lexical analysis        lexer.py          source text  →  tokens
   ▼  PHASE 2  Syntax analysis         syntax_parser.py  tokens       →  AST   (grammar theory: grammar.py)
   ▼  PHASE 3  Semantic analysis       semantic.py       AST          →  symbol table + errors + warnings
   │                                   symbol_table.py
   ▼  PHASE 4  Intermediate code       icg.py            AST          →  three-address code
   ▼  PHASE 5  Optimization            optimizer.py      TAC          →  better TAC
   ▼  PHASE 6  Code generation         codegen.py        TAC          →  assembly (2 registers)
   ▼  (vm.py)  executes the assembly   → program output
```

All phases communicate with the **symbol table** and the **error handler** (book, Chapter 3).

## Project status

- [x] Lexical analysis (regular expressions, panic-mode error recovery, `(id, n)` notation)
- [x] Syntax analysis (recursive descent + AST, panic-mode error recovery)
- [x] Grammar theory: left recursion removal, left factoring, FIRST / FOLLOW, LL(1) table, predictive parser trace
- [x] Symbol table (book attributes + cross-reference, scopes, 4 organisations: unordered / ordered / tree / hash)
- [x] Semantic analysis (type checking, coercion int → float, errors **and warnings**)
- [x] Intermediate code (three-address code with `inttofloat`)
- [x] Optimization (constant folding, constant propagation, copy elimination, dead-temporary removal)
- [x] Code generation + a tiny virtual machine that runs the result

## The language

| Item | Description |
|---|---|
| Types | `int`, `float`, `char`, `string`, `bool` (no arrays) |
| Literals | `5`  `3.14`  `'A'`  `"Sara"`  `true` / `false` |
| Declaration | `int x = 5;`  or  `int x;` |
| Statements | assignment, `print(expr);`, `if (...) {...} else {...}`, `while (...) {...}`, blocks `{ }` |
| Arithmetic | `+ - * /` on `int` / `float` (`int / int` is an integer division) |
| Comparison | `< > <= >=` (numbers or chars), `== !=` (numbers, or the same type) |
| Logic | `&& || !` on `bool` |
| Conversion | `int → float` automatic, `float → int` forbidden |
| Conditions | must be `bool` |
| Comments | `// ...` |
| Scopes | every `{ }` block is a new scope (the inner name hides the outer one) |

```
int age = 20;
float gpa = 3.5;
char grade = 'A';
string name = "Sara";
bool passed = true;
if (gpa > 2.0 && passed) {
    print(name);
}
```

## The grammar (CFG, already LL(1))

Terminals are written as the lexer's token names (`ID`, `INT_LIT`, `PLUS`, `SEMI` ...); `ε` is the empty string.
The same grammar, as code, is in `compiler/grammar.py` (`python -m tests.test_grammar` prints FIRST / FOLLOW and the parsing table).

```
Program    → StmtList
StmtList   → Stmt StmtList | ε
Stmt       → Decl | Assign | PrintStmt | IfStmt | WhileStmt | Block
Type       → int | float | char | string | bool
Decl       → Type ID DeclTail
DeclTail   → = Expr ; | ;
Assign     → ID = Expr ;
PrintStmt  → print ( Expr ) ;
IfStmt     → if ( Expr ) Block ElsePart
ElsePart   → else Block | ε
WhileStmt  → while ( Expr ) Block
Block      → { StmtList }

Expr       → OrExpr
OrExpr     → AndExpr OrTail          OrTail   → || AndExpr OrTail | ε
AndExpr    → EqExpr  AndTail         AndTail  → && EqExpr  AndTail | ε
EqExpr     → RelExpr EqTail          EqTail   → (== | !=) RelExpr EqTail | ε
RelExpr    → AddExpr RelTail         RelTail  → (< | > | <= | >=) AddExpr RelTail | ε
AddExpr    → Term AddTail            AddTail  → (+ | -) Term AddTail | ε
Term       → Unary TermTail          TermTail → (* | /) Unary TermTail | ε
Unary      → - Unary | ! Unary | Primary
Primary    → INT_LIT | FLOAT_LIT | CHAR_LIT | STRING_LIT | BOOL_LIT | ID | ( Expr )
```

Precedence (highest first): `!` and unary `-` · `* /` · `+ -` · `< > <= >=` · `== !=` · `&&` · `||`.
All binary operators are left associative. Braces are mandatory, so there is no dangling-else problem.

## Project structure

```
mini-compiler/
├── main.py                  # runs all the phases on a file
├── compiler/
│   ├── lexer.py             # phase 1
│   ├── ast_nodes.py         # AST classes + draw_tree / to_dot
│   ├── grammar.py           # CFG tools: FIRST/FOLLOW, LL(1) table, left recursion, left factoring
│   ├── syntax_parser.py     # phase 2
│   ├── symbol_table.py      # symbol table (4 organisations, scopes, cross-reference)
│   ├── semantic.py          # phase 3
│   ├── icg.py               # phase 4  three-address code
│   ├── optimizer.py         # phase 5
│   ├── codegen.py           # phase 6  assembly
│   └── vm.py                # runs the assembly
├── examples/                # valid.mc, book_example.mc, lex_/syntax_/semantic_errors.mc, runtime_error.mc
└── tests/                   # demos (print the results) + test_suite.py (assertions)
```

## How to run

Needs Python 3.8 or newer and **no external libraries**. Open a terminal in the project folder
(the one that contains `compiler` and `tests`) and use the `-m` form for the tests.

```
python main.py examples/valid.mc                    # all phases + program output
python main.py examples/valid.mc --phase lexer      # stop after one phase: lexer parser semantic icg opt asm run
python main.py examples/valid.mc --table tree       # symbol table: unordered | ordered | tree | hash (default)
python main.py examples/valid.mc --trace            # also show the LL(1) predictive-parser trace

python main.py examples/lex_errors.mc               # lexical errors
python main.py examples/syntax_errors.mc            # syntax errors
python main.py examples/semantic_errors.mc          # semantic errors + warnings
python main.py examples/runtime_error.mc            # run-time error (division by zero)

python -m tests.test_lexer          # tokens and lexical errors
python -m tests.test_parser         # AST drawing and syntax errors
python -m tests.test_grammar        # left recursion, left factoring, FIRST/FOLLOW, LL(1) table, trace
python -m tests.test_symbol_table   # the book's hash example, 4 organisations, cross-reference, scopes
python -m tests.test_semantic       # symbol table, errors and warnings
python -m tests.test_backend        # three-address code, optimization, assembly, output
python -m unittest tests.test_suite -v   # 33 automatic tests with assertions
```

## The four kinds of errors (book, Chapter 4)

| Kind | Found by | Example |
|---|---|---|
| Lexical | lexer | `@`, `int 1x23;`, `3.5.2`, `'AB'`, `"hello` |
| Syntax | parser | `int x = 5` (missing `;`), `x = (3 + 4;` |
| Semantic | semantic analyzer | `int x = "5";`, undeclared variable, `if (5) {}` |
| Run time | virtual machine | division by zero |

## Design notes and limitations

- Recursive descent: one method per non-terminal; the `while` loops in the binary-operator methods are the
  loop form of the `A'` rules produced by removing left recursion.
- The parser builds the **AST** directly (the book's parse tree is shown by the LL(1) trace).
- Each lexical / syntax error does not stop the compiler: it recovers (panic mode) and reports the next one.
- Warnings (unused variable, use before initialization, division by constant zero) do not stop compilation.
- "Used before initialization" is decided in source order (a simple approximation, not data-flow analysis).
- `&&` and `||` evaluate both operands (no short-circuit). Strings cannot contain `"` and have no escape sequences.
- Sizes follow the book (`int` 2 B, `float` 4 B, `char` 1 B); `bool` is 1 B and `string` a 2-byte reference.
- The `DIM` column of the symbol table is always 0 because the language has no arrays.

## Web interface (playground)

An interface to write a program and follow it through every phase: tokens table, syntax tree
drawing, symbol table with errors and warnings, three-address code before and after optimization,
assembly, and a step-by-step view of the virtual machine (registers and memory at each instruction).

```
pip install -r requirements.txt
streamlit run app.py
```

Run it from the project root folder. The interface only calls the compiler
(`compiler/pipeline.py` runs the phases and collects the results); it contains no compiler logic.
The command-line program (`python main.py FILE`) works exactly as before.

Files added for the interface: `app.py`, `compiler/pipeline.py`, `requirements.txt`,
`.streamlit/config.toml` (theme). `compiler/vm.py` received two optional parameters (`trace`, `out`)
used to record the execution step by step.