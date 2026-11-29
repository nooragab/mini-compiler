"""
app.py -- web interface of the mini compiler (Streamlit).

Run from the project root folder:
        streamlit run app.py

Layout (like a small IDE):
    toolbar                       choose an example, run the program
    editor  |  terminal           the source code, and what the program printed (or its errors)
    phases                        one tab per compiler phase, for whoever wants to look inside

The interface only CALLS the compiler (compiler/pipeline.py); it contains no compiler logic.
"""
import html
import re
from pathlib import Path

import pandas as pd
import streamlit as st

from compiler.pipeline import PHASES, run_pipeline, ll1_trace

ROOT = Path(__file__).parent
EXAMPLES = {
    "Valid program (all features)":   "valid.mc",
    "Lexical errors":                 "lex_errors.mc",
    "Syntax errors":                  "syntax_errors.mc",
    "Semantic errors":                "semantic_errors.mc",
    "Run-time error":                 "runtime_error.mc",
    "Book example (cross-reference)": "book_example.mc",
}
TABLE_KINDS = {
    "Hash table": "hash",
    "Binary search tree": "tree",
    "Ordered list": "ordered",
    "Unordered list": "unordered",
}
EDITOR_HEIGHT = 380


# --------------------------------------------------------------------------
# Small compatibility helpers (work on older and newer versions of Streamlit)
# --------------------------------------------------------------------------
def fill_call(fn):
    """Calls a widget so that it fills the width."""
    def wrapper(*args, **kwargs):
        if kwargs.pop("fill", False):
            try:
                return fn(*args, width="stretch", **kwargs)
            except Exception:
                return fn(*args, use_container_width=True, **kwargs)
        return fn(*args, **kwargs)
    return wrapper


dataframe = fill_call(st.dataframe)
button = fill_call(st.button)


def box(key):
    """A container with a CSS class (st-key-<key>) so that it can be styled."""
    try:
        return st.container(key=key)
    except TypeError:
        return st.container()


st.set_page_config(page_title="Mini Compiler", layout="wide", initial_sidebar_state="collapsed")

# --------------------------------------------------------------------------
# Style
# --------------------------------------------------------------------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Source+Serif+4:wght@500;600&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap');
:root {
  --page:#EEF1F5;  --card:#FFFFFF;  --rule:#D5DCE6;  --ink:#1B2A41;  --muted:#5B6778;  --accent:#1F4E79;
  --ed:#161B26;    --ed-bar:#0F131B; --ed-ink:#D6DEEB; --ed-dim:#7F8CA3;
  --ok:#2E7D5B; --fail:#B23A3A; --warn:#A66A00;
}
html, body, .stApp,
[class*="st-"]:not([data-testid^="stIcon"]):not([data-testid^="stExpanderIcon"]) {
  font-family:'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif; }
/* Streamlit draws its icons (expander arrows, alert icons) with an icon font: never override it */
[data-testid^="stIcon"], [data-testid^="stExpanderIcon"], [data-testid^="stExpanderIcon"] * {
  font-family:'Material Symbols Rounded', 'Material Symbols Outlined' !important; }
code, pre, textarea, .stCode *, .mc-mono { font-family:'JetBrains Mono', Consolas, 'Courier New', monospace !important; }
.stApp { background: var(--page); }
#MainMenu, footer, header[data-testid="stHeader"] { visibility:hidden; height:0; }
.block-container { padding-top:1.6rem; padding-bottom:3rem; max-width:1320px; }

/* ---------- title ---------- */
.mc-title { font-family:'Source Serif 4', Georgia, serif; font-size:1.9rem; font-weight:600; color:var(--ink);
            letter-spacing:-.01em; line-height:1.15; }
.mc-sub   { color:var(--muted); margin:.3rem 0 1.1rem 0; font-size:.98rem; }

/* ---------- toolbar ---------- */
.st-key-toolbar { background:var(--card); border:1px solid var(--rule); border-radius:8px; padding:.7rem 1rem .6rem 1rem; margin-bottom:.9rem; }
.st-key-toolbar label p { font-size:.8rem !important; color:var(--muted) !important; }
.st-key-run_btn button { background:var(--ok) !important; border:1px solid #256A4C !important; color:#fff !important;
                         font-weight:600; letter-spacing:.01em; }
.st-key-run_btn button:hover { background:#256A4C !important; }

/* ---------- editor and terminal (dark panels) ---------- */
.st-key-editor_panel, .st-key-terminal_panel { background:var(--ed); border:1px solid var(--ed-bar); border-radius:8px; overflow:hidden; }
.st-key-editor_panel [data-testid="stVerticalBlock"], .st-key-terminal_panel [data-testid="stVerticalBlock"] { gap:0; }
.mc-bar { display:flex; align-items:center; gap:.75rem; padding:.5rem .9rem; background:var(--ed-bar); color:var(--ed-dim); font-size:.8rem; }
.mc-bar .file { color:var(--ed-ink); background:var(--ed); padding:.28rem .8rem; border-radius:5px; }
.mc-bar .sp { flex:1; }
.mc-chip { padding:.15rem .6rem; border-radius:20px; font-size:.75rem; font-weight:600; }
.mc-chip.ok   { background:#17382B; color:#7FD1A8; }
.mc-chip.fail { background:#44201F; color:#FF9C94; }
.mc-chip.idle { background:#252C3A; color:var(--ed-dim); }

.st-key-editor_panel [data-baseweb="textarea"], .st-key-editor_panel [data-baseweb="base-input"] { background:var(--ed) !important; border:none !important; border-radius:0 !important; }
.st-key-editor_panel textarea { background:var(--ed) !important; color:var(--ed-ink) !important; font-size:.92rem !important;
        line-height:1.65 !important; caret-color:#79B8FF; padding:.9rem 1rem !important; -webkit-text-fill-color:var(--ed-ink) !important; }
.st-key-editor_panel [data-testid="InputInstructions"] { color:var(--ed-dim) !important; }

.mc-term { height:%(h)dpx; overflow:auto; padding:.9rem 1.1rem 1rem 1.1rem; color:var(--ed-ink); font-size:.86rem; line-height:1.6;
           white-space:pre; background:var(--ed); }
.mc-term .cmd  { color:#79B8FF; }
.mc-term .dim  { color:var(--ed-dim); }
.mc-term .ok   { color:#7FD1A8; }
.mc-term .err  { color:#FF9C94; }
.mc-term .warn { color:#F2C46D; }
.mc-term .out  { color:#F1F5FA; }
.mc-term .src  { color:#AEB9CC; }
.mc-term .sec  { color:#5E6A80; }
.mc-term b { font-weight:600; }

/* ---------- phases ---------- */
.mc-section { font-family:'Source Serif 4', Georgia, serif; font-size:1.3rem; font-weight:600; color:var(--ink); margin:1.8rem 0 .15rem 0; }
.mc-section-note { color:var(--muted); margin:0 0 .9rem 0; font-size:.95rem; }
.mc-phases { display:flex; flex-wrap:wrap; border:1px solid var(--rule); border-radius:8px; overflow:hidden; margin-bottom:1rem; background:var(--card); }
.mc-phase  { flex:1 1 130px; padding:.65rem .8rem .7rem .8rem; border-top:3px solid var(--rule); border-right:1px solid var(--rule); min-width:130px; }
.mc-phase:last-child { border-right:none; }
.mc-phase .n { font-size:.76rem; color:var(--muted); }
.mc-phase .t { font-weight:600; font-size:.88rem; color:var(--ink); margin:.1rem 0; }
.mc-phase .s { font-size:.78rem; color:var(--muted); }
.mc-phase.ok    { border-top-color:var(--ok); background:#F4FAF7; }   .mc-phase.ok .s { color:var(--ok); }
.mc-phase.error { border-top-color:var(--fail); background:#FDF4F4; } .mc-phase.error .s { color:var(--fail); font-weight:600; }

.st-key-phases_card { background:var(--card); border:1px solid var(--rule); border-radius:8px; padding:.4rem 1.4rem 1.4rem 1.4rem; }
.stTabs [data-baseweb="tab-list"] { gap:1.5rem; border-bottom:1px solid var(--rule); }
.stTabs [data-baseweb="tab"] { padding:.6rem 0; font-weight:500; color:var(--muted); }
.stTabs [aria-selected="true"] { color:var(--accent); }

.mc-ph { margin:.9rem 0 1.1rem 0; padding:.9rem 1.1rem; background:#F6F8FB; border:1px solid var(--rule); border-left:4px solid var(--accent); border-radius:6px; }
.mc-ph .h { font-family:'Source Serif 4', Georgia, serif; font-size:1.2rem; font-weight:600; color:var(--ink); }
.mc-ph .io { margin:.5rem 0 .55rem 0; display:flex; flex-wrap:wrap; gap:.5rem; align-items:center; font-size:.84rem; color:var(--muted); }
.mc-pill { padding:.15rem .65rem; border-radius:4px; font-size:.8rem; font-weight:500; }
.mc-pill.in  { background:#E4ECF5; color:#1F4E79; }
.mc-pill.out { background:#E4F0E8; color:#2E6B4E; }
.mc-ph .what { color:var(--ink); font-size:.93rem; margin-bottom:.45rem; max-width:78ch; }
.mc-ph .run  { color:var(--accent); font-size:.9rem; font-weight:600; }
.mc-ph.bad   { border-left-color:var(--fail); } .mc-ph.bad .run { color:var(--fail); }
[data-testid="stMetricValue"] { font-family:'Source Serif 4', Georgia, serif; }
</style>
""".replace("%(h)d", str(EDITOR_HEIGHT + 16)), unsafe_allow_html=True)

# --------------------------------------------------------------------------
# State
# --------------------------------------------------------------------------
def read_example(name):
    return (ROOT / "examples" / name).read_text(encoding="utf-8")


def compile_now():
    kind = TABLE_KINDS[st.session_state.get("table_label", "Hash table")]
    st.session_state["result"] = run_pipeline(st.session_state["source"], kind)
    st.session_state["run_id"] = st.session_state.get("run_id", 0) + 1


def load_example():
    st.session_state["source"] = read_example(EXAMPLES[st.session_state["example"]])
    compile_now()


if "source" not in st.session_state:
    st.session_state["source"] = read_example("valid.mc")
# a result kept from an older version of the program (the server was not restarted) is recomputed
if "result" not in st.session_state or not hasattr(st.session_state["result"], "ast_depth"):
    compile_now()

# --------------------------------------------------------------------------
# Terminal text
# --------------------------------------------------------------------------
LOC = re.compile(r"at line (\d+), col (\d+): (.*)")


def parse_diag(message):
    hit = LOC.search(str(message))
    if hit:
        return int(hit.group(1)), int(hit.group(2)), hit.group(3)
    return None, None, str(message)


def snippet(source_lines, line, col):
    """Two terminal lines: the source line and a caret under the column (like a real compiler)."""
    if line is None:
        return []
    text = source_lines[line - 1] if 1 <= line <= len(source_lines) else ""
    gutter = f"{line:>4} | "
    caret = f"{'':>4} | " + " " * max(col - 1, 0) + "^"
    return [f'<span class="src">{html.escape(gutter + text)}</span>',
            f'<span class="err">{html.escape(caret)}</span>']


def phase_detail(r, key):
    """One short phrase per phase, shown next to its check mark in the terminal."""
    if key == "lexical":  return f"{len(r.tokens) - 1} tokens"
    if key == "syntax":   return f"syntax tree with {r.ast_nodes} nodes"
    if key == "semantic":
        w = len(r.sem_warnings)
        return f"{len(r.table.history)} symbols" + (f", {w} warning{'s' if w != 1 else ''}" if w else "")
    if key == "icg":      return f"{len(r.tac.instrs)} instructions"
    if key == "opt":      return f"{len(r.tac.instrs)} to {len(r.opt.instrs)} instructions"
    if key == "codegen":  return f"{len(r.asm.code)} assembly instructions"
    if key == "run":      return f"{len(r.output)} line{'s' if len(r.output) != 1 else ''} printed"
    return ""


def error_count(r, key):
    return {"lexical": len(r.lex_errors), "syntax": len(r.syntax_errors),
            "semantic": len(r.sem_errors)}.get(key, 1 if key == "run" else 0)


def terminal_html(r):
    src = r.source.splitlines()
    out = ['<span class="cmd">$ mc program.mc</span>', ""]

    failed = None
    for key, title in PHASES:
        s = r.status[key]
        label = html.escape(title.ljust(20))
        if s == "ok":
            out.append(f'<span class="ok">✔</span> {label}<span class="dim">{html.escape(phase_detail(r, key))}</span>')
        elif s == "error":
            failed = (key, title)
            n = error_count(r, key)
            what = "failed" if key == "run" else f"{n} error{'s' if n != 1 else ''}"
            out.append(f'<span class="err">✘</span> {label}<span class="err">{what}</span>')
        else:
            out.append(f'<span class="dim">–  {label}not reached</span>')

    # ---- errors and warnings ----
    items = []
    for m in r.lex_errors + r.syntax_errors:
        items.append(("error", m))
    for d in r.sem_errors:
        items.append(("error", d))
    for d in r.sem_warnings:
        items.append(("warning", d))
    if items:
        out += ["", '<span class="sec">── Problems ' + "─" * 30 + "</span>"]
        for kind, m in items[:14]:
            line, col, msg = parse_diag(m)
            where = f"line {line}, col {col}" if line else ""
            cls = "err" if kind == "error" else "warn"
            out.append(f'<span class="{cls}"><b>{kind}</b></span> <span class="dim">{where}</span>')
            out.append("  " + html.escape(msg))
            out += snippet(src, line, col) if kind == "error" else []
            out.append("")
        if len(items) > 14:
            out.append(f'<span class="dim">… and {len(items) - 14} more (see the phase tabs below)</span>')
        elif out[-1] == "":
            out.pop()

    # ---- program output ----
    if r.status["run"] in ("ok", "error"):
        out += ["", '<span class="sec">── Program output ' + "─" * 24 + "</span>"]
        out += [f'<span class="out">{html.escape(line)}</span>' for line in r.output] or \
               ['<span class="dim">(the program printed nothing)</span>']
        if r.runtime_error:
            out.append(f'<span class="err"><b>{html.escape(r.runtime_error)}</b></span>')
    elif failed:
        n = [k for k, _ in PHASES].index(failed[0]) + 1
        out += ["", f'<span class="err">Compilation stopped at phase {n} ({html.escape(failed[1].lower())}).</span>',
                '<span class="dim">Open the tabs below to see what each phase produced.</span>']
    return '<div class="mc-term">' + "\n".join(out) + "</div>"


def terminal_state(r):
    if all(v == "ok" for v in r.status.values()):
        return '<span class="mc-chip ok">Finished</span>'
    bad = [i for i, (k, _) in enumerate(PHASES, 1) if r.status[k] == "error"]
    return f'<span class="mc-chip fail">Stopped at phase {bad[0]}</span>' if bad else ""


# --------------------------------------------------------------------------
# Title, toolbar, editor | terminal
# --------------------------------------------------------------------------
st.markdown('<div class="mc-title">Mini Compiler</div>'
            '<div class="mc-sub">Write a program, run it, and read the result in the terminal. '
            'The phases below show how the compiler transformed it step by step.</div>',
            unsafe_allow_html=True)

with box("toolbar"):
    t1, t2, t3 = st.columns([3, 2, 1.3], gap="medium", vertical_alignment="bottom")
    t1.selectbox("Example program", list(EXAMPLES), key="example", on_change=load_example,
                 index=None, placeholder="Choose an example")
    t2.selectbox("Symbol table organisation", list(TABLE_KINDS), key="table_label",
                 help="How the names of each scope are stored (book, Chapter 4). Press Run again to apply.")
    with t3:
        button("Run", key="run_btn", on_click=compile_now, fill=True)

res = st.session_state["result"]

col_ed, col_term = st.columns([11, 9], gap="medium")
with col_ed:
    with box("editor_panel"):
        st.markdown('<div class="mc-bar"><span class="file mc-mono">program.mc</span><span class="sp"></span>'
                    '<span>Ctrl+Enter runs the program</span></div>', unsafe_allow_html=True)
        st.text_area("Source program", key="source", height=EDITOR_HEIGHT, on_change=compile_now,
                     label_visibility="collapsed")
with col_term:
    with box("terminal_panel"):
        st.markdown('<div class="mc-bar"><span class="file mc-mono">Terminal</span><span class="sp"></span>'
                    + terminal_state(res) + "</div>", unsafe_allow_html=True)
        st.markdown(terminal_html(res), unsafe_allow_html=True)

# --------------------------------------------------------------------------
# Phases
# --------------------------------------------------------------------------
st.markdown('<div class="mc-section">Inside the compiler</div>'
            '<div class="mc-section-note">The result above is the end of a pipeline of six phases and a virtual machine. '
            'Each tab shows what one phase received and what it produced for your program.</div>',
            unsafe_allow_html=True)

LABEL = {"ok": "Completed", "error": "Failed", "skipped": "Not reached"}
cells = []
for i, (key, title) in enumerate(PHASES, 1):
    s = res.status[key]
    cells.append(f'<div class="mc-phase {s}"><div class="n">Phase {i}</div>'
                 f'<div class="t">{title}</div><div class="s">{LABEL[s]}</div></div>')
st.markdown('<div class="mc-phases">' + "".join(cells) + "</div>", unsafe_allow_html=True)


def head(key, title, inp, outp, what, run_text):
    bad = res.status[key] == "error"
    st.markdown(
        f'<div class="mc-ph {"bad" if bad else ""}"><div class="h">{title}</div>'
        f'<div class="io"><span class="mc-pill in">Input: {inp}</span><span>then</span>'
        f'<span class="mc-pill out">Output: {outp}</span></div>'
        f'<div class="what">{what}</div><div class="run">{html.escape(run_text)}</div></div>',
        unsafe_allow_html=True)


def blocked(key):
    if res.status[key] == "skipped":
        st.info("This phase was not reached because an earlier phase reported errors.")
        return True
    return False


def diagnostics(messages, kind):
    rows = []
    for m in messages:
        line, col, msg = parse_diag(m)
        rows.append({"Line": line, "Column": col, "Message": msg})
    (st.error if kind == "error" else st.warning)(f"{len(rows)} {kind}{'s' if len(rows) != 1 else ''}")
    dataframe(pd.DataFrame(rows), hide_index=True, fill=True,
              column_config={"Line": st.column_config.NumberColumn(width="small"),
                             "Column": st.column_config.NumberColumn(width="small"),
                             "Message": st.column_config.TextColumn(width="large")})


KEYWORDS = {"INT", "FLOAT", "CHAR", "STRING", "BOOL", "IF", "ELSE", "WHILE", "PRINT"}
DELIMS = {"LPAREN", "RPAREN", "LBRACE", "RBRACE", "SEMI"}
CLASS_COLOR = {"keyword": "#DCE6F2", "identifier": "#E4F0E8", "literal": "#FAF1DC",
               "operator": "#ECE8F5", "delimiter": "#EEF1F5", "end of input": "#EEF1F5"}


def token_class(t):
    if t in KEYWORDS: return "keyword"
    if t == "ID": return "identifier"
    if t.endswith("_LIT"): return "literal"
    if t in DELIMS: return "delimiter"
    if t == "EOF": return "end of input"
    return "operator"


def style_class_column(df):
    sty = df.style
    fn = sty.map if hasattr(sty, "map") else sty.applymap
    return fn(lambda v: f"background-color: {CLASS_COLOR.get(v, '')}", subset=["Class"])


def fmt_val(v):
    if v is True: return "true"
    if v is False: return "false"
    if v is None: return "empty"
    return str(v)


@st.fragment
def trace_viewer(r, run_id):
    trace = r.trace
    last = len(trace) - 1
    key = f"vm_step_{run_id}"
    st.session_state.setdefault(key, 0)

    def move(delta):
        st.session_state[key] = max(0, min(last, st.session_state[key] + delta))

    st.markdown("**Step through the execution**")
    st.caption("Move the slider to see the registers and memory just before each instruction runs. "
               "The arrow marks the instruction that runs next; changed memory cells are highlighted.")
    b1, b2, b3 = st.columns([1, 1, 8])
    fill_call(b1.button)("Previous", on_click=move, args=(-1,), key=f"prev_{run_id}", fill=True)
    fill_call(b2.button)("Next", on_click=move, args=(1,), key=f"next_{run_id}", fill=True)
    if last > 0:
        b3.slider("Step", 0, last, key=key, label_visibility="collapsed")
    step = st.session_state[key]
    pc, regs, mem, n_out = trace[step]
    finished = pc >= len(r.asm.code)

    c1, c2 = st.columns([3, 2], gap="large")
    with c1:
        st.code("\n".join(("> " if i == pc else "  ") + t for i, t in enumerate(r.asm_lines)), language=None)
        if finished:
            st.success("The program has finished.")
        elif step == last and r.runtime_error:
            st.error(r.runtime_error)
    with c2:
        m1, m2 = st.columns(2)
        m1.metric("R1", fmt_val(regs["R1"]))
        m2.metric("R2", fmt_val(regs["R2"]))
        prev_mem = trace[step - 1][2] if step > 0 else mem
        mdf = pd.DataFrame([{"Name": k, "Value": fmt_val(v), "Changed": "yes" if prev_mem.get(k) != v else ""}
                            for k, v in mem.items()])
        sty = mdf.style.apply(lambda row: ["background-color: #FAF1DC" if row["Changed"] else ""] * len(row), axis=1)
        dataframe(sty, hide_index=True, fill=True, height=min(300, 38 + 35 * len(mdf)))
        st.markdown("**Output so far**")
        st.code("\n".join(r.output[:n_out]) or "(nothing printed yet)", language=None)


with box("phases_card"):
    tabs = st.tabs([f"{i}  {title}" for i, (_, title) in enumerate(PHASES, 1)])

    # ---- 1. lexical ----
    with tabs[0]:
        n_tok = (len(res.tokens) - 1) if res.tokens else 0
        n_lines = len(res.source.splitlines())
        head("lexical", "Lexical analysis", "source text", "tokens",
             "The scanner reads the characters and groups them into tokens, the smallest meaningful units of the "
             "language (keywords, names, numbers, operators). Spaces and comments are dropped.",
             f"{len(res.lex_errors)} lexical error(s) found." if res.lex_errors
             else f"{n_tok} tokens found in {n_lines} lines.")
        if res.lex_errors:
            diagnostics(res.lex_errors, "error")
        else:
            df = pd.DataFrame([{"#": i, "Token": t.type, "Lexeme": t.value,
                                "Attribute": "" if t.attr is None else repr(t.attr),
                                "Line": t.line, "Column": t.col, "Class": token_class(t.type)}
                               for i, t in enumerate(res.tokens, 1)])
            dataframe(style_class_column(df), hide_index=True, fill=True, height=min(520, 38 + 35 * len(df)))
            ids = {}
            for t in res.tokens:
                if t.type == "ID":
                    ids.setdefault(t.attr, t.value)
            if ids:
                st.markdown("**Names.** Every distinct name gets a number, written (id, n):  "
                            + ",  ".join(f"`(id, {n})` is `{name}`" for n, name in sorted(ids.items())))

    # ---- 2. syntax ----
    with tabs[1]:
        head("syntax", "Syntax analysis", "tokens", "syntax tree (AST)",
             "The parser checks that the tokens follow the grammar and arranges them in a tree. "
             "Operators lower in the tree are evaluated first, which is how precedence is enforced.",
             f"{len(res.syntax_errors)} syntax error(s) found." if res.syntax_errors
             else (f"Tree with {res.ast_nodes} nodes and {res.ast_depth} levels." if res.status["syntax"] == "ok"
                   else "Not reached."))
        if not blocked("syntax"):
            if res.syntax_errors:
                diagnostics(res.syntax_errors, "error")
            else:
                st.graphviz_chart(res.tree_dot)
                st.caption("Blue boxes are statements, purple ellipses are operators, amber boxes are literal values "
                           "and green boxes are variables.")
                with st.expander("Text view of the tree"):
                    st.code(res.tree_text, language=None)
                with st.expander("Theory: LL(1) predictive parser trace"):
                    st.caption("The same program parsed with the table-driven parser of Chapter 6. "
                               "The stack top is on the left.")
                    ok, steps, msg = ll1_trace(res.tokens)
                    (st.success if ok else st.error)(msg)
                    if steps:
                        dataframe(pd.DataFrame(steps[:80], columns=["Stack", "Input", "Action"]),
                                  hide_index=True, fill=True, height=360)
                        if len(steps) > 80:
                            st.caption(f"Showing the first 80 of {len(steps)} steps.")

    # ---- 3. semantic ----
    with tabs[2]:
        head("semantic", "Semantic analysis", "syntax tree", "symbol table, errors and warnings",
             "The parser checked the shape of the program; this phase checks its meaning: every name is declared, "
             "types fit the operators, and conditions are boolean. Each variable is recorded in the symbol table.",
             f"{len(res.sem_errors)} error(s) and {len(res.sem_warnings)} warning(s)."
             if res.table else "Not reached.")
        if not blocked("semantic"):
            m1, m2, m3 = st.columns(3)
            m1.metric("Symbols", len(res.table.history))
            m2.metric("Errors", len(res.sem_errors))
            m3.metric("Warnings", len(res.sem_warnings))
            if res.sem_errors:
                diagnostics(res.sem_errors, "error")
            if res.sem_warnings:
                diagnostics([str(w) for w in res.sem_warnings], "warning")
            if res.table.history:
                st.markdown("**Symbol table**")
                dataframe(pd.DataFrame([{
                    "Name": s.name, "Type": s.type, "Size (bytes)": s.size, "Address": s.address,
                    "Scope level": s.scope_level, "Declared at line": s.line,
                    "Referenced at lines": ", ".join(str(x) for x in s.ref_lines) or "none",
                } for s in res.table.history]), hide_index=True, fill=True)
            with st.expander(f"How the names are stored ({res.table_kind})"):
                st.code(res.structure_text, language=None)

    # ---- 4. intermediate code ----
    with tabs[3]:
        head("icg", "Intermediate code", "checked syntax tree", "three-address code",
             "Every instruction does at most one operation. Temporaries (t1, t2, ...) hold partial results, and "
             "if and while become labels and jumps. This form is easy to optimise and to translate.",
             f"{len(res.tac.instrs)} instructions." if res.tac else "Not reached.")
        if not blocked("icg"):
            st.code(res.tac_text, language=None)

    # ---- 5. optimization ----
    with tabs[4]:
        head("opt", "Optimization", "three-address code", "shorter, equivalent code",
             "Constants are computed at compile time and temporaries that are not needed are removed. "
             "The program does exactly the same thing, with fewer instructions.",
             f"{len(res.tac.instrs)} instructions became {len(res.opt.instrs)}." if res.opt else "Not reached.")
        if not blocked("opt"):
            a, b = len(res.tac.instrs), len(res.opt.instrs)
            m1, m2, m3 = st.columns(3)
            m1.metric("Before", f"{a} instructions")
            m2.metric("After", f"{b} instructions")
            m3.metric("Removed", a - b)
            c1, c2 = st.columns(2, gap="large")
            with c1:
                st.markdown("**Before**")
                st.code(res.tac_text, language=None)
            with c2:
                st.markdown("**After**")
                st.code(res.opt_text, language=None)
            if res.opt_log:
                with st.expander(f"What the optimizer did ({len(res.opt_log)} changes)"):
                    for line in res.opt_log:
                        st.markdown(f"- {line}")

    # ---- 6. code generation ----
    with tabs[5]:
        head("codegen", "Code generation", "optimized code and symbol table", "assembly code",
             "Each instruction is translated into loads, an operation in a register, and a store. "
             "The target machine has two registers, R1 and R2, and every variable lives in memory at the address shown.",
             f"{len(res.asm.code)} assembly instructions, {len(res.asm.data)} memory cells." if res.asm else "Not reached.")
        if not blocked("codegen"):
            c1, c2 = st.columns([2, 3], gap="large")
            with c1:
                st.markdown("**Data segment**")
                dataframe(pd.DataFrame(res.asm.data, columns=["Name", "Address", "Type", "Size (bytes)"]),
                          hide_index=True, fill=True)
            with c2:
                st.markdown("**Code segment**")
                st.code("\n".join(res.asm_lines), language=None)

    # ---- 7. execution ----
    with tabs[6]:
        head("run", "Execution", "assembly code", "program output",
             "A small virtual machine executes the assembly. This is the same output as in the terminal; "
             "below you can step through it and watch the registers and memory change.",
             res.runtime_error if res.runtime_error
             else (f"{len(res.output)} line(s) printed." if res.status["run"] == "ok" else "Not reached."))
        if not blocked("run"):
            if res.runtime_error:
                st.error(res.runtime_error)
            if res.trace:
                if len(res.trace) >= 5000:
                    st.caption("The trace is limited to the first 5000 steps.")
                trace_viewer(res, st.session_state["run_id"])