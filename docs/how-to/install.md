# Install locally

From a trusted checkout with Python 3.11 or later, install the pinned build backend with `python -m pip install --require-hashes -r requirements/dev.txt`. Run `python tools/build_distribution.py --output dist` to build a wheel twice in clean directories and produce a single-file zipapp.

Pass the resulting wheel filename to `python -m pip install --no-deps WHEEL` or `pipx install WHEEL`. Run `pharaohs selftest --json` in the installed environment. For the archive use `python dist/pharaohs.pyz selftest --json`. Catalog commands require a project containing skills. Built-in rules ship inside both distributions.

Run `python tools/distribution_smoke.py dist` from a Python environment with uv and pipx 1.21 or later to test each distribution in temporary directories with package indexes disabled.
