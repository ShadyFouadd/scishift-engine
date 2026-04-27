"""Main conversion pipeline.

Flow:
1. Run analyser on the MATLAB code.
2. If rejected (too large), return an error ConversionResult.
3. Build the system prompt with relevant toolbox mappings.
4. Call the Anthropic API (claude-sonnet-4-6 by default).
5. Parse the JSON response; retry once if it is malformed.
6. Run the static validator on the Python output.
7. Return a populated ConversionResult.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field

from engine.core.analyser import AnalysisResult, analyse_matlab_code
from engine.core.prompt_builder import build_system_prompt, load_mappings
from engine.core.validator import run_all as run_validators


DEFAULT_MODEL = "claude-sonnet-4-6"
DEFAULT_MAX_TOKENS = 16384


# ---------------------------------------------------------------------------- #
# Public types
# ---------------------------------------------------------------------------- #

@dataclass
class UnmappedFunction:
    """Captures an unmapped MATLAB call so the changelog can list it explicitly."""

    name: str
    original_call: str = ""
    context: str = ""
    changelog_entry: dict = field(default_factory=dict)


@dataclass
class ConversionResult:
    python_code: str
    changelog_entries: list
    analysis: AnalysisResult
    unmapped_functions: list
    validation_warnings: list
    success: bool
    error_message: str | None
    model_used: str
    tokens_used: int


# ---------------------------------------------------------------------------- #
# Helpers
# ---------------------------------------------------------------------------- #

_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.DOTALL)


def _strip_json_fences(text: str) -> str:
    """Remove leading/trailing ```json ... ``` fences if present."""
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t)
        t = re.sub(r"\s*```$", "", t)
    return t.strip()


def _parse_response(text: str) -> dict:
    """Parse the model's JSON response, tolerating fenced blocks."""
    cleaned = _strip_json_fences(text)
    return json.loads(cleaned)


def _flatten_mappings(toolboxes: list) -> dict:
    """Produce a flat {matlab_name: entry} dict across every active toolbox."""
    merged: dict = {}
    for tb_name, tb_dict in load_mappings(toolboxes).items():
        merged.update(tb_dict)
    return merged


def _call_claude(system_prompt: str, user_message: str, model: str) -> tuple:
    """Call the Anthropic API and return (raw_text, tokens_used).

    Imported lazily so `analyse_matlab_code` can be used offline.
    """
    from anthropic import Anthropic

    client = Anthropic()  # reads ANTHROPIC_API_KEY from env
    response = client.messages.create(
        model=model,
        max_tokens=DEFAULT_MAX_TOKENS,
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}],
    )
    text = "".join(
        block.text for block in response.content if getattr(block, "type", "") == "text"
    )
    tokens = 0
    usage = getattr(response, "usage", None)
    if usage is not None:
        tokens = getattr(usage, "input_tokens", 0) + getattr(usage, "output_tokens", 0)
    return text, tokens


# ---------------------------------------------------------------------------- #
# Main entry point
# ---------------------------------------------------------------------------- #

def convert_code(
    matlab_code: str,
    user_context: str = "",
    model: str = DEFAULT_MODEL,
) -> ConversionResult:
    """Full MATLAB -> Python conversion pipeline."""

    # 1. Analyse the input.
    analysis = analyse_matlab_code(matlab_code)

    if not analysis.can_convert:
        return ConversionResult(
            python_code="",
            changelog_entries=[],
            analysis=analysis,
            unmapped_functions=[],
            validation_warnings=[],
            success=False,
            error_message=analysis.rejection_reason,
            model_used=model,
            tokens_used=0,
        )

    # 2. Build system prompt.
    system_prompt = build_system_prompt(analysis.detected_toolboxes)

    # 3. Compose user message.
    user_msg_parts = [
        "Convert the following MATLAB code to Python. Return ONLY the JSON "
        "object described in the system prompt's Section 5 -- no prose, no "
        "code fences.",
        "",
        "```matlab",
        matlab_code.rstrip(),
        "```",
    ]
    if user_context.strip():
        user_msg_parts.extend([
            "",
            "Additional context from the user:",
            user_context.strip(),
        ])
    user_message = "\n".join(user_msg_parts)

    # 4. Call the API.
    total_tokens = 0
    raw = ""
    try:
        raw, tokens = _call_claude(system_prompt, user_message, model)
        total_tokens += tokens
    except Exception as exc:  # network / auth / SDK-level failures
        return ConversionResult(
            python_code="",
            changelog_entries=[],
            analysis=analysis,
            unmapped_functions=[],
            validation_warnings=[],
            success=False,
            error_message=f"API call failed: {exc}",
            model_used=model,
            tokens_used=total_tokens,
        )

    # 5. Parse the JSON response. Retry once on malformed JSON.
    try:
        parsed = _parse_response(raw)
    except json.JSONDecodeError:
        retry_user = (
            user_message
            + "\n\nReminder: your previous response was not valid JSON. Return "
              "ONLY a JSON object with exactly two top-level keys, "
              "`python_code` (string) and `changelog` (list of objects). No "
              "Markdown fences, no prose."
        )
        try:
            raw, tokens = _call_claude(system_prompt, retry_user, model)
            total_tokens += tokens
            parsed = _parse_response(raw)
        except Exception as exc:
            return ConversionResult(
                python_code="",
                changelog_entries=[],
                analysis=analysis,
                unmapped_functions=[],
                validation_warnings=[],
                success=False,
                error_message=f"Model returned malformed JSON after retry: {exc}",
                model_used=model,
                tokens_used=total_tokens,
            )

    python_code = parsed.get("python_code", "") or ""
    changelog_entries = parsed.get("changelog", []) or []

    # 6. Validate the converted code.
    mappings = _flatten_mappings(analysis.detected_toolboxes)
    validation_warnings = run_validators(matlab_code, python_code, mappings)

    # 7. Extract unmapped functions from the changelog (fallback to analyser list).
    unmapped_funcs = []
    for entry in changelog_entries:
        if entry.get("gotcha_type") == "unmapped_function":
            name = entry.get("matlab_construct", "").split("(", 1)[0].strip()
            name = name.replace("[", "").replace("]", "").replace("=", "").strip()
            unmapped_funcs.append(
                UnmappedFunction(
                    name=name,
                    original_call=entry.get("matlab_construct", ""),
                    context=entry.get("explanation", ""),
                    changelog_entry=entry,
                )
            )
    # Also include any unmapped names the analyser spotted but the model
    # may not have flagged explicitly.
    flagged = {u.name for u in unmapped_funcs}
    for name in analysis.unmapped_functions:
        if name not in flagged:
            unmapped_funcs.append(UnmappedFunction(name=name))

    return ConversionResult(
        python_code=python_code,
        changelog_entries=changelog_entries,
        analysis=analysis,
        unmapped_functions=unmapped_funcs,
        validation_warnings=validation_warnings,
        success=True,
        error_message=None,
        model_used=model,
        tokens_used=total_tokens,
    )
