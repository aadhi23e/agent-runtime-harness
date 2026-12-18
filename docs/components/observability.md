
# Observability

The Observability module provides a provider-independent way to inspect agent execution. It captures lifecycle events, exposes execution metrics, and builds summaries of completed, failed, or incomplete runs.

It is designed to work independently or alongside the Agent Runtime. The runtime emits events; recorders decide what to do with them.

## Goals

- Expose the lifecycle of an agent run.
- Track model calls and tool executions.
- Preserve useful information about failed runs.
- Provide a lightweight recorder interface.
- Build summaries from recorded events.
- Avoid coupling the runtime to a logging or telemetry backend.

## Architecture

```text
AgentExecutor
    |
    | emits RuntimeEvent
    v
EventRecorder
    |
    +-- NoOpEventRecorder
    +-- InMemoryEventRecorder
    +-- ConsoleEventRecorder
    +-- Custom recorder
             |
             v
       Event storage/export
```

The `observability` package can also be used directly without `AgentExecutor`. Applications can construct events, record them, and build summaries themselves.

## Event model

Every event is represented by an immutable `RuntimeEvent`.

Important fields:

| Field | Purpose |
|---|---|
| `event_id` | Unique event identifier |
| `event_type` | Lifecycle event type |
| `run_id` | Identifies the complete agent run |
| `step_id` | Identifies a model execution step |
| `tool_call_id` | Identifies a tool invocation |
| `timestamp` | UTC event timestamp |
| `provider` | Model provider, when applicable |
| `model` | Model identifier, when applicable |
| `attributes` | Additional event-specific metadata |

Event types:

| Event | Meaning |
|---|---|
| `RUN_STARTED` | Agent execution started |
| `MODEL_CALL_STARTED` | A model invocation started |
| `MODEL_CALL_COMPLETED` | A model invocation completed |
| `TOOL_EXECUTION_STARTED` | A tool invocation started |
| `TOOL_EXECUTION_COMPLETED` | A tool invocation completed |
| `RUN_COMPLETED` | Agent execution completed successfully |
| `RUN_FAILED` | Agent execution failed |

Events are immutable. Their attributes are exposed as a read-only mapping.

## Recorders

All recorders implement the `EventRecorder` protocol:

```python
class EventRecorder(Protocol):
    async def record(self, event: RuntimeEvent) -> None: ...
```

### NoOpEventRecorder

Discards events. This is the default recorder when no recorder is supplied to the runtime.

### InMemoryEventRecorder

Stores events in memory and exposes them through an immutable tuple snapshot.

Useful for:
- Tests.
- Local debugging.
- Building summaries.
- Short-lived application diagnostics.

It is not a persistent storage solution.

### ConsoleEventRecorder

Serializes events as JSON and sends them through Python logging.

Useful for:
- Local development.
- Container logs.
- Basic integration with log collectors.

### Custom recorders

Implement `EventRecorder` to forward events to a database, message queue, telemetry backend, or application-specific system.

Recorder failures are intentionally isolated by the runtime's event-emission boundary. A recorder exception does not normally interrupt agent execution.

## Metrics

The package provides metric contracts for model and tool executions.

### ModelExecutionMetrics

Captures:
- Execution duration.
- Provider and model.
- Input, output, and total token counts.
- Time to first token.
- Estimated or reported cost.

Unavailable values should remain `None`. Do not fabricate token counts, latency values, or cost.

### ToolExecutionMetrics

Captures:
- Tool call ID and tool name.
- Execution duration.
- Success or failure.
- Error type, when available.

These are metric data contracts. Runtime events remain the primary event stream.

## Run summaries

`build_run_summary(events, run_id)` builds a `RunSummary` for one run.

The summary includes:
- Run status.
- Model step count.
- Tool execution, success, and failure counts.
- Total run duration.
- Aggregated model and tool durations.
- Token usage and cost when the corresponding event attributes are available.

A run can be `COMPLETED`, `FAILED`, or `UNKNOWN`.

`UNKNOWN` is used when no terminal run event is present, for example when inspecting an incomplete event stream.

Token and cost totals are only reported when the required values are present for all relevant model completion events. This avoids presenting partial totals as complete totals.

## Runtime integration

Pass a recorder to `AgentExecutor`:

```python
recorder = InMemoryEventRecorder()

agent = AgentExecutor(
    model_registry=model_registry,
    context_builder=context_builder,
    event_recorder=recorder,
)
```

After execution:

```python
result = await agent.execute(config, messages)

summary = build_run_summary(
    recorder.events,
    run_id=recorder.events[0].run_id,
)
```

In production code, retain the run ID from the emitted `RUN_STARTED` event or your own run orchestration context rather than assuming the first event is always present.

## Workflow and Multi-Agent events

The observability integration also records orchestration lifecycle events.

### Workflow events

- `WORKFLOW_STARTED`
- `WORKFLOW_STEP_STARTED`
- `WORKFLOW_STEP_COMPLETED`
- `WORKFLOW_STEP_FAILED`
- `WORKFLOW_COMPLETED`
- `WORKFLOW_FAILED`

### Multi-Agent events

- `AGENT_DELEGATION_STARTED`
- `AGENT_TASK_STARTED`
- `AGENT_TASK_COMPLETED`
- `AGENT_DELEGATION_COMPLETED`
- `AGENT_DELEGATION_FAILED`

These events use the existing RuntimeEvent and EventRecorder contracts.

Event recording is best-effort. Failures in an event recorder must not
silently change the outcome of workflow or delegated agent execution.

## Current limitations

- The initial implementation is in-process; it does not persist events.
- The in-memory recorder is not intended for long-running production storage.
- The runtime currently uses non-streaming model generation for its model calls. Time-to-first-token is therefore unavailable unless supplied by another source.
- Token usage and cost summaries depend on the corresponding values being added to model-completion event attributes. They remain unavailable when those values are not emitted.
- The approximate context token counter is not a substitute for provider-reported usage.
- The package does not require OpenTelemetry. An OpenTelemetry integration can be implemented as a custom recorder later.

## Design principles

- The runtime emits events; it does not own telemetry export.
- Recorders own event handling and delivery.
- Observability failures should not silently become agent execution failures.
- Missing metrics are represented as unavailable, not guessed.
- Event contracts remain provider-independent.
