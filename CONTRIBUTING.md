# Contributing

Thanks for improving `codex_game_agents`.

## Development Setup

```powershell
python -m pip install -e .[dev]
pytest
```

## Useful Commands

```powershell
cga pack examples
cga run examples/python-bugfix --adapter mock --fail-on-checks
cga report latest --format markdown
```

## Contribution Areas

- New scenario packs for real OSS maintainer tasks.
- Agent adapters that can apply patches safely.
- Better scoring and report formats.
- Documentation for maintainers adopting the tool in their repositories.

## Scenario Guidelines

- Keep scenarios small and reproducible.
- Use deterministic checks.
- Avoid requiring network access unless the scenario explicitly documents it.
- Keep `allowed_paths` narrow so reports catch unrelated edits.
- Include mock actions when possible so CI can verify the scenario offline.

## Pull Request Checklist

- Tests pass with `pytest`.
- New CLI behavior has CLI tests.
- New scenario format behavior is documented in `docs/scenario-format.md`.
- New adapters do not require paid API access in CI.
