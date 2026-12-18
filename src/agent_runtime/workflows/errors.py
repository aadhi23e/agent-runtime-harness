"""Exceptions raised by workflow execution."""


class WorkflowError(Exception):
    """Base exception for workflow failures."""


class WorkflowConfigurationError(WorkflowError):
    """Raised when a workflow definition is invalid."""


class WorkflowExecutionError(WorkflowError):
    """Raised when workflow execution fails."""


class WorkflowStepError(WorkflowExecutionError):
    """Raised when a workflow step fails."""

    def __init__(
        self,
        step_id: str,
        message: str,
    ) -> None:
        self.step_id = step_id
        super().__init__(message)


class WorkflowStepTimeoutError(WorkflowStepError):
    """Raised when a workflow step exceeds its timeout."""


class WorkflowLimitExceededError(WorkflowExecutionError):
    """Raised when a workflow exceeds its execution limits."""
