# SciShift Engine

LLM-powered scientific MATLAB-to-Python conversion. Catches silent
numerical deviations that generic syntactic converters miss --
eigenvalue ordering, FFT normalisation, reshape order, matrix-divide
semantics, copy-vs-reference, and statistical-default mismatches.

This repository is the open-source core. A more comprehensive
version with extended toolbox coverage is maintained separately.

## What's in this repo

- 5-stage conversion pipeline: analyse, prompt-assemble, convert
  (Anthropic API), validate, changelog
- Core MATLAB -> NumPy/SciPy mapping (~140 functions)
- Sample mappings for Signal Processing, Optimization, Statistics,
  and Curve Fitting toolboxes
- Templated system-prompt structure
- Sample deviation database (5 representative entries)
- Six worked example MATLAB scripts with expected behaviour
- Unit-test suite (mocked API)

## Quick start

```bash
cd engine
pip install -r requirements.txt
export ANTHROPIC_API_KEY="<your-api-key>"
python -m engine.cli input.m -o output.py
```

See [`engine/README.md`](engine/README.md) for architecture, CLI
flags, exit codes, and limitations.

## Licence

[MIT](LICENSE). MATLAB is a registered trademark of The MathWorks, Inc.
