"""Static analysis of converted Python code. No execution.

Scope:
- validate_syntax: ast.parse()
- validate_imports: each top-level import resolves
- validate_mappings: every mapped MATLAB call in input shows up in output
- validate_indexing: heuristic scan for unconverted 1-based patterns
- run_all: aggregate
"""

from __future__ import annotations

import ast
import importlib.util
import re


# ---------------------------------------------------------------------------- #
# Syntax
# ---------------------------------------------------------------------------- #

def validate_syntax(python_code: str) -> list:
    """Run ast.parse(). Return a list of syntax-error messages (empty if OK)."""
    try:
        ast.parse(python_code)
        return []
    except SyntaxError as e:
        return [f"SyntaxError at line {e.lineno}, col {e.offset}: {e.msg}"]


# ---------------------------------------------------------------------------- #
# Imports
# ---------------------------------------------------------------------------- #

def _top_level_modules(tree: ast.AST) -> list:
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                mods.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module and node.level == 0:
                mods.add(node.module.split(".")[0])
    return sorted(mods)


def validate_imports(python_code: str) -> list:
    """Return warnings for top-level modules that do not resolve in the current env."""
    try:
        tree = ast.parse(python_code)
    except SyntaxError:
        return []  # syntax validator covers this
    warnings = []
    for mod in _top_level_modules(tree):
        try:
            spec = importlib.util.find_spec(mod)
        except (ValueError, ModuleNotFoundError):
            spec = None
        if spec is None:
            warnings.append(
                f"Import '{mod}' does not resolve in the current environment. "
                "Install it or check the conversion."
            )
    return warnings


# ---------------------------------------------------------------------------- #
# Mapping coverage
# ---------------------------------------------------------------------------- #

_CALL_RE = re.compile(r"\b([A-Za-z_]\w*)\s*\(")

# Equivalence table: MATLAB function -> set of acceptable Python identifiers.
# If ANY of these appear in the Python output, the MATLAB function is considered
# covered — even if the canonical python_call symbol from the mapping is absent.
EQUIVALENCES: dict[str, set[str]] = {
    "length": {"len", "shape", "size"},
    "fprintf": {"print", "write", "sys"},
    "disp": {"print"},
    "sprintf": {"format", "join"},
    "size": {"shape"},
    "numel": {"size"},
    "ndims": {"ndim"},
    "isempty": {"size"},
    "struct": {"dict", "SimpleNamespace", "dataclass"},
    "error": {"raise", "RuntimeError", "ValueError", "Exception"},
    "warning": {"warn", "warnings"},
    "rng": {"default_rng", "seed", "RandomState"},
    "std": {"std", "nanstd"},
    "var": {"var", "nanvar"},
    "cov": {"cov"},
    "corrcoef": {"corrcoef"},
}


def _matlab_calls(matlab_code: str) -> set:
    # Strip comments / strings so we do not match identifiers like "filter" in prose.
    from engine.core.analyser import _strip_comments_and_strings
    cleaned = _strip_comments_and_strings(matlab_code)
    return set(_CALL_RE.findall(cleaned))


def _python_identifier_in(code: str, identifier: str) -> bool:
    # Match 'identifier' as a whole word (not part of a larger name).
    return re.search(r"\b" + re.escape(identifier) + r"\b", code) is not None


def validate_mappings(matlab_code: str, python_code: str, mappings: dict) -> list:
    """For every MATLAB function that has a mapping entry and appears in the input,
    check that its Python equivalent symbol appears in the output.

    `mappings` is the merged {matlab_name: entry} dict, as produced by
    prompt_builder.load_mappings() (flattened).

    Returns a list of warnings for any missing symbols."""
    matlab_called = _matlab_calls(matlab_code)
    warnings = []
    for matlab_name in matlab_called:
        if matlab_name not in mappings:
            continue  # unmapped -- handled separately
        entry = mappings[matlab_name]
        # Extract the first identifier(s) from python_call as the "symbol to expect".
        call_hint = entry.get("python_call", "") or ""
        # Grab each identifier-looking token from the hint and require at least
        # one of them (that is not a Python keyword / scipy-namespace prefix) to
        # appear in the output.
        candidates = re.findall(r"[A-Za-z_][A-Za-z_0-9]*", call_hint)
        interesting = [
            c for c in candidates
            if c not in {
                "np", "sp", "scipy", "sm", "import", "from", "as", "None",
                "True", "False", "size", "axis", "shape", "loc", "scale",
                "x", "y", "a", "b", "n", "s", "f", "q", "df", "t", "w", "h",
            }
        ]
        if not interesting:
            continue
        if any(_python_identifier_in(python_code, sym) for sym in interesting):
            continue
        # Check equivalence table before flagging.
        equiv_syms = EQUIVALENCES.get(matlab_name, set())
        if equiv_syms and any(_python_identifier_in(python_code, sym) for sym in equiv_syms):
            continue
        warnings.append(
            f"MATLAB '{matlab_name}' appeared in input but its Python equivalent "
            f"({', '.join(interesting[:3])}) was not found in the converted code."
        )
    return warnings


# ---------------------------------------------------------------------------- #
# Indexing heuristic
# ---------------------------------------------------------------------------- #

_ONE_BASED_PATTERNS = [
    # Parenthesised integer index that survived conversion, e.g. a(1) -> a(1) in py
    # (but a[1] is valid python). Only flag when `name(k)` looks like indexing.
    (re.compile(r"\b([A-Za-z_]\w*)\(([0-9]+)\)"),
     "Possible unconverted 1-based index: `{match}` -- MATLAB a(1) should be Python a[0]."),
    # MATLAB 'end' keyword used inside indexing expressions
    (re.compile(r"\bend\s*-\s*\d+"),
     "Leftover MATLAB 'end-k' indexing: `{match}` -- Python uses a[-k-1] or a[:-k]."),
    # element-wise .* or ./ operators leftover
    (re.compile(r"\.\*|\./|\.\^"),
     "Leftover MATLAB element-wise operator `{match}`; Python uses *, /, **."),
]


# Common Python-side false positives for the `name(k)` pattern.
_CALL_WHITELIST = {
    # Numeric constructors and casts
    "int", "float", "complex", "str", "bool", "bytes", "list", "tuple", "set",
    "dict", "range", "len", "abs", "round", "min", "max", "sum", "any", "all",
    # Numpy / scipy functions that legitimately take an int literal
    "eye", "zeros", "ones", "arange", "identity", "empty", "full",
    "reshape", "randn", "rand", "randint", "linspace", "logspace",
    "default_rng", "integers", "seed",
    # Window / signal constructors
    "hamming", "hann", "hanning", "blackman", "bartlett", "kaiser",
    "tukey", "gaussian", "chebwin", "rectwin", "dpss", "get_window",
    # Dataclass / constants
    "Exception", "ValueError", "TypeError", "KeyError", "RuntimeError",
    "print", "warn",
}


def _remove_python_strings(code: str) -> str:
    """Strip Python string literals so the indexing regex does not match inside them."""
    out = []
    i = 0
    while i < len(code):
        ch = code[i]
        if ch in ("'", '"'):
            # Triple-quoted?
            if code[i:i+3] in ("'''", '"""'):
                quote = code[i:i+3]
                end = code.find(quote, i + 3)
                if end == -1:
                    break
                out.append(" " * (end + 3 - i))
                i = end + 3
                continue
            quote = ch
            i += 1
            while i < len(code) and code[i] != quote:
                if code[i] == "\\" and i + 1 < len(code):
                    i += 2
                    continue
                if code[i] == "\n":
                    break
                i += 1
            if i < len(code):
                i += 1  # skip closing quote
            out.append("")
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _remove_python_comments(code: str) -> str:
    """Strip Python # comments so the indexing regex does not match inside them."""
    lines = code.split("\n")
    out = []
    for line in lines:
        # Naive but effective: find # not inside a string and blank the rest.
        # Since _remove_python_strings runs first, strings are already blanked.
        idx = line.find("#")
        if idx >= 0:
            out.append(line[:idx] + " " * (len(line) - idx))
        else:
            out.append(line)
    return "\n".join(out)


def validate_indexing(python_code: str) -> list:
    """Heuristic scan for unconverted 1-based patterns / MATLAB operators."""
    warnings = []
    scan_target = _remove_python_comments(_remove_python_strings(python_code))
    for regex, tmpl in _ONE_BASED_PATTERNS:
        for m in regex.finditer(scan_target):
            # For the name(k) pattern specifically, skip safe function calls.
            if regex is _ONE_BASED_PATTERNS[0][0]:
                if m.group(1) in _CALL_WHITELIST:
                    continue
                # Skip index literal 0 — already 0-based, not an unconverted 1-based index.
                if m.group(2) == "0":
                    continue
                # Also skip if this is inside a "def name(" or "class name(" line.
                line_start = scan_target.rfind("\n", 0, m.start()) + 1
                line = scan_target[line_start:m.end()]
                if re.match(r"\s*(def|class)\s+", line):
                    continue
            warnings.append(tmpl.format(match=m.group(0)))
    # Deduplicate while preserving order
    seen = set()
    unique = []
    for w in warnings:
        if w not in seen:
            seen.add(w)
            unique.append(w)
    return unique


# ---------------------------------------------------------------------------- #
# Aggregate
# ---------------------------------------------------------------------------- #

def run_all(matlab_code: str, python_code: str, mappings: dict) -> list:
    """Aggregate every validator's warnings in a stable order.

    Syntax errors short-circuit the rest because a file that cannot parse
    yields unreliable results from the other checks.
    """
    syntax = validate_syntax(python_code)
    if syntax:
        return syntax

    warnings = []
    warnings.extend(validate_imports(python_code))
    warnings.extend(validate_mappings(matlab_code, python_code, mappings))
    warnings.extend(validate_indexing(python_code))
    return warnings
