"""Format the per-conversion CHANGELOG.md that ships next to the Python output.

Customer-facing. A scientist should be able to read it top-to-bottom and know
exactly what the converter changed and why.
"""

from __future__ import annotations

from engine.core.analyser import AnalysisResult


def _heading(level: int, text: str) -> str:
    return f"{'#' * level} {text}\n\n"


def _bulleted(items, empty_msg: str = "_None._") -> str:
    if not items:
        return f"{empty_msg}\n\n"
    return "\n".join(f"- {it}" for it in items) + "\n\n"


def generate_changelog(
    changelog_entries: list,
    unmapped_functions: list,
    validation_warnings: list,
    analysis: AnalysisResult,
) -> str:
    """Return a Markdown CHANGELOG for the conversion."""

    # ----------------------------------------------------------------- #
    # 1. Summary
    # ----------------------------------------------------------------- #
    out = []
    out.append(_heading(1, "SciShift Conversion Changelog"))

    out.append(_heading(2, "Summary"))
    out.append(
        f"- Input size: **{analysis.line_count} lines**, complexity "
        f"**{analysis.complexity}**.\n"
        f"- Toolboxes detected: "
        f"{', '.join(analysis.detected_toolboxes) if analysis.detected_toolboxes else 'core only'}.\n"
        f"- MATLAB calls mapped: **{analysis.mapped_count}**. "
        f"Unmapped: **{analysis.unmapped_count}**.\n"
        f"- Gotchas flagged: **{len(changelog_entries)}**. "
        f"Validation warnings: **{len(validation_warnings)}**.\n\n"
    )

    # ----------------------------------------------------------------- #
    # 2. Numerical gotchas caught
    # ----------------------------------------------------------------- #
    out.append(_heading(2, "Numerical gotchas caught"))
    if not changelog_entries:
        out.append("_No gotchas flagged by the converter._\n\n")
    else:
        for i, entry in enumerate(changelog_entries, 1):
            m = entry.get("matlab_construct", "").strip()
            p = entry.get("python_translation", "").strip()
            g = entry.get("gotcha_type", "").strip()
            e = entry.get("explanation", "").strip()
            out.append(f"### {i}. `{g}`\n\n")
            if m:
                out.append(f"- **MATLAB:** `{m}`\n")
            if p:
                out.append(f"- **Python:** `{p}`\n")
            if e:
                out.append(f"- **Why:** {e}\n")
            out.append("\n")

    # ----------------------------------------------------------------- #
    # 3. Toolbox mappings applied
    # ----------------------------------------------------------------- #
    out.append(_heading(2, "Toolbox mappings applied"))
    tb_list = analysis.detected_toolboxes or []
    if tb_list:
        out.append(_bulleted([f"`{tb}` mapping rules applied" for tb in tb_list]))
    else:
        out.append("- Core MATLAB mappings only (no specialist toolboxes detected).\n\n")

    mapped_unique = sorted(set(analysis.mapped_functions))
    if mapped_unique:
        out.append("Mapped MATLAB functions found in input:\n\n")
        out.append(_bulleted([f"`{fn}`" for fn in mapped_unique]))

    # ----------------------------------------------------------------- #
    # 4. Unmapped functions
    # ----------------------------------------------------------------- #
    out.append(_heading(2, "Unmapped functions (manual review required)"))
    unmapped_union = sorted(set(analysis.unmapped_functions) | set(unmapped_functions))
    if not unmapped_union:
        out.append("_None._\n\n")
    else:
        out.append(
            "These calls have no Python equivalent in our mapping tables. "
            "They are preserved in the output as commented pseudocode. "
            "Replace them with your lab's Python equivalents before running.\n\n"
        )
        out.append(_bulleted([f"`{fn}`" for fn in unmapped_union]))

    # ----------------------------------------------------------------- #
    # 5. Validation warnings
    # ----------------------------------------------------------------- #
    out.append(_heading(2, "Validation warnings"))
    if not validation_warnings:
        out.append("_No validation issues._\n\n")
    else:
        out.append(_bulleted(validation_warnings))

    return "".join(out).rstrip() + "\n"
