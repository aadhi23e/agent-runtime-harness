
# Agent Run Results

## Overview

The Agent Runtime returns an `AgentRunResult` from `AgentExecutor.execute()`.

It represents the complete runtime execution rather than only the final provider response.

The result preserves the distinction between:

- Model invocations.
- Tool execution attempts.
- Successful tool executions.
- Failed tool executions.
- The final model response.

## Result structure

### AgentRunResult

| Field | Description |
|---|---|
| `final_response` | Final `ModelResponse` returned by the model provider. |
| `steps` | Ordered model invocation records. |

Computed properties:

| Property | Description |
|---|---|
| `model_step_count` | Number of model invocations. |
| `tool_calls_executed` | Number of tool execution attempts, including failures. |
| `successful_tool_calls` | Number of successful tool executions. |
| `failed_tool_calls` | Number of failed tool executions. |

### AgentStepResult

Each step represents one model invocation.

| Field | Description |
|---|---|
| `step_number` | One-based model invocation number. |
| `response` | Provider response for that invocation. |
| `tool_executions` | Tool execution results associated with that invocation. |

A model invocation without tool calls has an empty `tool_executions` tuple.

## Execution lifecycle

A typical tool-enabled run follows this sequence:

1. The runtime builds context.
2. The model generates a response.
3. If the response contains tool calls, the runtime validates execution limits.
4. The Tool Engine executes the requested tools.
5. Tool results are added to the conversation.
6. The runtime invokes the model again.
7. The final model response is returned inside `AgentRunResult`.

Every completed model invocation is recorded as an `AgentStepResult`.

## Tool execution failures

Tool argument validation failures are recorded as unsuccessful `ToolExecutionResult` objects.

The runtime adds the error to the conversation as a tool message, allowing the model to respond to the failure.

A failed execution attempt:

- Counts toward `tool_calls_executed`.
- Increments `failed_tool_calls`.
- Does not increment `successful_tool_calls`.
- Remains available in the corresponding step's execution records.

The runtime does not silently coerce invalid tool arguments.

## Example

```python
result = await agent.execute(config, messages)

response = result.final_response

print(response.message)
print(result.model_step_count)
print(result.tool_calls_executed)

for step in result.steps:
    print(f"Model step: {step.step_number}")

    for execution in step.tool_executions:
        print(
            execution.tool_name,
            execution.success,
            execution.duration_ms,
        )
```

## Design boundaries

`ModelResponse` remains a provider-level contract.

`AgentRunResult` is a runtime-level contract.

The runtime owns orchestration history; model adapters remain independent of runtime execution details.

## Current limitations

- Results are returned after a successful run; exceptions do not currently return partial run results.
- Execution records are in-memory and are not independently persisted.
- Token usage is currently exposed through individual model responses. Aggregated usage across all steps is a future observability improvement.
