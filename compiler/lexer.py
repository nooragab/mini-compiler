"""
lexer.py -- PHASE 1: Lexical Analysis (the scanner)

Input : source code (one string)
Output: list of tokens   <token-name, lexeme, attribute-value, line, column>

What the lexer does (Compiler Design book, Chapter 3):
  * reads the characters and groups them into lexemes
  * produces one token for every lexeme
  * strips white space and comments
  * keeps track of line / column numbers for error messages
  * numbers every distinct identifier (the "(id, 1)" notation of the book);
    the full information (type, address, ...) is filled in later by the
    semantic phase in the symbol table
  * reports lexical errors and recovers using PANIC MODE (it skips the bad
    characters and keeps scanning, so ALL lexical errors are reported at once)

Every token pattern below is a regular expression (see TOKEN_SPEC).
"""
import re
from dataclasses import dataclass


# --------------------------------------------------------------------------
# Token + error classes
# --------------------------------------------------------------------------
@dataclass
class Token:
    type: str            # token name, e.g. "ID", "INT_LIT", "PLUS", "IF"
    value: str           # the lexeme exactly as written in the source
    line: int
    col: int
    attr: object = None  # attribute value (see scan(): index for ID, number, char, ...)


class LexerError(Exception):
    """Raised after scanning if at least one lexical error was found."""
    def __init__(self, errors):
        self.errors = errors                       # list of message strings
        super().__init__("\n".join(errors))


# --------------------------------------------------------------------------
# Language vocabulary
# --------------------------------------------------------------------------
KEYWORDS = {"int", "float", "char", "string", "bool",
            "print", "if", "else", "while"}          # reserved words
BOOL_WORDS = {"true", "false"}                      # boolean literals

# The ORDER matters: Python tries the alternatives from top to bottom, so the
# erroneous lexemes and the longer lexemes must be listed before the shorter
# ones they overlap with (e.g. "==" before "=", "3.5" before "3").
TOKEN_SPEC = [
    # ---- things that are thrown away ------------------------------------
    ("COMMENT",    r"//[^\n]*"),
    ("NEWLINE",    r"\n"),
    ("SKIP",       r"[ \t\r]+"),
    # ---- malformed lexemes (lexical errors) ------------------------------
    ("BAD_IDENT",  r"[0-9]+[A-Za-z_][A-Za-z0-9_]*"),                    # 1x23
    ("BAD_NUMBER", r"[0-9]+\.[0-9]+(?:\.[0-9]+)+|[0-9]+\.(?![0-9])|\.[0-9]+"),  # 1.2.3  3.  .5
    # ---- literals ----------------------------------------------------------
    ("FLOAT_LIT",  r"[0-9]+\.[0-9]+"),
    ("INT_LIT",    r"[0-9]+"),
    ("STRING_LIT", r'"[^"\n]*"'),
    ("BAD_STRING", r'"[^"\n]*'),            # opening quote, but no closing quote
    ("CHAR_LIT",   r"'[^'\n]'"),
    ("BAD_CHAR",   r"'[^'\n]*'?"),          # '' or 'AB' or 'A (unterminated)
    # ---- identifiers / keywords -----------------------------------------
    ("ID",         r"[A-Za-z_][A-Za-z0-9_]*"),
    # ---- operators (two-character operators first) ---------------------------
    ("EQ",  r"=="), ("NE", r"!="), ("LE", r"<="), ("GE", r">="),
    ("AND", r"&&"), ("OR", r"\|\|"),
    ("ASSIGN", r"="), ("LT", r"<"), ("GT", r">"), ("NOT", r"!"),
    ("PLUS", r"\+"), ("MINUS", r"-"), ("MUL", r"\*"), ("DIV", r"/"),
    # ---- delimiters ----------------------------------------------------------
    ("LPAREN", r"\("), ("RPAREN", r"\)"),
    ("LBRACE", r"\{"), ("RBRACE", r"\}"),
    ("SEMI",   r";"),
    # ---- anything else is a lexical error ---------------------------------
    ("MISMATCH", r"."),
]

MASTER = re.compile("|".join(f"(?P<{name}>{pattern})" for name, pattern in TOKEN_SPEC))


# --------------------------------------------------------------------------
# The scanner
# --------------------------------------------------------------------------
def scan(source):
    """
    Scan the whole source text.
    Returns (tokens, errors, names):
        tokens : list of Token, always ends with an EOF token
        errors : list of lexical-error messages (empty if the code is fine)
        names  : dict  identifier-lexeme -> index (1, 2, 3 ... order of first appearance)
    """
    tokens, errors, names = [], [], {}
    line, line_start = 1, 0

    def error(msg, lineno, col):
        errors.append(f"Lexical Error at line {lineno}, col {col}: {msg}")

    for m in MASTER.finditer(source):
        kind, text = m.lastgroup, m.group()
        col = m.start() - line_start + 1

        if kind == "NEWLINE":
            line += 1
            line_start = m.end()
        elif kind in ("SKIP", "COMMENT"):
            continue

        # ------------------- lexical errors (panic mode: skip the lexeme) -------
        elif kind == "MISMATCH":
            hint = {"&": " (did you mean '&&'?)", "|": " (did you mean '||'?)"}.get(text, "")
            error(f"Unexpected character {text!r}{hint}", line, col)
        elif kind == "BAD_IDENT":
            error(f"Invalid identifier '{text}' (an identifier cannot start with a digit)", line, col)
        elif kind == "BAD_NUMBER":
            error(f"Malformed number '{text}'", line, col)
        elif kind == "BAD_STRING":
            error("Unterminated string literal (missing closing '\"')", line, col)
        elif kind == "BAD_CHAR":
            if text == "''":
                error("Empty character literal", line, col)
            elif len(text) > 3 and text.endswith("'"):
                error(f"Character literal must contain exactly one character: {text}", line, col)
            else:
                error("Unterminated character literal (missing closing \"'\")", line, col)

        # ------------------- valid tokens ---------------------------------------
        else:
            attr = None
            if kind == "ID":
                if text in KEYWORDS:
                    kind = text.upper()                       # int -> INT, while -> WHILE
                elif text in BOOL_WORDS:
                    kind, attr = "BOOL_LIT", (text == "true")
                else:
                    attr = names.setdefault(text, len(names) + 1)   # the (id, n) of the book
            elif kind == "INT_LIT":
                attr = int(text)
            elif kind == "FLOAT_LIT":
                attr = float(text)
            elif kind == "CHAR_LIT":
                attr = text[1]
            elif kind == "STRING_LIT":
                attr = text[1:-1]
            tokens.append(Token(kind, text, line, col, attr))

    tokens.append(Token("EOF", "", line, len(source) - line_start + 1))
    return tokens, errors, names


def tokenize(source):
    """Scan the source; raise LexerError (with ALL the errors) if there are any."""
    tokens, errors, _ = scan(source)
    if errors:
        raise LexerError(errors)
    return tokens


# --------------------------------------------------------------------------
# Pretty printing
# --------------------------------------------------------------------------
def print_token_table(tokens):
    print(f"{'#':<4}{'TOKEN':<12}{'LEXEME':<14}{'ATTRIBUTE':<12}{'LINE':<6}{'COL'}")
    print("-" * 52)
    for i, t in enumerate(tokens, 1):
        attr = "-" if t.attr is None else repr(t.attr)
        print(f"{i:<4}{t.type:<12}{t.value:<14}{attr:<12}{t.line:<6}{t.col}")
    ids = {}
    for t in tokens:
        if t.type == "ID":
            ids.setdefault(t.attr, t.value)
    if ids:
        print("\nIdentifiers  (id, n)  ->  lexeme")
        for n, name in sorted(ids.items()):
            print(f"  (id, {n})  ->  {name}")


def print_book_notation(tokens):
    """Prints the token stream the way the book writes it:  (id, 1) (=) (id, 2) (+) ..."""
    parts = []
    for t in tokens:
        if t.type == "EOF":
            continue
        if t.type == "ID":
            parts.append(f"(id, {t.attr})")
        elif t.type.endswith("_LIT"):
            parts.append(f"({t.type.lower()}, {t.value})")
        else:
            parts.append(f"({t.value})")
    print(" ".join(parts))


if __name__ == "__main__":
    code = 'int a = 1;\nstring s = "hi";\nif (a < 2 && a != 5) { print(a + 2); }'
    print_token_table(tokenize(code))
