# Scenario Format

`codex_game_agents` scenarios are small directories that describe one
reproducible open-source maintenance task.

## Layout

```text
my-scenario/
  scenario.yml
  workspace/
    files copied into a temporary run workspace
```

The runner copies `workspace/` into `.codex-game/runs/<run-id>/workspace`,
creates a git baseline commit, runs setup commands, invokes the selected agent
adapter, runs checks, and writes `report.json` plus `report.md`.

## Required Fields

```yaml
id: python-bugfix
title: Fix a failing Python test
task: Fix the calculator so the tests pass.
setup: []
checks:
  - name: pytest
    command: python -m pytest -q
    timeout_seconds: 60
scoring:
  pass_threshold: 1.0
allowed_paths:
  - calculator.py
```

### `id`

Stable machine-readable identifier. It is included in run ids and reports.

### `title`

Short human-readable title.

### `task`

Instruction shown to the agent. Keep this close to what a maintainer would write
in an issue, PR comment, or release task.

### `setup`

List of shell commands that prepare the workspace before the adapter runs. Use an
empty list when no setup is required.

### `checks`

List of shell commands that score the adapter output. A scenario passes when the
fraction of passing checks is greater than or equal to
`scoring.pass_threshold` and all changed files are allowed.

### `scoring.pass_threshold`

Number from `0` to `1`. A value of `1.0` requires every check to pass.

### `allowed_paths`

Files or directories the agent may change. Directory entries allow all nested
paths. Entries ending in `*` are treated as prefixes.

## Optional Mock Adapter Actions

The `mock` section gives deterministic offline behavior for tests and demos.

```yaml
mock:
  actions:
    - type: write_file
      path: review.md
      content: |
        risk: high
        action: Request changes.
```

Supported actions in v0.1:

- `write_file`: replace a file with `content`.
- `append_file`: append `content` to a file.

Mock paths must be relative and cannot escape the workspace.

## Recommended Scenario Types

- Bug fix: failing tests define the desired behavior.
- PR review: checks verify risk labels and required review content.
- Issue triage: checks verify labels, priority, and reproduction notes.
- Release prep: checks verify changelog sections and coverage of commits.
