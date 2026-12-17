"""Execution engine for registered tools."""

import asyncio
import inspect
import json
from collections.abc import Mapping
from time import perf_counter

from agent_runtime.models.contracts import ToolCall
from agent_runtime.tools.contracts import (
    ToolExecutionLimits,
    ToolExecutionResult,
)
from agent_runtime.tools.errors import (
    ToolExecutionTimeoutError,
    ToolOutputLimitError,
    ToolOutputSerializationError,
)
from agent_runtime.tools.registry import ToolRegistry
from agent_runtime.tools.schema import ToolArgumentValidator


class ToolExecutor:
    """Validate and execute registered tools."""

    def __init__(
        self,
        registry: ToolRegistry,
        validator: ToolArgumentValidator | None = None,
        limits: ToolExecutionLimits | None = None,
    ) -> None:
        self._registry = registry
        self._validator = validator or ToolArgumentValidator()
        self._limits = limits or ToolExecutionLimits()

    async def _invoke(
        self,
        function: object,
        arguments: Mapping[str, object],
    ) -> object:
        """Invoke a synchronous or asynchronous tool callable."""

        if inspect.iscoroutinefunction(function):
            return await function(**arguments)  # type: ignore[operator]

        result = await asyncio.to_thread(
            function,  # type: ignore[arg-type]
            **arguments,
        )

        if inspect.isawaitable(result):
            return await result

        return result

    def _validate_output(self, result: object) -> None:
        """Ensure the result is JSON-serializable and within the size limit."""

        try:
            serialized = json.dumps(
                result,
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            )
        except (TypeError, ValueError, OverflowError) as exc:
            raise ToolOutputSerializationError(
                "Tool result must be JSON-serializable."
            ) from exc

        output_size = len(serialized.encode("utf-8"))

        if output_size > self._limits.max_output_bytes:
            raise ToolOutputLimitError(
                "Tool output exceeds the configured limit "
                f"of {self._limits.max_output_bytes} bytes "
                f"(received {output_size} bytes)."
            )

    async def execute(self, tool_call: ToolCall) -> ToolExecutionResult:
        """Execute a tool call and return a normalized result."""

        started_at = perf_counter()

        try:
            tool = self._registry.get(tool_call.name)

            arguments = self._validator.validate_arguments(
                tool.definition,
                tool_call.arguments,
            )

            execution_task = asyncio.create_task(self._invoke(tool.function, arguments))

            done, _ = await asyncio.wait(
                {execution_task},
                timeout=self._limits.timeout_seconds,
            )

            if not done:
                execution_task.cancel()
                raise ToolExecutionTimeoutError(
                    f"Tool '{tool_call.name}' exceeded its execution timeout "
                    f"of {self._limits.timeout_seconds} seconds."
                )

            result = await execution_task

            self._validate_output(result)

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
