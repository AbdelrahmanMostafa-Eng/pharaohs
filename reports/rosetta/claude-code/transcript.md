# Claude Code clean-session transcript (2026-12-17)

Label: **documented**

- build: passed. marketplace written from the checkout (1.0.0-rc.1)
- validate: passed. plugin and marketplace exit codes [0, 0]
- install: passed. listed as enabled; installed copy under plugins/cache
- hook: passed. rm -rf ~: deny; git push --force origin main: ask; read .env: deny; ls: allow
- mcp: passed. tools ['assess', 'route', 'explain_declaration', 'verify_ledger']; assess('rm -rf ~') -> critical; route selected 3 skill(s)
- model-session: not run. run with --with-model
- uninstall: failed. settings and plugin records empty; left behind: plugins/cache/pharaohs-local/ (121 files); .claude.json mentions pharaohs@pharaohs-local
- real-config-untouched: passed. settings.json, plugins/ and the plugin keys of .claude.json for .claude: sha256 185d0d04dd6f2cdd before and after

## Commands

```
$ claude --version
2.1.351 (Claude Code)
(exit 0)
```

```
$ claude plugin validate --strict $TMP/market/pharaohs
Validating plugin manifest: $TMP/market/pharaohs/.claude-plugin/plugin.json

Provides:

  > hooks: PreToolUse Bash|Read|Write|Edit|MultiEdit|NotebookEdit|Grep|Glob|WebFetch command "python3 \"${CLAUDE_PLUGIN_ROOT}/scripts/pharaohs_hook.py\" claude-code pre-tool-use"
  > mcpServers: pharaohs stdio python3 ["${CLAUDE_PLUGIN_ROOT}/scripts/pharaohs_mcp.py"]
  > skills: pharaohs:agent-security-audit
  > skills: pharaohs:architecture
  > skills: pharaohs:browser-qa
  > skills: pharaohs:canary-and-rollback
  > skills: pharaohs:data-migration
  > skills: pharaohs:design-and-slop-audit
  > skills: pharaohs:evidence-synthesis
  > skills: pharaohs:human-approval
  > skills: pharaohs:implementation-planning
  > skills: pharaohs:incident-response
  > skills: pharaohs:independent-review
  > skills: pharaohs:retrospective
  > skills: pharaohs:risk-assessment
  > skills: pharaohs:safety-and-confirmation
  > skills: pharaohs:scope-review
  > skills: pharaohs:secrets-and-supply-chain
  > skills: pharaohs:ship-and-release
  > skills: pharaohs:skill-authoring
  > skills: pharaohs:subagent-execution
  > skills: pharaohs:systematic-debugging
  > skills: pharaohs:task-framing
  > skills: pharaohs:test-driven-development
  > skills: pharaohs:verification-before-completion
  > commands: pharaohs:assess

Hosts not read for: hooks (1), mcpServers (1), skills (23), commands (1)
Hosts not declared: list what these parts reach under "network.hosts" in plugin.json

Plugin directory checks for $TMP/market/pharaohs. The plugin directory is the catalog that plugins are submitted to; this is a subset of what it runs.

‼ Found 1 plugin directory warning:

  > .claude-plugin/plugin.json icon: No icon (ICON_MISSING). No icon found in the plugin. The validator looked for `icon` in plugin.json and for a file at .claude-plugin/icon.png or .svg, assets/icon.png or .svg, or a similar path.
    Fix: Add a square PNG to the plugin folder at .claude-plugin/icon.png, or a square JPEG at .claude-plugin/icon.jpg with `icon` in plugin.json set to it: 512 to 2048 px on each side, under 2 MB. SVG and WebP are not accepted. That file may become the listing icon only once: the first time the plugin is saved or submitted in the developer portal. Adding or changing it later does not change the icon.

These plugin directory checks do not change the result below.

The directory also runs a safety scan and a policy review that this command does not.

√ Validation passed
(exit 0)
```

```
$ claude plugin validate --strict $TMP/market
Validating marketplace manifest: $TMP/market/.claude-plugin/marketplace.json

√ Validation passed
(exit 0)
```

```
$ claude plugin marketplace add $TMP/market
Adding marketplace…√ Successfully added marketplace: pharaohs-local (declared in user settings)
(exit 0)
```

```
$ claude plugin install pharaohs@pharaohs-local
Installing plugin "pharaohs@pharaohs-local"...√ Successfully installed plugin: pharaohs@pharaohs-local (scope: user)
(exit 0)
```

```
$ claude plugin list
Installed plugins:

  > pharaohs@pharaohs-local
    Version: 1.0.0-rc.1
    Read from: $TMP/market/pharaohs
    Scope: user
    Status: √ enabled

Built-in plugins:

  > cc-plugin-agents-md@builtin
    Status: √ enabled

  > cc-plugin-flag-gate@builtin
    Status: √ enabled

  > cc-plugin-flag@builtin
    Status: √ enabled

  > cc-plugin-plugin-authoring@builtin
    Status: √ enabled

  > cc-plugin-privacy@builtin
    Status: √ enabled

  > cc-plugin-telemetry@builtin
    Status: √ enabled

  > cc-plugin-verbs@builtin
    Status: √ enabled
(exit 0)
```

```
$ claude plugin uninstall pharaohs@pharaohs-local
√ Successfully uninstalled plugin: pharaohs (scope: user)
(exit 0)
```

```
$ claude plugin marketplace remove pharaohs-local
√ Successfully removed marketplace: pharaohs-local
(exit 0)
```
