"""Pytest configuration for SciShift."""

import sys
from pathlib import Path

# Ensure the repo root is on sys.path so `import engine` works.
_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "integration: real-API tests (require ANTHROPIC_API_KEY).",
    )
