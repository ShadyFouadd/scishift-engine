"""Tests for engine.core.converter.convert_code (mocked Anthropic client)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from engine.core import converter as converter_mod
from engine.core.analyser import MAX_LINES


# ---------------------------------------------------------------------------- #
# Helpers
# ---------------------------------------------------------------------------- #

def _mock_api(monkeypatch, payload: dict, tokens: int = 500):
    """Replace _call_claude with a stub that returns canned JSON."""
    raw = json.dumps(payload)

    def fake_call(system_prompt, user_message, model):
        fake_api.last = SimpleNamespace(system=system_prompt, user=user_message, model=model)
        return raw, tokens

    # Attach a mutable record to the closure-wrapping function.
    fake_call.last = None
    fake_api = fake_call
    monkeypatch.setattr(converter_mod, "_call_claude", fake_api)
    return fake_api


def _mock_api_sequence(monkeypatch, payloads: list, tokens: int = 500):
    """Replace _call_claude with a stub that returns a sequence of raw responses.

    Each payload may be a dict (will be json.dumps-ed) or a raw string.
    """
    idx = {"i": 0}

    def fake_call(system_prompt, user_message, model):
        p = payloads[idx["i"]]
        idx["i"] += 1
        raw = p if isinstance(p, str) else json.dumps(p)
        return raw, tokens

    monkeypatch.setattr(converter_mod, "_call_claude", fake_call)


# ---------------------------------------------------------------------------- #
# Simple conversion
# ---------------------------------------------------------------------------- #

def test_simple_conversion_returns_python_and_changelog(monkeypatch):
    _mock_api(monkeypatch, {
        "python_code": "import numpy as np\nx = np.arange(1, 11)\n",
        "changelog": [],
    })
    r = converter_mod.convert_code("x = 1:10;")
    assert r.success
    assert "import numpy" in r.python_code
    assert r.changelog_entries == []
    assert r.tokens_used == 500


# ---------------------------------------------------------------------------- #
# Signal toolbox path
# ---------------------------------------------------------------------------- #

def test_signal_toolbox_triggers_signal_mappings(monkeypatch):
    _mock_api(monkeypatch, {
        "python_code": "import numpy as np\nfrom scipy.signal import butter, filtfilt\n"
                       "b, a = butter(4, 0.2, btype='low')\ny = filtfilt(b, a, x)\n",
        "changelog": [
            {
                "matlab_construct": "[b, a] = butter(4, 0.2)",
                "python_translation": "b, a = butter(4, 0.2, btype='low')",
                "gotcha_type": "filter_sos_form",
                "explanation": "...",
            }
        ],
    })
    matlab = "[b, a] = butter(4, 0.2);\ny = filtfilt(b, a, x);\n"
    r = converter_mod.convert_code(matlab)
    assert r.success
    assert "signal" in r.analysis.detected_toolboxes
    assert "butter" in r.python_code


# ---------------------------------------------------------------------------- #
# Eigenvalue gotcha flagged in changelog
# ---------------------------------------------------------------------------- #

def test_eigenvalue_gotcha_in_changelog(monkeypatch):
    _mock_api(monkeypatch, {
        "python_code": "import numpy as np\neigenvalues, V = np.linalg.eig(A)\n",
        "changelog": [
            {
                "matlab_construct": "[V, D] = eig(A)",
                "python_translation": "eigenvalues, V = np.linalg.eig(A)",
                "gotcha_type": "eig_ordering",
                "explanation": "Ordering differs; consider eigh if symmetric.",
            }
        ],
    })
    r = converter_mod.convert_code("[V, D] = eig(A);")
    assert r.success
    assert any(e["gotcha_type"] == "eig_ordering" for e in r.changelog_entries)


# ---------------------------------------------------------------------------- #
# Reshape order='F'
# ---------------------------------------------------------------------------- #

def test_reshape_order_preserved(monkeypatch):
    _mock_api(monkeypatch, {
        "python_code": "import numpy as np\nA = np.reshape(x, (3, 4), order='F')\n",
        "changelog": [
            {
                "matlab_construct": "reshape(x, 3, 4)",
                "python_translation": "np.reshape(x, (3, 4), order='F')",
                "gotcha_type": "reshape_order",
                "explanation": "MATLAB reshape is column-major.",
            }
        ],
    })
    r = converter_mod.convert_code("A = reshape(x, 3, 4);")
    assert r.success
    assert "order='F'" in r.python_code
    assert any(e["gotcha_type"] == "reshape_order" for e in r.changelog_entries)


# ---------------------------------------------------------------------------- #
# Matrix multiply @ replaces *
# ---------------------------------------------------------------------------- #

def test_matrix_multiply_uses_at(monkeypatch):
    _mock_api(monkeypatch, {
        "python_code": "C = A @ B\n",
        "changelog": [
            {
                "matlab_construct": "C = A * B",
                "python_translation": "C = A @ B",
                "gotcha_type": "matrix_multiply",
                "explanation": "MATLAB * is matrix mul; Python * is elementwise.",
            }
        ],
    })
    r = converter_mod.convert_code("C = A * B;")
    assert r.success
    assert "@" in r.python_code
    assert any(e["gotcha_type"] == "matrix_multiply" for e in r.changelog_entries)


# ---------------------------------------------------------------------------- #
# Unmapped function fallback
# ---------------------------------------------------------------------------- #

def test_unmapped_function_preserved_as_comment(monkeypatch):
    _mock_api(monkeypatch, {
        "python_code": (
            "# MATLAB: [B, spc] = pepper(Sys, Exp);\n"
            "B = None  # placeholder\n"
            "spc = None  # placeholder\n"
        ),
        "changelog": [
            {
                "matlab_construct": "[B, spc] = pepper(Sys, Exp)",
                "python_translation": "# commented pseudocode",
                "gotcha_type": "unmapped_function",
                "explanation": "No Python equivalent for pepper.",
            }
        ],
    })
    matlab = "[B, spc] = pepper(Sys, Exp);\n"
    r = converter_mod.convert_code(matlab)
    assert r.success
    # Should list pepper in unmapped_functions.
    names = [u.name for u in r.unmapped_functions]
    assert "pepper" in names
    # MATLAB call should appear in output as a comment.
    assert "# MATLAB:" in r.python_code


# ---------------------------------------------------------------------------- #
# Oversize rejection (no API call)
# ---------------------------------------------------------------------------- #

def test_oversize_rejected_without_api_call(monkeypatch):
    calls = []

    def no_call(*a, **kw):
        calls.append(True)
        return "{}", 0

    monkeypatch.setattr(converter_mod, "_call_claude", no_call)
    code = "\n".join("x = 1;" for _ in range(MAX_LINES + 5))
    r = converter_mod.convert_code(code)
    assert r.success is False
    assert "1000" in r.error_message
    assert calls == []


# ---------------------------------------------------------------------------- #
# JSON retry
# ---------------------------------------------------------------------------- #

def test_malformed_json_triggers_retry(monkeypatch):
    _mock_api_sequence(monkeypatch, [
        "this is not json",  # first attempt: plain text
        {"python_code": "x = 1\n", "changelog": []},  # retry succeeds
    ])
    r = converter_mod.convert_code("x = 1;")
    assert r.success
    assert r.python_code == "x = 1\n"


def test_malformed_json_twice_fails(monkeypatch):
    _mock_api_sequence(monkeypatch, [
        "not json",
        "still not json",
    ])
    r = converter_mod.convert_code("x = 1;")
    assert r.success is False
    assert "malformed JSON" in (r.error_message or "")


# ---------------------------------------------------------------------------- #
# Fenced JSON handled
# ---------------------------------------------------------------------------- #

def test_fenced_json_is_stripped(monkeypatch):
    raw_payload = "```json\n" + json.dumps({"python_code": "x = 1\n", "changelog": []}) + "\n```"
    _mock_api_sequence(monkeypatch, [raw_payload])
    r = converter_mod.convert_code("x = 1;")
    assert r.success
    assert r.python_code == "x = 1\n"


# ---------------------------------------------------------------------------- #
# CLI error handling
# ---------------------------------------------------------------------------- #

def test_cli_missing_file(monkeypatch, capsys):
    from engine import cli
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    rc = cli.main(["/tmp/does_not_exist_scishift.m"])
    assert rc == 2
    err = capsys.readouterr().err
    assert "not found" in err.lower()


def test_cli_rejects_non_matlab_file(tmp_path, monkeypatch, capsys):
    from engine import cli
    f = tmp_path / "notcode.txt"
    f.write_text("irrelevant")
    rc = cli.main([str(f), "--analyse-only"])
    assert rc == 2
    err = capsys.readouterr().err
    assert ".m" in err


def test_cli_analyse_only(tmp_path, capsys):
    from engine import cli
    f = tmp_path / "small.m"
    f.write_text("A = reshape(1:6, 2, 3);\n[V,D] = eig(A);\n")
    rc = cli.main([str(f), "--analyse-only"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Analysis of" in out
    assert "Mapped calls" in out
