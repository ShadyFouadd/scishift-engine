"""Tests for engine.core.analyser.analyse_matlab_code."""

from __future__ import annotations

import pytest

from engine.core.analyser import MAX_LINES, analyse_matlab_code


def test_detects_signal_toolbox():
    code = """
    [b, a] = butter(4, 0.2);
    y = filtfilt(b, a, x);
    """
    r = analyse_matlab_code(code)
    assert "signal" in r.detected_toolboxes
    assert "butter" in r.mapped_functions
    assert "filtfilt" in r.mapped_functions


def test_flags_unmapped():
    code = """
    Sys.g = 2.0023;
    [B, spc] = pepper(Sys, Exp);
    esfit(B, spc);
    """
    r = analyse_matlab_code(code)
    assert "pepper" in r.unmapped_functions
    assert "esfit" in r.unmapped_functions
    # Struct access like Sys.g should not be picked up as calls.
    assert "g" not in r.unmapped_functions


def test_rejects_oversized():
    code = "\n".join("x = 1;" for _ in range(MAX_LINES + 1))
    r = analyse_matlab_code(code)
    assert r.can_convert is False
    assert r.rejection_reason is not None
    assert "1000" in r.rejection_reason


def test_complexity_simple():
    code = "y = sin(x);\nz = cos(x);\n"
    r = analyse_matlab_code(code)
    assert r.complexity == "simple"


def test_complexity_complex_many_unmapped():
    # A dozen unmapped functions should push past "moderate" -> "complex".
    calls = "\n".join(f"y{i} = customFunc{i}(x);" for i in range(15))
    r = analyse_matlab_code(calls)
    assert r.unmapped_count >= 11
    assert r.complexity == "complex"


def test_complexity_complex_large_file():
    code = "\n".join("y = sin(x);" for _ in range(600))
    r = analyse_matlab_code(code)
    # Under MAX_LINES, but over 500 -> complex
    assert r.complexity == "complex"


def test_critical_gotchas_populated_for_reshape_and_eig():
    code = """
    A = reshape(1:12, 3, 4);
    [V, D] = eig(A);
    """
    r = analyse_matlab_code(code)
    joined = " ".join(r.likely_gotchas)
    assert "DEV-001" in joined
    assert "DEV-002" in joined


def test_keywords_not_flagged():
    # Keywords and control structures are never treated as calls.
    code = """
    for i = 1:10
        if mod(i, 2) == 0
            disp(i);
        end
    end
    """
    r = analyse_matlab_code(code)
    assert "if" not in r.unmapped_functions
    assert "for" not in r.unmapped_functions
    assert "end" not in r.unmapped_functions


def test_local_function_not_flagged_as_unmapped():
    code = """
    function y = helper(x)
        y = x + 1;
    end
    z = helper(3);
    """
    r = analyse_matlab_code(code)
    assert "helper" not in r.unmapped_functions


def test_strings_do_not_confuse_parser():
    code = """
    msg = 'pepper(x)';
    y = reshape(x, 2, 2);
    """
    r = analyse_matlab_code(code)
    assert "pepper" not in r.unmapped_functions
    assert "reshape" in r.mapped_functions
