# Pharaohs threat model

Pharaohs reads tasks, policies, instructions and skill metadata. Reviewers should run a trusted installation and treat the candidate checkout as data. The Python interpreter, OS, build backend, runner and reviewer are trusted.

| Threat | Control | Residual risk |
| --- | --- | --- |
| A task obscures a consequential action | The built-in assessment supplies a floor. Confirmations and regression scenarios cover known cases. | Unrecognized wording and ambiguous intent still require human review. |
| A contributor weakens a policy or removes a pack | Policy previews expose level, confirmation and control changes. Every pack must pass embedded examples. | A writer can remove project-specific protections or replace their tests. |
| A pack contains executable instructions | Data-only local formats, literal or glob matching and schema checks | A misleading pattern or statement can produce misleading advice. |
| A skill carries hidden instructions | Static audit checks text and manifests. Exact-line exceptions require justification. | Indirect runtime behavior can escape inspection. A stale exception may suppress a new finding. |
| A cache or catalog is replaced | Hash-based invalidation and a cache bypass. The PR check reads candidate files using trusted checker code. | A local writer can replace the cache and its digest. |
| A scan handles sensitive information | Fixed finding descriptions and local execution | Paths and assessment excerpts can reveal context when a user shares reports. |
| An input exhausts resources | Assessment size bound and scanner document limit | Large directories and catalogs still cost time and memory. |
| A released artifact is modified | Independent wheel builds, SHA-256 comparison and a prepared provenance workflow | Build reproducibility alone cannot establish who authorized the source. |

Use the [security reporting process](../../SECURITY.md) to report suspected defects privately.
