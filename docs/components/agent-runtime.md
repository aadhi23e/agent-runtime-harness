
# Agent Runtime

The Agent Runtime coordinates model execution, context construction, and local tool orchestration.

It is responsible for controlling an agent run from the initial conversation to the final model response.

## Responsibilities

- Resolve the model adapter through `ModelRegistry`.
- Build model-ready context using `ContextBuilder`.
- Supply registered tool definitions to the model.
- Execute model-requested tools through `ToolExecutor`.
- Append assistant tool calls and tool results to the conversation.
- Continue model execution after tool results.
- Enforce execution limits.
- Normalize runtime failures through a consistent exception hierarchy.

The runtime coordinates these components; it does not implement their underlying responsibilities.

## Execution lifecycle

A typical agent run follows this sequence:

1. Validate the run configuration and conversation.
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
Conversation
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
| `provider` | `None` | Registered model provider; required when executing |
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

### Recoverable tool failures

A tool that executes but returns a failed `ToolExecutionResult` does not immediately terminate the agent run.

Instead, the runtime converts the failure into a model-readable tool result. The model can then decide how to proceed.

Unexpected exceptions raised by the tool executor itself are wrapped in `AgentToolExecutionError`.

## Public API

The runtime public API is exposed through:

```python
from agent_runtime.runtime import (
    AgentExecutor,
    AgentRunConfig,
    AgentConfigurationError,
    AgentExecutionError,
    AgentModelExecutionError,
    AgentStepLimitExceededError,
    AgentToolCallLimitExceededError,
    AgentToolExecutionError,
)
```

### Responsibilities and boundaries

| Component | Responsibility |
|---|---|
| Context Engine | Build and manage model-ready context |
| Model Layer | Communicate with model providers |
| Tool Engine | Register, validate, and execute tools |
| Agent Runtime | Coordinate the execution lifecycle |

The Agent Runtime does not directly implement memory persistence, workflow orchestration, multi-agent coordination, or isolated tool sandboxing. These belong to later SDK stages.

## Current limitations

- Tool calls are executed sequentially.
- The runtime currently exposes a non-streaming `execute()` workflow.
- Execution limits apply per agent run.
- Tool execution isolation is not provided by the runtime itself.
- Context compaction and token estimation depend on the Context Engine implementation.
