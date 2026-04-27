"""SciShift CLI -- developer-facing MATLAB-to-Python converter.

Examples:
  python -m engine.cli input.m -o output.py
  python -m engine.cli ./matlab_src/ -o ./python_src/
  python -m engine.cli input.m --analyse-only
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from engine.core.analyser import analyse_matlab_code
from engine.core.changelog import generate_changelog
from engine.core.converter import DEFAULT_MODEL, convert_code
from engine.core.validator import validate_syntax


EXIT_OK = 0
EXIT_PARTIAL = 1
EXIT_FATAL = 2


# ---------------------------------------------------------------------------- #
# Argument parsing
# ---------------------------------------------------------------------------- #

def _build_argparser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="scishift",
        description=(
            "Convert MATLAB code to production-ready Python with a changelog "
            "of numerical gotchas caught. Phase 1 CLI -- not user-facing."
        ),
    )
    p.add_argument("input", help="Input .m file or directory containing .m files.")
    p.add_argument("-o", "--output",
                   help="Output .py file, or directory for directory inputs.")
    p.add_argument("--analyse-only", action="store_true",
                   help="Run the /init analyser only; do not call the API.")
    p.add_argument("--model", default=DEFAULT_MODEL,
                   help=f"Anthropic model id (default: {DEFAULT_MODEL}).")
    p.add_argument("--context", default="",
                   help="Optional free-form context to append to the user prompt.")
    p.add_argument("-v", "--verbose", action="store_true",
                   help="Print detailed per-file progress.")
    p.add_argument("--score", action="store_true",
                   help="Print a conversion quality score (0-100) per file.")
    return p


# ---------------------------------------------------------------------------- #
# File I/O helpers
# ---------------------------------------------------------------------------- #

def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


# ---------------------------------------------------------------------------- #
# Per-file pipeline
# ---------------------------------------------------------------------------- #

def _compute_score(python_code: str, validation_warnings: list, unmapped_functions: list) -> tuple:
    """Return (score, n_syntax_errors, n_warnings, n_unmapped).

    Scoring: start at 100, -20 per syntax error, -5 per validator warning,
    -3 per unmapped function. Floor at 0.
    """
    syntax_errors = validate_syntax(python_code)
    n_syntax = len(syntax_errors)
    n_warnings = len(validation_warnings)
    # Only count genuinely unmapped builtins, not variable-indexing false positives.
    n_unmapped = len(unmapped_functions)

    score = 100 - (20 * n_syntax) - (5 * n_warnings) - (3 * n_unmapped)
    return (max(score, 0), n_syntax, n_warnings, n_unmapped)


def _process_single_file(
    in_path: Path,
    out_path: Path | None,
    *,
    analyse_only: bool,
    model: str,
    context: str,
    verbose: bool,
    score: bool = False,
) -> tuple:
    """Return (success_flag, tokens_used, num_gotchas, num_unmapped)."""
    code = _read_text(in_path)

    if analyse_only:
        analysis = analyse_matlab_code(code)
        print(f"\n=== Analysis of {in_path} ===")
        print(analysis.summary())
        return (analysis.can_convert, 0, 0, analysis.unmapped_count)

    result = convert_code(code, user_context=context, model=model)

    if not result.success:
        print(f"[ERROR] {in_path}: {result.error_message}", file=sys.stderr)
        return (False, result.tokens_used, 0, 0)

    # Decide output paths.
    if out_path is None:
        out_py = in_path.with_suffix(".py")
    else:
        out_py = out_path
    out_changelog = out_py.with_name(out_py.stem + "_CHANGELOG.md")

    changelog_md = generate_changelog(
        changelog_entries=result.changelog_entries,
        unmapped_functions=[u.name for u in result.unmapped_functions],
        validation_warnings=result.validation_warnings,
        analysis=result.analysis,
    )

    _write_text(out_py, result.python_code)
    _write_text(out_changelog, changelog_md)

    if verbose:
        print(f"  -> {out_py}")
        print(f"  -> {out_changelog}")
        if result.validation_warnings:
            print(f"  {len(result.validation_warnings)} validation warning(s):")
            for w in result.validation_warnings:
                print(f"    - {w}")

    if score:
        sc, n_syn, n_warn, n_unmap = _compute_score(
            result.python_code,
            result.validation_warnings,
            result.unmapped_functions,
        )
        print(
            f"SCORE: {sc}/100 "
            f"({len(result.changelog_entries)} gotchas caught, "
            f"{n_warn} warnings, {n_syn} syntax errors, {n_unmap} unmapped)"
        )

    return (
        True,
        result.tokens_used,
        len(result.changelog_entries),
        len(result.unmapped_functions),
    )


# ---------------------------------------------------------------------------- #
# Top-level
# ---------------------------------------------------------------------------- #

def main(argv: list | None = None) -> int:
    parser = _build_argparser()
    args = parser.parse_args(argv)

    in_path = Path(args.input).expanduser().resolve()
    if not in_path.exists():
        print(f"[ERROR] Input not found: {in_path}", file=sys.stderr)
        return EXIT_FATAL

    # Gather file list.
    if in_path.is_file():
        if in_path.suffix != ".m":
            print(f"[ERROR] Expected a .m file, got: {in_path}", file=sys.stderr)
            return EXIT_FATAL
        files = [in_path]
        out_base = Path(args.output).expanduser().resolve() if args.output else None
    elif in_path.is_dir():
        files = sorted(in_path.rglob("*.m"))
        if not files:
            print(f"[ERROR] No .m files under {in_path}", file=sys.stderr)
            return EXIT_FATAL
        if args.output is None:
            out_base = in_path  # write alongside each .m file
        else:
            out_base = Path(args.output).expanduser().resolve()
            out_base.mkdir(parents=True, exist_ok=True)
    else:
        print(f"[ERROR] Unsupported input: {in_path}", file=sys.stderr)
        return EXIT_FATAL

    # Env check (skipped in --analyse-only).
    if not args.analyse_only and not os.environ.get("ANTHROPIC_API_KEY"):
        print("[ERROR] ANTHROPIC_API_KEY is not set.", file=sys.stderr)
        return EXIT_FATAL

    # Run.
    t0 = time.time()
    total_tokens = 0
    successes = 0
    failures = 0
    total_gotchas = 0
    total_unmapped = 0

    for f in files:
        if args.verbose:
            print(f"[INFO] Processing {f}")
        # Decide per-file output.
        if in_path.is_file():
            out_path = out_base  # may be None
        else:
            # Directory mode: mirror structure under out_base.
            if args.analyse_only:
                out_path = None
            else:
                rel = f.relative_to(in_path)
                out_path = out_base / rel.with_suffix(".py") if out_base is not None else None

        ok, tokens, gotchas, unmapped = _process_single_file(
            f,
            out_path,
            analyse_only=args.analyse_only,
            model=args.model,
            context=args.context,
            verbose=args.verbose,
            score=args.score,
        )
        total_tokens += tokens
        total_gotchas += gotchas
        total_unmapped += unmapped
        if ok:
            successes += 1
        else:
            failures += 1

    elapsed = time.time() - t0

    # Summary.
    print("\n==============================")
    print("SciShift Phase 1 CLI summary")
    print("==============================")
    print(f"Files processed : {len(files)}")
    print(f"Succeeded       : {successes}")
    print(f"Failed          : {failures}")
    if not args.analyse_only:
        print(f"Gotchas caught  : {total_gotchas}")
        print(f"Unmapped funcs  : {total_unmapped}")
        print(f"Tokens used     : {total_tokens}")
    print(f"Elapsed         : {elapsed:.2f}s")

    if failures == 0:
        return EXIT_OK
    if successes == 0:
        return EXIT_FATAL
    return EXIT_PARTIAL


if __name__ == "__main__":
    sys.exit(main())
