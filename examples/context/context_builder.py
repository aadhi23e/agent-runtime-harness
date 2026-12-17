
"""Build normalized conversation context.

Run from the repository root:

    uv run python examples/context/context_builder.py
"""

from agent_runtime.context import (
    ApproximateTokenCounter,
    ContextBuilder,
    Message,
    MessageRole,
)


def main() -> None:
    """Demonstrate basic context construction."""

    conversation = [
        Message(
            role=MessageRole.USER,
            content="What is an AI agent runtime?",
        ),
        Message(
            role=MessageRole.ASSISTANT,
            content="It manages the execution of AI agents.",
        ),
        Message(
            role=MessageRole.USER,
            content="What responsibilities does it handle?",
        ),
    ]

    builder = ContextBuilder(
        token_counter=ApproximateTokenCounter(),
    )

    context = builder.build(
        messages=conversation,
        system_instructions="You are a helpful AI engineering assistant.",
        developer_instructions=(
            "Explain technical concepts clearly and use concise examples."
        ),
    )

    print("Constructed context")
    print("=" * 60)

    for index, message in enumerate(context.messages, start=1):
        print(f"\nMessage {index} [{message.role.value}]")

        for part in message.content:
            print(part.text if hasattr(part, "text") else part)

    print("\nToken usage")
    print("=" * 60)
    print(f"Estimated total: {context.token_usage.total_estimated_tokens}")
    print(f"Text tokens: {context.token_usage.text_tokens}")
    print(f"Message overhead: {context.token_usage.message_overhead_tokens}")
    print(f"Approximate: {context.token_usage.is_approximate}")

    print("\nBudget")
    print(f"Input token limit: {context.input_token_limit}")
    print(f"Budget satisfied: {context.budget_satisfied}")
    print(f"Messages truncated: {context.was_truncated}")


if __name__ == "__main__":
    main()
