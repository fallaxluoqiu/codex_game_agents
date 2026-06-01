"""Data models for scenarios, checks, and score reports."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from codex_game_agents.exceptions import ScenarioValidationError


@dataclass(frozen=True)
class CommandSpec:
    """A shell command used for scenario setup or checking."""

    name: str
    command: str
    timeout_seconds: int = 120

    @classmethod
    def from_raw(cls, raw: Any, *, default_name: str) -> "CommandSpec":
        if isinstance(raw, str):
            return cls(name=default_name, command=raw)
        if not isinstance(raw, dict):
            raise ScenarioValidationError(f"{default_name} must be a string or mapping")

        command = raw.get("command")
        if not isinstance(command, str) or not command.strip():
            raise ScenarioValidationError(f"{default_name}.command is required")

        name = raw.get("name", default_name)
        if not isinstance(name, str) or not name.strip():
            raise ScenarioValidationError(f"{default_name}.name must be a non-empty string")

        timeout = raw.get("timeout_seconds", 120)
        if not isinstance(timeout, int) or timeout <= 0:
            raise ScenarioValidationError(f"{default_name}.timeout_seconds must be a positive integer")

        return cls(name=name, command=command, timeout_seconds=timeout)


@dataclass(frozen=True)
class Scenario:
    """A reproducible OSS maintenance task."""

    id: str
    title: str
    task: str
    setup: list[CommandSpec]
    checks: list[CommandSpec]
    scoring: dict[str, Any]
    allowed_paths: list[str]
    root: Path
    workspace: Path | None = None
    mock: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def load(cls, path: str | os.PathLike[str]) -> "Scenario":
        scenario_root = Path(path).resolve()
        yaml_path = scenario_root / "scenario.yml"
        if scenario_root.is_file():
            yaml_path = scenario_root
            scenario_root = scenario_root.parent

        if not yaml_path.exists():
            raise ScenarioValidationError(f"Missing scenario.yml at {yaml_path}")

        with yaml_path.open("r", encoding="utf-8") as handle:
            raw = yaml.safe_load(handle) or {}

        if not isinstance(raw, dict):
            raise ScenarioValidationError("scenario.yml must contain a mapping")

        required = ["id", "title", "task", "setup", "checks", "scoring", "allowed_paths"]
        for field_name in required:
            if field_name not in raw:
                raise ScenarioValidationError(f"Missing required field: {field_name}")

        scenario_id = cls._require_str(raw, "id")
        title = cls._require_str(raw, "title")
        task = cls._require_str(raw, "task")

        setup_raw = raw.get("setup")
        if setup_raw is None:
            setup_raw = []
        if not isinstance(setup_raw, list):
            raise ScenarioValidationError("setup must be a list")
        setup = [
            CommandSpec.from_raw(item, default_name=f"setup-{index + 1}")
            for index, item in enumerate(setup_raw)
        ]

        checks_raw = raw.get("checks")
        if not isinstance(checks_raw, list) or not checks_raw:
            raise ScenarioValidationError("checks must be a non-empty list")
        checks = [
            CommandSpec.from_raw(item, default_name=f"check-{index + 1}")
            for index, item in enumerate(checks_raw)
        ]

        scoring = raw.get("scoring")
        if not isinstance(scoring, dict):
            raise ScenarioValidationError("scoring must be a mapping")
        pass_threshold = scoring.get("pass_threshold", 1.0)
        if not isinstance(pass_threshold, int | float) or not 0 <= float(pass_threshold) <= 1:
            raise ScenarioValidationError("scoring.pass_threshold must be between 0 and 1")

        allowed_paths = raw.get("allowed_paths")
        if (
            not isinstance(allowed_paths, list)
            or not allowed_paths
            or not all(isinstance(item, str) and item.strip() for item in allowed_paths)
        ):
            raise ScenarioValidationError("allowed_paths must be a non-empty list of strings")

        workspace = scenario_root / "workspace"
        if not workspace.exists():
            workspace = None
        elif not workspace.is_dir():
            raise ScenarioValidationError("workspace must be a directory when present")

        mock = raw.get("mock", {})
        if not isinstance(mock, dict):
            raise ScenarioValidationError("mock must be a mapping when present")

        metadata = raw.get("metadata", {})
        if not isinstance(metadata, dict):
            raise ScenarioValidationError("metadata must be a mapping when present")

        return cls(
            id=scenario_id,
            title=title,
            task=task,
            setup=setup,
            checks=checks,
            scoring=scoring,
            allowed_paths=allowed_paths,
            root=scenario_root,
            workspace=workspace,
            mock=mock,
            metadata=metadata,
        )

    @staticmethod
    def _require_str(raw: dict[str, Any], field_name: str) -> str:
        value = raw.get(field_name)
        if not isinstance(value, str) or not value.strip():
            raise ScenarioValidationError(f"{field_name} must be a non-empty string")
        return value


@dataclass(frozen=True)
class CheckResult:
    """Result for one setup or check command."""

    name: str
    command: str
    passed: bool
    exit_code: int
    stdout: str
    stderr: str
    duration_seconds: float


@dataclass(frozen=True)
class ScoreReport:
    """Serializable report for one scenario run."""

    run_id: str
    scenario_id: str
    scenario_title: str
    adapter: str
    task: str
    started_at: str
    finished_at: str
    duration_seconds: float
    passed: bool
    score: float
    pass_threshold: float
    setup_results: list[CheckResult]
    check_results: list[CheckResult]
    changed_files: list[str]
    disallowed_changes: list[str]
    artifact_dir: str
    notes: list[str] = field(default_factory=list)
    adapter_metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        *,
        run_id: str,
        scenario: Scenario,
        adapter: str,
        started_at: datetime,
        finished_at: datetime,
        setup_results: list[CheckResult],
        check_results: list[CheckResult],
        changed_files: list[str],
        disallowed_changes: list[str],
        artifact_dir: Path,
        notes: list[str],
        adapter_metadata: dict[str, Any],
    ) -> "ScoreReport":
        passed_checks = sum(1 for result in check_results if result.passed)
        score = passed_checks / len(check_results) if check_results else 0.0
        pass_threshold = float(scenario.scoring.get("pass_threshold", 1.0))
        passed = score >= pass_threshold and not disallowed_changes

        return cls(
            run_id=run_id,
            scenario_id=scenario.id,
            scenario_title=scenario.title,
            adapter=adapter,
            task=scenario.task,
            started_at=started_at.astimezone(timezone.utc).isoformat(),
            finished_at=finished_at.astimezone(timezone.utc).isoformat(),
            duration_seconds=(finished_at - started_at).total_seconds(),
            passed=passed,
            score=score,
            pass_threshold=pass_threshold,
            setup_results=setup_results,
            check_results=check_results,
            changed_files=changed_files,
            disallowed_changes=disallowed_changes,
            artifact_dir=str(artifact_dir),
            notes=notes,
            adapter_metadata=adapter_metadata,
        )

    @classmethod
    def from_json(cls, value: str) -> "ScoreReport":
        raw = json.loads(value)
        raw["setup_results"] = [CheckResult(**item) for item in raw.get("setup_results", [])]
        raw["check_results"] = [CheckResult(**item) for item in raw.get("check_results", [])]
        return cls(**raw)

    @classmethod
    def load(cls, path: str | os.PathLike[str]) -> "ScoreReport":
        report_path = Path(path)
        return cls.from_json(report_path.read_text(encoding="utf-8"))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, sort_keys=True)

    def to_markdown(self) -> str:
        status = "PASS" if self.passed else "FAIL"
        lines = [
            f"# {self.scenario_title}",
            "",
            f"- Run: `{self.run_id}`",
            f"- Scenario: `{self.scenario_id}`",
            f"- Adapter: `{self.adapter}`",
            f"- Status: **{status}**",
            f"- Score: `{self.score:.2f}` / threshold `{self.pass_threshold:.2f}`",
            f"- Duration: `{self.duration_seconds:.2f}s`",
            "",
            "## Task",
            "",
            self.task,
            "",
            "## Checks",
            "",
        ]

        for result in self.check_results:
            check_status = "PASS" if result.passed else "FAIL"
            lines.append(
                f"- **{check_status}** `{result.name}`: `{result.command}` "
                f"({result.duration_seconds:.2f}s)"
            )

        lines.extend(["", "## Changed Files", ""])
        if self.changed_files:
            lines.extend(f"- `{path}`" for path in self.changed_files)
        else:
            lines.append("- No tracked changes detected.")

        if self.disallowed_changes:
            lines.extend(["", "## Disallowed Changes", ""])
            lines.extend(f"- `{path}`" for path in self.disallowed_changes)

        if self.notes:
            lines.extend(["", "## Notes", ""])
            lines.extend(f"- {note}" for note in self.notes)

        lines.append("")
        return "\n".join(lines)
