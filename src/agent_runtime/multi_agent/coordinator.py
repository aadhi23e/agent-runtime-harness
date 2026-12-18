"""Explicit task delegation between registered agents."""

from collections.abc import Sequence
from uuid import uuid4

from agent_runtime.multi_agent.contracts import (
    AgentDelegationResult,
    AgentTask,
    AgentTaskResult,
)
from agent_runtime.multi_agent.errors import (
    AgentDelegationError,
    DelegationLimitExceededError,
)
from agent_runtime.multi_agent.registry import AgentRegistry
from agent_runtime.observability import (
    EventRecorder,
    EventType,
    NoOpEventRecorder,
    RunID,
    RuntimeEvent,
    new_run_id,
)
from agent_runtime.security.contracts import SecurityContext


class AgentCoordinator:
    """Coordinate bounded, explicit agent delegation."""

    def __init__(
        self,
        registry: AgentRegistry,
        *,
        max_delegations: int = 4,
        event_recorder: EventRecorder | None = None,
    ) -> None:
        if not isinstance(registry, AgentRegistry):
            raise TypeError("registry must be an AgentRegistry")

        if max_delegations <= 0:
            raise ValueError("max_delegations must be positive")

        self._registry = registry
        self._max_delegations = max_delegations
        self._event_recorder = event_recorder or NoOpEventRecorder()

    async def delegate(
        self,
        tasks: Sequence[AgentTask],
        *,
        security_context: SecurityContext | None = None,
    ) -> AgentDelegationResult:
        """Execute a sequence of explicitly selected agent tasks."""

        if isinstance(tasks, (str, bytes)) or not isinstance(
            tasks,
            Sequence,
        ):
            raise TypeError("tasks must be a sequence of AgentTask objects")

        if not tasks:
            raise ValueError("At least one task is required")

        if len(tasks) > self._max_delegations:
            raise DelegationLimitExceededError(
                "Delegation request exceeds the configured limit."
            )

        if not all(isinstance(task, AgentTask) for task in tasks):
            raise TypeError("tasks must contain AgentTask objects")

        if security_context is not None and not isinstance(
            security_context,
            SecurityContext,
        ):
            raise TypeError("security_context must be a SecurityContext or None")

        task_ids = [task.task_id for task in tasks]

        if len(task_ids) != len(set(task_ids)):
            raise ValueError("Task IDs must be unique within a delegation")

        delegation_id = f"delegation_{uuid4().hex}"
        run_id = new_run_id()
        results: list[AgentTaskResult] = []

        await self._emit(
            EventType.AGENT_DELEGATION_STARTED,
            run_id,
            {
                "delegation_id": delegation_id,
                "task_count": len(tasks),
            },
        )

        try:
            for task in tasks:
                definition = self._registry.get(task.agent_name)

                await self._emit(
                    EventType.AGENT_TASK_STARTED,
                    run_id,
                    {
                        "delegation_id": delegation_id,
                        "task_id": task.task_id,
                        "agent_name": task.agent_name,
                    },
                )

                result = await definition.executor.execute(
                    definition.config,
                    task.messages,
                    system_instructions=task.system_instructions,
                    developer_instructions=task.developer_instructions,
                    security_context=security_context,
                )

                results.append(
                    AgentTaskResult(
                        task_id=task.task_id,
                        agent_name=task.agent_name,
                        result=result,
                    )
                )

                await self._emit(
                    EventType.AGENT_TASK_COMPLETED,
                    run_id,
                    {
                        "delegation_id": delegation_id,
                        "task_id": task.task_id,
                        "agent_name": task.agent_name,
                        "agent_model": result.final_response.model,
                    },
                )

        except Exception as exc:
            await self._emit(
                EventType.AGENT_DELEGATION_FAILED,
                run_id,
                {
                    "delegation_id": delegation_id,
                    "completed_tasks": len(results),
                    "error_type": type(exc).__name__,
                    "error_message": str(exc),
                },
            )

            if isinstance(exc, AgentDelegationError):
                raise

            raise AgentDelegationError("Agent delegation failed.") from exc

        await self._emit(
            EventType.AGENT_DELEGATION_COMPLETED,
            run_id,
            {
                "delegation_id": delegation_id,
                "completed_tasks": len(results),
            },
        )

        return AgentDelegationResult(
            delegation_id=delegation_id,
            tasks=tuple(results),
        )

    async def _emit(
        self,
        event_type: EventType,
        run_id: RunID,
        attributes: dict[str, object],
    ) -> None:
        """Record delegation events on a best-effort basis."""

        event = RuntimeEvent.create(
            event_type,
            run_id,
            attributes=attributes,
        )

        try:
            await self._event_recorder.record(event)
        except Exception:
            return
