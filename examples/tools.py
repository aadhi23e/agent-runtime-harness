from agent_runtime.models import ToolDefinition
from agent_runtime.tools import ToolRegistry


def search_web(query: str) -> str:
    return f"Found results for: {query}"


registry = ToolRegistry()

registry.register(
    definition=ToolDefinition(
        name="search_web",
        description="Search the web for information.",
        parameters_schema={
            "type": "object",
            "properties": {
                "query": {"type": "string"},
            },
            "required": ["query"],
        },
    ),
    function=search_web,
)

tool = registry.get("search_web")

print(tool.function(query="AI agents"))
print(registry.get_definitions())
