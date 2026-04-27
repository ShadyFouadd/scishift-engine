"""Core MATLAB -> NumPy/SciPy mappings.

Each entry tells the converter:
- python_import: the import line to add
- python_call: a canonical Python call pattern
- param_map: MATLAB parameter name -> Python parameter name
- return_diff: difference in return values between MATLAB and Python
- gotchas: list of behavioural pitfalls (verbatim text for the worst ones is
  pulled from engine/research/deviations.json, the single source of truth)
- severity: "critical" | "major" | "minor"

Critical entries cite their deviations.json id in the gotchas list so the
converter prompt and the changelog both agree on the wording.
"""

FUNCTION_NAMES = {
    # Linear algebra
    "eig", "eigs", "svd", "inv", "det", "rank", "null", "orth", "pinv",
    "mldivide", "mrdivide", "chol", "lu", "qr", "norm", "cond", "trace",
    # Matrix construction / manipulation
    "reshape", "repmat", "eye", "zeros", "ones", "rand", "randn", "randi",
    "rng", "nextpow2",
    "diag", "blkdiag", "sparse", "full", "cat", "horzcat", "vertcat",
    "fliplr", "flipud", "rot90", "kron", "squeeze", "permute", "ipermute",
    # FFT / frequency
    "fft", "ifft", "fft2", "ifft2", "fftshift", "ifftshift", "fftn", "ifftn",
    # Vector creation / ranges
    "linspace", "logspace", "colon",
    # Interpolation / fitting
    "interp1", "interp2", "interp3", "polyfit", "polyval", "polyder", "polyint",
    # Numerical integration / differentiation
    "trapz", "cumtrapz", "gradient", "diff", "conv", "deconv",
    # Reductions & stats basics
    "sum", "prod", "mean", "std", "var", "median", "cumsum", "cumprod",
    "max", "min", "any",
    # Element-wise math
    "ceil", "floor", "round", "fix", "mod", "rem", "abs", "sign",
    "sqrt", "exp", "log", "log2", "log10",  # treated as builtin, but included for safety
    # Shape / size introspection
    "size", "length", "numel", "ndims", "isempty", "isequal",
    # Grid / indexing helpers
    "meshgrid", "ndgrid", "sub2ind", "ind2sub",
    # Sorting / set operations
    "sort", "sortrows", "unique", "union", "intersect", "setdiff", "ismember",
    "find",
    # Vector products
    "cross", "dot",
    # Cell / struct conversion
    "cell2mat", "mat2cell", "num2cell", "struct2cell", "cell2struct",
    # String / number conversion
    "num2str", "str2num", "str2double",
    # I/O / formatting / diagnostics
    "fprintf", "sprintf", "disp", "error", "warning",
    # Regex / strings
    "regexp", "regexpi", "strsplit", "strjoin", "contains", "startsWith",
    "endsWith", "strtrim", "strrep", "lower", "upper",
    # Higher-order
    "accumarray", "arrayfun", "cellfun", "structfun",
    # Struct helpers
    "fieldnames", "isfield", "rmfield", "struct",
    # Matrix tests
    "isnan", "isinf", "isfinite", "isreal",
    # Complex
    "real", "imag", "conj", "angle", "unwrap",
    # File I/O (scientific)
    "load", "save",
}


MAPPINGS = {
    # ------------------------------------------------------------------ #
    # CRITICAL: copied verbatim from deviations.json DEV-001..DEV-017
    # ------------------------------------------------------------------ #
    "reshape": {
        "python_import": "import numpy as np",
        "python_call": "np.reshape(a, newshape, order='F')",
        "param_map": {"A": "a", "sz": "newshape"},
        "return_diff": "Same shape, but memory order differs.",
        "gotchas": [
            "DEV-001: MATLAB reshape uses column-major (Fortran) order. "
            "NumPy reshape defaults to row-major (C) order. Always pass "
            "order='F' when translating reshape, or data is silently reordered."
        ],
        "severity": "critical",
    },
    "eig": {
        "python_import": "import numpy as np",
        "python_call": "np.linalg.eig(a)  # use np.linalg.eigh(a) for symmetric/Hermitian",
        "param_map": {"A": "a"},
        "return_diff": "MATLAB returns [V, D] with D a diagonal matrix of eigenvalues. "
                      "NumPy returns (eigenvalues, eigenvectors) with eigenvalues as a 1D array.",
        "gotchas": [
            "DEV-002: Eigenvalue ordering is implementation-dependent and differs "
            "between MATLAB eig() and np.linalg.eig(). For symmetric / Hermitian "
            "matrices use np.linalg.eigh() which guarantees ascending order.",
            "MATLAB returns D as diag(eigenvalues); NumPy returns a 1D array.",
        ],
        "severity": "critical",
    },
    "eigs": {
        "python_import": "from scipy.sparse.linalg import eigs",
        "python_call": "eigs(A, k=6, which='LM')",
        "param_map": {"k": "k", "sigma": "sigma"},
        "return_diff": "Similar (eigenvalues, eigenvectors).",
        "gotchas": [
            "scipy.sparse.linalg.eigs has slightly different ordering ('LM','SM','LR',...)."
        ],
        "severity": "major",
    },
    "svd": {
        "python_import": "import numpy as np",
        "python_call": "U, s, Vh = np.linalg.svd(a, full_matrices=True)",
        "param_map": {"A": "a"},
        "return_diff": "MATLAB returns V directly such that A = U*S*V'. "
                      "NumPy returns Vh (conjugate transpose). A = U @ diag(s) @ Vh.",
        "gotchas": [
            "DEV-003: MATLAB svd returns V directly; NumPy returns Vh = V'. "
            "If you need V use V = Vh.conj().T. Forgetting this produces silently "
            "wrong reconstructions.",
            "MATLAB returns S as a diagonal matrix; NumPy returns s as a 1D array.",
        ],
        "severity": "critical",
    },
    "mldivide": {
        "python_import": "import numpy as np",
        "python_call": "np.linalg.solve(A, b)  # square; use np.linalg.lstsq for rectangular",
        "param_map": {},
        "return_diff": "MATLAB A\\b handles all shapes via one operator.",
        "gotchas": [
            "DEV-004: A\\b in MATLAB is shape-agnostic (QR for overdetermined, LU "
            "for square, min-norm for underdetermined). In Python pick "
            "np.linalg.solve for square non-singular A, "
            "np.linalg.lstsq(A, b, rcond=None) for rectangular or rank-deficient. "
            "lstsq returns a tuple (x, residuals, rank, sv)."
        ],
        "severity": "critical",
    },
    "mrdivide": {
        "python_import": "import numpy as np",
        "python_call": "np.linalg.solve(B.T, A.T).T  # equivalent to A/B",
        "param_map": {},
        "return_diff": "A/B solves xB = A in MATLAB.",
        "gotchas": [
            "MATLAB A/B == (B'\\A')'. Use np.linalg.solve on the transpose."
        ],
        "severity": "major",
    },
    "inv": {
        "python_import": "import numpy as np",
        "python_call": "np.linalg.inv(a)",
        "param_map": {"A": "a"},
        "return_diff": "Identical.",
        "gotchas": [
            "Prefer np.linalg.solve over explicit inv for linear systems "
            "(numerical stability)."
        ],
        "severity": "minor",
    },
    "det": {
        "python_import": "import numpy as np",
        "python_call": "np.linalg.det(a)",
        "param_map": {"A": "a"},
        "return_diff": "Identical.",
        "gotchas": ["For large matrices use np.linalg.slogdet for numerical stability."],
        "severity": "minor",
    },
    "rank": {
        "python_import": "import numpy as np",
        "python_call": "np.linalg.matrix_rank(a, tol=None)",
        "param_map": {"A": "a", "tol": "tol"},
        "return_diff": "Identical.",
        "gotchas": ["Default tolerance may differ slightly between MATLAB and NumPy."],
        "severity": "minor",
    },
    "null": {
        "python_import": "from scipy.linalg import null_space",
        "python_call": "null_space(A)",
        "param_map": {"A": "A"},
        "return_diff": "Returns an orthonormal basis for the null space.",
        "gotchas": ["MATLAB's null has an 'r' option for rational form; scipy lacks it."],
        "severity": "minor",
    },
    "orth": {
        "python_import": "from scipy.linalg import orth",
        "python_call": "orth(A)",
        "param_map": {"A": "A"},
        "return_diff": "Identical.",
        "gotchas": [],
        "severity": "minor",
    },
    "pinv": {
        "python_import": "import numpy as np",
        "python_call": "np.linalg.pinv(a, rcond=None)",
        "param_map": {"A": "a", "tol": "rcond"},
        "return_diff": "Identical.",
        "gotchas": ["Tolerance interpretation differs slightly."],
        "severity": "minor",
    },
    "chol": {
        "python_import": "import numpy as np",
        "python_call": "np.linalg.cholesky(a)",
        "param_map": {"A": "a"},
        "return_diff": "MATLAB chol returns upper-triangular R such that R'*R = A. "
                      "NumPy returns lower-triangular L such that L @ L.T = A.",
        "gotchas": [
            "MATLAB default is upper triangular; NumPy returns lower triangular. "
            "Use R = np.linalg.cholesky(A).T to match MATLAB."
        ],
        "severity": "major",
    },
    "lu": {
        "python_import": "from scipy.linalg import lu",
        "python_call": "P, L, U = lu(A)  # A == P @ L @ U",
        "param_map": {"A": "A"},
        "return_diff": "MATLAB [L,U,P] = lu(A) with A = P'*L*U. SciPy P,L,U = lu(A) with A = P@L@U.",
        "gotchas": [
            "DEV-017: MATLAB returns P such that A = P'*L*U. SciPy returns P such "
            "that A = P@L@U. The P matrix is effectively transposed between the two."
        ],
        "severity": "critical",
    },
    "qr": {
        "python_import": "import numpy as np",
        "python_call": "Q, R = np.linalg.qr(A, mode='reduced')",
        "param_map": {"A": "A"},
        "return_diff": "MATLAB supports three-output form [Q,R,P] with pivoting; NumPy does not directly.",
        "gotchas": [
            "For pivoted QR use scipy.linalg.qr(A, pivoting=True) which returns (Q, R, piv)."
        ],
        "severity": "major",
    },
    "norm": {
        "python_import": "import numpy as np",
        "python_call": "np.linalg.norm(x, ord=None, axis=None)",
        "param_map": {"p": "ord"},
        "return_diff": "Identical for common norms.",
        "gotchas": ["MATLAB 'fro' == ord='fro' in NumPy."],
        "severity": "minor",
    },
    "cond": {
        "python_import": "import numpy as np",
        "python_call": "np.linalg.cond(a, p=None)",
        "param_map": {"p": "p"},
        "return_diff": "Identical.",
        "gotchas": [],
        "severity": "minor",
    },
    "trace": {
        "python_import": "import numpy as np",
        "python_call": "np.trace(a)",
        "param_map": {"A": "a"},
        "return_diff": "Identical.",
        "gotchas": [],
        "severity": "minor",
    },

    # ------------------------------------------------------------------ #
    # Matrix construction
    # ------------------------------------------------------------------ #
    "repmat": {
        "python_import": "import numpy as np",
        "python_call": "np.tile(A, reps)",
        "param_map": {"A": "A", "m,n": "reps"},
        "return_diff": "Equivalent.",
        "gotchas": [
            "reps is a tuple in NumPy: np.tile(A, (m, n)). "
            "MATLAB repmat(A, m, n) takes separate args.",
        ],
        "severity": "minor",
    },
    "eye": {
        "python_import": "import numpy as np",
        "python_call": "np.eye(N, M=None, k=0, dtype=float)",
        "param_map": {"n": "N", "m": "M"},
        "return_diff": "Identical for default dtype.",
        "gotchas": [],
        "severity": "minor",
    },
    "zeros": {
        "python_import": "import numpy as np",
        "python_call": "np.zeros(shape, dtype=float)",
        "param_map": {},
        "return_diff": "Identical.",
        "gotchas": [
            "MATLAB zeros(3) -> 3x3 matrix. NumPy np.zeros(3) -> 1D array of length 3. "
            "Use np.zeros((3, 3)) for 3x3."
        ],
        "severity": "major",
    },
    "ones": {
        "python_import": "import numpy as np",
        "python_call": "np.ones(shape, dtype=float)",
        "param_map": {},
        "return_diff": "Identical.",
        "gotchas": ["Same scalar-vs-matrix trap as zeros()."],
        "severity": "major",
    },
    "rand": {
        "python_import": "import numpy as np",
        "python_call": "np.random.rand(*shape)",
        "param_map": {},
        "return_diff": "Both uniform [0,1).",
        "gotchas": [
            "rand(3) -> 3x3 in MATLAB. np.random.rand(3) -> 1D length-3. "
            "Use np.random.rand(3, 3)."
        ],
        "severity": "major",
    },
    "randn": {
        "python_import": "import numpy as np",
        "python_call": "np.random.randn(*shape)",
        "param_map": {},
        "return_diff": "Both standard normal.",
        "gotchas": ["Same scalar-vs-matrix trap as rand()."],
        "severity": "major",
    },
    "randi": {
        "python_import": "import numpy as np",
        "python_call": "np.random.randint(low, high+1, size=shape)  # or rng.integers(low, high, endpoint=True)",
        "param_map": {"imax": "high"},
        "return_diff": "MATLAB randi(imax) draws from [1, imax] inclusive. "
                      "np.random.randint high is exclusive, so add 1. "
                      "If using default_rng, use rng.integers(low, high, endpoint=True).",
        "gotchas": [
            "MATLAB randi is 1-indexed inclusive of upper bound. "
            "np.random.randint is 0-indexed and high is exclusive. "
            "If a generator object exists (from rng translation), prefer "
            "rng.integers(low, high, size=shape, endpoint=True)."
        ],
        "severity": "major",
    },
    "rng": {
        "python_import": "import numpy as np",
        "python_call": "rng = np.random.default_rng(seed)",
        "param_map": {"seed": "seed"},
        "return_diff": "MATLAB rng sets global state. NumPy default_rng returns a "
                      "Generator object. Downstream rand/randn/randi calls should "
                      "use rng.random(), rng.standard_normal(), rng.integers().",
        "gotchas": [
            "DEV-049: MATLAB and NumPy use different PRNG algorithms. Same seed "
            "produces different sequences. Document in changelog that results are "
            "statistically equivalent but not numerically identical. "
            "After rng(seed), replace subsequent rand/randn/randi calls with "
            "rng.random()/rng.standard_normal()/rng.integers()."
        ],
        "severity": "major",
    },
    "nextpow2": {
        "python_import": "import numpy as np",
        "python_call": "int(np.ceil(np.log2(n)))",
        "param_map": {"n": "n"},
        "return_diff": "Equivalent for positive n.",
        "gotchas": [
            "MATLAB nextpow2 returns the exponent p such that 2^p >= abs(n). "
            "Python has no builtin; use int(np.ceil(np.log2(n))) for positive n. "
            "For n <= 0 or n = 1, handle edge cases explicitly."
        ],
        "severity": "minor",
    },
    "diag": {
        "python_import": "import numpy as np",
        "python_call": "np.diag(v, k=0)",
        "param_map": {"k": "k"},
        "return_diff": "Equivalent.",
        "gotchas": ["Behaviour depends on whether input is 1D (build) or 2D (extract)."],
        "severity": "minor",
    },
    "blkdiag": {
        "python_import": "from scipy.linalg import block_diag",
        "python_call": "block_diag(*matrices)",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },
    "sparse": {
        "python_import": "from scipy import sparse",
        "python_call": "sparse.csr_matrix(A)  # or sparse.coo_matrix((data, (i, j)))",
        "param_map": {},
        "return_diff": "MATLAB sparse auto-picks CSC; SciPy has many formats.",
        "gotchas": [
            "SciPy defaults: csr_matrix is row-oriented, csc_matrix column-oriented. "
            "MATLAB sparse is column-oriented (CSC)."
        ],
        "severity": "major",
    },
    "full": {
        "python_import": "",
        "python_call": "A.toarray()",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },
    "cat": {
        "python_import": "import numpy as np",
        "python_call": "np.concatenate([a, b, ...], axis=dim-1)",
        "param_map": {"dim": "axis"},
        "return_diff": "Equivalent but axis is 0-based in NumPy.",
        "gotchas": ["Translate dim=1 (MATLAB) to axis=0 (NumPy), dim=2 to axis=1, etc."],
        "severity": "major",
    },
    "horzcat": {
        "python_import": "import numpy as np",
        "python_call": "np.hstack([a, b, ...])",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },
    "vertcat": {
        "python_import": "import numpy as np",
        "python_call": "np.vstack([a, b, ...])",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },
    "fliplr": {
        "python_import": "import numpy as np",
        "python_call": "np.fliplr(a)",
        "param_map": {},
        "return_diff": "Equivalent for 2D.",
        "gotchas": [],
        "severity": "minor",
    },
    "flipud": {
        "python_import": "import numpy as np",
        "python_call": "np.flipud(a)",
        "param_map": {},
        "return_diff": "Equivalent for 2D.",
        "gotchas": [],
        "severity": "minor",
    },
    "rot90": {
        "python_import": "import numpy as np",
        "python_call": "np.rot90(m, k=1)",
        "param_map": {"k": "k"},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },
    "kron": {
        "python_import": "import numpy as np",
        "python_call": "np.kron(a, b)",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },
    "squeeze": {
        "python_import": "import numpy as np",
        "python_call": "np.squeeze(a, axis=None)",
        "param_map": {},
        "return_diff": "Equivalent; minor differences for singleton leading dims.",
        "gotchas": [],
        "severity": "minor",
    },
    "permute": {
        "python_import": "import numpy as np",
        "python_call": "np.transpose(a, axes=[i-1 for i in order])",
        "param_map": {"order": "axes"},
        "return_diff": "Axes are 0-based in NumPy.",
        "gotchas": ["Remember to subtract 1 from each MATLAB axis index."],
        "severity": "major",
    },

    # ------------------------------------------------------------------ #
    # FFT
    # ------------------------------------------------------------------ #
    "fft": {
        "python_import": "import numpy as np",
        "python_call": "np.fft.fft(x, n=None, axis=-1)",
        "param_map": {"n": "n", "dim": "axis"},
        "return_diff": "Both unnormalised forward FFT.",
        "gotchas": [
            "DEV-006: Forward FFT is unnormalised in both. Where MATLAB code "
            "manually divides by N after fft, remove that in Python -- ifft "
            "already applies 1/N. Be especially careful when mixing with "
            "scipy.fft which exposes a norm= parameter."
        ],
        "severity": "critical",
    },
    "ifft": {
        "python_import": "import numpy as np",
        "python_call": "np.fft.ifft(X, n=None, axis=-1)",
        "param_map": {"n": "n", "dim": "axis"},
        "return_diff": "Both apply 1/N normalisation.",
        "gotchas": ["DEV-006: see fft -- manual rescaling after fft is a common trap."],
        "severity": "critical",
    },
    "fft2": {
        "python_import": "import numpy as np",
        "python_call": "np.fft.fft2(x, s=None, axes=(-2,-1))",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },
    "ifft2": {
        "python_import": "import numpy as np",
        "python_call": "np.fft.ifft2(X, s=None, axes=(-2,-1))",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },
    "fftshift": {
        "python_import": "import numpy as np",
        "python_call": "np.fft.fftshift(x, axes=None)",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },
    "ifftshift": {
        "python_import": "import numpy as np",
        "python_call": "np.fft.ifftshift(x, axes=None)",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },
    "fftn": {
        "python_import": "import numpy as np",
        "python_call": "np.fft.fftn(x)",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },
    "ifftn": {
        "python_import": "import numpy as np",
        "python_call": "np.fft.ifftn(x)",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },

    # ------------------------------------------------------------------ #
    # Ranges, interp, integration
    # ------------------------------------------------------------------ #
    "linspace": {
        "python_import": "import numpy as np",
        "python_call": "np.linspace(start, stop, num=100)",
        "param_map": {"n": "num"},
        "return_diff": "Identical, both include endpoints.",
        "gotchas": ["Default num is 100 in both."],
        "severity": "minor",
    },
    "logspace": {
        "python_import": "import numpy as np",
        "python_call": "np.logspace(start, stop, num=50)",
        "param_map": {"n": "num"},
        "return_diff": "Identical; both use 10**x by default.",
        "gotchas": [],
        "severity": "minor",
    },
    "colon": {
        "python_import": "import numpy as np",
        "python_call": "np.arange(start, stop + step, step)  # MATLAB includes stop when reachable",
        "param_map": {},
        "return_diff": "MATLAB a:b:c includes c if reachable. np.arange does not.",
        "gotchas": [
            "MATLAB 1:5 -> [1 2 3 4 5]. Python np.arange(1, 5) -> [1 2 3 4]. "
            "Use np.arange(1, 6) or np.arange(1, 5+1)."
        ],
        "severity": "major",
    },
    "interp1": {
        "python_import": "from scipy.interpolate import interp1d",
        "python_call": "interp1d(x, v, kind='linear', bounds_error=False, fill_value=np.nan)(xq)",
        "param_map": {"method": "kind"},
        "return_diff": "Equivalent.",
        "gotchas": [
            "MATLAB 'linear' -> 'linear'. 'spline' -> kind='cubic' (scipy cubic spline). "
            "Use scipy.interpolate.PchipInterpolator for 'pchip'."
        ],
        "severity": "major",
    },
    "interp2": {
        "python_import": "from scipy.interpolate import RegularGridInterpolator",
        "python_call": "RegularGridInterpolator((x, y), V.T, method='linear')",
        "param_map": {},
        "return_diff": "Different API shape.",
        "gotchas": [
            "MATLAB interp2 uses meshgrid orientation. In scipy the value grid is "
            "indexed (x_index, y_index), so transpose or pass axes carefully."
        ],
        "severity": "major",
    },
    "interp3": {
        "python_import": "from scipy.interpolate import RegularGridInterpolator",
        "python_call": "RegularGridInterpolator((x, y, z), V, method='linear')",
        "param_map": {},
        "return_diff": "Different API shape.",
        "gotchas": ["Mind grid orientation between meshgrid and ndgrid conventions."],
        "severity": "major",
    },
    "polyfit": {
        "python_import": "import numpy as np",
        "python_call": "np.polyfit(x, y, deg)",
        "param_map": {"n": "deg"},
        "return_diff": "Identical: highest-degree coefficient first.",
        "gotchas": [],
        "severity": "minor",
    },
    "polyval": {
        "python_import": "import numpy as np",
        "python_call": "np.polyval(p, x)",
        "param_map": {},
        "return_diff": "Identical.",
        "gotchas": [],
        "severity": "minor",
    },
    "polyder": {
        "python_import": "import numpy as np",
        "python_call": "np.polyder(p, m=1)",
        "param_map": {"k": "m"},
        "return_diff": "Identical.",
        "gotchas": [],
        "severity": "minor",
    },
    "polyint": {
        "python_import": "import numpy as np",
        "python_call": "np.polyint(p, m=1, k=0)",
        "param_map": {},
        "return_diff": "Identical.",
        "gotchas": [],
        "severity": "minor",
    },
    "trapz": {
        "python_import": "import numpy as np",
        "python_call": "np.trapz(y, x=None, dx=1.0, axis=-1)",
        "param_map": {"dim": "axis"},
        "return_diff": "Equivalent.",
        "gotchas": [
            "MATLAB default axis differs from NumPy (which defaults to axis=-1). "
            "MATLAB trapz(Y) sums down columns; NumPy sums along last axis."
        ],
        "severity": "major",
    },
    "cumtrapz": {
        "python_import": "from scipy.integrate import cumulative_trapezoid",
        "python_call": "cumulative_trapezoid(y, x=None, initial=0)",
        "param_map": {},
        "return_diff": "MATLAB cumtrapz starts with 0; scipy requires initial=0 to match.",
        "gotchas": ["Pass initial=0 to match MATLAB output length."],
        "severity": "major",
    },
    "gradient": {
        "python_import": "import numpy as np",
        "python_call": "np.gradient(f, *varargs, axis=None)",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": [
            "MATLAB gradient on 2D returns [FX, FY] with FX varying along columns. "
            "NumPy returns a list with axis-0 gradient first."
        ],
        "severity": "major",
    },
    "diff": {
        "python_import": "import numpy as np",
        "python_call": "np.diff(a, n=1, axis=-1)",
        "param_map": {"n": "n", "dim": "axis"},
        "return_diff": "Both compute finite differences.",
        "gotchas": [
            "MATLAB diff defaults to operating along first non-singleton dim. "
            "NumPy defaults to axis=-1 (last dim). Be explicit about axis."
        ],
        "severity": "major",
    },
    "conv": {
        "python_import": "import numpy as np",
        "python_call": "np.convolve(a, v, mode='full')",
        "param_map": {"shape": "mode"},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },
    "deconv": {
        "python_import": "from scipy.signal import deconvolve",
        "python_call": "quotient, remainder = deconvolve(signal, divisor)",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },

    # ------------------------------------------------------------------ #
    # Reductions & stats
    # ------------------------------------------------------------------ #
    "sum": {
        "python_import": "import numpy as np",
        "python_call": "np.sum(a, axis=None)",
        "param_map": {"dim": "axis"},
        "return_diff": "Equivalent but default axis differs.",
        "gotchas": [
            "MATLAB sum(A) sums along first non-singleton dim (columns for 2D). "
            "np.sum(A) sums everything (no axis). Use axis=0 for column sums."
        ],
        "severity": "major",
    },
    "prod": {
        "python_import": "import numpy as np",
        "python_call": "np.prod(a, axis=None)",
        "param_map": {"dim": "axis"},
        "return_diff": "Equivalent but default axis differs.",
        "gotchas": ["Same default-axis caveat as sum()."],
        "severity": "major",
    },
    "mean": {
        "python_import": "import numpy as np",
        "python_call": "np.mean(a, axis=None)",
        "param_map": {"dim": "axis"},
        "return_diff": "Equivalent but default axis differs.",
        "gotchas": ["Same default-axis caveat as sum()."],
        "severity": "major",
    },
    "std": {
        "python_import": "import numpy as np",
        "python_call": "np.std(a, axis=None, ddof=1)",
        "param_map": {"dim": "axis", "flag": "ddof"},
        "return_diff": "MATLAB default is N-1 normalisation; NumPy default is N (ddof=0).",
        "gotchas": [
            "MATLAB std(x) uses ddof=1 (sample std). NumPy default is ddof=0. "
            "Pass ddof=1 to match MATLAB."
        ],
        "severity": "major",
    },
    "var": {
        "python_import": "import numpy as np",
        "python_call": "np.var(a, axis=None, ddof=1)",
        "param_map": {"dim": "axis", "flag": "ddof"},
        "return_diff": "Same ddof trap as std.",
        "gotchas": ["Pass ddof=1 to match MATLAB default."],
        "severity": "major",
    },
    "median": {
        "python_import": "import numpy as np",
        "python_call": "np.median(a, axis=None)",
        "param_map": {"dim": "axis"},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },
    "cumsum": {
        "python_import": "import numpy as np",
        "python_call": "np.cumsum(a, axis=None)",
        "param_map": {"dim": "axis"},
        "return_diff": "Default axis differs.",
        "gotchas": ["Explicitly pass axis when translating."],
        "severity": "major",
    },
    "cumprod": {
        "python_import": "import numpy as np",
        "python_call": "np.cumprod(a, axis=None)",
        "param_map": {"dim": "axis"},
        "return_diff": "Default axis differs.",
        "gotchas": [],
        "severity": "minor",
    },
    "max": {
        "python_import": "import numpy as np",
        "python_call": "np.max(a, axis=None) / np.maximum(a, b)",
        "param_map": {"dim": "axis"},
        "return_diff": "MATLAB max(A) over matrix returns row vector of column maxima.",
        "gotchas": [
            "DEV-012: MATLAB max(A) returns per-column maxima. "
            "np.max(A) returns global scalar. Use A.max(axis=0) for column maxima. "
            "For element-wise max of two arrays use np.maximum (not np.max)."
        ],
        "severity": "critical",
    },
    "min": {
        "python_import": "import numpy as np",
        "python_call": "np.min(a, axis=None) / np.minimum(a, b)",
        "param_map": {"dim": "axis"},
        "return_diff": "Same per-column caveat as max.",
        "gotchas": ["DEV-012: see max -- same axis trap and element-wise via np.minimum."],
        "severity": "critical",
    },

    "any": {
        "python_import": "import numpy as np",
        "python_call": "np.any(a, axis=0)",
        "param_map": {"dim": "axis"},
        "return_diff": "MATLAB any(A) on a matrix returns row vector of per-column results.",
        "gotchas": [
            "Same default-axis trap as max/min/sum. MATLAB any(A) on a matrix "
            "tests each column (dim=1). np.any(A) with no axis tests the entire "
            "array. Use axis=0 to match MATLAB column-wise behaviour."
        ],
        "severity": "major",
    },

    # ------------------------------------------------------------------ #
    # Element-wise math
    # ------------------------------------------------------------------ #
    "ceil":  {"python_import": "import numpy as np", "python_call": "np.ceil(x)",  "param_map": {}, "return_diff": "Identical.", "gotchas": [], "severity": "minor"},
    "floor": {"python_import": "import numpy as np", "python_call": "np.floor(x)", "param_map": {}, "return_diff": "Identical.", "gotchas": [], "severity": "minor"},
    "round": {"python_import": "import numpy as np", "python_call": "np.round(x)", "param_map": {}, "return_diff": "Half-to-even vs half-away-from-zero can differ.", "gotchas": ["MATLAB rounds half away from zero; NumPy uses banker's rounding."], "severity": "major"},
    "fix":   {"python_import": "import numpy as np", "python_call": "np.fix(x)",   "param_map": {}, "return_diff": "Identical (truncate toward zero).", "gotchas": [], "severity": "minor"},
    "mod":   {"python_import": "import numpy as np", "python_call": "np.mod(x, y)", "param_map": {}, "return_diff": "Identical for positive y.", "gotchas": ["Both MATLAB mod and np.mod follow floor division; agree with each other."], "severity": "minor"},
    "rem":   {"python_import": "import numpy as np", "python_call": "np.remainder(x, y)  # differs from mod for negative inputs", "param_map": {}, "return_diff": "Differs from MATLAB rem for negative inputs.", "gotchas": ["MATLAB rem truncates toward zero; np.remainder floors. Use np.fmod for truncated remainder."], "severity": "major"},
    "abs":   {"python_import": "import numpy as np", "python_call": "np.abs(x)",   "param_map": {}, "return_diff": "Identical.", "gotchas": [], "severity": "minor"},
    "sign":  {"python_import": "import numpy as np", "python_call": "np.sign(x)",  "param_map": {}, "return_diff": "Identical for real inputs.", "gotchas": ["MATLAB sign of complex returns x/|x|; NumPy returns 0, +-1 only."], "severity": "minor"},

    # ------------------------------------------------------------------ #
    # Shape / size introspection
    # ------------------------------------------------------------------ #
    "size": {
        "python_import": "",
        "python_call": "a.shape  # or a.shape[dim-1] for MATLAB's size(A, dim)",
        "param_map": {"dim": "axis"},
        "return_diff": "MATLAB size returns 2D even for vectors. NumPy shape reflects true ndim.",
        "gotchas": [
            "DEV-015: MATLAB vectors are always at least 2D (1xN or Nx1). "
            "NumPy 1D arrays have shape (N,). size() translations should usually "
            "use .shape directly, not a wrapper that forces 2D."
        ],
        "severity": "critical",
    },
    "length": {
        "python_import": "",
        "python_call": "max(a.shape)",
        "param_map": {},
        "return_diff": "MATLAB length returns max of size; Python len() on 2D returns first dim.",
        "gotchas": [
            "Do NOT translate MATLAB length(A) to Python len(A). len(A) returns the "
            "first-axis size. Use max(A.shape) (or A.size for element count)."
        ],
        "severity": "major",
    },
    "numel": {
        "python_import": "",
        "python_call": "a.size",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },
    "ndims": {
        "python_import": "",
        "python_call": "a.ndim",
        "param_map": {},
        "return_diff": "MATLAB min ndims is 2; NumPy can be 1.",
        "gotchas": [],
        "severity": "minor",
    },
    "isempty": {
        "python_import": "",
        "python_call": "a.size == 0",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },
    "isequal": {
        "python_import": "import numpy as np",
        "python_call": "np.array_equal(a, b)",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": ["For float comparisons prefer np.allclose."],
        "severity": "minor",
    },

    # ------------------------------------------------------------------ #
    # Grid / indexing helpers
    # ------------------------------------------------------------------ #
    "meshgrid": {
        "python_import": "import numpy as np",
        "python_call": "X, Y = np.meshgrid(x, y)",
        "param_map": {},
        "return_diff": "Equivalent, but numpy also offers indexing='ij'.",
        "gotchas": [
            "np.meshgrid default is indexing='xy' (matches MATLAB). "
            "Watch for code that assumes MATLAB meshgrid shape if indexing='ij' is used."
        ],
        "severity": "major",
    },
    "ndgrid": {
        "python_import": "import numpy as np",
        "python_call": "X, Y = np.meshgrid(x, y, indexing='ij')",
        "param_map": {},
        "return_diff": "Equivalent with indexing='ij'.",
        "gotchas": ["Pass indexing='ij' to mimic MATLAB ndgrid."],
        "severity": "major",
    },
    "sub2ind": {
        "python_import": "import numpy as np",
        "python_call": "np.ravel_multi_index((rows-1, cols-1), shape, order='F')",
        "param_map": {},
        "return_diff": "MATLAB returns 1-based linear indices (col-major).",
        "gotchas": [
            "DEV-010: MATLAB linear indexing is column-major and 1-based. "
            "Use order='F' and subtract 1 from MATLAB subscripts, add 1 to output if needed."
        ],
        "severity": "critical",
    },
    "ind2sub": {
        "python_import": "import numpy as np",
        "python_call": "rows, cols = np.unravel_index(ind-1, shape, order='F')",
        "param_map": {},
        "return_diff": "Index base and memory order conversion required.",
        "gotchas": ["DEV-010: subtract 1 from linear indices; add 1 to output subscripts if needed."],
        "severity": "critical",
    },

    # ------------------------------------------------------------------ #
    # Sorting / set operations
    # ------------------------------------------------------------------ #
    "sort": {
        "python_import": "import numpy as np",
        "python_call": "np.sort(a, axis=0)",
        "param_map": {"dim": "axis"},
        "return_diff": "Default axis differs.",
        "gotchas": [
            "DEV-011: MATLAB sort(A) sorts each column (dim=1). np.sort(A) sorts "
            "each row (axis=-1 default). Pass axis=0 to match."
        ],
        "severity": "critical",
    },
    "sortrows": {
        "python_import": "import numpy as np",
        "python_call": "a[np.argsort(a[:, col])]",
        "param_map": {},
        "return_diff": "No direct equivalent in NumPy.",
        "gotchas": ["Use np.lexsort for multi-column sort, with keys reversed."],
        "severity": "major",
    },
    "unique": {
        "python_import": "import numpy as np",
        "python_call": "np.unique(a, return_index=False, return_inverse=False)",
        "param_map": {},
        "return_diff": "MATLAB returns indices as 1-based.",
        "gotchas": ["Adjust returned indices if MATLAB code uses them directly."],
        "severity": "major",
    },
    "union": {
        "python_import": "import numpy as np",
        "python_call": "np.union1d(a, b)",
        "param_map": {},
        "return_diff": "Equivalent for flat arrays.",
        "gotchas": [],
        "severity": "minor",
    },
    "intersect": {
        "python_import": "import numpy as np",
        "python_call": "np.intersect1d(a, b)",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },
    "setdiff": {
        "python_import": "import numpy as np",
        "python_call": "np.setdiff1d(a, b)",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },
    "ismember": {
        "python_import": "import numpy as np",
        "python_call": "np.isin(a, b)",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },
    "find": {
        "python_import": "import numpy as np",
        "python_call": "np.nonzero(cond)  # or np.flatnonzero(cond) for linear indices",
        "param_map": {},
        "return_diff": "MATLAB returns 1-based linear indices; NumPy returns 0-based tuple of arrays.",
        "gotchas": [
            "DEV-009: MATLAB find() -> 1-based linear indices. "
            "np.nonzero() -> tuple (rows, cols) of 0-based index arrays. "
            "Boolean indexing A[A > 0] is often the cleanest substitute."
        ],
        "severity": "critical",
    },

    # ------------------------------------------------------------------ #
    # Vector products
    # ------------------------------------------------------------------ #
    "cross": {
        "python_import": "import numpy as np",
        "python_call": "np.cross(a, b)",
        "param_map": {},
        "return_diff": "Equivalent.",
        "gotchas": [],
        "severity": "minor",
    },
    "dot": {
        "python_import": "import numpy as np",
        "python_call": "np.dot(a, b)",
        "param_map": {},
        "return_diff": "MATLAB dot defaults to column-wise for matrices; NumPy sums all if 1D.",
        "gotchas": ["For batch dot products use np.sum(a*b, axis=0) to match MATLAB dot on matrices."],
        "severity": "major",
    },

    # ------------------------------------------------------------------ #
    # Cell / struct / string
    # ------------------------------------------------------------------ #
    "cell2mat": {"python_import": "import numpy as np", "python_call": "np.block(cell) / np.array(cell)", "param_map": {}, "return_diff": "Python lists of arrays are already close.", "gotchas": [], "severity": "minor"},
    "num2cell": {"python_import": "", "python_call": "[x for x in a]  # or a.tolist()", "param_map": {}, "return_diff": "No true cell type in Python.", "gotchas": [], "severity": "minor"},
    "mat2cell": {"python_import": "import numpy as np", "python_call": "[a[i:j] for ...]  # manual split", "param_map": {}, "return_diff": "No cell type; use list of ndarrays.", "gotchas": [], "severity": "minor"},
    "num2str":  {"python_import": "", "python_call": "str(x)  # or f'{x:.4g}'", "param_map": {}, "return_diff": "Formatting may differ.", "gotchas": [], "severity": "minor"},
    "str2num":  {"python_import": "import numpy as np", "python_call": "np.fromstring(s, sep=' ')  # only simple cases; avoid eval", "param_map": {}, "return_diff": "MATLAB str2num uses eval -- dangerous.", "gotchas": ["Do NOT translate to Python eval(). Use ast.literal_eval or np.fromstring."], "severity": "major"},
    "str2double": {"python_import": "", "python_call": "float(s)", "param_map": {}, "return_diff": "MATLAB returns NaN on failure; Python raises ValueError.", "gotchas": ["Wrap in try/except or use pandas.to_numeric(..., errors='coerce')."], "severity": "major"},

    # ------------------------------------------------------------------ #
    # I/O / printing
    # ------------------------------------------------------------------ #
    "fprintf": {"python_import": "", "python_call": "print(f'...')  # or sys.stdout.write", "param_map": {}, "return_diff": "MATLAB fprintf to fid=1 is stdout.", "gotchas": ["fprintf(fid, ...) with non-1 fid needs an explicit file object."], "severity": "major"},
    "sprintf": {"python_import": "", "python_call": "f'...'  # or '%...' % args", "param_map": {}, "return_diff": "Format specifiers overlap.", "gotchas": ["%d, %f, %e work identically; %g differs subtly."], "severity": "minor"},
    "disp":    {"python_import": "", "python_call": "print(x)", "param_map": {}, "return_diff": "Identical for most purposes.", "gotchas": [], "severity": "minor"},
    "error": {
        "python_import": "",
        "python_call": "raise RuntimeError(message)",
        "param_map": {"msgID": "message"},
        "return_diff": "MATLAB error stops execution with a message. "
                      "Python equivalent is raising RuntimeError (or ValueError as appropriate).",
        "gotchas": [
            "MATLAB error('id', 'msg', args) uses sprintf formatting. "
            "Translate to raise RuntimeError(f'msg') with f-string formatting. "
            "If MATLAB code catches the error by msgID, use a custom exception class."
        ],
        "severity": "minor",
    },
    "warning": {
        "python_import": "import warnings",
        "python_call": "warnings.warn(message)",
        "param_map": {"msgID": "message"},
        "return_diff": "MATLAB warning displays but does not halt. "
                      "Python warnings.warn is equivalent.",
        "gotchas": [
            "MATLAB warning('id', 'msg', args) uses sprintf formatting. "
            "Translate to warnings.warn(f'msg'). "
            "If MATLAB code uses warning('off', 'id'), translate to "
            "warnings.filterwarnings('ignore', ...) with appropriate category."
        ],
        "severity": "minor",
    },

    # ------------------------------------------------------------------ #
    # Regex / string
    # ------------------------------------------------------------------ #
    "regexp": {
        "python_import": "import re",
        "python_call": "re.findall(pattern, string)  # or re.search/finditer as needed",
        "param_map": {},
        "return_diff": "Very different output shapes depending on flags.",
        "gotchas": ["MATLAB regexp has many return-mode flags ('match','tokens','start','split'). Match the specific mode carefully."],
        "severity": "major",
    },
    "regexpi":    {"python_import": "import re", "python_call": "re.findall(pattern, string, flags=re.IGNORECASE)", "param_map": {}, "return_diff": "Same as regexp + ignorecase.", "gotchas": [], "severity": "minor"},
    "strsplit":   {"python_import": "", "python_call": "s.split(delim)", "param_map": {}, "return_diff": "Equivalent.", "gotchas": [], "severity": "minor"},
    "strjoin":    {"python_import": "", "python_call": "delim.join(parts)", "param_map": {}, "return_diff": "Equivalent.", "gotchas": [], "severity": "minor"},
    "contains":   {"python_import": "", "python_call": "needle in haystack", "param_map": {}, "return_diff": "Equivalent for strings.", "gotchas": [], "severity": "minor"},
    "startsWith": {"python_import": "", "python_call": "s.startswith(prefix)", "param_map": {}, "return_diff": "Equivalent.", "gotchas": [], "severity": "minor"},
    "endsWith":   {"python_import": "", "python_call": "s.endswith(suffix)", "param_map": {}, "return_diff": "Equivalent.", "gotchas": [], "severity": "minor"},
    "strtrim":    {"python_import": "", "python_call": "s.strip()", "param_map": {}, "return_diff": "Equivalent.", "gotchas": [], "severity": "minor"},
    "strrep":     {"python_import": "", "python_call": "s.replace(old, new)", "param_map": {}, "return_diff": "Equivalent.", "gotchas": [], "severity": "minor"},
    "lower":      {"python_import": "", "python_call": "s.lower()", "param_map": {}, "return_diff": "Equivalent.", "gotchas": [], "severity": "minor"},
    "upper":      {"python_import": "", "python_call": "s.upper()", "param_map": {}, "return_diff": "Equivalent.", "gotchas": [], "severity": "minor"},

    # ------------------------------------------------------------------ #
    # Higher-order + structs
    # ------------------------------------------------------------------ #
    "accumarray": {
        "python_import": "import numpy as np",
        "python_call": "np.bincount(subs-1, weights=vals, minlength=sz)  # 1D case",
        "param_map": {},
        "return_diff": "No one-shot equivalent for N-D.",
        "gotchas": [
            "Remember MATLAB subs are 1-based. "
            "For the 2D case use scipy.sparse.coo_matrix((vals, (subs[:,0]-1, subs[:,1]-1)), shape=...).toarray()."
        ],
        "severity": "major",
    },
    "arrayfun": {"python_import": "import numpy as np", "python_call": "np.vectorize(f)(a)  # or list-comp for speed", "param_map": {}, "return_diff": "Vectorise or list-comprehend.", "gotchas": ["Prefer true vectorised ops over np.vectorize for speed."], "severity": "minor"},
    "cellfun":   {"python_import": "", "python_call": "[f(x) for x in cell]", "param_map": {}, "return_diff": "Equivalent pattern.", "gotchas": [], "severity": "minor"},
    "structfun": {"python_import": "", "python_call": "{k: f(v) for k, v in obj.__dict__.items()}", "param_map": {}, "return_diff": "No direct struct type.", "gotchas": [], "severity": "minor"},
    "fieldnames": {"python_import": "", "python_call": "list(d.keys())  # or list(obj.__dict__.keys())", "param_map": {}, "return_diff": "Use dict or dataclass.", "gotchas": [], "severity": "minor"},
    "isfield":    {"python_import": "", "python_call": "'name' in d", "param_map": {}, "return_diff": "Equivalent.", "gotchas": [], "severity": "minor"},
    "rmfield":    {"python_import": "", "python_call": "d.pop('name', None)", "param_map": {}, "return_diff": "In-place vs returning a new dict.", "gotchas": ["MATLAB rmfield returns a modified struct; dict.pop mutates."], "severity": "minor"},
    "struct":     {"python_import": "", "python_call": "dict(k1=v1, k2=v2)  # or a dataclass", "param_map": {}, "return_diff": "Use dicts or dataclasses.", "gotchas": [], "severity": "minor"},

    # ------------------------------------------------------------------ #
    # Tests & complex
    # ------------------------------------------------------------------ #
    "isnan":   {"python_import": "import numpy as np", "python_call": "np.isnan(x)",   "param_map": {}, "return_diff": "Equivalent.", "gotchas": [], "severity": "minor"},
    "isinf":   {"python_import": "import numpy as np", "python_call": "np.isinf(x)",   "param_map": {}, "return_diff": "Equivalent.", "gotchas": [], "severity": "minor"},
    "isfinite":{"python_import": "import numpy as np", "python_call": "np.isfinite(x)","param_map": {}, "return_diff": "Equivalent.", "gotchas": [], "severity": "minor"},
    "isreal":  {"python_import": "import numpy as np", "python_call": "np.isreal(x).all()", "param_map": {}, "return_diff": "Equivalent for array-wide test.", "gotchas": [], "severity": "minor"},
    "real":    {"python_import": "import numpy as np", "python_call": "np.real(x)",    "param_map": {}, "return_diff": "Equivalent.", "gotchas": [], "severity": "minor"},
    "imag":    {"python_import": "import numpy as np", "python_call": "np.imag(x)",    "param_map": {}, "return_diff": "Equivalent.", "gotchas": [], "severity": "minor"},
    "conj":    {"python_import": "import numpy as np", "python_call": "np.conj(x)",    "param_map": {}, "return_diff": "Equivalent.", "gotchas": [], "severity": "minor"},
    "angle":   {"python_import": "import numpy as np", "python_call": "np.angle(x)",   "param_map": {}, "return_diff": "Equivalent.", "gotchas": [], "severity": "minor"},
    "unwrap":  {"python_import": "import numpy as np", "python_call": "np.unwrap(p)",  "param_map": {}, "return_diff": "Equivalent.", "gotchas": [], "severity": "minor"},

    # ------------------------------------------------------------------ #
    # File I/O
    # ------------------------------------------------------------------ #
    "load": {
        "python_import": "import numpy as np  # or scipy.io.loadmat for .mat",
        "python_call": "np.loadtxt(path) / scipy.io.loadmat(path)",
        "param_map": {},
        "return_diff": "MATLAB auto-detects .mat/.txt. Python needs explicit loader.",
        "gotchas": [
            "For .mat files use scipy.io.loadmat; it returns a dict and "
            "wraps arrays in extra dims. Use squeeze_me=True, struct_as_record=False."
        ],
        "severity": "major",
    },
    "save": {
        "python_import": "import numpy as np  # or scipy.io.savemat",
        "python_call": "np.savetxt(path, a) / scipy.io.savemat(path, mdict)",
        "param_map": {},
        "return_diff": "MATLAB save is polymorphic; Python needs explicit format.",
        "gotchas": [],
        "severity": "major",
    },
}
