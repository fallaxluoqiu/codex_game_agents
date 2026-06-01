# codex_game_agents

OSS Maintainer Arena for Codex-like coding agents.

`codex_game_agents` turns open-source maintenance work into reproducible game
episodes: bug fixes, PR review, issue triage, and release preparation. It gives
maintainers a small Python CLI and SDK for running scenarios, invoking an agent,
checking the result, and saving score reports that can be compared over time.

The project is designed for the OpenAI Codex for Open Source program. It works
offline by default and only uses OpenAI API credits when an OpenAI-backed adapter
is explicitly selected.

## Status

This repository is an early v0.1 implementation. The core CLI, SDK, examples,
and tests are intentionally small so new contributors can understand the full
loop quickly.

## Install

```powershell
python -m pip install -e .[dev]
```

## Quick Start

Run the bundled bug-fix scenario in offline manual mode:

```powershell
cga run examples/python-bugfix --adapter manual
```

Manual mode records a run without changing files. To see a passing deterministic
run, use the mock adapter:

```powershell
cga run examples/python-bugfix --adapter mock
```

Generate a report:

```powershell
cga report latest --format markdown
```

Create a new scenario pack:

```powershell
cga init
cga pack scenarios
```

## CLI

```text
cga init [path]
cga run <scenario> --adapter manual|mock|codex-cli|openai
cga score <run-id>
cga report <run-id> --format markdown|json
cga pack <scenario-path>
```

Run artifacts are stored under `.codex-game/runs/` by default.

## SDK

```python
from pathlib import Path

from codex_game_agents import ManualAdapter, Runner, Scenario

scenario = Scenario.load(Path("examples/python-bugfix"))
report = Runner().run(scenario, adapter=ManualAdapter())

print(report.to_markdown())
```

## Scenario Format

Each scenario directory contains `scenario.yml` and an optional `workspace/`
directory. The minimal YAML fields are:

```yaml
id: python-bugfix
title: Fix a failing Python test
task: Fix the calculator so the tests pass.
setup: []
checks:
  - name: pytest
    command: python -m pytest -q
scoring:
  pass_threshold: 1.0
allowed_paths:
  - calculator.py
```

See [docs/scenario-format.md](docs/scenario-format.md) for the full v0.1 format.

## Adapters

- `manual`: no-op adapter for human/manual runs and baseline measurement.
- `mock`: deterministic offline adapter driven by optional scenario `mock`
  actions. Used for examples and tests.
- `codex-cli`: invokes a local Codex CLI command when available.
- `openai`: optional OpenAI Responses API adapter. Requires `pip install
  -e .[openai]`, `OPENAI_API_KEY`, and `CGA_OPENAI_MODEL`.

## Why This Helps OSS Maintainers

Maintainers need more than single-shot code generation. They need repeatable
automation for triage, reviews, releases, and bug-fix validation. This project
creates portable scenarios and score reports so maintainers can evaluate Codex
workflows against real repository tasks before trusting them on live issues and
pull requests.

## Codex for OSS Application Text

Suggested answer for "Why does this repository qualify?":

> codex_game_agents turns OSS maintenance into reproducible agent games: triage,
> review, bug-fix, and release scenarios with deterministic checks and score
> reports. It helps maintainers evaluate Codex-like agents on real repo workflows
> instead of toy tasks, producing reusable benchmarks and automation patterns for
> the OSS ecosystem.

Suggested answer for "How will you use API credits?":

> API credits will power optional OpenAI agent adapters, nightly scenario runs,
> PR review/triage assistants for this repo, release-note generation, and public
> comparison reports. Credits will be spent only on maintainer automation and
> reproducible benchmark runs, with prompts/results logged when safe.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). The short version:

```powershell
python -m pip install -e .[dev]
pytest
```

## License

Apache-2.0. See [LICENSE](LICENSE).
