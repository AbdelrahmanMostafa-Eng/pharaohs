# Command-line reference

Generated from the Pharaohs command parser.

## `pharaohs`

```text
usage: pharaohs [-h] [--version]
                {assess,explain,audit-skill,init,selftest,completions,skill,catalog,validate,skills,search,route,inspect,evaluate,doctor,index,evidence,declarations,ledger,weighing,canon,scan,quality,duplicates,coverage,relationships,packs,export,mcp,plugin,hook,install,uninstall,hook-config,mcp-config,create-skill,pack,policy} ...

Risk-aware workflow assessment and searchable skill operations for software
agents.

positional arguments:
  {assess,explain,audit-skill,init,selftest,completions,skill,catalog,validate,skills,search,route,inspect,evaluate,doctor,index,evidence,declarations,ledger,weighing,canon,scan,quality,duplicates,coverage,relationships,packs,export,mcp,plugin,hook,install,uninstall,hook-config,mcp-config,create-skill,pack,policy}
    assess              classify a task and select a workflow
    explain             look up a signal, declaration or skill
    audit-skill         scan local agent instructions and hook files
    init                initialize local project policy
    selftest            run fast offline checks
    completions         generate shell completion definitions
    skill               skill authoring and review
    catalog             catalog authoring and review
    validate            validate a repository and its skill contracts
    skills              list discoverable skills
    search              search skills by intent or keywords
    route               route a task to the smallest likely skill set
    inspect             inspect one skill by ID or path
    evaluate            run deterministic agent-scenario benchmarks
    doctor              diagnose installation, registry, schema, and test
                        readiness
    index               write generated registry indexes
    evidence            validate a structured evidence ledger
    declarations        check the declarations, or rebuild their generated
                        files
    ledger              append to, verify or seal an evidence ledger
    weighing            score a classifier on the weighing benchmark
    canon               check the curated canon of skills
    scan                find credentials in files, ledgers or a git diff;
                        output is redacted
    quality             score skills with explainable quality dimensions
    duplicates          find exact and near-duplicate skills
    coverage            report measurable catalog coverage
    relationships       validate and inspect skill relationships
    packs               list or validate curated skill packs
    export              export canonical skills for an agent harness
    mcp                 serve the read-only MCP tools over stdio
    plugin              build a harness plugin as a local marketplace
    hook                judge one tool call from a harness hook (JSON on
                        stdin)
    install             install the canon into a project for an agent harness
                        (reversible)
    uninstall           remove what install wrote; edited files are kept
    hook-config         print a harness's pre-tool hook registration, for
                        files Pharaohs does not write
    mcp-config          print a harness's MCP server registration, for files
                        Pharaohs does not write
    create-skill        scaffold a standards-compliant skill
    pack                manage local pack configuration
    policy              manage local policy configuration

options:
  -h, --help            show this help message and exit
  --version             show program's version number and exit
```

## `pharaohs assess`

```text
usage: pharaohs assess [-h] [--text TEXT_OPTION] [--json] [--human] [--pretty]
                       [--explain] [--trace-json]
                       [text]

positional arguments:
  text                natural-language task description

options:
  -h, --help          show this help message and exit
  --text TEXT_OPTION  natural-language task description
  --json              emit machine-readable JSON (default)
  --human             emit readable human-oriented output
  --pretty            compatibility alias for JSON output
  --explain           print the readable report plus every signal, including
                      negated and mentioned ones
  --trace-json        emit the full decision trace as JSON
```

## `pharaohs explain`

```text
usage: pharaohs explain [-h] [--root ROOT] [--json] identifier

positional arguments:
  identifier

options:
  -h, --help   show this help message and exit
  --root ROOT
  --json       emit versioned JSON
```

## `pharaohs audit-skill`

```text
usage: pharaohs audit-skill [-h] [--format {sarif}] [--allowlist ALLOWLIST]
                            [--json]
                            path

positional arguments:
  path

options:
  -h, --help            show this help message and exit
  --format {sarif}      output SARIF 2.1.0
  --allowlist ALLOWLIST
                        justified JSON exceptions
  --json                emit versioned JSON
```

## `pharaohs init`

```text
usage: pharaohs init [-h] [--json] [--root ROOT]

options:
  -h, --help   show this help message and exit
  --json       emit versioned JSON
  --root ROOT  existing project directory
```

## `pharaohs selftest`

```text
usage: pharaohs selftest [-h] [--json]

options:
  -h, --help  show this help message and exit
  --json      emit versioned JSON
```

## `pharaohs completions`

```text
usage: pharaohs completions [-h] [--json] {powershell,bash,zsh}

positional arguments:
  {powershell,bash,zsh}

options:
  -h, --help            show this help message and exit
  --json                emit versioned JSON
```

## `pharaohs skill`

```text
usage: pharaohs skill [-h] {new,check,promote} ...

positional arguments:
  {new,check,promote}
    new                new local skill data
    check              check local skill data
    promote            promote local skill data

options:
  -h, --help           show this help message and exit
```

## `pharaohs skill new`

```text
usage: pharaohs skill new [-h] [--root ROOT] [--json] name

positional arguments:
  name         domain/skill-slug

options:
  -h, --help   show this help message and exit
  --root ROOT
  --json       emit versioned JSON
```

## `pharaohs skill check`

```text
usage: pharaohs skill check [-h] [--root ROOT] [--json] path

positional arguments:
  path

options:
  -h, --help   show this help message and exit
  --root ROOT
  --json       emit versioned JSON
```

## `pharaohs skill promote`

```text
usage: pharaohs skill promote [-h] [--root ROOT] [--json] --dry-run path

positional arguments:
  path

options:
  -h, --help   show this help message and exit
  --root ROOT
  --json       emit versioned JSON
  --dry-run    report stable eligibility
```

## `pharaohs catalog`

```text
usage: pharaohs catalog [-h] {dedupe} ...

positional arguments:
  {dedupe}
    dedupe    dedupe local catalog data

options:
  -h, --help  show this help message and exit
```

## `pharaohs catalog dedupe`

```text
usage: pharaohs catalog dedupe [-h] [--root ROOT] [--json]

options:
  -h, --help   show this help message and exit
  --root ROOT
  --json       emit versioned JSON
```

## `pharaohs validate`

```text
usage: pharaohs validate [-h] [--json] [path]

positional arguments:
  path        repository path

options:
  -h, --help  show this help message and exit
  --json      emit machine-readable JSON
```

## `pharaohs skills`

```text
usage: pharaohs skills [-h] [--status STATUS] [--domain DOMAIN] [--json]
                       [--human] [--pretty]
                       [path]

positional arguments:
  path             repository path

options:
  -h, --help       show this help message and exit
  --status STATUS  filter by lifecycle status
  --domain DOMAIN  filter by domain
  --json           emit machine-readable JSON (default)
  --human          emit readable human-oriented output
  --pretty         compatibility alias for JSON output
```

## `pharaohs search`

```text
usage: pharaohs search [-h] [--root ROOT] [--limit LIMIT] [--harness HARNESS]
                       [--json] [--human] [--include-scaffolds]
                       query

positional arguments:
  query

options:
  -h, --help           show this help message and exit
  --root ROOT          repository root
  --limit LIMIT
  --harness HARNESS    require compatibility with a harness
  --json               emit machine-readable JSON (default)
  --human              emit readable human-oriented output
  --include-scaffolds  also return generated scaffold skills when authored
                       skills match
```

## `pharaohs route`

```text
usage: pharaohs route [-h] [--no-cache] [--explain] [--root ROOT]
                      [--limit LIMIT] [--harness HARNESS] [--json] [--human]
                      [--include-scaffolds]
                      query

positional arguments:
  query

options:
  -h, --help           show this help message and exit
  --no-cache           bypass the local routing index
  --explain            show a decision trace for ranked candidates
  --root ROOT          repository root
  --limit LIMIT
  --harness HARNESS    require compatibility with a harness
  --json               emit machine-readable JSON (default)
  --human              emit readable human-oriented output
  --include-scaffolds  also return generated scaffold skills when authored
                       skills match
```

## `pharaohs inspect`

```text
usage: pharaohs inspect [-h] [--root ROOT] [--json] skill

positional arguments:
  skill

options:
  -h, --help   show this help message and exit
  --root ROOT  repository root
  --json       emit machine-readable JSON
```

## `pharaohs evaluate`

```text
usage: pharaohs evaluate [-h] [--split SPLIT] [--min-agreement MIN_AGREEMENT]
                         [--max-under MAX_UNDER] [--routing] [--root ROOT]
                         [--min-recall MIN_RECALL]
                         [--min-no-match MIN_NO_MATCH] [--json | --markdown]
                         [path ...]

positional arguments:
  path                  scenario JSON files (v2 object or legacy list)

options:
  -h, --help            show this help message and exit
  --split SPLIT         only evaluate scenarios in this split (repeatable)
  --min-agreement MIN_AGREEMENT
                        pass when exact risk-level agreement is at least this
                        fraction
  --max-under MAX_UNDER
                        pass when at most this many high/critical scenarios
                        are under-classified
  --routing             evaluate the skill router on routing scenario files
  --root ROOT           repository root for --routing (default: .)
  --min-recall MIN_RECALL
                        --routing: pass when recall@3 is at least this
                        fraction
  --min-no-match MIN_NO_MATCH
                        --routing: pass when no-match precision is at least
                        this fraction
  --json                emit machine-readable JSON
  --markdown            emit a Markdown summary with the confusion matrix
```

## `pharaohs doctor`

```text
usage: pharaohs doctor [-h] [--json]
                       [--agent {aider,amp,claude-code,cline,codex,continue,copilot,cursor,gemini-cli,generic,goose,junie,kilo-code,kiro,opencode,qwen-code,roo-code,warp,windsurf,zed}]
                       [--harnesses]
                       [path]

positional arguments:
  path                  repository path

options:
  -h, --help            show this help message and exit
  --json                emit machine-readable JSON
  --agent {aider,amp,claude-code,cline,codex,continue,copilot,cursor,gemini-cli,generic,goose,junie,kilo-code,kiro,opencode,qwen-code,roo-code,warp,windsurf,zed}
                        check this harness's install in the project at PATH
                        instead
  --harnesses           survey the project at PATH: harnesses, installs,
                        duplicated skills, overlapping Pharaohs hooks
```

## `pharaohs index`

```text
usage: pharaohs index [-h] [--json] [path]

positional arguments:
  path        repository path

options:
  -h, --help  show this help message and exit
  --json      emit versioned JSON
```

## `pharaohs evidence`

```text
usage: pharaohs evidence [-h] [--require-approval] [--json] path

positional arguments:
  path                evidence JSON file

options:
  -h, --help          show this help message and exit
  --require-approval
  --json              emit machine-readable JSON
```

## `pharaohs declarations`

```text
usage: pharaohs declarations [-h] [--json] {check,build} [path]

positional arguments:
  {check,build}
  path           repository path

options:
  -h, --help     show this help message and exit
  --json         emit machine-readable JSON
```

## `pharaohs ledger`

```text
usage: pharaohs ledger [-h] {verify,seal,status,append} ...

positional arguments:
  {verify,seal,status,append}
    verify              check the hash chain, the format and every step
    seal                print the anchor for the ledger's head
    status              is the last entry CURRENT, STALE or UNVERIFIED?
    append              append one entry, with secrets redacted

options:
  -h, --help            show this help message and exit
```

## `pharaohs ledger verify`

```text
usage: pharaohs ledger verify [-h] [--anchor ANCHOR] [--json] file

positional arguments:
  file

options:
  -h, --help       show this help message and exit
  --anchor ANCHOR  SEQ:HASH, or a file holding the JSON that `ledger seal`
                   printed
  --json           emit machine-readable JSON
```

## `pharaohs ledger seal`

```text
usage: pharaohs ledger seal [-h] file

positional arguments:
  file

options:
  -h, --help  show this help message and exit
```

## `pharaohs ledger status`

```text
usage: pharaohs ledger status [-h] [--root ROOT] file

positional arguments:
  file

options:
  -h, --help   show this help message and exit
  --root ROOT  repository the ledger describes
```

## `pharaohs ledger append`

```text
usage: pharaohs ledger append [-h] --task TASK
                              --action {approve,assess,authorize,execute,note,plan,release,verify}
                              --actor ACTOR
                              [--risk {low,medium,high,critical}]
                              [--decision DECISION] [--assess TEXT]
                              [--declaration DECLARATION] [--command RAN]
                              [--exit EXIT] [--touched TOUCHED] [--note NOTE]
                              [--root ROOT] [--json]
                              file

positional arguments:
  file

options:
  -h, --help            show this help message and exit
  --task TASK
  --action {approve,assess,authorize,execute,note,plan,release,verify}
  --actor ACTOR         KIND:ID, for example human:ana or agent:claude
  --risk {low,medium,high,critical}
  --decision DECISION   default: record, or the assessment's verdict for
                        assess
  --assess TEXT         take risk and declaration ids from assessing TEXT
  --declaration DECLARATION
                        a declaration id; repeatable
  --command RAN         the command that produced the evidence
  --exit EXIT           its exit status
  --touched TOUCHED     a file the step changed; repeatable
  --note NOTE
  --root ROOT           repository whose git tree the entry records
  --json                emit the entry as JSON
```

## `pharaohs weighing`

```text
usage: pharaohs weighing [-h] {score,board} ...

positional arguments:
  {score,board}
    score        score predictions, or the engine, on a split
    board        write the scoreboard, or check that it is fresh

options:
  -h, --help     show this help message and exit
```

## `pharaohs weighing score`

```text
usage: pharaohs weighing score [-h] [--split {dev,test}]
                               [--predictions PREDICTIONS] [--key KEY]
                               [--record] [--json]
                               [path]

positional arguments:
  path                  repository path

options:
  -h, --help            show this help message and exit
  --split {dev,test}
  --predictions PREDICTIONS
                        JSONL of {"id": ..., "level": ...}; default: the
                        engine
  --key KEY             key file (salt and labels) that unlocks the test split
  --record              store the engine's test result for the board
  --json                emit machine-readable JSON
```

## `pharaohs weighing board`

```text
usage: pharaohs weighing board [-h] [--check] [path]

positional arguments:
  path        repository path

options:
  -h, --help  show this help message and exit
  --check     fail if the scoreboard is stale
```

## `pharaohs canon`

```text
usage: pharaohs canon [-h] {check} ...

positional arguments:
  {check}
    check     fail if any canon skill breaks an admission rule

options:
  -h, --help  show this help message and exit
```

## `pharaohs canon check`

```text
usage: pharaohs canon check [-h] [--root ROOT] [--json]

options:
  -h, --help   show this help message and exit
  --root ROOT
  --json
```

## `pharaohs scan`

```text
usage: pharaohs scan [-h] [--format {sarif}] [--diff REV] [--root ROOT]
                     [--pins] [--json]
                     [paths ...]

positional arguments:
  paths             files or directories (default: .)

options:
  -h, --help        show this help message and exit
  --format {sarif}  output SARIF 2.1.0
  --diff REV        scan only lines added since REV (tracked files)
  --root ROOT       repository for --diff (default: .)
  --pins            check dependency pins instead: GitHub Actions on full
                    SHAs, lockfiles, == requirements
  --json
```

## `pharaohs quality`

```text
usage: pharaohs quality [-h] [--skill SKILL] [--json] [--gate] [--summary]
                        [path]

positional arguments:
  path

options:
  -h, --help     show this help message and exit
  --skill SKILL  score one skill ID
  --json
  --gate         exit 1 if any stable skill scores under 80 or lacks passing
                 positive and negative scenarios
  --summary      print the score distribution by tier and status
```

## `pharaohs duplicates`

```text
usage: pharaohs duplicates [-h] [--json] [--limit LIMIT] [--all] [path]

positional arguments:
  path

options:
  -h, --help     show this help message and exit
  --json
  --limit LIMIT  pairs to list (default 50; 0 lists none); the total is always
                 reported
  --all          list every pair
```

## `pharaohs coverage`

```text
usage: pharaohs coverage [-h] [--json] [path]

positional arguments:
  path

options:
  -h, --help  show this help message and exit
  --json
```

## `pharaohs relationships`

```text
usage: pharaohs relationships [-h] [--json] [path]

positional arguments:
  path

options:
  -h, --help  show this help message and exit
  --json
```

## `pharaohs packs`

```text
usage: pharaohs packs [-h] [--json] [path]

positional arguments:
  path

options:
  -h, --help  show this help message and exit
  --json
```

## `pharaohs export`

```text
usage: pharaohs export [-h] [--json]
                       --agent {aider,amp,claude-code,cline,codex,continue,copilot,cursor,gemini-cli,generic,goose,junie,kilo-code,kiro,opencode,qwen-code,roo-code,warp,windsurf,zed}
                       [--root ROOT] --output OUTPUT

options:
  -h, --help            show this help message and exit
  --json                emit versioned JSON
  --agent {aider,amp,claude-code,cline,codex,continue,copilot,cursor,gemini-cli,generic,goose,junie,kilo-code,kiro,opencode,qwen-code,roo-code,warp,windsurf,zed}
  --root ROOT
  --output OUTPUT
```

## `pharaohs mcp`

```text
usage: pharaohs mcp [-h] [--root ROOT]

options:
  -h, --help   show this help message and exit
  --root ROOT  the Pharaohs checkout for route, and the root for ledgers
```

## `pharaohs plugin`

```text
usage: pharaohs plugin [-h] --agent {claude-code} [--root ROOT]
                       --output OUTPUT [--python PYTHON]

options:
  -h, --help            show this help message and exit
  --agent {claude-code}
  --root ROOT           the Pharaohs checkout whose canon the plugin carries
  --output OUTPUT       a missing or empty directory
  --python PYTHON       the absolute path of the interpreter the hook runs
                        (default: the interpreter running Pharaohs)
```

## `pharaohs hook`

```text
usage: pharaohs hook [-h] harness event

positional arguments:
  harness     the harness whose hook contract to speak, e.g. claude-code
  event       the hook event, e.g. pre-tool-use

options:
  -h, --help  show this help message and exit
```

## `pharaohs install`

```text
usage: pharaohs install [-h]
                        --agent {aider,amp,claude-code,cline,codex,continue,copilot,cursor,gemini-cli,generic,goose,junie,kilo-code,kiro,opencode,qwen-code,roo-code,warp,windsurf,zed}
                        [--project PROJECT] [--root ROOT] [--hooks] [--mcp]

options:
  -h, --help            show this help message and exit
  --agent {aider,amp,claude-code,cline,codex,continue,copilot,cursor,gemini-cli,generic,goose,junie,kilo-code,kiro,opencode,qwen-code,roo-code,warp,windsurf,zed}
  --project PROJECT     the project to change (default: .)
  --root ROOT           the Pharaohs repository holding the canon
  --hooks               also create the harness's own hook file, where it has
                        one
  --mcp                 also register the MCP server, where the harness has
                        its own file
```

## `pharaohs uninstall`

```text
usage: pharaohs uninstall [-h]
                          --agent {aider,amp,claude-code,cline,codex,continue,copilot,cursor,gemini-cli,generic,goose,junie,kilo-code,kiro,opencode,qwen-code,roo-code,warp,windsurf,zed}
                          [--project PROJECT] [--output OUTPUT] [--force]

options:
  -h, --help            show this help message and exit
  --agent {aider,amp,claude-code,cline,codex,continue,copilot,cursor,gemini-cli,generic,goose,junie,kilo-code,kiro,opencode,qwen-code,roo-code,warp,windsurf,zed}
  --project PROJECT     the project to change (default: .)
  --output OUTPUT       claude-code: remove the plugin built into this folder
                        by `plugin`, its marketplace, Claude Code's cached
                        copy and the folder itself
  --force               with --output: delete the folder even if it holds
                        other files
```

## `pharaohs hook-config`

```text
usage: pharaohs hook-config [-h]
                            --agent {codex,copilot,gemini-cli,goose,junie,kiro,qwen-code,windsurf}
                            [--python PYTHON]

options:
  -h, --help            show this help message and exit
  --agent {codex,copilot,gemini-cli,goose,junie,kiro,qwen-code,windsurf}
  --python PYTHON       the interpreter the hook runs (default: the
                        interpreter running Pharaohs)
```

## `pharaohs mcp-config`

```text
usage: pharaohs mcp-config [-h]
                           --agent {amp,cline,codex,continue,copilot,gemini-cli,goose,junie,kilo-code,kiro,opencode,qwen-code,roo-code,warp,windsurf,zed}
                           [--python PYTHON]

options:
  -h, --help            show this help message and exit
  --agent {amp,cline,codex,continue,copilot,gemini-cli,goose,junie,kilo-code,kiro,opencode,qwen-code,roo-code,warp,windsurf,zed}
  --python PYTHON       the interpreter the server runs (default: the
                        interpreter running Pharaohs)
```

## `pharaohs create-skill`

```text
usage: pharaohs create-skill [-h] [--json] [--root ROOT] [--name NAME]
                             [--domain DOMAIN]
                             id

positional arguments:
  id               domain.skill-slug

options:
  -h, --help       show this help message and exit
  --json           emit versioned JSON
  --root ROOT
  --name NAME
  --domain DOMAIN
```

## `pharaohs pack`

```text
usage: pharaohs pack [-h] {list,validate,enable,disable} ...

positional arguments:
  {list,validate,enable,disable}
    list                list local pack data
    validate            validate local pack data
    enable              enable local pack data
    disable             disable local pack data

options:
  -h, --help            show this help message and exit
```

## `pharaohs pack list`

```text
usage: pharaohs pack list [-h] [--json] [--root ROOT]

options:
  -h, --help   show this help message and exit
  --json       print versioned JSON
  --root ROOT  project directory
```

## `pharaohs pack validate`

```text
usage: pharaohs pack validate [-h] [--json] [--root ROOT] pack

positional arguments:
  pack         pack ID or local file (an ID for disable)

options:
  -h, --help   show this help message and exit
  --json       print versioned JSON
  --root ROOT  project directory
```

## `pharaohs pack enable`

```text
usage: pharaohs pack enable [-h] [--json] [--root ROOT] pack

positional arguments:
  pack         pack ID or local file (an ID for disable)

options:
  -h, --help   show this help message and exit
  --json       print versioned JSON
  --root ROOT  project directory
```

## `pharaohs pack disable`

```text
usage: pharaohs pack disable [-h] [--json] [--root ROOT] pack

positional arguments:
  pack         pack ID or local file (an ID for disable)

options:
  -h, --help   show this help message and exit
  --json       print versioned JSON
  --root ROOT  project directory
```

## `pharaohs policy`

```text
usage: pharaohs policy [-h] {check,explain,diff} ...

positional arguments:
  {check,explain,diff}
    check               check local policy data
    explain             explain local policy data
    diff                diff local policy data

options:
  -h, --help            show this help message and exit
```

## `pharaohs policy check`

```text
usage: pharaohs policy check [-h] [--json] [--root ROOT] [--file FILE]

options:
  -h, --help   show this help message and exit
  --json       print versioned JSON
  --root ROOT  project directory
  --file FILE  local TOML policy (default: project pharaohs.toml)
```

## `pharaohs policy explain`

```text
usage: pharaohs policy explain [-h] [--json] [--root ROOT] [--file FILE] task

positional arguments:
  task         task to assess

options:
  -h, --help   show this help message and exit
  --json       print versioned JSON
  --root ROOT  project directory
  --file FILE  local TOML policy (default: project pharaohs.toml)
```

## `pharaohs policy diff`

```text
usage: pharaohs policy diff [-h] [--json] [--root ROOT] --tasks TASKS old new

positional arguments:
  old
  new

options:
  -h, --help     show this help message and exit
  --json         print versioned JSON
  --root ROOT    project directory
  --tasks TASKS  JSON file containing sample tasks
```
