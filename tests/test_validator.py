"""Tests for engine.core.validator."""

from __future__ import annotations

from engine.core.validator import (
    run_all,
    validate_imports,
    validate_indexing,
    validate_mappings,
    validate_syntax,
)


def test_syntax_ok():
    assert validate_syntax("x = 1\ny = x + 1\n") == []


def test_syntax_broken():
    warnings = validate_syntax("def foo(:\n")
    assert len(warnings) == 1
    assert "SyntaxError" in warnings[0]


def test_imports_missing_package():
    warnings = validate_imports("import numpy\nimport definitely_not_installed_xyz\n")
    assert any("definitely_not_installed_xyz" in w for w in warnings)
    assert not any("numpy" in w for w in warnings)


def test_indexing_flags_one_based_call():
    warnings = validate_indexing("y = A(1)\n")
    assert any("1-based" in w for w in warnings)


def test_indexing_whitelists_np_eye():
    # np.eye(3) is perfectly fine; np wrappers and eye are whitelisted.
    warnings = validate_indexing("M = np.eye(3)\n")
    assert not any("1-based" in w for w in warnings)


def test_indexing_flags_end_minus():
    warnings = validate_indexing("x = A(end-1)\n")
    assert any("end-k" in w for w in warnings)


def test_indexing_flags_elementwise_op():
    warnings = validate_indexing("y = A .* B\n")
    assert any("element-wise" in w for w in warnings)


def test_mappings_flag_unconverted_find():
    matlab = "idx = find(A > 0);\n"
    python = "idx = A > 0\n"   # left MATLAB find() unconverted
    warnings = validate_mappings(matlab, python, {"find": {"python_call": "np.nonzero(cond)"}})
    assert any("find" in w for w in warnings)


def test_mappings_pass_when_converted():
    matlab = "idx = find(A > 0);\n"
    python = "rows, cols = np.nonzero(A > 0)\n"
    warnings = validate_mappings(matlab, python, {"find": {"python_call": "np.nonzero(cond)"}})
    assert warnings == []


def test_run_all_short_circuits_on_syntax_error():
    matlab = "x = 1;\n"
    python = "def foo(:\n"
    warnings = run_all(matlab, python, {})
    # Only the syntax error should come through.
    assert len(warnings) == 1
    assert "SyntaxError" in warnings[0]
