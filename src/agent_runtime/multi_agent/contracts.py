"""Contracts for explicit multi-agent delegation."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from agent_runtime.context.messages import Message
from agent_runtime.runtime.config import AgentRunConfig
from agent_runtime.runtime.executor import AgentExecutor
from agent_runtime.runtime.results import AgentRunResult


@dataclass(frozen=True, slots=True)
class AgentDefinition:
    """A registered agent and its execution configuration."""

    name: str
    executor: AgentExecutor
    config: AgentRunConfig
    description: str = ""

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Agent name must not be empty")

        if not isinstance(self.executor, AgentExecutor):
            raise TypeError("executor must be an AgentExecutor")

        if not isinstance(self.config, AgentRunConfig):
            raise TypeError("config must be an AgentRunConfig")


@dataclass(frozen=True, slots=True)
class AgentTask:
    """A task explicitly delegated to a registered agent."""

    agent_name: str
    messages: Sequence[Message]
    task_id: str
    system_instructions: str | None = None
    developer_instructions: str | None = None
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.agent_name.strip():
            raise ValueError("agent_name must not be empty")

        if not self.task_id.strip():
            raise ValueError("task_id must not be empty")

        if not self.messages:
            raise ValueError("messages must not be empty")

        if not all(isinstance(message, Message) for message in self.messages):
            raise TypeError("messages must contain Message objects")


@dataclass(frozen=True, slots=True)
class AgentTaskResult:
    """Result of a delegated agent task."""

    task_id: str
    agent_name: str
    result: AgentRunResult


@dataclass(frozen=True, slots=True)
class AgentDelegationResult:
    """Result of a complete delegation operation."""

    delegation_id: str
    tasks: tuple[AgentTaskResult, ...]

    @property
    def successful_tasks(self) -> int:
        """Number of successfully completed delegated tasks."""
        return len(self.tasks)
