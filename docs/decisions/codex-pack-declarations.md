# Pack declarations and distribution

2026-12-17. Pack declarations are local to a pack. Each rule refers to statements in its own validated document. Signals identify their pack and its declaration IDs. The Phase 0 plan assigns the global declaration registry to Phase 2. Assigning global meanings to future IDs would exceed the approved lane.

A packaged JSON resource provides the exact shipped packs inside the installed wheel. Repository copies in `packs/rules/` provide standalone installation files. Tests check that the copies agree. This uses the existing package-data rule and preserves the dependency-free install.
