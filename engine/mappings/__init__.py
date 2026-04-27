"""Toolbox mapping registry.

Exactly five mapping modules, each contributing FUNCTION_NAMES (fast
containment test) and MAPPINGS (dict of per-function metadata).
"""

from engine.mappings import (
    core_matlab,
    signal,
    optimization,
    statistics,
    curve_fitting,
)

TOOLBOXES = {
    "core_matlab": core_matlab,
    "signal": signal,
    "optimization": optimization,
    "statistics": statistics,
    "curve_fitting": curve_fitting,
}


def all_function_names() -> dict:
    """Return a map of toolbox name -> FUNCTION_NAMES set."""
    return {name: mod.FUNCTION_NAMES for name, mod in TOOLBOXES.items()}


def lookup(matlab_name: str):
    """Return (toolbox_name, mapping_entry) for matlab_name, or (None, None)."""
    for toolbox_name, mod in TOOLBOXES.items():
        if matlab_name in mod.MAPPINGS:
            return toolbox_name, mod.MAPPINGS[matlab_name]
    return None, None
