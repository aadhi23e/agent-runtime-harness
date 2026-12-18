"""Example: explicit delegation to specialist agents."""

import asyncio

from agent_runtime.context import Message, MessageRole
from agent_runtime.multi_agent import (
    AgentCoordinator,
    AgentDefinition,
    AgentRegistry,
    AgentTask,
)
from agent_runtime.runtime.config import AgentRunConfig
from agent_runtime.runtime.executor import AgentExecutor


async def run_delegation(
    research_executor: AgentExecutor,
    research_config: AgentRunConfig,
    review_executor: AgentExecutor,
    review_config: AgentRunConfig,
) -> None:
    """Delegate research and review tasks to specialist agents."""

    registry = AgentRegistry()

    registry.register(
        AgentDefinition(
            name="researcher",
            description="Researches a topic and produces findings.",
            executor=research_executor,
            config=research_config,
        )
    )

    registry.register(
        AgentDefinition(
            name="reviewer",
            description="Reviews research findings and identifies weaknesses.",
            executor=review_executor,
            config=review_config,
        )
    )

    coordinator = AgentCoordinator(
        registry,
        max_delegations=4,
    )

    tasks = (
        AgentTask(
            task_id="research-001",
            agent_name="researcher",
            messages=(
                Message(
                    role=MessageRole.USER,
                    content=(
                        "Explain the architecture of an AI agent runtime. "
                        "Focus on context management, tool execution, "
                        "security, and observability."
                    ),
                ),
            ),
        ),
        AgentTask(
            task_id="review-001",
            agent_name="reviewer",
            messages=(
                Message(
                    role=MessageRole.USER,
                    content=(
                        "Review the agent runtime architecture and identify "
                        "important design considerations."
                    ),
                ),
            ),
        ),
    )

    result = await coordinator.delegate(tasks)

    print("\nDelegation result")
    print("-----------------")
    print(f"Delegation ID: {result.delegation_id}")
    print(f"Completed tasks: {result.successful_tasks}")

    for task_result in result.tasks:
        response = task_result.result.final_response

        print(f"\nAgent: {task_result.agent_name}")
        print(f"Task ID: {task_result.task_id}")
        print(f"Model: {response.model}")

        if response.message is not None:
            print(response.message.content)


async def main() -> None:
    # Construct your model registries, context builders, and
    # AgentExecutors using your existing provider configuration.
    #
    # Then pass the configured executors and their run configurations
    # to run_delegation().
    #
    # Example:
    #
    # await run_delegation(
    #     research_executor,
    #     research_config,
    #     review_executor,
    #     review_config,
    # )

    raise NotImplementedError("Connect your configured AgentExecutor instances here.")


if __name__ == "__main__":
    asyncio.run(main())
