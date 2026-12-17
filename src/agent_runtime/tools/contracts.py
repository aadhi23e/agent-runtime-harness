"""Contracts for registered tools and their execution results."""

import math
from collections.abc import Callable
from dataclasses import dataclass

from agent_runtime.models.contracts import ToolDefinition


@dataclass(frozen=True, slots=True)
class RegisteredTool:
    """A tool definition paired with its Python callable."""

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


@dataclass(frozen=True, slots=True)
class ToolExecutionLimits:
    """Resource limits applied to each tool execution."""

    timeout_seconds: float = 30.0
    max_output_bytes: int = 1_048_576

    def __post_init__(self) -> None:
        if (
            isinstance(self.timeout_seconds, bool)
            or not isinstance(self.timeout_seconds, (int, float))
            or not math.isfinite(self.timeout_seconds)
            or self.timeout_seconds <= 0
        ):
            raise ValueError("timeout_seconds must be a finite positive number")

        if (
            isinstance(self.max_output_bytes, bool)
            or not isinstance(self.max_output_bytes, int)
            or self.max_output_bytes <= 0
        ):
            raise ValueError("max_output_bytes must be a positive integer")


@dataclass(frozen=True, slots=True)
class ToolExecutionResult:
    """Normalized outcome of a tool invocation."""

    call_id: str
    tool_name: str
    success: bool
    result: object = None
    error_type: str | None = None
    error_message: str | None = None
    duration_ms: float = 0.0

    def __post_init__(self) -> None:
        if not self.call_id:
            raise ValueError("call_id must not be empty")

        if not self.tool_name:
            raise ValueError("tool_name must not be empty")

        if self.duration_ms < 0:
            raise ValueError("duration_ms must not be negative")

        if self.success and (
            self.error_type is not None or self.error_message is not None
        ):
            raise ValueError("Successful results cannot contain error details")

        if not self.success and (self.error_type is None or self.error_message is None):
            raise ValueError("Failed results must contain error details")
