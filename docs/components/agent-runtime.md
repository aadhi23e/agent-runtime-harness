# Agent Runtime

The Agent Runtime coordinates model execution, context construction, tool orchestration, and optional session persistence.

It controls an agent run from the initial conversation input to the final model response. It delegates specialized responsibilities to the Context Engine, Model Layer, Tool Engine, and Memory component.

## Responsibilities

- Validate agent run configuration and input messages.
- Resolve model adapters through `ModelRegistry`.
- Build model-ready context using `ContextBuilder`.
- Supply registered tool definitions to model requests.
- Execute model-requested tools through `ToolExecutor`.
- Maintain conversation state during the execution loop.
- Enforce model-step and tool-call limits.
- Optionally load and persist session messages through `SessionStore`.
- Normalize execution and integration failures through runtime exceptions.

The runtime coordinates these components; it does not implement their underlying responsibilities.

## Execution lifecycle

A typical stateless agent run follows this sequence:

1. Validate the run configuration and input messages.
2. Resolve the configured model provider.
3. Build context from the conversation and optional instructions.
4. Construct a `ModelRequest`, including available tool definitions.
5. Execute the model request.
6. If the model requests tools:
   - Preserve the assistant tool-call message.
   - Validate the tool-call limit.
   - Execute tools through `ToolExecutor`.
   - Append tool results to the conversation.
   - Continue the execution loop.
7. If the model returns a final response, return the `ModelResponse`.

```text
Application
    |
    v
AgentExecutor
    |
    +---- Optional SessionStore
    |
    v
ContextBuilder
    |
    v
ModelRequest
    |
    v
Model Adapter
    |
    v
ModelResponse
    |
    +---- Final response ----> Return
    |
    +---- Tool calls
              |
              v
         ToolExecutor
              |
              v
         Tool results
              |
              v
       Updated conversation
              |
              +----> Model Adapter
```

## Configuration

`AgentRunConfig` configures an individual agent run.

| Option | Default | Description |
|---|---:|---|
| `model` | Required | Model identifier |
| `provider` | `None` | Registered model provider; required for execution |
| `max_steps` | `8` | Maximum model requests per run |
| `max_tool_calls` | `16` | Maximum individual tool executions per run |
| `generation` | Default config | Generation parameters |
| `reasoning` | Default config | Reasoning configuration |

### Execution limits

`max_steps` counts model requests, not individual tool calls.

`max_tool_calls` counts individual tool executions across the entire run.

A batch of tool calls that exceeds the remaining allowance is rejected before any tool in that batch is executed.

A run that requests tools on its final permitted model step raises `AgentStepLimitExceededError`, because another model request would be required to continue.

A zero tool-call allowance permits ordinary model responses but rejects tool calls.

## Session persistence

Session persistence is optional. Applications can inject an implementation of `SessionStore` into `AgentExecutor`.

```python
executor = AgentExecutor(
    model_registry=model_registry,
    context_builder=context_builder,
    session_store=session_store,
)
```

Session-aware execution uses the optional `session_id` argument:

```python
response = await executor.execute(
    config,
    messages,
    session_id="session-123",
)
```

When `session_id` is supplied:

1. The runtime verifies that the session exists.
2. It loads the persisted message history.
3. It appends and persists the newly supplied messages.
4. It builds context from the combined conversation.
5. It persists assistant tool-call messages and tool results.
6. It persists the final assistant response.

The supplied `messages` represent new messages for that execution, not the complete persisted conversation history.

The application is responsible for creating sessions before using them. When no `session_id` is supplied, the executor retains its stateless behavior.

Session persistence is incremental. It is not a transaction covering the entire agent execution.

## MCP tools

The Agent Runtime can use MCP tools through its existing Tool Engine integration.

Applications can:

1. Create a `ToolRegistry`.
2. Connect to MCP servers using `MCPManager`.
3. Allow the manager to discover and register remote tools.
4. Supply the registry and a configured `ToolExecutor` to `AgentExecutor`.

The runtime then exposes those registered tool definitions to the model and executes model-requested calls through the normal Tool Engine path.

The runtime does not manage MCP connections directly. The application is responsible for connecting servers before execution and closing them when they are no longer needed.

Security policies configured on the `ToolExecutor` also apply to MCP-registered tools.

See [MCP Integration](mcp.md) for the connection and registration workflow.

## Failure handling

The runtime exposes a consistent exception hierarchy.

| Exception | Meaning |
|---|---|
| `AgentRuntimeError` | Base runtime exception |
| `AgentConfigurationError` | Invalid configuration or unavailable provider |
| `AgentExecutionError` | General execution failure |
| `AgentModelExecutionError` | Model generation failure or invalid response |
| `AgentToolExecutionError` | Unexpected Tool Engine failure |
| `AgentStepLimitExceededError` | Model-step limit exceeded |
| `AgentToolCallLimitExceededError` | Tool-call limit exceeded |
| `AgentSessionNotFoundError` | Requested session does not exist |
| `AgentMemoryPersistenceError` | Session persistence operation failed |

### Recoverable tool failures

A tool that executes but returns a failed `ToolExecutionResult` does not immediately terminate the agent run.

Instead, the runtime converts the failure into a model-readable tool result. The model can then decide how to proceed.

Unexpected exceptions raised by the tool executor itself are wrapped in `AgentToolExecutionError`.

## Workflow and Multi-Agent integration

Agent Runtime can be used as an execution backend for the SDK's Workflow
and Multi-Agent components.

- Workflows can coordinate multiple operations and pass outputs between steps.
- Multi-Agent Orchestration can delegate tasks to registered AgentExecutor
  instances.
- Delegated execution continues to use the normal Agent Runtime execution
  lifecycle, Tool Engine, security checks, and observability integration.

The Agent Runtime remains responsible for executing an individual agent run.
Workflow and Multi-Agent components coordinate those executions.

## Public API

The runtime public API is exposed through `agent_runtime.runtime`. It includes `AgentExecutor`, `AgentRunConfig`, and the runtime exception types listed above.

## Responsibilities and boundaries

| Component | Responsibility |
|---|---|
| Context Engine | Build and manage model-ready context |
| Model Layer | Communicate with model providers |
| Tool Engine | Register, validate, and execute tools |
| Memory | Define session and memory persistence interfaces and implementations |
| Agent Runtime | Coordinate the execution lifecycle and optional session persistence |

The Agent Runtime does not directly implement model inference, storage backends, workflow orchestration, multi-agent coordination, or isolated tool sandboxing.

## Current limitations

- Tool calls are executed sequentially.
- The runtime exposes a non-streaming `execute()` workflow.
- Execution limits apply per agent run.
- Tool execution isolation is not provided by the runtime itself.
- Session persistence is incremental rather than transactional across a complete run.
- Long-term memory retrieval is not automatically integrated into context construction.
- Execution tracing and structured observability are planned for v0.7.0.
