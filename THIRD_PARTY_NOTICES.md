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

## Website (`site/`)

The website is a separate Node project. It is not part of the Python package and adds no runtime dependency to it.

### Fonts, SIL Open Font License 1.1

The site serves WOFF2 subsets that `site/scripts/make_fonts.py` builds with fontTools from the official google/fonts sources (`ofl/newsreader`, `ofl/geist`, `ofl/geistmono` at commit `f8656d9819bfc7754f09a597410c58825a5efcfc`). The same script writes the static TTF instances the OG image renderer uses at build time.
The license file of each family ships next to the fonts as `site/public/fonts/OFL-*.txt`, with copies in `site/src/og/`.
None of the three license files declares a Reserved Font Name, so the subsets keep the family names.

| Font | Source | Copyright, as in the family's license |
|---|---|---|
| Newsreader (variable weight 400–600, optical size 48; roman and italic) | google/fonts `ofl/newsreader` | Copyright 2020 The Newsreader Project Authors (github.com/productiontype/Newsreader) |
| Geist (variable weight 400–700; roman and italic) | google/fonts `ofl/geist` | Copyright 2024 The Geist Project Authors (github.com/vercel/geist-font) |
| Geist Mono (variable weight 400–600) | google/fonts `ofl/geistmono` | Copyright 2024 The Geist Project Authors (github.com/vercel/geist-font) |
| Noto Sans Egyptian Hieroglyphs (outlines of 13 signs only; the font is not served) | google/fonts `ofl/notosansegyptianhieroglyphs` at the same commit | Copyright 2022 The Noto Project Authors (github.com/notofonts/egyptian-hieroglyphs) |

`site/scripts/make_glyphs.py` extracts the outlines of 13 signs with fontTools into `site/src/data/glyphs.json`, from which the site draws them as inline SVG, and writes `site/public/favicon.svg` from two of them. Its license ships as `site/public/fonts/OFL-NotoSansEgyptianHieroglyphs.txt` and declares no Reserved Font Name.

The site's layout patterns (versions 2 and 3) were studied from three commercial website templates supplied by the owner (Tessera, Ox and Icessia, built on Framer). They were used as design reference only: no code, image, font, logo or text from them is in this repository. `site/DESIGN.md` sections 0 and 0a list what was taken as a pattern.

### Build tools (not shipped to readers)

`site/package-lock.json` pins every package. These are the direct ones:

| Package | Version | License |
|---|---|---|
| astro | 7.4.14 | MIT |
| @astrojs/mdx | 8.1.6 | MIT |
| @astrojs/markdown-remark | 7.3.10 | MIT |
| @astrojs/check | 0.9.12 | MIT |
| @resvg/resvg-js | 2.6.2 | MPL-2.0 (renders the OG PNGs at build time; unmodified) |
| typescript | 6.0.3 | Apache-2.0 |
| playwright | 1.63.0 | Apache-2.0 (tests only) |
| @axe-core/playwright | 4.14.1 | MPL-2.0 (tests only) |
| @types/node | 22.20.8 | MIT |

Astro's build-time SVGO 4.1.0 uses patched selector dependencies through an npm override scoped to SVGO. The lockfile uses `css-select` 7.0.0, `css-what` 8.1.0 and `domutils` 4.1.2. The dependencies process repository SVG files during the build. CI fails on high and critical advisories. [CSS selector advisory](https://github.com/advisories/GHSA-4x64-245j-54h4), [DOM utility advisory](https://github.com/advisories/GHSA-42h4-gpjh-8xhf)

### Engine and verifier copies

`site/api/_engine/` is a byte-for-byte copy of `pharaohs/policy/`, with a SHA-256 manifest. `site/src/vendor/verify.js` is a copy of `hieroglyphics/ledger/verify.js`.
Both are this project's own code, under its license. `tests/test_site_parity.py` fails if either copy differs from its source.

### Egyptological sources

The Method and Credits pages (`site/src/content/method.mdx`, `credits.mdx`) list the museum and university sources the design was meant to check its motifs against.
None could be opened from the build environment: UCL and the British Museum returned 403, the Met and the Brooklyn Museum returned 429, and eScholarship returned empty responses.
So every source is labelled **unverified** on the Credits page. No glyph, image or text was taken from any of them, and the site draws no hieroglyphs.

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

## Simple Icons: agents' logos on the website

- **File:** `site/src/data/agent-logos.json` (the path data of 11 icons), written by `tools/agent_logos.py`
- **Source:** <https://simpleicons.org>, npm package `simple-icons` 16.41.0
- **License:** CC0 1.0 for the icon data. The logos themselves remain the trademarks of their owners. The site shows
  them only to name the agent beside each one, which does not imply endorsement.
