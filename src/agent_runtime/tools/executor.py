"""Validate, authorize, and execute registered tools."""

import asyncio
import inspect
import json
from collections.abc import Mapping
from time import perf_counter

from agent_runtime.models.contracts import ToolCall
from agent_runtime.security import (
    ApprovalCoordinator,
    PermissionDecision,
    PermissionPolicy,
    PermissionRequest,
    SecurityContext,
)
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
    """Validate, authorize, and execute registered tools."""

    def __init__(
        self,
        registry: ToolRegistry,
        validator: ToolArgumentValidator | None = None,
        limits: ToolExecutionLimits | None = None,
        *,
        permission_policy: PermissionPolicy | None = None,
        approval_coordinator: ApprovalCoordinator | None = None,
    ) -> None:
        if permission_policy is None and approval_coordinator is not None:
            raise ValueError("approval_coordinator requires a permission_policy")

        self._registry = registry
        self._validator = validator or ToolArgumentValidator()
        self._limits = limits or ToolExecutionLimits()
        self._permission_policy = permission_policy
        self._approval_coordinator = (
            approval_coordinator or ApprovalCoordinator()
            if permission_policy is not None
            else None
        )

    async def _authorize(
        self,
        tool_call: ToolCall,
        arguments: Mapping[str, object],
        security_context: SecurityContext | None,
    ) -> None:
        """Authorize a validated tool call before invoking its function."""

        if self._permission_policy is None:
            return

        permission_request = PermissionRequest(
            tool_name=tool_call.name,
            tool_call_id=tool_call.id,
            principal_id=(
                security_context.principal_id if security_context is not None else None
            ),
            run_id=(security_context.run_id if security_context is not None else None),
            arguments=arguments,
        )

        decision = await self._permission_policy.evaluate(permission_request)

        if not isinstance(decision, PermissionDecision):
            raise TypeError(
                "Permission policy returned an invalid decision; "
                "expected PermissionDecision"
            )

        if self._approval_coordinator is None:
            raise RuntimeError("Security approval coordinator is not configured")

        await self._approval_coordinator.authorize(
            permission_request,
            decision,
        )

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

    async def execute(
        self,
        tool_call: ToolCall,
        *,
        security_context: SecurityContext | None = None,
    ) -> ToolExecutionResult:
        """Authorize and execute a tool call."""

        started_at = perf_counter()

        try:
            tool = self._registry.get(tool_call.name)

            arguments = self._validator.validate_arguments(
                tool.definition,
                tool_call.arguments,
            )

            await self._authorize(
                tool_call,
                arguments,
                security_context,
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
