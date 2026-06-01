"""Agent adapters used by the runner."""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from codex_game_agents.exceptions import AdapterError
from codex_game_agents.models import Scenario


@dataclass(frozen=True)
class AdapterResult:
    """Result returned by an agent adapter."""

    notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


class AgentAdapter(Protocol):
    """Protocol for agent adapters."""

    name: str

    def run(self, scenario: Scenario, workspace: Path, artifacts: Path) -> AdapterResult:
        """Apply the adapter to the prepared workspace."""


class ManualAdapter:
    """No-op adapter for human/manual runs."""

    name = "manual"

    def run(self, scenario: Scenario, workspace: Path, artifacts: Path) -> AdapterResult:
        prompt_path = artifacts / "task.md"
        prompt_path.write_text(_task_markdown(scenario), encoding="utf-8")
        return AdapterResult(
            notes=[
                "Manual adapter did not change the workspace.",
                f"Task prompt saved to {prompt_path.name}.",
            ],
            metadata={"prompt_path": str(prompt_path)},
        )


class MockAdapter:
    """Deterministic offline adapter driven by scenario mock actions."""

    name = "mock"

    def run(self, scenario: Scenario, workspace: Path, artifacts: Path) -> AdapterResult:
        actions = scenario.mock.get("actions", [])
        if not isinstance(actions, list):
            raise AdapterError("mock.actions must be a list")

        notes: list[str] = []
        for index, action in enumerate(actions, start=1):
            if not isinstance(action, dict):
                raise AdapterError(f"mock action {index} must be a mapping")
            action_type = action.get("type")
            if action_type == "write_file":
                rel_path = _require_relative_path(action.get("path"), f"mock action {index}")
                content = action.get("content")
                if not isinstance(content, str):
                    raise AdapterError(f"mock action {index}.content must be a string")
                destination = _safe_join(workspace, rel_path)
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_text(content, encoding="utf-8")
                notes.append(f"Mock wrote {rel_path}.")
            elif action_type == "append_file":
                rel_path = _require_relative_path(action.get("path"), f"mock action {index}")
                content = action.get("content")
                if not isinstance(content, str):
                    raise AdapterError(f"mock action {index}.content must be a string")
                destination = _safe_join(workspace, rel_path)
                destination.parent.mkdir(parents=True, exist_ok=True)
                with destination.open("a", encoding="utf-8") as handle:
                    handle.write(content)
                notes.append(f"Mock appended {rel_path}.")
            else:
                raise AdapterError(f"Unsupported mock action type: {action_type!r}")

        (artifacts / "task.md").write_text(_task_markdown(scenario), encoding="utf-8")
        return AdapterResult(notes=notes or ["Mock adapter had no actions."])


class CodexCliAdapter:
    """Adapter that invokes a local Codex CLI command."""

    name = "codex-cli"

    def __init__(self, command: str | None = None, timeout_seconds: int = 900) -> None:
        self.command = command or os.environ.get("CGA_CODEX_COMMAND", "codex")
        self.timeout_seconds = timeout_seconds

    def run(self, scenario: Scenario, workspace: Path, artifacts: Path) -> AdapterResult:
        prompt = _task_markdown(scenario)
        prompt_path = artifacts / "task.md"
        prompt_path.write_text(prompt, encoding="utf-8")

        executable = shutil.which(self.command)
        if executable is None:
            raise AdapterError(
                f"Codex CLI command {self.command!r} was not found. "
                "Install Codex CLI or set CGA_CODEX_COMMAND."
            )

        result = subprocess.run(
            [executable, prompt],
            cwd=workspace,
            text=True,
            capture_output=True,
            timeout=self.timeout_seconds,
            check=False,
        )
        (artifacts / "codex-cli.stdout.txt").write_text(result.stdout, encoding="utf-8")
        (artifacts / "codex-cli.stderr.txt").write_text(result.stderr, encoding="utf-8")

        if result.returncode != 0:
            raise AdapterError(f"Codex CLI exited with code {result.returncode}")

        return AdapterResult(
            notes=["Codex CLI adapter completed."],
            metadata={"command": executable, "prompt_path": str(prompt_path)},
        )


class OpenAIAdapter:
    """Optional OpenAI Responses API adapter."""

    name = "openai"

    def __init__(self, model: str | None = None) -> None:
        self.model = model or os.environ.get("CGA_OPENAI_MODEL")

    def run(self, scenario: Scenario, workspace: Path, artifacts: Path) -> AdapterResult:
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise AdapterError("Install the OpenAI extra with `pip install -e .[openai]`.") from exc

        if not os.environ.get("OPENAI_API_KEY"):
            raise AdapterError("OPENAI_API_KEY is required for the OpenAI adapter.")
        if not self.model:
            raise AdapterError("CGA_OPENAI_MODEL is required for the OpenAI adapter.")

        prompt = (
            _task_markdown(scenario)
            + "\n\nReturn a concise maintenance plan and patch instructions. "
            "This v0.1 adapter records the response but does not auto-apply patches."
        )
        prompt_path = artifacts / "task.md"
        prompt_path.write_text(prompt, encoding="utf-8")

        client = OpenAI()
        response = client.responses.create(
            model=self.model,
            input=prompt,
        )
        output_text = getattr(response, "output_text", "")
        (artifacts / "openai-response.txt").write_text(output_text, encoding="utf-8")

        return AdapterResult(
            notes=[
                "OpenAI adapter recorded model output but did not mutate the workspace.",
                "Use codex-cli or a custom adapter for patch application.",
            ],
            metadata={"model": self.model, "prompt_path": str(prompt_path)},
        )


def get_adapter(name: str) -> AgentAdapter:
    normalized = name.strip().lower()
    if normalized == "manual":
        return ManualAdapter()
    if normalized == "mock":
        return MockAdapter()
    if normalized in {"codex", "codex-cli"}:
        return CodexCliAdapter()
    if normalized == "openai":
        return OpenAIAdapter()
    raise AdapterError(f"Unknown adapter: {name}")


def _task_markdown(scenario: Scenario) -> str:
    allowed = "\n".join(f"- `{path}`" for path in scenario.allowed_paths)
    return (
        f"# {scenario.title}\n\n"
        f"Scenario: `{scenario.id}`\n\n"
        "## Task\n\n"
        f"{scenario.task}\n\n"
        "## Allowed Paths\n\n"
        f"{allowed}\n"
    )


def _require_relative_path(value: Any, context: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AdapterError(f"{context}.path must be a non-empty string")
    candidate = Path(value)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise AdapterError(f"{context}.path must be relative and stay inside the workspace")
    return value


def _safe_join(root: Path, rel_path: str) -> Path:
    destination = (root / rel_path).resolve()
    root_resolved = root.resolve()
    if root_resolved != destination and root_resolved not in destination.parents:
        raise AdapterError(f"Path escapes workspace: {rel_path}")
    return destination
