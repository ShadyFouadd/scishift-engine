"""Optimization Toolbox -> scipy.optimize mappings.

Same schema as core_matlab.py.

NOTE: This is a sample with 3 representative entries. The full version
covers 18 functions across constrained/unconstrained minimisation,
least squares, root finding, and linear/quadratic programming.
"""

FUNCTION_NAMES = {
    "fmincon", "fminsearch", "lsqcurvefit",
}


MAPPINGS = {
    # ------------------------------------------------------------------ #
    # Constrained minimisation
    # ------------------------------------------------------------------ #
    "fmincon": {
        "python_import": "from scipy.optimize import minimize",
        "python_call": "res = minimize(fun, x0, method='SLSQP', bounds=bounds, constraints=cons)",
        "param_map": {"fun": "fun", "x0": "x0", "lb/ub": "bounds", "A/b/Aeq/beq": "constraints", "nonlcon": "constraints"},
        "return_diff": "MATLAB returns [x, fval, exitflag, output]. scipy returns OptimizeResult with .x, .fun, .success, .message.",
        "gotchas": [
            "MATLAB fmincon default algorithm is 'interior-point'. Closest scipy equivalent is method='trust-constr' or 'SLSQP'.",
            "Inequality constraints: MATLAB A*x <= b vs scipy dict {'type':'ineq', 'fun': lambda x: b - A @ x} (scipy expects fun(x) >= 0)."
        ],
        "severity": "major",
    },

    # ------------------------------------------------------------------ #
    # Unconstrained minimisation
    # ------------------------------------------------------------------ #
    "fminsearch": {
        "python_import": "from scipy.optimize import minimize",
        "python_call": "res = minimize(fun, x0, method='Nelder-Mead')",
        "param_map": {"fun": "fun", "x0": "x0"},
        "return_diff": "MATLAB returns [x, fval, exitflag, output]. scipy returns OptimizeResult.",
        "gotchas": ["Default tolerances differ; pass options={'xatol':..., 'fatol':...} to match."],
        "severity": "major",
    },

    # ------------------------------------------------------------------ #
    # Least squares curve fitting
    # ------------------------------------------------------------------ #
    "lsqcurvefit": {
        "python_import": "from scipy.optimize import curve_fit",
        "python_call": "popt, pcov = curve_fit(f, xdata, ydata, p0=x0, bounds=(lb, ub))",
        "param_map": {"fun": "f", "x0": "p0", "xdata": "xdata", "ydata": "ydata"},
        "return_diff": "curve_fit returns (popt, pcov); MATLAB lsqcurvefit returns [x, resnorm, residual, exitflag, ...].",
        "gotchas": [
            "MATLAB lsqcurvefit model signature is fun(x, xdata). scipy curve_fit expects f(xdata, *params). "
            "Remember to reorder arguments."
        ],
        "severity": "major",
    },
}
