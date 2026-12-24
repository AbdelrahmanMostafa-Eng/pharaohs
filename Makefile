.PHONY: validate test test-coverage skills search route index evaluate doctor quality quality-gate duplicates coverage relationships packs package declarations weighing ledger canon summaries bundle check

validate:
	PYTHONPATH=. python3 -m pharaohs validate .

# Reading or writing text without an explicit encoding is an error: Windows would use its ANSI code page.
test:
	PYTHONPATH=. python3 -X warn_default_encoding -W error::EncodingWarning -m unittest discover -s tests -v

skills:
	PYTHONPATH=. python3 -m pharaohs skills . --pretty

search:
	PYTHONPATH=. python3 -m pharaohs search "$(QUERY)" --root . --limit 10

route:
	PYTHONPATH=. python3 -m pharaohs route "$(QUERY)" --root . --limit 5

index:
	PYTHONPATH=. python3 -m pharaohs index .

evaluate:
	PYTHONPATH=. python3 -m pharaohs evaluate evaluation/scenarios.json evaluation/policy/dev.json evaluation/policy/probes.json --min-agreement 0.95 --max-under 0

doctor:
	PYTHONPATH=. python3 -m pharaohs doctor .

declarations:
	PYTHONPATH=. python3 -m pharaohs declarations check .

weighing:
	PYTHONPATH=. python3 -m pharaohs weighing board --check .

summaries:
	PYTHONPATH=. python3 tools/build_summaries.py --check

bundle:
	python3 tools/build_bundle.py --check
	python3 tools/build_marketplace.py --check
	PYTHONPATH=. python3 tools/build_prefilter.py --check
	PYTHONPATH=. python3 tools/hook_rates.py --check
	PYTHONPATH=. python3 tools/generate_matrix.py --check

canon:
	PYTHONPATH=. python3 -m pharaohs canon check

ledger:
	PYTHONPATH=. python3 tools/ledger_vectors.py --check
	node hieroglyphics/ledger/run-vectors.mjs

quality:
	PYTHONPATH=. python3 -m pharaohs quality .

quality-gate:
	PYTHONPATH=. python3 -m pharaohs quality . --gate

duplicates:
	PYTHONPATH=. python3 -m pharaohs duplicates .

coverage:
	PYTHONPATH=. python3 -m pharaohs coverage .

relationships:
	PYTHONPATH=. python3 -m pharaohs relationships .

packs:
	PYTHONPATH=. python3 -m pharaohs packs .

package:
	python3 -m pip wheel --no-deps . -w dist

check: validate test evaluate doctor declarations weighing ledger canon summaries bundle quality-gate

# Needs the dev extra (pip install -e .[dev]); the runtime itself has no dependencies.
test-coverage:
	PYTHONPATH=. python3 -m coverage run -m unittest discover -s tests -q
	python3 -m coverage report
