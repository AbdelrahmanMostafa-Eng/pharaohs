# Decision explanations

Use `pharaohs assess --explain "Review the release notes"` for the classification, the signals that determine the level, and the reason for requiring confirmation. Each signal carries its original character offsets. Use `--trace-json` to receive the versioned trace. The original `--explain` flag keeps its human-readable output.

Use `pharaohs route "Review the release notes" --explain` for the ranked shortlist. The trace shows the score and the selection or rejection reason. Add `--json` for the task and effective risk, mismatches and each candidate's scoring evidence.

Use `pharaohs explain baseline.read` to look up a built-in signal. The same command accepts skill IDs, project signal IDs and pack declarations such as `payments:D01`. An unqualified declaration is accepted when unique. The response identifies the supporting document. Exit 0 indicates a match and exit 1 an unknown or ambiguous ID. Argument parsing errors return 2.
