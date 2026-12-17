"""Model execution entry point for the agent runtime."""

from collections.abc import Sequence

from agent_runtime.context import (
    ContextBudget,
    ContextBuilder,
    Message,
)
from agent_runtime.models import ModelRegistry
from agent_runtime.models.contracts import ModelRequest, ModelResponse
from agent_runtime.runtime.config import AgentRunConfig
from agent_runtime.runtime.errors import (
    AgentConfigurationError,
    AgentModelExecutionError,
)


class AgentExecutor:
    """Coordinate context construction and a single model generation."""

    def __init__(
        self,
        model_registry: ModelRegistry,
        context_builder: ContextBuilder,
    ) -> None:
        self._model_registry = model_registry
        self._context_builder = context_builder

    async def execute(
        self,
        config: AgentRunConfig,
        messages: Sequence[Message],
        *,
        system_instructions: str | None = None,
        developer_instructions: str | None = None,
        budget: ContextBudget | None = None,
    ) -> ModelResponse:
        """Build context and execute one model request.

        Tool calls returned by the model are preserved in ModelResponse.
        They are not executed here; tool orchestration belongs to the
        agent loop.
        """

        if not isinstance(config, AgentRunConfig):
            raise TypeError("config must be an AgentRunConfig")

        if config.provider is None:
            raise AgentConfigurationError(
                "provider must be specified in AgentRunConfig"
            )

        built_context = self._context_builder.build(
            messages,
            system_instructions=system_instructions,
            developer_instructions=developer_instructions,
            budget=budget,
        )

        adapter = self._model_registry.get(config.provider)

        request = ModelRequest(
            model=config.model,
            messages=built_context.messages,
            generation=config.generation,
            reasoning=config.reasoning,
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

        return response
