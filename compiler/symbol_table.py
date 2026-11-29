"""
symbol_table.py -- the SYMBOL TABLE (Chapter 4 of the book)

A symbol table binds names to information.  The operations of the book:
    - an empty table                          -> SymbolTable()
    - bind (insert) a name to information     -> declare()
    - look a name up                          -> lookup()
    - enter a new scope / exit a scope        -> enter_scope() / exit_scope()

ATTRIBUTES stored for every variable (exactly the list of the book):
    1. variable name
    2. object-code address      (where the value lives at run time)
    3. data type                (and its size:  int 2 B, float 4 B, char 1 B ...)
    4. number of dimensions     (simple variable = 0; we have no arrays, so always 0)
    5. line where it is declared
    6. lines where it is referenced   (the "cross-reference")

The table for ONE scope can be stored in any of the 4 organisations of the book:
    "unordered" - sequential list, search is linear,  ASL = (n + 1) / 2
    "ordered"   - alphabetically ordered list, binary search
    "tree"      - binary search tree, O(log n) on average
    "hash"      - hash table, O(1);  Hash(name) = (length + ASCII of 1st letter) % table size
(the default is "hash": "the most commonly used method" - book)

Scopes are handled with a STACK of tables (lexical / static binding): the closest
declaration of a name wins, and leaving a block restores the outer table.
"""
from dataclasses import dataclass, field

# Sizes in bytes (the book: int 2B, char 1B, float 4B).  bool = 1 B.
# A string is stored as a 2-byte reference (like an int-sized pointer).
TYPE_SIZES = {"int": 2, "float": 4, "char": 1, "bool": 1, "string": 2}


@dataclass
class Symbol:
    counter: int                 # row number in the table
    name: str
    type: str
    size: int                    # bytes
    address: int                 # object-code address
    dim: int                     # number of dimensions (always 0 here)
    line: int                    # line declared
    col: int
    scope_level: int
    unique_name: str             # name used in the generated code (handles shadowing)
    initialized: bool = False    # has a value been stored yet?
    ref_lines: list = field(default_factory=list)    # lines where it is referenced


# ======================================================================
#  The four ways of organising the names of ONE scope
# ======================================================================
class _Storage:
    kind = ""

    def __init__(self):
        self.lookups = 0         # how many searches were made
        self.comparisons = 0     # how many names were compared (to measure the search length)

    def put(self, sym):
        raise NotImplementedError

    def get(self, name):
        raise NotImplementedError

    def describe(self):
        raise NotImplementedError


class UnorderedStorage(_Storage):
    """Names are appended in the order they are declared; searching is linear."""
    kind = "unordered"

    def __init__(self):
        super().__init__()
        self.items = []

    def put(self, sym):
        self.items.append(sym)

    def get(self, name):
        self.lookups += 1
        for s in self.items:
            self.comparisons += 1
            if s.name == name:
                return s
        return None

    def describe(self):
        return ["  " + "  ->  ".join(s.name for s in self.items) if self.items else "  (empty)"]


class OrderedStorage(_Storage):
    """Names are kept in alphabetical order; searching is a binary search."""
    kind = "ordered"

    def __init__(self):
        super().__init__()
        self.items = []

    def _find(self, name):
        lo, hi = 0, len(self.items) - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            self.comparisons += 1
            cur = self.items[mid].name
            if cur == name:
                return True, mid
            if cur < name:
                lo = mid + 1
            else:
                hi = mid - 1
        return False, lo

    def put(self, sym):
        _, pos = self._find(sym.name)
        self.items.insert(pos, sym)

    def get(self, name):
        self.lookups += 1
        found, pos = self._find(name)
        return self.items[pos] if found else None

    def describe(self):
        return ["  " + "  <  ".join(s.name for s in self.items) if self.items else "  (empty)"]


class _TreeNode:
    def __init__(self, sym):
        self.sym, self.left, self.right = sym, None, None


class TreeStorage(_Storage):
    """Binary search tree: every name is a node, smaller names go left, bigger go right."""
    kind = "tree"

    def __init__(self):
        super().__init__()
        self.root = None

    def put(self, sym):
        node = _TreeNode(sym)
        if self.root is None:
            self.root = node
            return
        cur = self.root
        while True:
            if sym.name < cur.sym.name:
                if cur.left is None:
                    cur.left = node
                    return
                cur = cur.left
            else:
                if cur.right is None:
                    cur.right = node
                    return
                cur = cur.right

    def get(self, name):
        self.lookups += 1
        cur = self.root
        while cur is not None:
            self.comparisons += 1
            if name == cur.sym.name:
                return cur.sym
            cur = cur.left if name < cur.sym.name else cur.right
        return None

    def describe(self):
        lines = []

        def walk(node, indent, tag):
            if node is None:
                return
            lines.append("  " + "    " * indent + f"{tag}{node.sym.name}")
            walk(node.left, indent + 1, "L: ")
            walk(node.right, indent + 1, "R: ")

        walk(self.root, 0, "root: ")
        return lines or ["  (empty)"]


class HashStorage(_Storage):
    """
    Hash table with chaining (book):  Hash(name) = (length of name + ASCII of first letter) % size
    Two structures are kept: the array of buckets and the symbols themselves.
    """
    kind = "hash"

    def __init__(self, size=10):
        super().__init__()
        self.size = size
        self.buckets = [[] for _ in range(size)]

    def hash(self, name):
        return (len(name) + ord(name[0])) % self.size

    def put(self, sym):
        self.buckets[self.hash(sym.name)].append(sym)

    def get(self, name):
        self.lookups += 1
        for s in self.buckets[self.hash(name)]:
            self.comparisons += 1
            if s.name == name:
                return s
        return None

    def describe(self):
        return [f"  [{i}]  " + "  ->  ".join(s.name for s in b)
                for i, b in enumerate(self.buckets) if b] or ["  (empty)"]


STORAGES = {"unordered": UnorderedStorage, "ordered": OrderedStorage,
            "tree": TreeStorage, "hash": HashStorage}


# ======================================================================
#  The symbol table (a stack of scopes)
# ======================================================================
class SymbolTable:
    def __init__(self, kind="hash", hash_size=10):
        if kind not in STORAGES:
            raise ValueError(f"unknown symbol table kind '{kind}' (use one of {list(STORAGES)})")
        self.kind = kind
        self.hash_size = hash_size
        self.scopes = []              # stack: innermost scope is the LAST element
        self.scope_log = []           # every scope that ever existed: (level, storage)
        self.history = []             # every declared Symbol, in declaration order
        self.undeclared = {}          # name -> lines where an undeclared name was used
        self.next_address = 0
        self._name_count = {}         # name -> how many times it was declared (for unique names)
        self.enter_scope()            # the global scope

    # ---- scopes --------------------------------------------------------------
    @property
    def level(self):
        return len(self.scopes) - 1

    def _new_storage(self):
        return HashStorage(self.hash_size) if self.kind == "hash" else STORAGES[self.kind]()

    def enter_scope(self):
        st = self._new_storage()
        self.scopes.append(st)
        self.scope_log.append((self.level, st))

    def exit_scope(self):
        self.scopes.pop()

    # ---- bind / look up ------------------------------------------------------------
    def declare(self, name, type_, line, col):
        """Binds `name` in the CURRENT scope. Returns the Symbol, or None if it is a redeclaration."""
        if self.scopes[-1].get(name) is not None:
            return None
        n = self._name_count.get(name, 0)
        self._name_count[name] = n + 1
        unique = name if n == 0 else f"{name}@{n}"
        size = TYPE_SIZES[type_]
        sym = Symbol(counter=len(self.history) + 1, name=name, type=type_, size=size,
                     address=self.next_address, dim=0, line=line, col=col,
                     scope_level=self.level, unique_name=unique)
        self.next_address += size
        self.scopes[-1].put(sym)
        self.history.append(sym)
        return sym

    def lookup(self, name):
        """Searches from the innermost scope to the global scope (closest declaration wins)."""
        for scope in reversed(self.scopes):
            sym = scope.get(name)
            if sym is not None:
                return sym
        return None

    def lookup_current(self, name):
        return self.scopes[-1].get(name)

    def reference(self, sym, line):
        """Records that `sym` is used on `line` (the cross-reference column)."""
        if line not in sym.ref_lines:
            sym.ref_lines.append(line)

    def undeclared_use(self, name, line):
        lines = self.undeclared.setdefault(name, [])
        if line not in lines:
            lines.append(line)

    # ---- printing ----------------------------------------------------------------
    def print_table(self):
        """The cross-reference symbol table, in the layout used by the book."""
        print(f"{'#':<4}{'NAME':<10}{'ADDRESS':<9}{'TYPE':<8}{'SIZE':<6}{'DIM':<5}"
              f"{'LINE DECLARED':<15}{'LINE REFERENCE':<17}{'SCOPE'}")
        print("-" * 82)
        for s in self.history:
            refs = ", ".join(map(str, s.ref_lines)) or "-"
            print(f"{s.counter:<4}{s.name:<10}{s.address:<9}{s.type:<8}{s.size:<6}{s.dim:<5}"
                  f"{s.line:<15}{refs:<17}{s.scope_level}")
        n = len(self.history)
        for k, (name, lines) in enumerate(self.undeclared.items(), 1):
            refs = ", ".join(map(str, lines))
            print(f"{n + k:<4}{name:<10}{'-':<9}{'-':<8}{'-':<6}{0:<5}{'-':<15}{refs:<17}-")

    def print_structure(self):
        """Shows how the names are really organised inside each scope."""
        print(f"Storage organisation: {self.kind.upper()}"
              + (f" (table size = {self.hash_size}, "
                 f"hash(name) = (len(name) + ASCII(first letter)) % {self.hash_size})"
                 if self.kind == "hash" else ""))
        empty = 0
        for level, st in self.scope_log:
            if st.describe() == ["  (empty)"]:
                empty += 1
                continue
            avg = f"{st.comparisons / st.lookups:.2f}" if st.lookups else "-"
            print(f"\n  scope level {level}   (searches: {st.lookups}, comparisons: {st.comparisons}, "
                  f"average search length: {avg})")
            for line in st.describe():
                print("  " + line)
        if empty:
            print(f"\n  ({empty} block scope(s) declared no variables)")


if __name__ == "__main__":
    # The example of the book: frog, tree, hill, bird, bad, cat with a hash table of size 6
    st = SymbolTable("hash", hash_size=6)
    for w in ["frog", "tree", "hill", "bird", "bad", "cat"]:
        st.declare(w, "int", 1, 1)
    st.print_structure()
