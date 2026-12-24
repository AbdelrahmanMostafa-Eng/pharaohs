# GitHub Copilot verification: partial

Mode: fake
Surface: GitHub Copilot CLI
Proven mode: none
Model: not run

The Copilot CLI status was: not checked in fake mode. This run records offline checks and fake-launcher behavior only; fake-runner results never prove a real model session. The combined CLI, VS Code, and cloud-agent Rosetta entry remains `documented` until matching surface evidence passes and the generator can express it.

For a real run, first install the official Copilot CLI and provide authentication through an existing environment variable without writing credentials to disk. Then run:

```powershell
python tools\verify_harness_session.py --agent copilot --mode guided --confirm-uses-my-account
```
