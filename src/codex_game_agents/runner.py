"""Scenario runner implementation."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from codex_game_agents.adapters import AgentAdapter, AdapterResult, ManualAdapter
from codex_game_agents.exceptions import AdapterError, CodexGameAgentsError, RunNotFoundError
from codex_game_agents.models import CheckResult, CommandSpec, Scenario, ScoreReport


@dataclass(frozen=True)
class RunnerConfig:
    """Configuration for scenario runs."""

    artifact_root: Path = Path(".codex-game/runs")
    keep_workspace: bool = True


class Runner:
    """Prepare, execute, check, and record one scenario run."""

    def __init__(self, config: RunnerConfig | None = None) -> None:
        self.config = config or RunnerConfig()

    def run(
        self,
        scenario: Scenario,
        adapter: AgentAdapter | None = None,
        *,
        run_id: str | None = None,
    ) -> ScoreReport:
        adapter = adapter or ManualAdapter()
        run_id = run_id or self._new_run_id(scenario.id)
        artifact_dir = self.config.artifact_root.resolve() / run_id
        workspace_dir = artifact_dir / "workspace"
        artifact_dir.mkdir(parents=True, exist_ok=False)

        started_at = datetime.now(timezone.utc)
        setup_results: list[CheckResult] = []
        check_results: list[CheckResult] = []
        notes: list[str] = []
        adapter_metadata = {}

        try:
            self._prepare_workspace(scenario, workspace_dir)
            self._git(workspace_dir, "init")
            self._git(workspace_dir, "config", "user.email", "codex-game-agents@example.invalid")
            self._git(workspace_dir, "config", "user.name", "codex_game_agents")
            self._git(workspace_dir, "add", ".")
            self._git(workspace_dir, "commit", "-m", "baseline")

            setup_results = [self._run_command(spec, workspace_dir) for spec in scenario.setup]
            failed_setup = [result for result in setup_results if not result.passed]
            if failed_setup:
                notes.append("Setup failed; adapter was not invoked.")
            else:
                adapter_result = adapter.run(scenario, workspace_dir, artifact_dir)
                notes.extend(adapter_result.notes)
                adapter_metadata = adapter_result.metadata
                check_results = [self._run_command(spec, workspace_dir) for spec in scenario.checks]

            changed_files = self._changed_files(workspace_dir)
            disallowed_changes = self._disallowed_changes(changed_files, scenario.allowed_paths)
            finished_at = datetime.now(timezone.utc)

            report = ScoreReport.create(
                run_id=run_id,
                scenario=scenario,
                adapter=getattr(adapter, "name", adapter.__class__.__name__),
                started_at=started_at,
                finished_at=finished_at,
                setup_results=setup_results,
                check_results=check_results,
                changed_files=changed_files,
                disallowed_changes=disallowed_changes,
                artifact_dir=artifact_dir,
                notes=notes,
                adapter_metadata=adapter_metadata,
            )
            self._write_report(report, artifact_dir)
            self._write_latest(run_id)
            return report
        except Exception as exc:
            finished_at = datetime.now(timezone.utc)
            error_path = artifact_dir / "error.json"
            error_path.write_text(
                json.dumps(
                    {
                        "run_id": run_id,
                        "scenario_id": scenario.id,
                        "error_type": exc.__class__.__name__,
                        "message": str(exc),
                        "started_at": started_at.isoformat(),
                        "finished_at": finished_at.isoformat(),
                    },
                    indent=2,
                    sort_keys=True,
                ),
                encoding="utf-8",
            )
            self._write_latest(run_id)
            if isinstance(exc, CodexGameAgentsError):
                raise
            raise CodexGameAgentsError(str(exc)) from exc

    def score(self, run_id: str) -> ScoreReport:
        return ScoreReport.load(self.resolve_report_path(run_id))

    def resolve_report_path(self, run_id: str) -> Path:
        resolved_run_id = self._resolve_run_id(run_id)
        report_path = self.config.artifact_root.resolve() / resolved_run_id / "report.json"
        if not report_path.exists():
            raise RunNotFoundError(f"Run report not found: {run_id}")
        return report_path

    def _prepare_workspace(self, scenario: Scenario, workspace_dir: Path) -> None:
        if scenario.workspace is None:
            workspace_dir.mkdir(parents=True, exist_ok=True)
        else:
            ignore = shutil.ignore_patterns("__pycache__", ".pytest_cache", ".git")
            shutil.copytree(scenario.workspace, workspace_dir, ignore=ignore)
        self._write_default_gitignore(workspace_dir)

    @staticmethod
    def _write_default_gitignore(workspace_dir: Path) -> None:
        gitignore = workspace_dir / ".gitignore"
        defaults = ["__pycache__/", ".pytest_cache/", "*.py[cod]", ".coverage"]
        existing = gitignore.read_text(encoding="utf-8").splitlines() if gitignore.exists() else []
        updated = list(existing)
        for pattern in defaults:
            if pattern not in existing:
                updated.append(pattern)
        gitignore.write_text("\n".join(updated).strip() + "\n", encoding="utf-8")

    def _run_command(self, spec: CommandSpec, cwd: Path) -> CheckResult:
        started = datetime.now(timezone.utc)
        try:
            result = subprocess.run(
                spec.command,
                cwd=cwd,
                shell=True,
                text=True,
                capture_output=True,
                timeout=spec.timeout_seconds,
                check=False,
            )
            exit_code = result.returncode
            stdout = result.stdout
            stderr = result.stderr
        except subprocess.TimeoutExpired as exc:
            exit_code = 124
            stdout = exc.stdout or ""
            stderr = (exc.stderr or "") + f"\nTimed out after {spec.timeout_seconds}s"

        finished = datetime.now(timezone.utc)
        return CheckResult(
            name=spec.name,
            command=spec.command,
            passed=exit_code == 0,
            exit_code=exit_code,
            stdout=stdout,
            stderr=stderr,
            duration_seconds=(finished - started).total_seconds(),
        )

    def _git(self, cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            ["git", *args],
            cwd=cwd,
            text=True,
            capture_output=True,
            check=False,
        )
        if result.returncode != 0:
            raise CodexGameAgentsError(
                f"git {' '.join(args)} failed with code {result.returncode}: {result.stderr}"
            )
        return result

    def _changed_files(self, cwd: Path) -> list[str]:
        result = self._git(cwd, "status", "--short")
        changed: list[str] = []
        for line in result.stdout.splitlines():
            if not line:
                continue
            path = line[3:].strip()
            if " -> " in path:
                path = path.split(" -> ", 1)[1]
            changed.append(path.replace(os.sep, "/"))
        return sorted(changed)

    @staticmethod
    def _disallowed_changes(changed_files: list[str], allowed_paths: list[str]) -> list[str]:
        normalized_allowed = [path.rstrip("/").replace("\\", "/") for path in allowed_paths]
        disallowed: list[str] = []
        for changed in changed_files:
            normalized_changed = changed.replace("\\", "/")
            if not any(
                normalized_changed == allowed
                or normalized_changed.startswith(f"{allowed}/")
                or (allowed.endswith("*") and normalized_changed.startswith(allowed[:-1]))
                for allowed in normalized_allowed
            ):
                disallowed.append(changed)
        return disallowed

    def _write_report(self, report: ScoreReport, artifact_dir: Path) -> None:
        (artifact_dir / "report.json").write_text(report.to_json(), encoding="utf-8")
        (artifact_dir / "report.md").write_text(report.to_markdown(), encoding="utf-8")

    def _write_latest(self, run_id: str) -> None:
        latest_path = self.config.artifact_root.resolve() / "latest"
        latest_path.parent.mkdir(parents=True, exist_ok=True)
        latest_path.write_text(run_id, encoding="utf-8")

    def _resolve_run_id(self, run_id: str) -> str:
        if run_id != "latest":
            return run_id
        latest_path = self.config.artifact_root.resolve() / "latest"
        if not latest_path.exists():
            raise RunNotFoundError("No latest run exists yet.")
        return latest_path.read_text(encoding="utf-8").strip()

    @staticmethod
    def _new_run_id(scenario_id: str) -> str:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        suffix = uuid.uuid4().hex[:8]
        return f"{timestamp}-{scenario_id}-{suffix}"
