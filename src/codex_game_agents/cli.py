"""Command-line interface for codex_game_agents."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from codex_game_agents.adapters import get_adapter
from codex_game_agents.exceptions import CodexGameAgentsError, ScenarioValidationError
from codex_game_agents.models import Scenario
from codex_game_agents.runner import Runner, RunnerConfig

app = typer.Typer(help="OSS maintainer arena for Codex-like coding agents.", no_args_is_help=True)
console = Console()


@app.command()
def init(
    path: Annotated[
        Path,
        typer.Argument(help="Directory where .codex-game.yml and scenarios/ should be created."),
    ] = Path("."),
) -> None:
    """Scaffold local configuration and a starter scenario."""

    target = path.resolve()
    target.mkdir(parents=True, exist_ok=True)
    config_path = target / ".codex-game.yml"
    scenarios_dir = target / "scenarios" / "starter"
    workspace_dir = scenarios_dir / "workspace"

    if not config_path.exists():
        config_path.write_text(
            "artifact_root: .codex-game/runs\n"
            "default_adapter: manual\n",
            encoding="utf-8",
        )

    scenarios_dir.mkdir(parents=True, exist_ok=True)
    workspace_dir.mkdir(parents=True, exist_ok=True)
    scenario_path = scenarios_dir / "scenario.yml"
    if not scenario_path.exists():
        scenario_path.write_text(
            "id: starter\n"
            "title: Starter maintenance task\n"
            "task: Update NOTES.md with a short maintenance note.\n"
            "setup: []\n"
            "checks:\n"
            "  - name: notes-exists\n"
            "    command: python -c \"from pathlib import Path; "
            "assert Path('NOTES.md').exists()\"\n"
            "scoring:\n"
            "  pass_threshold: 1.0\n"
            "allowed_paths:\n"
            "  - NOTES.md\n"
            "mock:\n"
            "  actions:\n"
            "    - type: write_file\n"
            "      path: NOTES.md\n"
            "      content: \"# Notes\\n\\nMaintainer note from mock adapter.\\n\"\n",
            encoding="utf-8",
        )

    console.print(f"Initialized codex_game_agents project at [bold]{target}[/bold]")


@app.command()
def run(
    scenario: Annotated[Path, typer.Argument(help="Scenario directory or scenario.yml path.")],
    adapter: Annotated[
        str,
        typer.Option("--adapter", "-a", help="Adapter: manual, mock, codex-cli, or openai."),
    ] = "manual",
    artifact_root: Annotated[
        Path,
        typer.Option("--artifact-root", help="Directory where run artifacts are stored."),
    ] = Path(".codex-game/runs"),
    fail_on_checks: Annotated[
        bool,
        typer.Option("--fail-on-checks", help="Return exit code 1 when scenario checks fail."),
    ] = False,
) -> None:
    """Run a scenario and write artifacts."""

    try:
        loaded = Scenario.load(scenario)
        report = Runner(RunnerConfig(artifact_root=artifact_root)).run(
            loaded,
            adapter=get_adapter(adapter),
        )
    except CodexGameAgentsError as exc:
        raise typer.BadParameter(str(exc)) from exc

    _print_report_summary(report)
    raise typer.Exit(code=0 if report.passed or not fail_on_checks else 1)


@app.command()
def score(
    run_id: Annotated[str, typer.Argument(help="Run id or 'latest'.")],
    artifact_root: Annotated[
        Path,
        typer.Option("--artifact-root", help="Directory where run artifacts are stored."),
    ] = Path(".codex-game/runs"),
) -> None:
    """Load and summarize a saved run report."""

    try:
        report = Runner(RunnerConfig(artifact_root=artifact_root)).score(run_id)
    except CodexGameAgentsError as exc:
        raise typer.BadParameter(str(exc)) from exc
    _print_report_summary(report)


@app.command()
def report(
    run_id: Annotated[str, typer.Argument(help="Run id or 'latest'.")],
    format: Annotated[
        str,
        typer.Option("--format", "-f", help="Output format: markdown or json."),
    ] = "markdown",
    artifact_root: Annotated[
        Path,
        typer.Option("--artifact-root", help="Directory where run artifacts are stored."),
    ] = Path(".codex-game/runs"),
) -> None:
    """Emit a saved report as Markdown or JSON."""

    try:
        loaded = Runner(RunnerConfig(artifact_root=artifact_root)).score(run_id)
    except CodexGameAgentsError as exc:
        raise typer.BadParameter(str(exc)) from exc

    normalized = format.strip().lower()
    if normalized == "markdown":
        console.print(loaded.to_markdown())
    elif normalized == "json":
        console.print_json(loaded.to_json())
    else:
        raise typer.BadParameter("format must be markdown or json")


@app.command()
def pack(
    scenario_path: Annotated[Path, typer.Argument(help="Scenario directory or parent directory.")],
) -> None:
    """Validate one scenario or every scenario under a directory."""

    paths = _discover_scenarios(scenario_path)
    if not paths:
        raise typer.BadParameter(f"No scenario.yml files found under {scenario_path}")

    table = Table(title="Scenario Pack")
    table.add_column("ID")
    table.add_column("Title")
    table.add_column("Checks")
    table.add_column("Path")

    for path in paths:
        try:
            scenario = Scenario.load(path)
        except ScenarioValidationError as exc:
            raise typer.BadParameter(f"{path}: {exc}") from exc
        table.add_row(
            scenario.id,
            scenario.title,
            str(len(scenario.checks)),
            str(scenario.root),
        )

    console.print(table)
    console.print(f"Validated {len(paths)} scenario(s).")


def _discover_scenarios(path: Path) -> list[Path]:
    resolved = path.resolve()
    if resolved.is_file() and resolved.name == "scenario.yml":
        return [resolved]
    if (resolved / "scenario.yml").exists():
        return [resolved]
    return sorted(item for item in resolved.rglob("scenario.yml") if item.is_file())


def _print_report_summary(report) -> None:
    status = "PASS" if report.passed else "FAIL"
    color = "green" if report.passed else "red"
    table = Table(title=f"Run {report.run_id}")
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("Scenario", report.scenario_id)
    table.add_row("Adapter", report.adapter)
    table.add_row("Status", f"[{color}]{status}[/{color}]")
    table.add_row("Score", f"{report.score:.2f} / {report.pass_threshold:.2f}")
    table.add_row("Artifacts", report.artifact_dir)
    console.print(table)

    if report.disallowed_changes:
        console.print("[red]Disallowed changes:[/red]")
        for path in report.disallowed_changes:
            console.print(f"- {path}")

    failed = [result for result in report.check_results if not result.passed]
    if failed:
        console.print("[red]Failed checks:[/red]")
        for result in failed:
            console.print(f"- {result.name}: {result.command}")
