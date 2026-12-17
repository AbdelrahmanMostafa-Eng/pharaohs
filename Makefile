.PHONY: validate test skills search route index evaluate doctor quality duplicates coverage relationships packs package check

validate:
	PYTHONPATH=. python3 -m aegisforge validate .

test:
	PYTHONPATH=. python3 -m unittest discover -s tests -v

skills:
	PYTHONPATH=. python3 -m aegisforge skills . --pretty

search:
	PYTHONPATH=. python3 -m aegisforge search "$(QUERY)" --root . --limit 10

route:
	PYTHONPATH=. python3 -m aegisforge route "$(QUERY)" --root . --limit 5

index:
	PYTHONPATH=. python3 -m aegisforge index .

evaluate:
	PYTHONPATH=. python3 -m aegisforge evaluate evaluation/scenarios.json evaluation/policy/dev.json evaluation/policy/probes.json --min-agreement 0.95 --max-under 0

doctor:
	PYTHONPATH=. python3 -m aegisforge doctor .

quality:
	PYTHONPATH=. python3 -m aegisforge quality .

duplicates:
	PYTHONPATH=. python3 -m aegisforge duplicates .

coverage:
	PYTHONPATH=. python3 -m aegisforge coverage .

relationships:
	PYTHONPATH=. python3 -m aegisforge relationships .

packs:
	PYTHONPATH=. python3 -m aegisforge packs .

package:
	python3 -m pip wheel --no-deps . -w dist

check: validate test evaluate doctor
