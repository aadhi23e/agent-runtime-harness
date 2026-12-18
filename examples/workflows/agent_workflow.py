"""Example: use a multi-agent coordinator inside a workflow."""

import asyncio

from agent_runtime.context import Message, MessageRole
from agent_runtime.multi_agent import (
    AgentCoordinator,
    AgentTask,
)
from agent_runtime.security.contracts import SecurityContext
from agent_runtime.workflows import (
    Workflow,
    WorkflowContext,
    WorkflowExecutor,
    WorkflowStep,
)


def create_research_step(
    coordinator: AgentCoordinator,
):
    async def research(context: WorkflowContext) -> object:
        topic = context.inputs["topic"]

        result = await coordinator.delegate(
            (
                AgentTask(
                    task_id="research",
                    agent_name="researcher",
                    messages=(
                        Message(
                            role=MessageRole.USER,
                            content=f"Research this topic: {topic}",
                        ),
                    ),
                ),
            ),
            security_context=context.security_context,
        )

        research_output = result.tasks[0].result.final_response.message

        context.set("research_output", research_output)

        return research_output

    return research


def create_review_step(
    coordinator: AgentCoordinator,
):
    async def review(context: WorkflowContext) -> object:
        research_output = context.get("research_output")

        result = await coordinator.delegate(
            (
                AgentTask(
                    task_id="review",
                    agent_name="reviewer",
                    messages=(
                        Message(
                            role=MessageRole.USER,
                            content=(
                                "Review this research and identify gaps:\n"
                                f"{research_output}"
                            ),
                        ),
                    ),
                ),
            ),
            security_context=context.security_context,
        )

        review_output = result.tasks[0].result.final_response.message

        context.set("review_output", review_output)

        return review_output

    return review


async def run_workflow(
    coordinator: AgentCoordinator,
) -> None:
    workflow = Workflow(
        name="research-and-review",
        steps=(
            WorkflowStep(
                step_id="research",
                action=create_research_step(coordinator),
            ),
            WorkflowStep(
                step_id="review",
                action=create_review_step(coordinator),
            ),
        ),
    )

    result = await WorkflowExecutor().execute(
        workflow,
        inputs={"topic": "LLM Agent Runtime Architecture"},
        security_context=SecurityContext(principal_id="example-user"),
    )

    print(f"Workflow status: {result.status.value}")
    print(f"Workflow outputs: {result.outputs}")


async def main() -> None:
    # Register configured agents and construct an AgentCoordinator.
    # Then call run_workflow(coordinator).
    raise NotImplementedError("Connect your configured AgentCoordinator here.")


if __name__ == "__main__":
    asyncio.run(main())
