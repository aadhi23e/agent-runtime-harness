"""Sequential workflow execution with lifecycle observability."""

import asyncio
from collections.abc import Mapping
from time import perf_counter
from types import MappingProxyType

from agent_runtime.observability import (
    EventRecorder,
    EventType,
    NoOpEventRecorder,
    RunID,
    RuntimeEvent,
    StepID,
    new_run_id,
)
from agent_runtime.security.contracts import SecurityContext
from agent_runtime.workflows.contracts import (
    Workflow,
    WorkflowContext,
    WorkflowResult,
    WorkflowStatus,
    WorkflowStepResult,
    WorkflowStepStatus,
)
from agent_runtime.workflows.errors import WorkflowExecutionError


class WorkflowExecutor:
    """Execute workflow steps sequentially."""

    def __init__(
        self,
        *,
        event_recorder: EventRecorder | None = None,
    ) -> None:
        self._event_recorder = event_recorder or NoOpEventRecorder()

    async def execute(
        self,
        workflow: Workflow,
        inputs: Mapping[str, object] | None = None,
        *,
        security_context: SecurityContext | None = None,
    ) -> WorkflowResult:
        """Execute a workflow and return its result."""

        if not isinstance(workflow, Workflow):
            raise TypeError("workflow must be a Workflow")

        if security_context is not None and not isinstance(
            security_context,
            SecurityContext,
        ):
            raise TypeError("security_context must be a SecurityContext or None")

        if inputs is not None and not isinstance(inputs, Mapping):
            raise TypeError("inputs must be a mapping or None")

        run_id = new_run_id()
        workflow_id = str(run_id)
        started_at = perf_counter()

        context = WorkflowContext(
            workflow_id=workflow_id,
            workflow_name=workflow.name,
            inputs=MappingProxyType(dict(inputs or {})),
            security_context=security_context,
        )

        results: list[WorkflowStepResult] = []
        active_step_id: str | None = None
        workflow_status = WorkflowStatus.RUNNING

        await self._emit(
            EventType.WORKFLOW_STARTED,
            run_id,
            attributes={
                "workflow_id": workflow_id,
                "workflow_name": workflow.name,
                "step_count": len(workflow.steps),
            },
        )

        async def execute_steps() -> None:
            nonlocal active_step_id
            nonlocal workflow_status

            for step in workflow.steps:
                active_step_id = step.step_id
                step_started = perf_counter()

                await self._emit(
                    EventType.WORKFLOW_STEP_STARTED,
                    run_id,
                    step_id=StepID(step.step_id),
                    attributes={
                        "workflow_id": workflow_id,
                        "workflow_name": workflow.name,
                    },
                )

                timeout = (
                    step.timeout_seconds
                    if step.timeout_seconds is not None
                    else workflow.limits.step_timeout_seconds
                )

                try:
                    output = await asyncio.wait_for(
                        step.action(context),
                        timeout=timeout,
                    )

                except TimeoutError as exc:
                    duration_ms = (perf_counter() - step_started) * 1000

                    results.append(
                        WorkflowStepResult(
                            step_id=step.step_id,
                            status=WorkflowStepStatus.FAILED,
                            error_type="TimeoutError",
                            error_message="Workflow step timed out.",
                            duration_ms=duration_ms,
                        )
                    )

                    await self._emit(
                        EventType.WORKFLOW_STEP_FAILED,
                        run_id,
                        step_id=StepID(step.step_id),
                        attributes={
                            "workflow_id": workflow_id,
                            "error_type": "TimeoutError",
                            "duration_ms": duration_ms,
                        },
                    )

                    active_step_id = None

                    if workflow.stop_on_failure:
                        raise WorkflowExecutionError(
                            f"Workflow step '{step.step_id}' timed out."
                        ) from exc

                    continue

                except asyncio.CancelledError:
                    raise

                except Exception as exc:
                    duration_ms = (perf_counter() - step_started) * 1000

                    results.append(
                        WorkflowStepResult(
                            step_id=step.step_id,
                            status=WorkflowStepStatus.FAILED,
                            error_type=type(exc).__name__,
                            error_message=str(exc),
                            duration_ms=duration_ms,
                        )
                    )

                    await self._emit(
                        EventType.WORKFLOW_STEP_FAILED,
                        run_id,
                        step_id=StepID(step.step_id),
                        attributes={
                            "workflow_id": workflow_id,
                            "error_type": type(exc).__name__,
                            "error_message": str(exc),
                            "duration_ms": duration_ms,
                        },
                    )

                    active_step_id = None

                    if workflow.stop_on_failure:
                        raise WorkflowExecutionError(
                            f"Workflow step '{step.step_id}' failed."
                        ) from exc

                    continue

                duration_ms = (perf_counter() - step_started) * 1000

                results.append(
                    WorkflowStepResult(
                        step_id=step.step_id,
                        status=WorkflowStepStatus.COMPLETED,
                        output=output,
                        duration_ms=duration_ms,
                    )
                )

                await self._emit(
                    EventType.WORKFLOW_STEP_COMPLETED,
                    run_id,
                    step_id=StepID(step.step_id),
                    attributes={
                        "workflow_id": workflow_id,
                        "duration_ms": duration_ms,
                    },
                )

                active_step_id = None

            workflow_status = (
                WorkflowStatus.FAILED
                if any(result.status is WorkflowStepStatus.FAILED for result in results)
                else WorkflowStatus.COMPLETED
            )

        try:
            await asyncio.wait_for(
                execute_steps(),
                timeout=workflow.limits.timeout_seconds,
            )

        except TimeoutError:
            workflow_status = WorkflowStatus.FAILED

            if active_step_id is not None:
                results.append(
                    WorkflowStepResult(
                        step_id=active_step_id,
                        status=WorkflowStepStatus.FAILED,
                        error_type="TimeoutError",
                        error_message="Workflow execution timed out.",
                    )
                )

            self._append_skipped_steps(workflow, results)

        except WorkflowExecutionError:
            workflow_status = WorkflowStatus.FAILED
            self._append_skipped_steps(workflow, results)

        except asyncio.CancelledError:
            await self._emit(
                EventType.WORKFLOW_FAILED,
                run_id,
                attributes={
                    "workflow_id": workflow_id,
                    "reason": "cancelled",
                },
            )
            raise

        except Exception as exc:
            workflow_status = WorkflowStatus.FAILED
            self._append_skipped_steps(workflow, results)

            await self._emit(
                EventType.WORKFLOW_FAILED,
                run_id,
                attributes={
                    "workflow_id": workflow_id,
                    "error_type": type(exc).__name__,
                    "error_message": str(exc),
                },
            )

            raise WorkflowExecutionError(
                "Unexpected workflow execution failure."
            ) from exc

        duration_ms = (perf_counter() - started_at) * 1000

        event_type = (
            EventType.WORKFLOW_COMPLETED
            if workflow_status is WorkflowStatus.COMPLETED
            else EventType.WORKFLOW_FAILED
        )

        await self._emit(
            event_type,
            run_id,
            attributes={
                "workflow_id": workflow_id,
                "workflow_name": workflow.name,
                "status": workflow_status.value,
                "duration_ms": duration_ms,
                "successful_steps": sum(
                    result.status is WorkflowStepStatus.COMPLETED for result in results
                ),
                "failed_steps": sum(
                    result.status is WorkflowStepStatus.FAILED for result in results
                ),
                "skipped_steps": sum(
                    result.status is WorkflowStepStatus.SKIPPED for result in results
                ),
            },
        )

        return WorkflowResult(
            workflow_id=workflow_id,
            workflow_name=workflow.name,
            status=workflow_status,
            steps=tuple(results),
            outputs=MappingProxyType(dict(context.state)),
            duration_ms=duration_ms,
        )

    @staticmethod
    def _append_skipped_steps(
        workflow: Workflow,
        results: list[WorkflowStepResult],
    ) -> None:
        """Mark workflow steps that were not reached as skipped."""

        completed_ids = {result.step_id for result in results}

        for step in workflow.steps:
            if step.step_id not in completed_ids:
                results.append(
                    WorkflowStepResult(
                        step_id=step.step_id,
                        status=WorkflowStepStatus.SKIPPED,
                    )
                )

    async def _emit(
        self,
        event_type: EventType,
        run_id: RunID,
        *,
        step_id: StepID | None = None,
        attributes: Mapping[str, object] | None = None,
    ) -> None:
        """Record an event without interrupting workflow execution."""

        event = RuntimeEvent.create(
            event_type,
            run_id,  # RuntimeEvent expects the typed RunID.
            step_id=step_id,
            attributes=attributes,
        )

        try:
            await self._event_recorder.record(event)
        except Exception:
            return
