from pathlib import Path

from typer.testing import CliRunner

from codex_game_agents.cli import app


runner = CliRunner()


def test_cli_init_creates_starter(tmp_path: Path) -> None:
    result = runner.invoke(app, ["init", str(tmp_path)])

    assert result.exit_code == 0
    assert (tmp_path / ".codex-game.yml").exists()
    assert (tmp_path / "scenarios" / "starter" / "scenario.yml").exists()


def test_cli_pack_examples() -> None:
    result = runner.invoke(app, ["pack", "examples"])

    assert result.exit_code == 0
    assert "python-bugfix" in result.stdout
    assert "pr-review" in result.stdout
    assert "release-notes" in result.stdout


def test_cli_run_score_report(tmp_path: Path) -> None:
    artifact_root = tmp_path / "runs"
    run_result = runner.invoke(
        app,
        [
            "run",
            "examples/python-bugfix",
            "--adapter",
            "mock",
            "--artifact-root",
            str(artifact_root),
            "--fail-on-checks",
        ],
    )

    assert run_result.exit_code == 0
    assert "PASS" in run_result.stdout

    score_result = runner.invoke(
        app,
        ["score", "latest", "--artifact-root", str(artifact_root)],
    )
    assert score_result.exit_code == 0
    assert "python-bugfix" in score_result.stdout

    report_result = runner.invoke(
        app,
        ["report", "latest", "--format", "json", "--artifact-root", str(artifact_root)],
    )
    assert report_result.exit_code == 0
    assert '"scenario_id": "python-bugfix"' in report_result.stdout


def test_cli_manual_run_exits_zero_by_default(tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "run",
            "examples/python-bugfix",
            "--adapter",
            "manual",
            "--artifact-root",
            str(tmp_path / "runs"),
        ],
    )

    assert result.exit_code == 0
    assert "FAIL" in result.stdout
