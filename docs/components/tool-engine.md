# Tool Execution Engine

The Tool Execution Engine manages locally registered Python tools and executes normalized tool calls produced by model adapters.

It is part of the `agent-runtime-harness` SDK.

## Responsibilities

- Register and retrieve Python tool functions.
- Expose provider-independent tool definitions to the Model Layer.
- Validate tool parameter schemas using JSON Schema.
- Validate arguments before execution.
- Execute synchronous and asynchronous Python functions.
- Normalize execution results and errors.
- Apply execution timeouts and output-size limits.

## Architecture

The Tool Engine uses contracts from the Model Layer:

- `ToolDefinition`: describes a tool and its JSON Schema parameters.
- `ToolCall`: represents a normalized tool invocation from a model.

The Tool Engine adds:

- `RegisteredTool`: pairs a definition with a Python callable.
- `ToolRegistry`: stores and retrieves registered tools.
- `ToolArgumentValidator`: validates schemas and invocation arguments.
- `ToolExecutor`: executes registered callables.
- `ToolExecutionResult`: represents execution success or failure.
- `ToolExecutionLimits`: configures timeout and output-size limits.

## Basic usage

```python
from agent_runtime.models import ToolDefinition, ToolCall
from agent_runtime.tools import ToolExecutor, ToolRegistry


def search_web(query: str) -> str:
    return f"Found results for: {query}"


registry = ToolRegistry()

registry.register(
    definition=ToolDefinition(
        name="search_web",
        description="Search the web.",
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

executor = ToolExecutor(registry)

# Normally produced by a model adapter.
tool_call = ToolCall(
    id="call_001",
    name="search_web",
    arguments={"query": "AI agents"},
)

result = await executor.execute(tool_call)

if result.success:
    print(result.result)
else:
    print(result.error_message)
```

`ToolExecutor.execute()` is asynchronous, including when the registered function is synchronous.

## Execution limits

Default limits:

| Limit | Default |
|---|---:|
| Execution timeout | 30 seconds |
| Maximum serialized output | 1 MiB |

Custom limits:

```python
from agent_runtime.tools import ToolExecutionLimits, ToolExecutor

executor = ToolExecutor(
    registry,
    limits=ToolExecutionLimits(
        timeout_seconds=10,
        max_output_bytes=512_000,
    ),
)
```

Output size is measured using the UTF-8 encoded JSON representation of the result. Results must be JSON-serializable.

## Execution behavior

- Arguments are validated before the callable is invoked.
- Synchronous functions execute in a worker thread.
- Asynchronous functions are awaited.
- Exceptions are returned as failed `ToolExecutionResult` instances.
- Timeouts are reported as `ToolExecutionTimeoutError`.
- Oversized outputs are reported as `ToolOutputLimitError`.
- Non-JSON-serializable outputs are reported as `ToolOutputSerializationError`.

### Timeout limitation

Cancelling a synchronous function running in a worker thread does not forcibly terminate the underlying function. It may continue running after the executor stops waiting for it.

Process isolation and hard termination are outside the current Tool Engine scope.

## Responsibilities outside this component

The Tool Engine does not:

- Decide when a model should call a tool.
- Manage conversation history or context.
- Run the agent loop.
- Select models or providers.
- Implement MCP communication.
- Provide a security sandbox for arbitrary Python code.
- Own end-to-end execution tracing or observability.

The Agent Runtime coordinates model requests, tool execution, and the agent loop. The Tool Engine provides the execution capability used by that Runtime.

## MCP tool integration

The Tool Engine can execute remote MCP tools through the same registry and executor used for local Python tools.

`MCPToolAdapter` converts discovered MCP tool definitions into `ToolDefinition` instances and registers remote callables in `ToolRegistry`.

When an MCP tool is invoked through `ToolExecutor`, the normal execution pipeline still applies:

- JSON Schema argument validation.
- Configured execution limits.
- Permission policy evaluation.
- Approval handling, when configured.
- Normalized execution results and errors.

The Tool Engine does not communicate with MCP servers directly. The MCP component owns transport and remote invocation.

See [MCP Integration](mcp.md) for connection configuration, discovery, and execution details.