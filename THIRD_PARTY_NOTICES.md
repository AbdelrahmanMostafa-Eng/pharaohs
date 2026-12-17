# Third-party notices

Pharaohs has no runtime dependencies. This repository includes the following material from other projects, each
under its own license.

## JSON Canonicalization Scheme test data

- **Files:** `hieroglyphics/ledger/jcs-vectors/input/*.json`, `hieroglyphics/ledger/jcs-vectors/output/*.json`
- **Source:** <https://github.com/cyberphone/json-canonicalization>, `testdata/`, commit
  `32a48195b9b20fe67b1795e39e4509f14d860b45`
- **Copyright:** 2018 Anders Rundgren
- **License:** Apache License 2.0; the full text is in `hieroglyphics/ledger/jcs-vectors/LICENSE`. The files are
  unmodified.

## RFC 8785 number samples

- **File:** `hieroglyphics/ledger/jcs-vectors/numbers.json`
- **Source:** RFC 8785, *JSON Canonicalization Scheme (JCS)*, Appendix B, <https://www.rfc-editor.org/rfc/rfc8785>
- **Copyright:** IETF Trust and the persons identified as the document authors. The table's values are transcribed
  as data; RFC 8785 is an Informational RFC published under the IETF Trust's Legal Provisions.

## Ideas credited, no material copied

The canon skills (`hieroglyphics/canon/canon.json`) and the sprint (`docs/architecture/sprint.md`) were written in this
project's own words. Their shape owes ideas to three MIT-licensed projects, read at the commits below. No text, code
or file from them is included here, and the sub-licensed parts of each (listed in
`docs/plans/pharaohs-v1-research.md`) were not opened by the author of the canon.

| Project | Commit | License | Ideas taken |
|---|---|---|---|
| obra/superpowers | `22f0b463e7a5` | MIT, Copyright (c) 2025 Jesse Vincent | testing skills by whether agents find and follow them; subagent execution with a spec review before a quality review |
| affaan-m/ECC | `4adeee6732a1` | MIT, Copyright (c) 2026 Affaan Mustafa | capability statements instead of marketing tiers; security review of agent configuration |
| garrytan/gstack | `f87d5e6dca13` | MIT, Copyright (c) 2026 Garry Tan | a sprint in which each stage consumes the previous stage's artifact; a graded design audit that looks for generic output; canary and retro stages |
