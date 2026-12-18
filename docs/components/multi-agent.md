# Multi-Agent Orchestration

The Multi-Agent component provides a coordination layer for delegating tasks
to multiple configured Agent Runtime executors.

It builds on the existing Agent Runtime rather than introducing a separate
agent execution implementation.

## Responsibilities

- Register and manage agent definitions.
- Resolve agents by their registered names.
- Coordinate task delegation.
- Execute delegated tasks through AgentExecutor.
- Collect task results.
- Propagate security context.
- Emit delegation and task lifecycle events.

## Architecture

The component consists of three primary concepts:

- **AgentDefinition** — describes an agent available for delegation.
- **AgentRegistry** — stores and resolves registered agent definitions.
- **AgentCoordinator** — coordinates task delegation and execution.

Each agent definition is associated with an existing AgentExecutor and its
configuration.

The coordinator resolves the requested agent and delegates the task to
that executor.

## Delegation lifecycle

A delegation is executed through the following high-level sequence:

1. Start a delegation.
2. Resolve the target agent.
3. Start the delegated task.
4. Execute the task through AgentExecutor.
5. Collect the AgentRunResult.
6. Record task and delegation completion or failure.

The current coordinator executes delegated tasks sequentially.

## Results

Each completed task produces an AgentTaskResult containing:

- Task identifier.
- Agent name.
- AgentRunResult.

The underlying AgentRunResult retains the normal Agent Runtime result
structure, including the final model response and execution steps.

The final user-facing response is available through:

`result.final_response.message`

The model identifier is available through:

`result.final_response.model`

The model identifier is not a runtime run identifier.

## Security integration

Delegated execution uses the existing Agent Runtime security integration.

The coordinator propagates the supplied SecurityContext to the delegated
AgentExecutor. Runtime execution establishes its own run identifier while
preserving the principal identity.

Tool permission checks and sandbox enforcement continue through the
normal Tool Engine execution path.

## Observability

The coordinator emits lifecycle events for:

- Delegation started.
- Agent task started.
- Agent task completed.
- Delegation completed.
- Delegation failed.

Events use the SDK EventRecorder interface and are recorded on a
best-effort basis.

## Scope and limitations

The current implementation provides sequential task delegation.

It does not currently provide parallel agent execution, distributed
coordination, automatic agent discovery, or autonomous delegation planning.

Agent executors and their model configurations must be prepared by the
application before they are registered.
