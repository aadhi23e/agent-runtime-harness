"""Run an agent that can call registered tools."""

import asyncio

from agent_runtime.context import (
    ApproximateTokenCounter,
    ContextBuilder,
    Message,
    MessageRole,
)
from agent_runtime.models import ModelRegistry, OllamaAdapter, ToolDefinition
from agent_runtime.models.contracts import GenerationConfig
from agent_runtime.runtime import AgentExecutor, AgentRunConfig
from agent_runtime.tools import ToolExecutor, ToolRegistry


def multiply(a: float, b: float) -> float:
    """Multiply two numbers."""
    return a * b


def get_message_text(message: Message | None) -> str:
    """Extract readable text from a message's content parts."""
    if message is None:
        return "(No text message returned.)"

    if isinstance(message.content, str):
        return message.content

    parts = [part.text for part in message.content if hasattr(part, "text")]
    return "\n".join(parts) or "(No text content.)"


async def main() -> None:
    model_registry = ModelRegistry()

    async with OllamaAdapter() as adapter:
        model_registry.register(adapter)

        # Register tools.
        tool_registry = ToolRegistry()

        multiply_definition = ToolDefinition(
            name="multiply",
            description="Multiply two numbers and return the result.",
            parameters_schema={
                "type": "object",
                "properties": {
                    "a": {
                        "type": "number",
                        "description": "The first number.",
                    },
                    "b": {
                        "type": "number",
                        "description": "The second number.",
                    },
                },
                "required": ["a", "b"],
                "additionalProperties": False,
            },
        )

        tool_registry.register(multiply_definition, multiply)

        # Create the tool execution engine.
        tool_executor = ToolExecutor(tool_registry)

        context_builder = ContextBuilder(
            token_counter=ApproximateTokenCounter(),
        )

        # Assemble the runtime.
        agent = AgentExecutor(
            model_registry=model_registry,
            context_builder=context_builder,
            tool_registry=tool_registry,
            tool_executor=tool_executor,
        )

        config = AgentRunConfig(
            provider="ollama",
            model="llama3.2:3b",
            max_steps=5,
            max_tool_calls=3,
            generation=GenerationConfig(
                temperature=0.0,
                max_output_tokens=256,
            ),
        )

        messages = [
            Message(
                role=MessageRole.USER,
                content=(
                    "Calculate 19 multiplied by 23. "
                    "You must use the multiply tool to perform the calculation. "
                    "Explain the result briefly."
                ),
            ),
        ]

        result = await agent.execute(
            config,
            messages,
            system_instructions=(
                "You are a helpful assistant. "
                "Use the multiply tool to perform the requested calculation. "
                "After receiving the tool result, explain the answer."
            ),
        )

        response = result.final_response

        print("Agent response")
        print("=" * 60)
        print(get_message_text(response.message))

        print("\nExecution metadata")
        print("=" * 60)
        print(f"Provider: {response.provider}")
        print(f"Model: {response.model}")
        print(f"Finish reason: {response.finish_reason}")
        print(f"Model steps: {result.model_step_count}")
        print(f"Tool calls executed: {result.tool_calls_executed}")

        print("\nTool execution records")
        print("=" * 60)

        for step in result.steps:
            print(f"Model step: {step.step_number}")

            for tool in step.tool_executions:
                print(f"  Tool: {tool.tool_name}")
                print(f"  Success: {tool.success}")
                print(f"  Duration: {tool.duration_ms:.2f} ms")

                if tool.success:
                    print(f"  Result: {tool.result}")
                else:
                    print(f"  Error: {tool.error_message}")

        if response.usage is not None:
            print("\nToken usage")
            print("=" * 60)
            print(f"Input tokens: {response.usage.input_tokens}")
            print(f"Output tokens: {response.usage.output_tokens}")
            print(f"Total tokens: {response.usage.total_tokens}")


if __name__ == "__main__":
    asyncio.run(main())
