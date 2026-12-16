
# SDK Foundation

## 1. Purpose

Agent Runtime & Harness is a reusable Python SDK for developing AI agents.

It provides common infrastructure for model communication, context management, tool execution, agent orchestration, memory, and observability.

The SDK should allow developers to build agents without repeatedly implementing these capabilities in individual applications.

## 2. Design Principles

### Modularity

Each component should have one clear responsibility.

Components should be independently testable and reusable within the SDK.

### Reusability

Components should not depend on a particular application or user interface.

### Provider Independence

The core runtime should not depend on a specific model provider.

Provider-specific communication belongs in adapters.

### Extensibility

Developers should be able to add custom:

- Model providers.
- Tools.
- Memory backends.
- Storage backends.
- Execution policies.
- Observability integrations.

### Testability

Core functionality should be testable without requiring live model servers or external services.

Mock implementations and deterministic tests should be used where appropriate.

### Simplicity

Prefer straightforward implementations over unnecessary abstractions.

Introduce additional complexity only when a real requirement justifies it.

## 3. Package Strategy

The initial project will use one installable Python package with modular internals.

```text
agent_runtime/
    context/
    models/
    tools/
    runtime/
    memory/
    persistence/
    observability/
    sandbox/
    mcp/
    workflows/
    multi_agent/
```

These are internal modules of one SDK, not independently published packages.

Individual components may be extracted into separate distributions in the future if there is a clear reason.

## 4. Component Ownership

| Component | Owns | Does Not Own |
|---|---|---|
| Context | Model-ready context construction | Model inference |
| Models | Provider communication | Agent orchestration |
| Tools | Tool registration and execution | Deciding the agent's overall goal |
| Runtime | Agent lifecycle and execution loop | Provider-specific HTTP communication |
| Memory | Information storage and retrieval | Current request orchestration |
| Persistence | Durable application state | Model generation |
| Observability | Events, traces, and metrics | Business decisions |
| Sandbox | Execution isolation | Agent reasoning |
| MCP | External protocol communication | Internal tool implementation |
| Workflows | Multi-step execution | Provider-specific communication |

## 5. Interface Strategy

Components should communicate through explicit interfaces and normalized data structures.

Examples:

- Model adapters implement a common model interface.
- Tools follow a common tool definition and execution contract.
- Memory backends implement a common memory interface.
- Observability integrations consume standardized events.
- Sandbox backends implement a common execution interface.

Internal implementation details should not leak into the public API unnecessarily.

## 6. Execution Strategy

The SDK will use asynchronous execution for I/O-oriented operations where appropriate.

The runtime will support:

- Bounded execution.
- Configurable limits.
- Cancellation.
- Consistent error handling.
- Execution state tracking.

Synchronous integrations may be supported through controlled adapters or execution mechanisms.

## 7. Model Independence

The SDK will use normalized model requests and responses.

Provider adapters will handle differences in:

- Request formats.
- Response formats.
- Streaming.
- Tool calling.
- Model capabilities.
- Multimodal input and output.
- Provider errors.

The SDK will use provider-native capabilities when available rather than unnecessarily recreating them.

However, the runtime will own the validation and execution of requested tools.

## 8. Tool Execution and Security

Tools must be registered and executed through the SDK's tool execution system.

Execution should support:

- Argument validation.
- Timeouts.
- Error handling.
- Permissions.
- Execution tracking.

Potentially dangerous tools must use appropriate isolation and security controls.

The SDK should not provide unrestricted shell or arbitrary Python execution by default.

## 9. Public API

The public API should be:

- Consistent.
- Easy to understand.
- Documented.
- Stable where possible.
- Extensible without exposing unnecessary internals.

Internal modules should not automatically become public APIs.

The intended developer experience is:

```python
from agent_runtime import Agent

agent = Agent(
    model="ollama/llama3.2:3b",
    instructions="You are a helpful assistant.",
)

result = await agent.run("Hello!")
```

This is a design target, not an implemented API.

## 10. Testing Strategy

Testing will be divided into:

### Unit Tests

Test individual components without external services.

### Integration Tests

Test interactions between SDK components and supported providers.

### End-to-End Tests

Test complete agent executions.

External provider tests should be optional so ordinary development does not require running every model server.

## 11. Dependency Policy

Use established libraries where they solve a clear problem.

Prefer a small core dependency set.

Avoid introducing large frameworks when the project is intended to implement and understand the underlying agent infrastructure.

New dependencies should have a clear justification.

## 12. Scope Boundaries

This SDK provides agent infrastructure.

It does not own:

- Frontend interfaces.
- Application user authentication.
- Application-specific business logic.
- User-facing personal assistant features.
- Model training.
- Model inference server implementation.

Applications using the SDK own their application-specific concerns.

## 13. Development Approach

Development follows an incremental process:

1. Define the component's responsibility.
2. Design its interface.
3. Define input and output contracts.
4. Implement the core functionality.
5. Add unit tests.
6. Create a working example.
7. Document usage.
8. Integrate it with other components.
9. Add integration tests.

Architecture should evolve based on implementation experience rather than speculative complexity.
