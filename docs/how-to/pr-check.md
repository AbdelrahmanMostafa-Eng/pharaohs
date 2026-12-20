# Review pull requests with SARIF

After the checker is on the protected base branch, copy `pr-check.example.yml` into `.github/workflows/` and enable code scanning for the repository. The example installs the checker from the base commit and reads the proposed checkout as input. The runner uses an isolated Python import path. Findings cause a failed check after the upload step. An incomplete scan fails before upload.

For a local rehearsal, install the trusted checkout in a virtual environment and run `python tools/pr_check.py CANDIDATE OUTPUT`. The output directory must be outside the candidate tree. Exit 0 means clean, 1 means findings and 2 means incomplete. Only the GitHub runner uploads results.

The CLI accepts `--format sarif` for scan and audit-skill. SARIF locations use one-based lines and columns. Reports include fixed descriptions rather than the matching source line. [GitHub code scanning format](https://docs.github.com/en/code-security/reference/code-scanning/sarif-files/sarif-support).
