# SciShift Engine

LLM-powered scientific MATLAB-to-Python conversion.

## Background

Scientific computing is migrating from MATLAB to Python. Generic LLM-based converters reproduce syntax but routinely change behaviour: eigenvalues come back in a different order, FFTs use different normalisation conventions, `reshape` swaps row-major and column-major, slicing returns views instead of copies. The translated code runs. The numbers it produces are silently different from the original. For published research, that is a reproducibility problem.

SciShift is a five-stage conversion pipeline that uses Claude as the translation backbone, a toolbox-aware prompt builder, and a static validator to catch this class of deviation before it ships. Every conversion produces a Python file and a changelog of every gotcha caught and how it was handled.

This repository is the open-source core. A more comprehensive version with extended toolbox coverage and a larger deviation database is maintained separately.

## Architecture

```
engine/
├── core/
│   ├── converter.py       <- Pipeline: analyse -> prompt -> API -> validate
│   ├── analyser.py        <- Detect toolboxes, flag unmapped functions
│   ├── prompt_builder.py  <- Assemble system prompt with relevant mappings
│   ├── validator.py       <- Static analysis (syntax, imports, indexing)
│   └── changelog.py       <- Format the gotcha report
├── mappings/              <- MATLAB -> NumPy/SciPy/scipy.signal/etc.
├── prompt_templates/
│   └── conversion_prompt.md   <- Templated example (full prompt private)
├── research/
│   └── deviations.json        <- Sample entries (full database private)
├── cli.py
└── requirements.txt
```

## Installation

```bash
cd engine
pip install -r requirements.txt
```

Requires Python 3.10+.

## Usage

```bash
export ANTHROPIC_API_KEY="<your-api-key>"

# Analyse only (no API call)
python -m engine.cli input.m --analyse-only

# Convert a file
python -m engine.cli input.m -o output.py

# Convert a directory
python -m engine.cli ./matlab_src/ -o ./python_src/

# Score a conversion
python -m engine.cli input.m --score
```

### CLI options

| Flag | Description |
|------|-------------|
| `-o, --output` | Output file or directory |
| `--analyse-only` | Run analyser only, skip conversion |
| `--model` | Anthropic model ID (default: `claude-sonnet-4-6`) |
| `--context` | Free-form context appended to the user prompt |
| `-v, --verbose` | Detailed per-file progress |
| `--score` | Print conversion quality score per file |

### Exit codes

| Code | Meaning |
|------|---------|
| 0 | All files converted successfully |
| 1 | Some files failed, some succeeded |
| 2 | Fatal error (no files converted, missing API key, bad input) |

## Toolbox coverage in this repository

| Toolbox | Python target | Mappings in this repo |
|---------|---------------|----------------------|
| Core MATLAB | NumPy, SciPy | ~144 |
| Signal Processing | scipy.signal | 5 (sample) |
| Statistics | scipy.stats, statsmodels | 5 (sample) |
| Optimization | scipy.optimize | 3 (sample) |
| Curve Fitting | lmfit, scipy.optimize | 3 (sample) |

Functions from unmapped toolboxes (EasySpin, Simulink, Image Processing, custom toolboxes, etc.) are preserved as commented pseudocode with context annotations. They never block conversion and are never hallucinated.

## Running tests

```bash
pytest tests/ -v
```

Unit tests for the analyser, validator, and converter (mocked API).

## Limitations

- Per-file cap: 1,000 lines. Larger files must be split.
- Static validation only -- does not execute converted code or compare numerical output between MATLAB and Python.
- Requires an Anthropic API key.

## Licence

[MIT](../LICENSE). MATLAB is a registered trademark of The MathWorks, Inc.
