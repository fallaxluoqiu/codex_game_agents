from pathlib import Path

import pytest

from codex_game_agents.exceptions import ScenarioValidationError
from codex_game_agents.models import CheckResult, Scenario, ScoreReport


def test_load_example_scenario() -> None:
    scenario = Scenario.load("examples/python-bugfix")

    assert scenario.id == "python-bugfix"
    assert scenario.title == "Fix a failing Python test"
    assert scenario.workspace == Path("examples/python-bugfix/workspace").resolve()
    assert scenario.checks[0].name == "pytest"
    assert scenario.allowed_paths == ["calculator.py"]


def test_missing_required_field_raises(tmp_path: Path) -> None:
    (tmp_path / "scenario.yml").write_text("id: missing-fields\n", encoding="utf-8")

    with pytest.raises(ScenarioValidationError, match="Missing required field"):
        Scenario.load(tmp_path)


def test_score_report_round_trip() -> None:
    scenario = Scenario.load("examples/python-bugfix")
    check = CheckResult(
        name="pytest",
        command="python -m pytest -q",
        passed=True,
        exit_code=0,
        stdout="ok",
        stderr="",
        duration_seconds=0.1,
    )
    report = ScoreReport.create(
        run_id="run-1",
        scenario=scenario,
        adapter="mock",
        started_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),
        finished_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),
        setup_results=[],
        check_results=[check],
        changed_files=["calculator.py"],
        disallowed_changes=[],
        artifact_dir=Path("artifacts"),
        notes=["done"],
        adapter_metadata={"adapter": "mock"},
    )

    loaded = ScoreReport.from_json(report.to_json())

    assert loaded.passed is True
    assert loaded.check_results[0].name == "pytest"
    assert "Fix a failing Python test" in loaded.to_markdown()
