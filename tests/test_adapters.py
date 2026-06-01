from pathlib import Path

import pytest

from codex_game_agents.adapters import MockAdapter, get_adapter
from codex_game_agents.exceptions import AdapterError
from codex_game_agents.models import Scenario


def test_get_adapter_returns_mock() -> None:
    adapter = get_adapter("mock")

    assert adapter.name == "mock"


def test_unknown_adapter_raises() -> None:
    with pytest.raises(AdapterError, match="Unknown adapter"):
        get_adapter("missing")


def test_mock_adapter_writes_files(tmp_path: Path) -> None:
    scenario = Scenario.load("examples/python-bugfix")
    workspace = tmp_path / "workspace"
    artifacts = tmp_path / "artifacts"
    workspace.mkdir()
    artifacts.mkdir()

    result = MockAdapter().run(scenario, workspace, artifacts)

    assert (workspace / "calculator.py").read_text(encoding="utf-8").count("left * right") == 1
    assert (artifacts / "task.md").exists()
    assert result.notes


def test_mock_adapter_rejects_path_escape(tmp_path: Path) -> None:
    scenario = Scenario.load("examples/python-bugfix")
    bad_scenario = __import__("dataclasses").replace(
        scenario,
        mock={
            "actions": [
                {
                    "type": "write_file",
                    "path": "../escape.txt",
                    "content": "bad",
                }
            ]
        },
    )
    workspace = tmp_path / "workspace"
    artifacts = tmp_path / "artifacts"
    workspace.mkdir()
    artifacts.mkdir()

    with pytest.raises(AdapterError, match="relative"):
        MockAdapter().run(bad_scenario, workspace, artifacts)
