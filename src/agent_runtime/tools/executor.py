"""Execution engine for registered tools."""

import asyncio
import inspect
from time import perf_counter

from agent_runtime.models.contracts import ToolCall
from agent_runtime.tools.contracts import ToolExecutionResult
from agent_runtime.tools.registry import ToolRegistry
from agent_runtime.tools.schema import ToolArgumentValidator


class ToolExecutor:
    """Validate and execute registered tools."""

    def __init__(
        self,
        registry: ToolRegistry,
        validator: ToolArgumentValidator | None = None,
    ) -> None:
        self._registry = registry
        self._validator = validator or ToolArgumentValidator()

    async def execute(self, tool_call: ToolCall) -> ToolExecutionResult:
        """Execute a tool call and return a normalized result.

        Synchronous functions run in a worker thread so they do not
        block the event loop. Asynchronous functions are awaited.
        """

        started_at = perf_counter()

        try:
            tool = self._registry.get(tool_call.name)

            arguments = self._validator.validate_arguments(
                tool.definition,
                tool_call.arguments,
            )

            result = await asyncio.to_thread(
                tool.function,
                **arguments,
            )

            if inspect.isawaitable(result):
                result = await result

            return ToolExecutionResult(
                call_id=tool_call.id,
                tool_name=tool_call.name,
                success=True,
                result=result,
                duration_ms=(perf_counter() - started_at) * 1000,
            )

        except Exception as exc:
            return ToolExecutionResult(
                call_id=tool_call.id,
                tool_name=tool_call.name,
                success=False,
                error_type=type(exc).__name__,
                error_message=str(exc) or type(exc).__name__,
                duration_ms=(perf_counter() - started_at) * 1000,
            )
