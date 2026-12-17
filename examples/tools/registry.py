
"""Register and manage tools independently of the agent runtime.

Run from the repository root:

    uv run python examples/tools/registry.py
"""

from agent_runtime.models import ToolDefinition
from agent_runtime.tools import (
    ToolAlreadyRegisteredError,
    ToolNotFoundError,
    ToolRegistry,
)


def add(a: float, b: float) -> float:
    """Add two numbers."""

    return a + b


def multiply(a: float, b: float) -> float:
    """Multiply two numbers."""

    return a * b


def main() -> None:
    """Demonstrate the ToolRegistry public API."""

    registry = ToolRegistry()

    # Define the model-facing tool contracts.
    add_definition = ToolDefinition(
        name="add",
        description="Add two numbers and return their sum.",
        parameters_schema={
            "type": "object",
            "properties": {
                "a": {"type": "number"},
                "b": {"type": "number"},
            },
            "required": ["a", "b"],
            "additionalProperties": False,
        },
    )

    multiply_definition = ToolDefinition(
        name="multiply",
        description="Multiply two numbers and return their product.",
        parameters_schema={
            "type": "object",
            "properties": {
                "a": {"type": "number"},
                "b": {"type": "number"},
            },
            "required": ["a", "b"],
            "additionalProperties": False,
        },
    )

    # Register Python functions with their definitions.
    registry.register(add_definition, add)
    registry.register(multiply_definition, multiply)

    print("Registered tools:")
    for tool in registry.list_tools():
        print(f"- {tool.name}: {tool.definition.description}")

    print(f"\nTotal registered tools: {len(registry)}")

    # Check whether a tool is registered.
    print(f"\nIs 'add' registered? {'add' in registry}")
    print(f"Is 'search' registered? {'search' in registry}")

    # Retrieve a registered tool.
    registered_add = registry.get("add")

    print("\nRetrieved tool:")
    print(f"Name: {registered_add.name}")
    print(f"Function: {registered_add.function.__name__}")

    # Retrieve definitions to pass to a model.
    definitions = registry.get_definitions()

    print("\nModel-facing tool definitions:")
    for definition in definitions:
        print(f"- {definition.name}: {definition.parameters_schema}")

    # Duplicate registration is rejected.
    print("\nDuplicate registration:")
    try:
        registry.register(add_definition, add)
    except ToolAlreadyRegisteredError as exc:
        print(f"Rejected: {exc}")

    # Unregister a tool.
    removed_tool = registry.unregister("multiply")

    print(f"\nUnregistered: {removed_tool.name}")
    print(f"Remaining tools: {len(registry)}")

    # Retrieving an unregistered tool raises an error.
    try:
        registry.get("multiply")
    except ToolNotFoundError as exc:
        print(f"Lookup rejected: {exc}")


if __name__ == "__main__":
    main()
