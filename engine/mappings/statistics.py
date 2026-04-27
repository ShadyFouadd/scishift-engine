"""Statistics and Machine Learning Toolbox -> scipy.stats / statsmodels.

Same schema as core_matlab.py.

NOTE: This is a sample with 5 representative entries. The full version
covers 89 functions across distribution fitting, hypothesis testing,
ANOVA, regression, descriptive statistics, and clustering.
"""

FUNCTION_NAMES = {
    "normfit", "normpdf", "normcdf", "ttest2", "corrcoef",
}


def _dist(name_py, extra_gotchas=None, severity="minor"):
    """Helper to generate symmetric pdf/cdf/inv/rnd entries."""
    return {
        "python_import": f"from scipy.stats import {name_py}",
        "python_call": f"{name_py}.pdf(x, ...) / .cdf / .ppf (inv) / .rvs (rnd)",
        "param_map": {},
        "return_diff": "scipy distribution objects use a consistent interface (.pdf/.cdf/.ppf/.rvs).",
        "gotchas": extra_gotchas or [],
        "severity": severity,
    }


MAPPINGS = {
    # ------------------------------------------------------------------ #
    # Normal distribution
    # ------------------------------------------------------------------ #
    "normfit": {
        "python_import": "from scipy.stats import norm",
        "python_call": "mu, sigma = norm.fit(data)",
        "param_map": {},
        "return_diff": "MATLAB normfit returns [mu, sigma, muci, sigmaci]. scipy norm.fit returns (mu, sigma) only.",
        "gotchas": ["Confidence intervals not returned; compute separately with np.percentile on bootstrap or use statsmodels."],
        "severity": "major",
    },
    "normpdf": {"python_import": "from scipy.stats import norm", "python_call": "norm.pdf(x, loc=mu, scale=sigma)", "param_map": {}, "return_diff": "Equivalent.", "gotchas": [], "severity": "minor"},
    "normcdf": {"python_import": "from scipy.stats import norm", "python_call": "norm.cdf(x, loc=mu, scale=sigma)", "param_map": {}, "return_diff": "Equivalent.", "gotchas": [], "severity": "minor"},

    # ------------------------------------------------------------------ #
    # Hypothesis tests
    # ------------------------------------------------------------------ #
    "ttest2": {"python_import": "from scipy.stats import ttest_ind", "python_call": "res = ttest_ind(x, y, equal_var=True)", "param_map": {"vartype": "equal_var"}, "return_diff": "scipy TtestResult.", "gotchas": ["Pass equal_var=False for Welch's t-test ('unequal')."], "severity": "major"},

    # ------------------------------------------------------------------ #
    # Descriptive
    # ------------------------------------------------------------------ #
    "corrcoef": {"python_import": "import numpy as np", "python_call": "np.corrcoef(X, rowvar=False)", "param_map": {}, "return_diff": "MATLAB corrcoef operates column-wise (variables in columns). NumPy default is rowvar=True.", "gotchas": ["Pass rowvar=False to match MATLAB: variables in columns."], "severity": "major"},
}
