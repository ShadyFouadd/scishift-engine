"""Curve Fitting Toolbox -> lmfit / scipy.optimize.curve_fit.

Same schema as core_matlab.py.

NOTE: This is a sample with 3 representative entries. The full version
covers 12 functions including prepareCurveData, predint, coeffvalues,
coeffnames, feval, cfit, differentiate, and integrate.
"""

FUNCTION_NAMES = {
    "fit", "fittype", "confint",
}


MAPPINGS = {
    # ------------------------------------------------------------------ #
    # Core fit construction
    # ------------------------------------------------------------------ #
    "fit": {
        "python_import": "from scipy.optimize import curve_fit\n# or lmfit: from lmfit import Model",
        "python_call": "popt, pcov = curve_fit(f, x, y, p0=p0)\n# or: result = Model(f).fit(y, x=x, **init_params)",
        "param_map": {"x": "xdata", "y": "ydata", "ft": "f", "StartPoint": "p0"},
        "return_diff": "MATLAB fit returns a cfit object with methods; scipy returns (popt, pcov). lmfit returns a Model.fit() result object with richer reporting.",
        "gotchas": [
            "MATLAB fit parses a string equation via fittype(); in Python pass a plain callable f(x, *params).",
            "For confidence intervals on parameters, prefer lmfit.Model over scipy.optimize.curve_fit -- "
            "lmfit has .ci() and .conf_interval() built in.",
        ],
        "severity": "major",
    },
    "fittype": {
        "python_import": "from lmfit import Model",
        "python_call": "model = Model(lambda x, a, b, c: a*np.exp(-b*x)+c)",
        "param_map": {},
        "return_diff": "Python uses a plain callable instead of a string equation.",
        "gotchas": ["MATLAB fittype(\"a*exp(-b*x)+c\") must be converted to a Python lambda; parameters become function args."],
        "severity": "major",
    },

    # ------------------------------------------------------------------ #
    # Post-fit inspection
    # ------------------------------------------------------------------ #
    "confint": {
        "python_import": "# use lmfit, or derive from pcov manually",
        "python_call": "ci = result.conf_interval()  # lmfit\n# OR: se = np.sqrt(np.diag(pcov)); ci = popt[:,None] + se[:,None]*np.array([-1.96, 1.96])",
        "param_map": {"alpha": "sigmas"},
        "return_diff": "scipy does not return CIs directly; lmfit does.",
        "gotchas": ["MATLAB confint default is 95% CI. lmfit's conf_interval defaults to 1,2,3 sigma."],
        "severity": "major",
    },
}
