# Command-line reference

Generated from the Pharaohs command parser.

## `pharaohs`

```text
usage: pharaohs [-h] [--version]
                {assess,explain,audit-skill,init,selftest,completions,skill,catalog,validate,skills,search,route,inspect,evaluate,doctor,index,evidence,scan,quality,duplicates,coverage,relationships,packs,export,create-skill,pack,policy} ...

Risk-aware workflow assessment and searchable skill operations for software
agents.

positional arguments:
  {assess,explain,audit-skill,init,selftest,completions,skill,catalog,validate,skills,search,route,inspect,evaluate,doctor,index,evidence,scan,quality,duplicates,coverage,relationships,packs,export,create-skill,pack,policy}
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
    scan                find credentials in files, ledgers or a git diff;
                        output is redacted
    quality             score skills with explainable quality dimensions
    duplicates          find exact and near-duplicate skills
    coverage            report measurable catalog coverage
    relationships       validate and inspect skill relationships
    packs               list or validate curated skill packs
    export              export canonical skills for an agent harness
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
usage: pharaohs doctor [-h] [--json] [path]

positional arguments:
  path        repository path

options:
  -h, --help  show this help message and exit
  --json      emit machine-readable JSON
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
                       --agent {claude-code,cursor,codex,generic}
                       [--root ROOT] --output OUTPUT

options:
  -h, --help            show this help message and exit
  --json                emit versioned JSON
  --agent {claude-code,cursor,codex,generic}
  --root ROOT
  --output OUTPUT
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
