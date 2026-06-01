"""Package-specific exceptions."""


class CodexGameAgentsError(Exception):
    """Base exception for expected codex_game_agents failures."""


class ScenarioValidationError(CodexGameAgentsError):
    """Raised when a scenario definition is missing required data."""


class AdapterError(CodexGameAgentsError):
    """Raised when an agent adapter cannot run."""


class RunNotFoundError(CodexGameAgentsError):
    """Raised when a saved run cannot be located."""
