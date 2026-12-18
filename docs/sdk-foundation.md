# SDK Foundation

## 1. Purpose

Agent Runtime & Harness is a reusable Python SDK for developing AI agents.

It provides common infrastructure for model communication, context management, tool execution, agent orchestration, persistence, and—starting with v0.7.0—observability.

The SDK allows developers to build agents without repeatedly implementing these capabilities in individual applications.

## 2. Design Principles

### Modularity

Each component has one clear responsibility. Components should be independently testable and reusable within the SDK.

### Reusability

Components should not depend on a particular application, user interface, or deployment environment.

### Provider Independence

The core runtime should not depend on a specific model provider. Provider-specific communication belongs in adapters.

### Extensibility

Developers should be able to add custom:

- Model providers.
- Tools.
- Memory backends.
- Storage backends.
- Execution policies.
- Observability integrations.

### Testability

Core functionality should be testable without requiring live model servers or external services. Mock implementations and deterministic tests should be used where appropriate.

### Simplicity

Prefer straightforward implementations over unnecessary abstractions. Introduce additional complexity only when a real requirement justifies it.

## 3. Package Strategy

The project uses one installable Python package with modular internals.

```text
agent_runtime/
    context/
    models/
    tools/
    runtime/
    memory/
    observability/       # v0.7.0
    security/            # implemented — v0.8.0
    mcp/                 # planned — v0.8.0
    workflows/           # planned
    multi_agent/         # planned
```

These are internal modules of one SDK, not independently published packages.

Individual components may be extracted into separate distributions in the future if there is a clear reason.

## 4. Component Ownership

| Component | Owns | Does Not Own |
|---|---|---|
| Context | Model-ready context construction and budgeting | Model inference or persistence |
| Models | Provider communication and normalized model contracts | Agent orchestration |
| Tools | Tool registration, validation, and execution | Agent goals and overall orchestration |
| Runtime | Agent lifecycle and execution loop | Provider-specific HTTP communication |
| Memory | Session and memory storage interfaces and implementations | Model generation or context construction |
| Observability | Structured runtime events, identifiers, metric contracts, recorders, and run summaries | Agent orchestration, business decisions, and telemetry storage |
| Security | Permission policies, approval workflows, sandbox contracts, and controlled execution | Model reasoning and application-specific authorization |
| MCP | External MCP protocol communication and tool integration | Internal tool implementation and agent orchestration |
| Workflows | Multi-step execution | Provider-specific communication |
| Multi-Agent | Agent coordination and delegation | Provider implementation |

## 5. Interface Strategy

Components communicate through explicit interfaces and normalized data structures.

Examples:

- Model adapters implement a common model interface.
- Tools follow common definition and execution contracts.
- Memory backends implement storage protocols.
- Observability recorders consume standardized runtime events through an explicit protocol.
- Sandbox backends implement a common execution interface.
- External tool integrations should connect through the common tool contracts where appropriate.

Internal implementation details should not leak into the public API unnecessarily.

## 6. Execution Strategy

The SDK uses asynchronous execution for I/O-oriented operations where appropriate.

The runtime supports:

- Bounded execution.
- Configurable limits.
- Consistent error handling.
- Optional session persistence.
- Controlled tool execution.

Cancellation, recovery, and advanced execution lifecycle management may be extended in later milestones.

Synchronous integrations may be supported through controlled adapters or execution mechanisms.

## 7. Model Independence

The SDK uses normalized model requests and responses.

Provider adapters handle differences in:

- Request formats.
- Response formats.
- Streaming.
- Tool calling.
- Model capabilities.
- Multimodal input and output.
- Provider errors.

The SDK uses provider-native capabilities when available rather than unnecessarily recreating them.

The runtime owns validation and orchestration of requested tools.

## 8. Tool Execution and Security

Tools are registered, validated, and executed through the SDK's Tool Engine.

Current execution support includes:

- Argument validation.
- Execution timeouts.
- Output-size limits.
- Normalized execution results.
- Permission policy evaluation.
- Default-deny rule-based permission policies.
- Approval-required execution.
- Security context propagation from Agent Runtime.

The Security component provides controlled execution interfaces and sandbox backends.

Implemented sandbox backends:

- Bubblewrap on supported Linux environments.
- OCI containers through Docker or Podman.

The SDK supports backend discovery, readiness inspection, capability reporting, and backend selection.

Sandbox execution applies filesystem and network isolation controls, environment validation, and supported resource limits. Exact capabilities depend on the selected backend.

### Security limitations

- Bubblewrap is Linux-specific.
- OCI execution requires a working container runtime and a locally available image.
- OCI CPU-time limits are not supported; CPU quota is a separate control.
- Bubblewrap does not currently enforce the configured memory and CPU resource limits.
- Sandbox isolation guarantees depend on the host operating system, kernel, runtime configuration, and backend capabilities.
- Sandbox execution is not a substitute for application-level authorization or a complete security boundary against every host-level threat.

MCP integration is planned. External tools must use the common Tool Engine execution path so configured permission and approval policies remain enforceable.

The SDK should not provide unrestricted shell or arbitrary Python execution by default.

## 9. Memory and Persistence

The Memory component provides storage protocols for sessions and long-term memory records.

The initial implementation uses SQLite.

The Agent Runtime can optionally use `SessionStore` to load and persist conversation history during execution.

Storage implementations should remain independent of the Runtime and Context Engine.

Automatic semantic retrieval, memory extraction, and memory-aware context construction are not currently implemented.


## 10. Observability Strategy

Observability is introduced in v0.7.0 as an optional component.

The initial implementation provides:

- Structured runtime lifecycle events.
- Run, step, event, and tool-call identifiers.
- Model and tool execution metric contracts.
- Runtime execution summaries.
- A no-op recorder.
- An in-memory event recorder.
- A console event recorder.
- A custom recorder interface.
- Optional integration with `AgentExecutor`.

The runtime emits events, while recorders decide how to handle them. The runtime should not own telemetry storage, logging configuration, or external export mechanisms.

Instrumentation must not change normal execution semantics. Recorder failures are isolated by the runtime's event-emission boundary.

The initial implementation is in-process and does not require OpenTelemetry or another telemetry backend.

### Current limitations

- No built-in JSONL exporter or persistent event storage.
- No distributed tracing or parent-child span model.
- Token usage and cost are only available when corresponding values are supplied in event attributes.
- Time-to-first-token is unavailable through the current non-streaming runtime execution path.
- Automatic sensitive-data filtering and redaction are not implemented.

Sensitive information such as API keys, credentials, and unrestricted prompt contents must not be deliberately added to event attributes. Applications implementing custom recorders are responsible for their own data-handling policies.

Future integrations may add persistent storage, exporters, OpenTelemetry support, and configurable data filtering without making them mandatory dependencies of the core SDK.


## 11. Public API

The public API should be:

- Consistent.
- Easy to understand.
- Documented.
- Stable where possible.
- Extensible without exposing unnecessary internals.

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

## 12. Testing Strategy

Testing is divided into:

### Unit Tests

Test individual components without external services.

### Integration Tests

Test interactions between SDK components and supported providers.

### End-to-End Tests

Test complete agent executions.

External provider tests should be optional so ordinary development does not require running every model server.

Observability tests should verify event correctness, optional behavior, and that instrumentation does not alter execution results.

## 13. Dependency Policy

Use established libraries where they solve a clear problem.

Prefer a small core dependency set.

Avoid introducing large frameworks when the project is intended to implement and understand the underlying agent infrastructure.

New dependencies should have a clear justification. Optional integrations should not become mandatory core dependencies without a strong reason.

## 14. Scope Boundaries

This SDK provides agent infrastructure.

It does not own:

- Frontend interfaces.
- Application user authentication.
- Application-specific business logic.
- User-facing personal assistant features.
- Model training.
- Model inference server implementation.
- Application-specific deployment infrastructure.

Applications using the SDK own their application-specific concerns.

## 15. Development Approach

Development follows an incremental process:

1. Define the component's responsibility.
2. Review dependencies and existing contracts.
3. Design its interface.
4. Define input and output contracts.
5. Implement the core functionality.
6. Add unit tests.
7. Integrate with existing components where appropriate.
8. Add integration tests.
9. Update documentation and examples.
10. Run quality checks before committing.

Architecture should evolve based on implementation experience rather than speculative complexity.