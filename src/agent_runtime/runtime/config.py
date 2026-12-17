"""Configuration for agent execution."""

from dataclasses import dataclass, field

from agent_runtime.models.contracts import GenerationConfig, ReasoningConfig
from agent_runtime.runtime.errors import AgentConfigurationError


@dataclass(frozen=True, slots=True)
class AgentRunConfig:
    """Configuration shared across a single agent run."""

    model: str
    provider: str | None = None
    max_steps: int = 8
    max_tool_calls: int = 16

    generation: GenerationConfig = field(default_factory=GenerationConfig)
    reasoning: ReasoningConfig = field(default_factory=ReasoningConfig)

    def __post_init__(self) -> None:
        if not isinstance(self.model, str) or not self.model.strip():
            raise AgentConfigurationError("model must not be empty")

        object.__setattr__(self, "model", self.model.strip())

        if self.provider is not None:
            if not isinstance(self.provider, str) or not self.provider.strip():
                raise AgentConfigurationError("provider must not be empty")

            object.__setattr__(self, "provider", self.provider.strip().lower())

        if not isinstance(self.max_steps, int) or isinstance(self.max_steps, bool):
            raise TypeError("max_steps must be an integer")

        if self.max_steps <= 0:
            raise AgentConfigurationError("max_steps must be positive")

        if not isinstance(self.max_tool_calls, int) or isinstance(
            self.max_tool_calls, bool
        ):
            raise TypeError("max_tool_calls must be an integer")

        if self.max_tool_calls < 0:
            raise AgentConfigurationError("max_tool_calls cannot be negative")

        if not isinstance(self.generation, GenerationConfig):
            raise TypeError("generation must be a GenerationConfig")

        if not isinstance(self.reasoning, ReasoningConfig):
            raise TypeError("reasoning must be a ReasoningConfig")
