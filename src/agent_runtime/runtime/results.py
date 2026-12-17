"""Structured results produced by agent runtime execution."""

from dataclasses import dataclass

from agent_runtime.context import Message
from agent_runtime.models.contracts import (
    CostBreakdown,
    FinishReason,
    ModelResponse,
    ModelUsage,
    ToolCall,
)
from agent_runtime.models.metrics import ModelMetrics
from agent_runtime.tools.contracts import ToolExecutionResult


@dataclass(frozen=True, slots=True)
class AgentStepResult:
    """Result of one model invocation and its associated tool executions."""

    step_number: int
    response: ModelResponse
    tool_executions: tuple[ToolExecutionResult, ...] = ()


@dataclass(frozen=True, slots=True)
class AgentRunResult:
    """Complete result of an agent execution.

    ModelResponse remains the provider-level contract. This runtime-level
    result contains the complete orchestration history.

    Common ModelResponse properties are forwarded temporarily to make
    migration from the previous execute() return type easier.
    """

    final_response: ModelResponse
    steps: tuple[AgentStepResult, ...]

    @property
    def model_step_count(self) -> int:
        """Return the number of model invocations."""
        return len(self.steps)

    @property
    def tool_calls_executed(self) -> int:
        """Return the number of tool execution attempts, including failures."""
        return sum(len(step.tool_executions) for step in self.steps)

    @property
    def successful_tool_calls(self) -> int:
        """Return the number of successful tool executions."""
        return sum(
            execution.success
            for step in self.steps
            for execution in step.tool_executions
        )

    @property
    def failed_tool_calls(self) -> int:
        """Return the number of failed tool executions."""
        return sum(
            not execution.success
            for step in self.steps
            for execution in step.tool_executions
        )

    # Temporary compatibility properties for existing callers.

    @property
    def message(self) -> Message | None:
        """Forward the final response message."""
        return self.final_response.message

    @property
    def provider(self) -> str:
        """Forward the final response provider."""
        return self.final_response.provider

    @property
    def model(self) -> str:
        """Forward the final response model."""
        return self.final_response.model

    @property
    def finish_reason(self) -> FinishReason:
        """Forward the final response finish reason."""
        return self.final_response.finish_reason

    @property
    def tool_calls(self) -> tuple[ToolCall, ...]:
        """Forward tool calls from the final model response."""
        return self.final_response.tool_calls

    @property
    def usage(self) -> ModelUsage | None:
        """Forward usage from the final model response."""
        return self.final_response.usage

    @property
    def metrics(self) -> ModelMetrics | None:
        """Forward metrics from the final model response."""
        return self.final_response.metrics

    @property
    def cost(self) -> CostBreakdown | None:
        """Forward cost information from the final model response."""
        return self.final_response.cost
