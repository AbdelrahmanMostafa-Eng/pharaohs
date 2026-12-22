# GitHub Copilot claim corrections

No Rosetta capability or level claim was changed. The available evidence verifies Pharaohs' local adapter
behavior, not a Copilot model session. The matrix row therefore remains `documented`, level 3, and its existing
generated reason remains accurate: no clean-session test has passed.

The generated matrix and harness checklist were not edited by hand. No passing evidence was placed at
`reports/rosetta/copilot/result.json`, so the generator has no basis to flip the badge.

One implementation limit is documented separately: Copilot's official reference says command-hook timeouts fail
open. The existing level-3 wording describes the shipped pre-tool hook's ability to block when it executes; it
must not be read as a guarantee against timeouts or as proof that every listed Copilot surface loads the hook.
