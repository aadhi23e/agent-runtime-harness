"""Example: sequential workflow with shared state."""

import asyncio

from agent_runtime.workflows import (
    Workflow,
    WorkflowContext,
    WorkflowExecutor,
    WorkflowLimits,
    WorkflowStep,
)


async def collect_sources(context: WorkflowContext) -> dict[str, object]:
    """Simulate collecting research sources."""

    topic = context.inputs["topic"]

    sources = [
        f"Source A about {topic}",
        f"Source B about {topic}",
        f"Source C about {topic}",
    ]

    context.set("sources", sources)

    print(f"Collected {len(sources)} sources.")

    return {"source_count": len(sources)}


async def analyze_sources(context: WorkflowContext) -> dict[str, object]:
    """Analyze the collected sources."""

    sources = context.get("sources", [])

    analysis = {
        "source_count": len(sources),
        "findings": [
            "Finding one",
            "Finding two",
            "Finding three",
        ],
    }

    context.set("analysis", analysis)

    print("Analysis completed.")

    return analysis


async def create_report(context: WorkflowContext) -> dict[str, object]:
    """Create a final report from the workflow state."""

    topic = context.inputs["topic"]
    analysis = context.get("analysis")

    report = {
        "topic": topic,
        "analysis": analysis,
        "status": "completed",
    }

    context.set("report", report)

    print("Report created.")

    return report


async def main() -> None:
    workflow = Workflow(
        name="research-pipeline",
        steps=(
            WorkflowStep(
                step_id="collect-sources",
                action=collect_sources,
            ),
            WorkflowStep(
                step_id="analyze-sources",
                action=analyze_sources,
            ),
            WorkflowStep(
                step_id="create-report",
                action=create_report,
            ),
        ),
        limits=WorkflowLimits(
            max_steps=5,
            timeout_seconds=30,
            step_timeout_seconds=10,
        ),
    )

    executor = WorkflowExecutor()

    result = await executor.execute(
        workflow,
        inputs={"topic": "Agent Runtime Architecture"},
    )

    print("\nWorkflow result")
    print("----------------")
    print(f"Workflow ID: {result.workflow_id}")
    print(f"Status: {result.status.value}")
    print(f"Successful steps: {result.successful_steps}")
    print(f"Failed steps: {result.failed_steps}")
    print(f"Skipped steps: {result.skipped_steps}")
    print(f"Duration: {result.duration_ms:.2f} ms")

    print("\nFinal report:")
    print(result.outputs.get("report"))


if __name__ == "__main__":
    asyncio.run(main())
