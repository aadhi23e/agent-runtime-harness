
"""Enforce a context token budget and inspect truncation.

Run from the repository root:

    uv run python examples/context/context_budget.py
"""

from agent_runtime.context import (
    ApproximateTokenCounter,
    ContextBudget,
    ContextBuilder,
    Message,
    MessageRole,
)


def main() -> None:
    """Demonstrate context budget enforcement."""

    conversation = [
        Message(
            role=MessageRole.USER,
            content="Explain neural networks in detail.",
        ),
        Message(
            role=MessageRole.ASSISTANT,
            content="Neural networks are computational models inspired by "
            "biological neurons. They learn patterns from data.",
        ),
        Message(
            role=MessageRole.USER,
            content="Explain backpropagation.",
        ),
        Message(
            role=MessageRole.ASSISTANT,
            content="Backpropagation calculates gradients of the loss "
            "with respect to model parameters.",
        ),
        Message(
            role=MessageRole.USER,
            content="What is gradient descent?",
        ),
    ]

    builder = ContextBuilder(
        token_counter=ApproximateTokenCounter(
            characters_per_token=4,
            message_overhead_tokens=4,
        ),
    )

    budget = ContextBudget(
        max_context_tokens=180,
        reserved_output_tokens=40,
        safety_margin_tokens=20,
    )

    context = builder.build(
        messages=conversation,
        system_instructions="You are an AI engineering tutor.",
        developer_instructions="Answer accurately and concisely.",
        budget=budget,
    )

    print("Context budget")
    print("=" * 60)
    print(f"Maximum context: {budget.max_context_tokens}")
    print(f"Reserved output: {budget.reserved_output_tokens}")
    print(f"Safety margin: {budget.safety_margin_tokens}")
    print(f"Available input: {budget.input_token_limit}")

    print("\nRetained messages")
    print("=" * 60)

    for message in context.messages:
        text = " ".join(
            part.text for part in message.content if hasattr(part, "text")
        )
        print(f"[{message.role.value}] {text}")

    print("\nRemoved messages")
    print("=" * 60)

    for message in context.dropped_messages:
        text = " ".join(
            part.text for part in message.content if hasattr(part, "text")
        )
        print(f"[{message.role.value}] {text}")

    print("\nBudget result")
    print("=" * 60)
    print(f"Estimated input: {context.token_usage.total_estimated_tokens}")
    print(f"Input limit: {context.input_token_limit}")
    print(f"Budget satisfied: {context.budget_satisfied}")
    print(f"Was truncated: {context.was_truncated}")


if __name__ == "__main__":
    main()
