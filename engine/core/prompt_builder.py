"""Assemble the conversion system prompt for a given MATLAB input.

The base prompt lives in engine/prompt_templates/conversion_prompt.md. This
module loads it, looks up mappings for the toolboxes the analyser detected,
formats them for the model, and substitutes them into the template.
"""

from __future__ import annotations

from pathlib import Path

from engine.mappings import TOOLBOXES


PROMPT_PATH = (
    Path(__file__).resolve().parents[1]
    / "prompt_templates"
    / "conversion_prompt.md"
)
INJECTION_MARKER = "{{TOOLBOX_MAPPINGS}}"


# ---------------------------------------------------------------------------- #
# Mapping loading
# ---------------------------------------------------------------------------- #

def load_mappings(toolboxes: list) -> dict:
    """Return {toolbox_name: MAPPINGS dict} for core_matlab + detected toolboxes.

    core_matlab is always included because it is the baseline. Any additional
    toolbox name in `toolboxes` (from the analyser) is additively included if
    we have a mapping module for it.
    """
    result: dict = {"core_matlab": TOOLBOXES["core_matlab"].MAPPINGS}
    for tb in toolboxes:
        if tb == "core_matlab":
            continue
        if tb in TOOLBOXES:
            result[tb] = TOOLBOXES[tb].MAPPINGS
    return result


# ---------------------------------------------------------------------------- #
# Formatting for the LLM
# ---------------------------------------------------------------------------- #

def _format_entry(matlab_name: str, entry: dict) -> str:
    """Format one mapping entry as readable numbered bullets."""
    lines = [f"### `{matlab_name}`  (severity: {entry.get('severity', 'minor')})"]
    if entry.get("python_import"):
        lines.append(f"  1. Import: `{entry['python_import']}`")
    if entry.get("python_call"):
        lines.append(f"  2. Python call: `{entry['python_call']}`")
    if entry.get("param_map"):
        pm = ", ".join(f"{k} -> {v}" for k, v in entry["param_map"].items())
        lines.append(f"  3. Parameter mapping: {pm}")
    if entry.get("return_diff"):
        lines.append(f"  4. Return-value differences: {entry['return_diff']}")
    if entry.get("gotchas"):
        lines.append("  5. Gotchas:")
        for g in entry["gotchas"]:
            lines.append(f"     - {g}")
    return "\n".join(lines)


def format_mappings_for_prompt(mappings: dict) -> str:
    """Render the {toolbox_name: {mapping_dict}} structure as Markdown text
    suitable for direct injection into the system prompt."""
    sections = []
    for tb_name, tb_mappings in mappings.items():
        header = f"## Toolbox: {tb_name}  ({len(tb_mappings)} functions)"
        body = "\n\n".join(
            _format_entry(name, entry)
            for name, entry in tb_mappings.items()
        )
        sections.append(f"{header}\n\n{body}")
    return "\n\n---\n\n".join(sections)


# ---------------------------------------------------------------------------- #
# Full assembly
# ---------------------------------------------------------------------------- #

def build_system_prompt(toolboxes: list) -> str:
    """Read conversion_prompt.md and substitute the toolbox mappings block."""
    mappings = load_mappings(toolboxes)
    formatted = format_mappings_for_prompt(mappings)
    template = PROMPT_PATH.read_text()
    if INJECTION_MARKER not in template:
        raise RuntimeError(
            f"Conversion prompt template is missing {INJECTION_MARKER}; "
            f"check {PROMPT_PATH}"
        )
    return template.replace(INJECTION_MARKER, formatted)
