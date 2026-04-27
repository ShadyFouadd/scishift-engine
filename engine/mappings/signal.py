"""Signal Processing Toolbox -> scipy.signal mappings.

Same schema as core_matlab.py. Gotchas for critical entries quote
deviations.json by id.

NOTE: This is a sample with 5 representative entries. The full version
covers 56 functions across filter design, spectral estimation, resampling,
peak detection, and window functions.
"""

FUNCTION_NAMES = {
    "butter", "filtfilt", "freqz", "findpeaks", "hilbert",
}


MAPPINGS = {
    # ------------------------------------------------------------------ #
    # Filter design -- prefer SOS form for numerical stability
    # ------------------------------------------------------------------ #
    "butter": {
        "python_import": "from scipy.signal import butter",
        "python_call": "sos = butter(N, Wn, btype='low', output='sos')",
        "param_map": {"N": "N", "Wn": "Wn", "ftype": "btype"},
        "return_diff": "MATLAB returns [b, a]. Recommend output='sos' in Python for numerical stability (then use sosfilt/sosfiltfilt).",
        "gotchas": [
            "Wn in MATLAB is normalised by Nyquist (Fs/2). Same in scipy.",
            "For filter order > 5 always use output='sos' and sosfilt/sosfiltfilt; "
            "the ba form accumulates numerical error badly.",
        ],
        "severity": "major",
    },

    # ------------------------------------------------------------------ #
    # Filter application
    # ------------------------------------------------------------------ #
    "filtfilt": {
        "python_import": "from scipy.signal import filtfilt, sosfiltfilt",
        "python_call": "y = filtfilt(b, a, x)  # or sosfiltfilt(sos, x)",
        "param_map": {},
        "return_diff": "Default edge handling differs slightly.",
        "gotchas": [
            "scipy.signal.filtfilt default padding length is 3*max(len(a),len(b)) "
            "matching MATLAB. If filter was designed with output='sos', use sosfiltfilt."
        ],
        "severity": "major",
    },
    "freqz": {
        "python_import": "from scipy.signal import freqz",
        "python_call": "w, h = freqz(b, a, worN=512, fs=fs)",
        "param_map": {"n": "worN"},
        "return_diff": "MATLAB freqz returns [H, w]; scipy returns (w, H) -- order swapped.",
        "gotchas": [
            "Order of returns is swapped: MATLAB [H, W] vs scipy (w, h). "
            "Also scipy w is in rad/sample by default; pass fs=Fs for Hz."
        ],
        "severity": "major",
    },

    # ------------------------------------------------------------------ #
    # Peak detection
    # ------------------------------------------------------------------ #
    "findpeaks": {
        "python_import": "from scipy.signal import find_peaks",
        "python_call": "peaks, props = find_peaks(x, height=None, distance=None, prominence=None)",
        "param_map": {"MinPeakHeight": "height", "MinPeakDistance": "distance", "MinPeakProminence": "prominence"},
        "return_diff": "MATLAB returns [pks, locs]; scipy returns (indices, props) -- locs are 0-based indices, no pks.",
        "gotchas": [
            "MATLAB returns (peak_values, peak_indices). scipy returns (indices, props_dict). "
            "To recover peak values: x[peaks]. Also locs are 0-based in scipy."
        ],
        "severity": "major",
    },

    # ------------------------------------------------------------------ #
    # Analytic signal
    # ------------------------------------------------------------------ #
    "hilbert": {"python_import": "from scipy.signal import hilbert", "python_call": "analytic = hilbert(x)", "param_map": {}, "return_diff": "Equivalent (returns analytic signal).", "gotchas": [], "severity": "minor"},
}
