"""/init analyser for SciShift.

Scans raw MATLAB source and returns an AnalysisResult powering the pre-conversion
preview. Pure static analysis: comments and string literals are stripped before
the function-call regex runs, and call sites are looked up against the
FUNCTION_NAMES sets exposed by each toolbox mapping module.

The analyser also cross-references detected calls against
engine/research/deviations.json to surface critical-severity gotchas.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from engine.mappings import TOOLBOXES


# ---------------------------------------------------------------------------- #
# Public types
# ---------------------------------------------------------------------------- #

@dataclass
class AnalysisResult:
    """Summary of a MATLAB source file, used to gate conversion and preview."""

    line_count: int
    detected_toolboxes: list
    mapped_functions: list
    unmapped_functions: list
    mapped_count: int
    unmapped_count: int
    complexity: str                  # "simple" | "moderate" | "complex"
    likely_gotchas: list
    can_convert: bool
    rejection_reason: str | None = None

    def summary(self) -> str:
        """Human-readable one-paragraph preview."""
        tb = ", ".join(self.detected_toolboxes) if self.detected_toolboxes else "none"
        lines = [
            f"Lines: {self.line_count}",
            f"Complexity: {self.complexity}",
            f"Toolboxes detected: {tb}",
            f"Mapped calls: {self.mapped_count}  |  Unmapped calls: {self.unmapped_count}",
        ]
        if self.unmapped_functions:
            preview = ", ".join(self.unmapped_functions[:10])
            extra = "" if len(self.unmapped_functions) <= 10 else f" (+{len(self.unmapped_functions)-10} more)"
            lines.append(f"Unmapped: {preview}{extra}")
        if self.likely_gotchas:
            lines.append("Likely gotchas:")
            for g in self.likely_gotchas[:5]:
                lines.append(f"  - {g}")
            if len(self.likely_gotchas) > 5:
                lines.append(f"  ... and {len(self.likely_gotchas)-5} more")
        if not self.can_convert:
            lines.append(f"Cannot convert: {self.rejection_reason}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------- #
# Constants
# ---------------------------------------------------------------------------- #

MAX_LINES = 1000

# MATLAB keywords / control structures / trivial builtins that are not library calls.
_MATLAB_KEYWORDS = {
    "if", "elseif", "else", "for", "while", "switch", "case", "otherwise", "end",
    "function", "return", "break", "continue", "global", "persistent", "try",
    "catch", "error", "warning", "assert", "nargin", "nargout", "varargin",
    "varargout", "true", "false",
}
_TRIVIAL_BUILTINS = {
    # Ignored because the wrapper (e.g. np.sqrt) is obvious and not worth flagging.
    "sqrt", "exp", "log", "log2", "log10", "sin", "cos", "tan",
    "asin", "acos", "atan", "atan2", "sinh", "cosh", "tanh",
    "pi", "eps", "inf", "nan", "Inf", "NaN", "true", "false",
    "abs", "real", "imag", "conj",  # so trivial that we skip the call-site even though they are in mappings
    # NOTE: keep these out of the "unmapped" bucket even if not in a mapping set.
}

_CALL_SITE_RE = re.compile(r"\b([A-Za-z_]\w*)\s*\(")


# ---------------------------------------------------------------------------- #
# Deviation database (cached)
# ---------------------------------------------------------------------------- #

_DEVIATIONS_PATH = Path(__file__).resolve().parents[1] / "research" / "deviations.json"
_DEVIATIONS_CACHE: list | None = None


def _load_deviations() -> list:
    global _DEVIATIONS_CACHE
    if _DEVIATIONS_CACHE is None:
        with open(_DEVIATIONS_PATH) as f:
            _DEVIATIONS_CACHE = json.load(f)
    return _DEVIATIONS_CACHE


def _critical_deviation_for(fn: str) -> str | None:
    """Return the critical-severity deviation description for a given MATLAB fn, if any."""
    for entry in _load_deviations():
        if entry.get("severity") != "critical":
            continue
        # matlab_function fields sometimes look like "reshape()" or "A\\b (mldivide)"
        key = entry.get("matlab_function", "").lower()
        if fn.lower() in key or key.startswith(fn.lower() + "("):
            return f"{entry['id']}: {entry['description']}"
    return None


# ---------------------------------------------------------------------------- #
# Preprocessing
# ---------------------------------------------------------------------------- #

def _strip_comments_and_strings(code: str) -> str:
    """Remove % line comments, %{ %} block comments, and '...' / "..." strings.

    Best-effort: MATLAB's single-quote is both string and transpose, which is
    genuinely ambiguous without a full parser. We only strip quotes that look
    like strings (following a non-alphanumeric char or beginning of line).
    """
    out_lines = []
    in_block_comment = False
    for raw in code.splitlines():
        line = raw
        if in_block_comment:
            if re.match(r"\s*%\}", line):
                in_block_comment = False
            out_lines.append("")
            continue
        if re.match(r"\s*%\{", line):
            in_block_comment = True
            out_lines.append("")
            continue

        # Remove % comments (anything from an un-escaped % to EOL).
        # MATLAB does not have backslash-escaping for %, so a literal % in a string
        # is uncommon; we accept the rare false positive.
        i = 0
        cleaned_chars = []
        in_str_single = False
        in_str_double = False
        prev_nonspace = ""  # for ' disambiguation
        while i < len(line):
            ch = line[i]
            if in_str_single:
                if ch == "'":
                    if i + 1 < len(line) and line[i + 1] == "'":  # '' inside string
                        i += 2
                        continue
                    in_str_single = False
                i += 1
                continue
            if in_str_double:
                if ch == '"':
                    in_str_double = False
                i += 1
                continue
            if ch == "%":
                # strip to end of line
                break
            if ch == '"':
                in_str_double = True
                i += 1
                continue
            if ch == "'":
                # Likely a string literal if the previous non-space is an
                # operator / opener / start-of-token. If previous non-space
                # is an identifier/number/) then this is probably transpose.
                if prev_nonspace == "" or prev_nonspace in "=(,;:+-*/^&|<>~":
                    in_str_single = True
                    i += 1
                    continue
                # Otherwise leave the ' (transpose) in place so we do not break identifiers.
                cleaned_chars.append(ch)
            else:
                cleaned_chars.append(ch)
            if ch != " " and ch != "\t":
                prev_nonspace = ch
            i += 1
        out_lines.append("".join(cleaned_chars))
    return "\n".join(out_lines)


# ---------------------------------------------------------------------------- #
# Main entry point
# ---------------------------------------------------------------------------- #

def analyse_matlab_code(matlab_code: str) -> AnalysisResult:
    """Scan MATLAB code before conversion. Powers the /init preview."""

    raw_line_count = len(matlab_code.splitlines())

    # 1. Reject oversize
    if raw_line_count > MAX_LINES:
        return AnalysisResult(
            line_count=raw_line_count,
            detected_toolboxes=[],
            mapped_functions=[],
            unmapped_functions=[],
            mapped_count=0,
            unmapped_count=0,
            complexity="complex",
            likely_gotchas=[],
            can_convert=False,
            rejection_reason=(
                f"File exceeds the {MAX_LINES}-line per-file cap "
                f"({raw_line_count} lines). Split the file and convert each part separately."
            ),
        )

    # 2. Strip comments / strings so we do not false-match identifiers in them.
    cleaned = _strip_comments_and_strings(matlab_code)

    # 3. Find all function-like call sites.
    raw_names = _CALL_SITE_RE.findall(cleaned)
    seen_names = []
    dedup = set()
    for n in raw_names:
        if n in _MATLAB_KEYWORDS:
            continue
        if n in dedup:
            continue
        dedup.add(n)
        seen_names.append(n)

    # 4. Also collect function names defined inside this file so we do not flag
    #    a local helper as "unmapped library function".
    local_funcs = set(re.findall(r"(?m)^\s*function[^=]*=\s*([A-Za-z_]\w*)\s*\(", cleaned))
    local_funcs |= set(re.findall(r"(?m)^\s*function\s+([A-Za-z_]\w*)\s*\(", cleaned))

    # 5. Look up against mapping sets.
    toolbox_names = {name: mod.FUNCTION_NAMES for name, mod in TOOLBOXES.items()}

    detected_toolboxes: set = set()
    mapped: list = []
    unmapped: list = []

    for name in seen_names:
        if name in _TRIVIAL_BUILTINS:
            continue
        if name in local_funcs:
            continue

        hit_toolbox = None
        for tb_name, fn_set in toolbox_names.items():
            if name in fn_set:
                hit_toolbox = tb_name
                break
        if hit_toolbox is not None:
            mapped.append(name)
            if hit_toolbox != "core_matlab":
                detected_toolboxes.add(hit_toolbox)
            # core_matlab is always implicitly "included" -- no need to report it as detected.
        else:
            unmapped.append(name)

    # 6. Gotchas: critical-severity deviations for every detected function.
    likely_gotchas: list = []
    seen_gotcha = set()
    for fn in mapped:
        msg = _critical_deviation_for(fn)
        if msg and msg not in seen_gotcha:
            seen_gotcha.add(msg)
            likely_gotchas.append(msg)

    # 7. Complexity heuristic.
    unmapped_count = len(unmapped)
    if raw_line_count < 100 and unmapped_count == 0:
        complexity = "simple"
    elif raw_line_count > 500 or unmapped_count > 10:
        complexity = "complex"
    else:
        complexity = "moderate"

    return AnalysisResult(
        line_count=raw_line_count,
        detected_toolboxes=sorted(detected_toolboxes),
        mapped_functions=mapped,
        unmapped_functions=unmapped,
        mapped_count=len(mapped),
        unmapped_count=unmapped_count,
        complexity=complexity,
        likely_gotchas=likely_gotchas,
        can_convert=True,
        rejection_reason=None,
    )
