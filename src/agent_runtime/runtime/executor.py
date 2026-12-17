"""Agent execution and tool orchestration."""

import json
from collections.abc import Sequence
from typing import cast

from agent_runtime.context import (
    ContextBudget,
    ContextBuilder,
    Message,
    MessageRole,
)
from agent_runtime.models import ModelRegistry
from agent_runtime.models.contracts import (
    JSONValue,
    ModelRequest,
    ModelResponse,
)
from agent_runtime.runtime.config import AgentRunConfig
from agent_runtime.runtime.errors import (
    AgentConfigurationError,
    AgentExecutionError,
    AgentModelExecutionError,
    AgentStepLimitExceededError,
)
from agent_runtime.tools import (
    ToolExecutionResult,
    ToolExecutor,
    ToolRegistry,
)


class AgentExecutor:
    """Coordinate model generation and local tool execution."""

    def __init__(
        self,
        model_registry: ModelRegistry,
        context_builder: ContextBuilder,
        tool_registry: ToolRegistry | None = None,
        tool_executor: ToolExecutor | None = None,
    ) -> None:
        self._model_registry = model_registry
        self._context_builder = context_builder
        self._tool_registry = tool_registry
        self._tool_executor = tool_executor

        if (tool_registry is None) != (tool_executor is None):
            raise ValueError(
                "tool_registry and tool_executor must be provided together"
            )

    async def execute(
        self,
        config: AgentRunConfig,
        messages: Sequence[Message],
        *,
        system_instructions: str | None = None,
        developer_instructions: str | None = None,
        budget: ContextBudget | None = None,
    ) -> ModelResponse:
        """Run a bounded model/tool orchestration loop."""

        if not isinstance(config, AgentRunConfig):
            raise TypeError("config must be an AgentRunConfig")

        if config.provider is None:
            raise AgentConfigurationError(
                "provider must be specified in AgentRunConfig"
            )

        adapter = self._model_registry.get(config.provider)

        conversation = list(messages)

        if not conversation:
            raise AgentExecutionError("At least one conversation message is required")

        for step in range(1, config.max_steps + 1):
            built_context = self._context_builder.build(
                conversation,
                system_instructions=system_instructions,
                developer_instructions=developer_instructions,
                budget=budget,
            )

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

            try:
                response = await adapter.generate(request)
            except Exception as exc:
                raise AgentModelExecutionError(
                    f"Model generation failed for provider '{config.provider}' "
                    f"and model '{config.model}'"
                ) from exc

            if not isinstance(response, ModelResponse):
                raise AgentModelExecutionError(
                    "Model adapter returned an invalid response; expected ModelResponse"
                )

            if response.tool_calls:
                if self._tool_registry is None or self._tool_executor is None:
                    raise AgentExecutionError(
                        "The model returned tool calls, but no Tool Engine "
                        "was configured"
                    )

                conversation.append(self._build_assistant_tool_message(response))

                for tool_call in response.tool_calls:
                    result = await self._tool_executor.execute(tool_call)
                    conversation.append(self._build_tool_result_message(result))

                if step == config.max_steps:
                    raise AgentStepLimitExceededError(
                        f"Agent reached its maximum of {config.max_steps} "
                        "model steps while tool calls were still pending"
                    )

                continue

            if response.message is not None:
                conversation.append(response.message)

            return response

        raise AgentStepLimitExceededError(
            f"Agent exceeded its maximum of {config.max_steps} model steps"
        )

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
