"""Agent execution, tool orchestration, and optional session persistence."""

import json
from collections.abc import Sequence
from time import perf_counter
from typing import cast

from agent_runtime.context import (
    ContextBudget,
    ContextBuilder,
    Message,
    MessageRole,
)
from agent_runtime.memory.protocols import SessionStore
from agent_runtime.models import ModelRegistry
from agent_runtime.models.contracts import (
    JSONValue,
    ModelRequest,
    ModelResponse,
)
from agent_runtime.observability import (
    EventRecorder,
    EventType,
    NoOpEventRecorder,
    RunID,
    RuntimeEvent,
    StepID,
    new_run_id,
    new_step_id,
)
from agent_runtime.runtime.config import AgentRunConfig
from agent_runtime.runtime.errors import (
    AgentConfigurationError,
    AgentExecutionError,
    AgentMemoryPersistenceError,
    AgentModelExecutionError,
    AgentSessionNotFoundError,
    AgentStepLimitExceededError,
    AgentToolCallLimitExceededError,
    AgentToolExecutionError,
)
from agent_runtime.runtime.results import AgentRunResult, AgentStepResult
from agent_runtime.security import SecurityContext
from agent_runtime.tools import (
    ToolExecutionResult,
    ToolExecutor,
    ToolRegistry,
)


class AgentExecutor:
    """Coordinate model generation, tools, persistence, and observability."""

    def __init__(
        self,
        model_registry: ModelRegistry,
        context_builder: ContextBuilder,
        tool_registry: ToolRegistry | None = None,
        tool_executor: ToolExecutor | None = None,
        *,
        session_store: SessionStore | None = None,
        event_recorder: EventRecorder | None = None,
    ) -> None:
        if (tool_registry is None) != (tool_executor is None):
            raise ValueError(
                "tool_registry and tool_executor must be provided together"
            )

        self._model_registry = model_registry
        self._context_builder = context_builder
        self._tool_registry = tool_registry
        self._tool_executor = tool_executor
        self._session_store = session_store
        self._event_recorder = event_recorder or NoOpEventRecorder()

    async def execute(
        self,
        config: AgentRunConfig,
        messages: Sequence[Message],
        *,
        system_instructions: str | None = None,
        developer_instructions: str | None = None,
        budget: ContextBudget | None = None,
        session_id: str | None = None,
        security_context: SecurityContext | None = None,
    ) -> AgentRunResult:
        """Run a bounded model/tool orchestration loop and emit lifecycle events."""

        self._validate_execution_inputs(config, messages)

        run_id = new_run_id()

        runtime_security_context = SecurityContext(
            principal_id=(
                security_context.principal_id if security_context is not None else None
            ),
            run_id=run_id,
        )

        await self._emit_event(
            EventType.RUN_STARTED,
            run_id,
            attributes={
                "model": config.model,
                "provider": config.provider,
                "session_backed": session_id is not None,
            },
        )

        started_at = perf_counter()

        try:
            result = await self._execute_run(
                config,
                messages,
                run_id=run_id,
                system_instructions=system_instructions,
                developer_instructions=developer_instructions,
                budget=budget,
                session_id=session_id,
                security_context=runtime_security_context,
            )
        except Exception as exc:
            await self._emit_event(
                EventType.RUN_FAILED,
                run_id,
                attributes={
                    "duration_ms": (perf_counter() - started_at) * 1000,
                    "error_type": type(exc).__name__,
                    "error_message": str(exc),
                },
            )
            raise

        await self._emit_event(
            EventType.RUN_COMPLETED,
            run_id,
            attributes={
                "duration_ms": (perf_counter() - started_at) * 1000,
                "model_step_count": result.model_step_count,
                "tool_calls_executed": result.tool_calls_executed,
                "successful_tool_calls": result.successful_tool_calls,
                "failed_tool_calls": result.failed_tool_calls,
            },
        )

        return result

    async def _execute_run(
        self,
        config: AgentRunConfig,
        messages: Sequence[Message],
        *,
        run_id: RunID,
        system_instructions: str | None,
        developer_instructions: str | None,
        budget: ContextBudget | None,
        session_id: str | None,
        security_context: SecurityContext,
    ) -> AgentRunResult:
        """Execute the orchestration loop for an already-started run."""

        if session_id is not None:
            if not isinstance(session_id, str) or not session_id.strip():
                raise AgentConfigurationError("session_id must be a non-empty string")

            session_id = session_id.strip()

            if self._session_store is None:
                raise AgentConfigurationError(
                    "A SessionStore must be configured to execute with session_id"
                )

        if config.provider is None:
            raise AgentConfigurationError(
                "provider must be specified in AgentRunConfig"
            )

        try:
            adapter = self._model_registry.get(config.provider)
        except Exception as exc:
            raise AgentConfigurationError(
                f"No model adapter is registered for provider '{config.provider}'"
            ) from exc

        if session_id is None:
            conversation = list(messages)
        else:
            conversation = await self._load_session_messages(session_id)

            for message in messages:
                await self._persist_session_message(session_id, message)
                conversation.append(message)

        steps: list[AgentStepResult] = []
        tool_calls_executed = 0

        for step_number in range(1, config.max_steps + 1):
            try:
                built_context = self._context_builder.build(
                    conversation,
                    system_instructions=system_instructions,
                    developer_instructions=developer_instructions,
                    budget=budget,
                )
            except Exception as exc:
                raise AgentExecutionError("Failed to build the model context") from exc

            definitions = (
                self._tool_registry.get_definitions()
                if self._tool_registry is not None
                else ()
            )

            request = ModelRequest(
                model=config.model,
                messages=built_context.messages,
                generation=config.generation,
                reasoning=config.reasoning,
                tools=definitions,
            )

            step_id = new_step_id()
            model_started_at = perf_counter()

            await self._emit_event(
                EventType.MODEL_CALL_STARTED,
                run_id,
                step_id=step_id,
                provider=config.provider,
                model=config.model,
                attributes={"step_number": step_number},
            )

            try:
                response = await adapter.generate(request)
            except Exception as exc:
                raise AgentModelExecutionError(
                    f"Model generation failed for provider '{config.provider}' "
                    f"and model '{config.model}'"
                ) from exc

            model_duration_ms = (perf_counter() - model_started_at) * 1000

            if not isinstance(response, ModelResponse):
                raise AgentModelExecutionError(
                    "Model adapter returned an invalid response; expected ModelResponse"
                )

            await self._emit_event(
                EventType.MODEL_CALL_COMPLETED,
                run_id,
                step_id=step_id,
                provider=response.provider,
                model=response.model,
                attributes={
                    "step_number": step_number,
                    "duration_ms": model_duration_ms,
                    "finish_reason": response.finish_reason.value,
                    "tool_call_count": len(response.tool_calls),
                },
            )

            if response.tool_calls:
                if self._tool_registry is None or self._tool_executor is None:
                    raise AgentExecutionError(
                        "The model returned tool calls, but no Tool Engine "
                        "was configured"
                    )

                requested_calls = len(response.tool_calls)
                remaining_calls = config.max_tool_calls - tool_calls_executed

                if requested_calls > remaining_calls:
                    raise AgentToolCallLimitExceededError(
                        f"Agent tool-call limit of {config.max_tool_calls} "
                        f"would be exceeded: {tool_calls_executed} already "
                        f"executed, {requested_calls} requested"
                    )

                assistant_tool_message = self._build_assistant_tool_message(response)

                await self._persist_and_append(
                    conversation,
                    assistant_tool_message,
                    session_id,
                )

                step_tool_executions: list[ToolExecutionResult] = []

                for tool_call in response.tool_calls:
                    tool_started_at = perf_counter()

                    await self._emit_event(
                        EventType.TOOL_EXECUTION_STARTED,
                        run_id,
                        step_id=step_id,
                        tool_call_id=tool_call.id,
                        attributes={"tool_name": tool_call.name},
                    )

                    try:
                        result = await self._tool_executor.execute(
                            tool_call,
                            security_context=security_context,
                        )
                    except Exception as exc:
                        await self._emit_event(
                            EventType.TOOL_EXECUTION_COMPLETED,
                            run_id,
                            step_id=step_id,
                            tool_call_id=tool_call.id,
                            attributes={
                                "tool_name": tool_call.name,
                                "duration_ms": (perf_counter() - tool_started_at)
                                * 1000,
                                "success": False,
                                "error_type": type(exc).__name__,
                                "error_message": str(exc),
                            },
                        )
                        raise AgentToolExecutionError(
                            f"Tool engine failed while executing '{tool_call.name}'"
                        ) from exc

                    tool_duration_ms = (perf_counter() - tool_started_at) * 1000

                    if not isinstance(result, ToolExecutionResult):
                        await self._emit_event(
                            EventType.TOOL_EXECUTION_COMPLETED,
                            run_id,
                            step_id=step_id,
                            tool_call_id=tool_call.id,
                            attributes={
                                "tool_name": tool_call.name,
                                "duration_ms": tool_duration_ms,
                                "success": False,
                                "error_type": "InvalidToolExecutionResult",
                            },
                        )
                        raise AgentToolExecutionError(
                            "Tool executor returned an invalid result; "
                            "expected ToolExecutionResult"
                        )

                    await self._emit_event(
                        EventType.TOOL_EXECUTION_COMPLETED,
                        run_id,
                        step_id=step_id,
                        tool_call_id=result.call_id,
                        attributes={
                            "tool_name": result.tool_name,
                            "duration_ms": tool_duration_ms,
                            "success": result.success,
                            "error_type": result.error_type,
                        },
                    )

                    step_tool_executions.append(result)
                    tool_calls_executed += 1

                    tool_result_message = self._build_tool_result_message(result)

                    await self._persist_and_append(
                        conversation,
                        tool_result_message,
                        session_id,
                    )

                steps.append(
                    AgentStepResult(
                        step_number=step_number,
                        response=response,
                        tool_executions=tuple(step_tool_executions),
                    )
                )

                if step_number == config.max_steps:
                    raise AgentStepLimitExceededError(
                        f"Agent reached its maximum of {config.max_steps} "
                        "model steps while tool calls were still pending"
                    )

                continue

            steps.append(
                AgentStepResult(
                    step_number=step_number,
                    response=response,
                )
            )

            if response.message is not None:
                await self._persist_and_append(
                    conversation,
                    response.message,
                    session_id,
                )

            return AgentRunResult(
                final_response=response,
                steps=tuple(steps),
            )

        raise AgentStepLimitExceededError(
            f"Agent exceeded its maximum of {config.max_steps} model steps"
        )

    async def _emit_event(
        self,
        event_type: EventType,
        run_id: RunID,
        *,
        step_id: StepID | None = None,
        tool_call_id: str | None = None,
        provider: str | None = None,
        model: str | None = None,
        attributes: dict[str, object] | None = None,
    ) -> None:
        """Record an event without allowing recorder failures to break a run."""

        event = RuntimeEvent.create(
            event_type,
            run_id,
            step_id=step_id,
            tool_call_id=tool_call_id,
            provider=provider,
            model=model,
            attributes=attributes,
        )

        try:
            await self._event_recorder.record(event)
        except Exception:
            # Observability is best-effort by default. A recorder failure must
            # not interrupt model execution, tool execution, or persistence.
            return

    async def _load_session_messages(
        self,
        session_id: str,
    ) -> list[Message]:
        """Load the existing conversation history for a session."""

        if self._session_store is None:
            raise AgentConfigurationError("No SessionStore is configured")

        try:
            session = await self._session_store.get_session(session_id)

            if session is None:
                raise AgentSessionNotFoundError(
                    f"Session {session_id!r} does not exist"
                )

            return list(await self._session_store.list_messages(session_id))

        except AgentSessionNotFoundError:
            raise
        except Exception as exc:
            raise AgentMemoryPersistenceError(
                f"Could not load session {session_id!r}"
            ) from exc

    async def _persist_session_message(
        self,
        session_id: str,
        message: Message,
    ) -> None:
        """Persist one message to the active session."""

        if self._session_store is None:
            raise AgentConfigurationError("No SessionStore is configured")

        try:
            await self._session_store.append_message(session_id, message)
        except Exception as exc:
            raise AgentMemoryPersistenceError(
                f"Could not persist a message for session {session_id!r}"
            ) from exc

    async def _persist_and_append(
        self,
        conversation: list[Message],
        message: Message,
        session_id: str | None,
    ) -> None:
        """Persist a message when session-backed, then update local history."""

        if session_id is not None:
            await self._persist_session_message(session_id, message)

        conversation.append(message)

    @staticmethod
    def _validate_execution_inputs(
        config: AgentRunConfig,
        messages: Sequence[Message],
    ) -> None:
        """Validate inputs before starting an agent run."""

        if not isinstance(config, AgentRunConfig):
            raise TypeError("config must be an AgentRunConfig")

        if isinstance(messages, (str, bytes)) or not isinstance(messages, Sequence):
            raise TypeError("messages must be a sequence of Message objects")

        if not messages:
            raise AgentExecutionError("At least one conversation message is required")

        if not all(isinstance(message, Message) for message in messages):
            raise TypeError("messages must contain only Message objects")

    @staticmethod
    def _build_assistant_tool_message(
        response: ModelResponse,
    ) -> Message:
        """Preserve the assistant's structured tool-call history."""

        tool_calls = tuple(
            {
                "id": call.id,
                "name": call.name,
                "arguments": dict(call.arguments),
            }
            for call in response.tool_calls
        )

        content = response.message.content if response.message is not None else ()

        return Message(
            role=MessageRole.ASSISTANT,
            content=content,
            tool_calls=tool_calls,
        )

    @staticmethod
    def _build_tool_result_message(
        result: ToolExecutionResult,
    ) -> Message:
        """Convert a tool execution result into a model-readable message."""

        if result.success:
            content_data: JSONValue = cast(JSONValue, result.result)
        else:
            content_data = {
                "error": {
                    "type": result.error_type,
                    "message": result.error_message,
                }
            }

        content = json.dumps(
            content_data,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )

        return Message(
            role=MessageRole.TOOL,
            content=content,
            name=result.tool_name,
            tool_call_id=result.call_id,
        )
