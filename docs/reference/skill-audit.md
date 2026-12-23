# Inspect agent instructions

Run `pharaohs audit-skill PATH` on a skill directory or an instructions file. The scanner reads UTF-8 locally and reports rule IDs, severity, paths, and one-based character positions. It examines skill and rule text, plugin manifests, and hook scripts. It reports fixed descriptions so a matching line containing credentials stays out of the report. Structured JSON is available with `--json`.

A justified exception uses an exact relative path, rule and line number. Pass the JSON file with `--allowlist FILE`. Suppressed findings and their reasons remain visible in JSON. A match refers to the current contents at that location. Review exceptions after editing files.

Exit 0 means the scan completed with no unsuppressed findings. Exit 1 means the scan completed with findings. Exit 2 means an argument, configuration or input error. Directory traversal skips vendored and generated folders. Explicit files can have any extension. Local files larger than 1 MiB or invalid UTF-8 fail the scan.

The held-out corpus budget is zero flagged documents among the 20 benign examples. This measures behavior on that named corpus. The scanner uses static text rules and cannot establish that arbitrary instructions or code are safe.
