"""Public workflow contracts."""

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum

from agent_runtime.security.contracts import SecurityContext

type WorkflowOutput = object

type WorkflowAction = Callable[
    ["WorkflowContext"],
    Awaitable[WorkflowOutput],
]


class WorkflowStatus(StrEnum):
    """Workflow execution status."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class WorkflowStepStatus(StrEnum):
    """Individual workflow step status."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass(frozen=True, slots=True)
class WorkflowLimits:
    """Execution limits for a workflow."""

    max_steps: int = 32
    timeout_seconds: float = 300.0
    step_timeout_seconds: float = 60.0

    def __post_init__(self) -> None:
        if self.max_steps <= 0:
            raise ValueError("max_steps must be positive")

        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")

        if self.step_timeout_seconds <= 0:
            raise ValueError("step_timeout_seconds must be positive")


@dataclass(frozen=True, slots=True)
class WorkflowStep:
    """A single sequential workflow operation."""

    step_id: str
    action: WorkflowAction
    timeout_seconds: float | None = None

    def __post_init__(self) -> None:
        if not self.step_id.strip():
            raise ValueError("step_id must not be empty")

        if not callable(self.action):
            raise TypeError("action must be callable")

        if self.timeout_seconds is not None and self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")


@dataclass(frozen=True, slots=True)
class Workflow:
    """An ordered collection of workflow steps."""

    name: str
    steps: tuple[WorkflowStep, ...]
    limits: WorkflowLimits = field(default_factory=WorkflowLimits)
    stop_on_failure: bool = True

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Workflow name must not be empty")

        if not self.steps:
            raise ValueError("Workflow must contain at least one step")

        if len(self.steps) > self.limits.max_steps:
            raise ValueError("Workflow contains more steps than its configured limit")

        identifiers = [step.step_id for step in self.steps]

        if len(identifiers) != len(set(identifiers)):
            raise ValueError("Workflow step IDs must be unique")


@dataclass(slots=True)
class WorkflowContext:
    """Mutable state shared between sequential workflow steps."""

    workflow_id: str
    workflow_name: str
    inputs: Mapping[str, object]
    state: dict[str, object] = field(default_factory=dict)
    security_context: SecurityContext | None = None

    def get(self, key: str, default: object = None) -> object:
        """Read a value from workflow state."""
        return self.state.get(key, default)

    def set(self, key: str, value: object) -> None:
        """Store a value for subsequent workflow steps."""
        if not key.strip():
            raise ValueError("State key must not be empty")

        self.state[key] = value


@dataclass(frozen=True, slots=True)
class WorkflowStepResult:
    """Result of an individual workflow step."""

    step_id: str
    status: WorkflowStepStatus
    output: object = None
    error_type: str | None = None
    error_message: str | None = None
    duration_ms: float = 0.0


@dataclass(frozen=True, slots=True)
class WorkflowResult:
    """Final workflow execution result."""

    workflow_id: str
    workflow_name: str
    status: WorkflowStatus
    steps: tuple[WorkflowStepResult, ...]
    outputs: Mapping[str, object]
    duration_ms: float

    @property
    def successful_steps(self) -> int:
        """Number of completed steps."""
        return sum(step.status is WorkflowStepStatus.COMPLETED for step in self.steps)

    @property
    def failed_steps(self) -> int:
        """Number of failed steps."""
        return sum(step.status is WorkflowStepStatus.FAILED for step in self.steps)

    @property
    def skipped_steps(self) -> int:
        """Number of skipped steps."""
        return sum(step.status is WorkflowStepStatus.SKIPPED for step in self.steps)
