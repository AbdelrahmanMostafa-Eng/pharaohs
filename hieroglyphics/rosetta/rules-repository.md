## Working in this repository

Use the integrated runtime from the repository root:

```bash
PYTHONPATH=. python3 -m pharaohs assess --text "<task>"
PYTHONPATH=. python3 -m pharaohs search "<intent>" --root .
PYTHONPATH=. python3 -m pharaohs route "<task>" --root .
PYTHONPATH=. python3 -m pharaohs validate .
```

Search is for discovery; route is for selecting the smallest likely skill set while preferring stable, lower-risk entries. Neither command grants permission to perform an external side effect. Generated catalog entries are experimental until their procedures, verification cases, and safety boundaries are reviewed.

Before changing policy behavior, run `pharaohs evaluate evaluation/scenarios.json`. Add a regression scenario when a policy defect or false positive/negative is discovered.
