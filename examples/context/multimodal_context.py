
"""Represent text and multimodal content in normalized messages.

Run from the repository root:

    uv run python examples/context/multimodal_context.py
"""

from agent_runtime.context import (
    ApproximateTokenCounter,
    ContextBuilder,
    FileContent,
    ImageContent,
    Message,
    MessageRole,
    TextContent,
)


def main() -> None:
    """Demonstrate multimodal context representation and token estimates."""

    messages = [
        Message(
            role=MessageRole.USER,
            content=[
                TextContent(
                    text="Describe this image and explain what is happening."
                ),
                ImageContent(
                    uri="file:///tmp/agent-runtime-diagram.png",
                    detail="high",
                ),
            ],
        ),
        Message(
            role=MessageRole.USER,
            content=[
                TextContent(
                    text="Use this document as additional context."
                ),
                FileContent(
                    uri="file:///tmp/agent-runtime-notes.pdf",
                    mime_type="application/pdf",
                    filename="agent-runtime-notes.pdf",
                ),
            ],
        ),
    ]

    counter = ApproximateTokenCounter()

    builder = ContextBuilder(token_counter=counter)
    context = builder.build(messages=messages)

    print("Multimodal context")
    print("=" * 60)

    for index, message in enumerate(context.messages, start=1):
        print(f"\nMessage {index} [{message.role.value}]")

        for part in message.content:
            if isinstance(part, TextContent):
                print(f"Text: {part.text}")

            elif isinstance(part, ImageContent):
                print(f"Image URI: {part.uri}")
                print(f"Image detail: {part.detail}")

            elif isinstance(part, FileContent):
                print(f"File URI: {part.uri}")
                print(f"MIME type: {part.mime_type}")
                print(f"Filename: {part.filename}")

    usage = context.token_usage

    print("\nToken estimation")
    print("=" * 60)
    print(f"Text tokens: {usage.text_tokens}")
    print(f"Multimodal estimated tokens: {usage.multimodal_estimated_tokens}")
    print(f"Message overhead: {usage.message_overhead_tokens}")
    print(f"Uncounted content parts: {usage.uncounted_content_parts}")
    print(f"Estimate complete: {usage.is_complete}")
    print(f"Approximate counter: {usage.is_approximate}")
    print(f"Budget status: {context.budget_satisfied}")


if __name__ == "__main__":
    main()
