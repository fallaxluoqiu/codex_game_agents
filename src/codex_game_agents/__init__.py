"""Public SDK entry points for codex_game_agents."""

from codex_game_agents.adapters import (
    AgentAdapter,
    AdapterResult,
    CodexCliAdapter,
    ManualAdapter,
    MockAdapter,
    OpenAIAdapter,
    get_adapter,
)
from codex_game_agents.models import CheckResult, CommandSpec, Scenario, ScoreReport
from codex_game_agents.runner import Runner, RunnerConfig

__all__ = [
    "AdapterResult",
    "AgentAdapter",
    "CheckResult",
    "CodexCliAdapter",
    "CommandSpec",
    "ManualAdapter",
    "MockAdapter",
    "OpenAIAdapter",
    "Runner",
    "RunnerConfig",
    "Scenario",
    "ScoreReport",
    "get_adapter",
]
