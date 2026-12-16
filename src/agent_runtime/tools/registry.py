"""Registry for locally executable tools."""

from collections.abc import Callable

from agent_runtime.models.contracts import ToolDefinition
from agent_runtime.tools.contracts import RegisteredTool
from agent_runtime.tools.errors import (
    ToolAlreadyRegisteredError,
    ToolNotFoundError,
)
from agent_runtime.tools.schema import ToolArgumentValidator


class ToolRegistry:
    """Store and manage registered Python tools."""

    def __init__(self) -> None:
        self._tools: dict[str, RegisteredTool] = {}
        self._validator = ToolArgumentValidator()

    def register(
        self,
        definition: ToolDefinition,
        function: Callable[..., object],
    ) -> RegisteredTool:
        """Register a tool after validating its parameter schema."""

        tool = RegisteredTool(
            definition=definition,
            function=function,
        )

        if tool.name in self._tools:
            raise ToolAlreadyRegisteredError(
                f"Tool '{tool.name}' is already registered."
            )

        self._validator.validate_schema(definition)

        self._tools[tool.name] = tool
        return tool

    def get(self, name: str) -> RegisteredTool:
        """Return a registered tool by name."""

        if not isinstance(name, str) or not name.strip():
            raise ValueError("Tool name must not be empty.")

        try:
            return self._tools[name]
        except KeyError:
            raise ToolNotFoundError(f"Tool '{name}' is not registered.") from None

    def unregister(self, name: str) -> RegisteredTool:
        """Remove and return a registered tool."""

        if not isinstance(name, str) or not name.strip():
            raise ValueError("Tool name must not be empty.")

        try:
            return self._tools.pop(name)
        except KeyError:
            raise ToolNotFoundError(f"Tool '{name}' is not registered.") from None

    def list_tools(self) -> tuple[RegisteredTool, ...]:
        """Return registered tools in registration order."""

        return tuple(self._tools.values())

    def get_definitions(self) -> tuple[ToolDefinition, ...]:
        """Return model-facing definitions for all registered tools."""

        return tuple(tool.definition for tool in self._tools.values())

    def __contains__(self, name: object) -> bool:
        return name in self._tools

    def __len__(self) -> int:
        return len(self._tools)
