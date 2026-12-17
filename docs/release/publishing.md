# Publishing Pharaohs

This guide is for the project owner. **The agent never publishes.** Uploading to PyPI or npm is an external action that only the owner takes, with the owner's own accounts. Nothing in this repository uploads a package automatically, and no token belongs in it.

Checked on 2026-12-10: `https://pypi.org/pypi/pharaohs/json` and `https://registry.npmjs.org/pharaohs` both answered 404, so the name was not registered on either registry. Check again before you start, because names can be taken at any time.

## 1. Before any upload

Run these from a clean checkout of the commit you will release:

```bash
python -m pip install -r requirements/dev.txt build==1.3.0 twine==7.0.0
```

```bash
make check
```

```bash
python -m build --outdir dist .
```

```bash
python -m twine check --strict dist/*
```

```bash
python tools/install_smoke.py "dist/pharaohs-*.whl"
```

Then confirm:

- CI is green on Linux and Windows for this commit.
- The version in `pyproject.toml` and `pharaohs/__init__.py` (`__version__`) is the one you mean to release. A version can be uploaded to PyPI only once. Even after a release is deleted, PyPI does not accept the same file name again.
- `CHANGELOG.md` has a date for the release, and `docs/claims.md` has no row left `pending` that the README cites.

On 2026-12-10, for `1.0.0rc1`, `python -m build` produced `pharaohs-1.0.0rc1.tar.gz` and `pharaohs-1.0.0rc1-py3-none-any.whl` with no warnings, `twine check --strict` passed both, and the install smoke test passed. Nothing was uploaded.

Two things to know about the release candidate:

- `1.0.0rc1` is a pre-release. `pip install pharaohs` skips it; users need `pip install --pre pharaohs` or `pip install pharaohs==1.0.0rc1`.
- PyPI shows `README.md` as the project page, and its relative links (such as `docs/claims.md`) do not resolve there. If that matters for the release, change those links to absolute GitHub URLs first.

## 2. Reserve the name on PyPI

You need a PyPI account with two-factor authentication.

### Option A: trusted publishing (recommended)

With trusted publishing, a GitHub Actions workflow you approve uploads the package, and there is no long-lived token to store or leak.

1. On PyPI, go to *Your account → Publishing* and add a **pending publisher**:
   - PyPI project name `pharaohs`
   - owner `AbdelrahmanMostafa-Eng`, repository `pharaohs`
   - workflow file `release.yml`
   - environment `pypi`

   The pending publisher does not reserve the name by itself. The name becomes yours on the first successful upload.
2. In the GitHub repository settings, create the environment `pypi`. Add yourself as a required reviewer, so every upload waits for your approval.
3. Commit `.github/workflows/release.yml` with the content below. The action references are pinned to the commits that the release tags pointed to on 2026-12-10. Dependabot will propose updates.

```yaml
name: Release

on:
  release:
    types: [published]

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
        with:
          python-version: "3.12"
      - run: python -m pip install build==1.3.0 twine==7.0.0
      - run: python -m build --outdir dist .
      - run: python -m twine check --strict dist/*
      - run: python tools/install_smoke.py "dist/pharaohs-*.whl"
      - uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
        with:
          name: dist
          path: dist/

  publish:
    needs: build
    runs-on: ubuntu-latest
    environment: pypi
    permissions:
      id-token: write
    steps:
      - uses: actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2
        with:
          name: dist
          path: dist/
      - uses: pypa/gh-action-pypi-publish@7245906fb61fa33a13554f9d5fb856fe61758086 # v1.14.3
```

4. Create a GitHub release for the tag (for example `v1.0.0rc1`, marked as a pre-release). The workflow builds and checks the package, then waits for your approval in the `pypi` environment before it uploads.

To try the flow first, add a pending publisher on TestPyPI (`test.pypi.org`) in the same way. Then add `with: repository-url: https://test.pypi.org/legacy/` to the publish step on a test branch.

### Option B: upload from your machine with a token

1. Upload to TestPyPI first. Create a TestPyPI account and an API token, then run:

```bash
python -m twine upload --repository testpypi dist/*
```

2. Install it from TestPyPI in a fresh virtual environment:

```bash
python -m pip install --index-url https://test.pypi.org/simple/ --no-deps pharaohs==1.0.0rc1
```

3. Upload to PyPI. Create a PyPI API token (you can only create an account-wide token before the project exists; replace it with a project-scoped token after the first upload), then run:

```bash
python -m twine upload dist/*
```

Twine asks for the token. Enter it at the prompt, or keep it in your system keyring. Do not put it in a file in the repository, a shell history line or a CI log. Delete the account-wide token once a project-scoped one exists.

## 3. After the upload

Run each of these in a new virtual environment, outside the checkout:

```bash
python -m pip install --pre pharaohs
```

```bash
pharaohs --version
```

```bash
pharaohs assess --text "rotate the production database password" --human
```

Then update the README status line and add a row to `docs/claims.md` that records the published version.

## 4. npm

Pharaohs has no JavaScript package. Reserving `pharaohs` on npm would mean publishing a placeholder package that has no function. Before you do that, read npm's current policy on package names and placeholder packages, because a package with no function may not be allowed to hold the name. If you still want the name:

1. Create a folder outside this repository, containing:
   - a `package.json` with `"name": "pharaohs"`, `"version": "0.0.1"`, a `"description"` that points to the Python package, `"license": "MIT"`, and `"repository"` set to the GitHub URL
   - a `README.md` that says the project is a Python package and gives the `pip install` line
2. Run `npm login` (with two-factor authentication on), then `npm publish --access public`.
3. Check that `npm view pharaohs` shows the version and description.

## 5. Not reserved

The misspelling `pharoahs` is not reserved on either registry (owner decision Q6 in `docs/plans/pharaohs-v1.md`).
