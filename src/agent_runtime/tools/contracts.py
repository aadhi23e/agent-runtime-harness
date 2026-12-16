"""Contracts for registered executable tools."""

from collections.abc import Callable
from dataclasses import dataclass

from agent_runtime.models.contracts import ToolDefinition


@dataclass(frozen=True, slots=True)
class RegisteredTool:
    """A model-facing tool definition connected to a Python callable."""

    definition: ToolDefinition
    function: Callable[..., object]

    def __post_init__(self) -> None:
        if not isinstance(self.definition, ToolDefinition):
            raise TypeError("definition must be a ToolDefinition")

        if not callable(self.function):
            raise TypeError("function must be callable")

    @property
    def name(self) -> str:
        """Return the registered tool name."""

        return self.definition.name
