from pathlib import Path

from codex_game_agents import ManualAdapter, MockAdapter, Runner, RunnerConfig, Scenario


def test_runner_mock_passes_python_bugfix(tmp_path: Path) -> None:
    scenario = Scenario.load("examples/python-bugfix")
    runner = Runner(RunnerConfig(artifact_root=tmp_path / "runs"))

    report = runner.run(scenario, adapter=MockAdapter(), run_id="mock-run")

    assert report.passed is True
    assert report.score == 1.0
    assert report.changed_files == ["calculator.py"]
    assert report.disallowed_changes == []
    assert (tmp_path / "runs" / "mock-run" / "report.json").exists()
    assert (tmp_path / "runs" / "latest").read_text(encoding="utf-8") == "mock-run"


def test_runner_manual_records_failure_without_adapter_changes(tmp_path: Path) -> None:
    scenario = Scenario.load("examples/python-bugfix")
    runner = Runner(RunnerConfig(artifact_root=tmp_path / "runs"))

    report = runner.run(scenario, adapter=ManualAdapter(), run_id="manual-run")

    assert report.passed is False
    assert report.changed_files == []
    assert report.check_results[0].passed is False
    assert "Manual adapter" in " ".join(report.notes)


def test_runner_detects_disallowed_changes(tmp_path: Path) -> None:
    scenario = Scenario.load("examples/python-bugfix")
    bad_scenario = __import__("dataclasses").replace(
        scenario,
        mock={
            "actions": [
                {
                    "type": "write_file",
                    "path": "test_calculator.py",
                    "content": "def test_bad():\n    assert True\n",
                }
            ]
        },
    )
    runner = Runner(RunnerConfig(artifact_root=tmp_path / "runs"))

    report = runner.run(bad_scenario, adapter=MockAdapter(), run_id="disallowed-run")

    assert report.passed is False
    assert report.disallowed_changes == ["test_calculator.py"]
