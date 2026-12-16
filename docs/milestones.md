
# Development Milestones

This document tracks the planned releases of Agent Runtime & Harness.

Each milestone represents a meaningful improvement to the SDK.

Versions may be adjusted as implementation and integration reveal new requirements.

## Release Roadmap

| Version | Milestone | Main Deliverable |
|---|---|---|
| v0.1.0 | SDK Foundation | Package structure, core interfaces, development setup |
| v0.2.0 | Context Engine | Context construction, message management, token budgeting |
| v0.3.0 | Model Layer | Normalized model interface and initial provider adapters |
| v0.4.0 | Tool Engine | Tool registration, validation, and execution |
| v0.5.0 | Agent Runtime | First complete tool-using agent |
| v0.6.0 | Memory & Persistence | Sessions, long-term memory foundations, execution persistence |
| v0.7.0 | Observability | Events, logs, traces, and execution metrics |
| v0.8.0 | Security & MCP | Tool permissions, sandbox integration, MCP client |
| v0.9.0 | Workflows & Multi-Agent | Workflow execution and agent coordination |
| v1.0.0 | Stable SDK | Stabilized API, documentation, testing, and packaging |

## Milestone Details

### v0.1.0 — SDK Foundation

- Repository and package structure.
- Development dependencies.
- Architecture documentation.
- Public API conventions.
- Component boundaries.
- Testing conventions.
- Initial CI setup.

### v0.2.0 — Context Engine

- Normalized message and content structures.
- Text, image, and file-reference content.
- Token counting abstraction.
- Approximate token counting.
- Context construction.
- System and developer instruction handling.
- Context token budgeting.
- Basic message truncation.
- Context budget reporting.
- Unit and integration tests.
- Public API verification.

### v0.3.0 — Model Layer

- Normalized model request and response structures.
- Model adapter interface.
- Model capability definitions.
- Provider registry.
- Ollama adapter.
- llama.cpp adapter.
- Non-streaming generation.
- Streaming generation.
- Normalized streaming events.
- Provider error handling.
- Tool-call request normalization.
- Unit and provider integration tests.
- Provider usage examples.

### v0.4.0 — Tool Engine

- Tool definitions.
- Tool registry.
- Schema generation and validation.
- Tool execution.
- Timeouts and error handling.
- Built-in tool examples.

### v0.5.0 — Agent Runtime

- Agent configuration.
- Execution state.
- Agent lifecycle.
- Bounded execution loop.
- Model and tool coordination.
- Basic execution events.
- Integration tests.

**Target:** A developer can build and run a working tool-using agent.

### v0.6.0 — Memory and Persistence

- Session history.
- Persistent execution records.
- Memory interfaces.
- Initial memory implementation.
- Checkpointing foundations.
- Recovery support.

### v0.7.0 — Observability

- Structured logging.
- Runtime events.
- Execution traces.
- Model and tool timing.
- Token usage.
- Metrics.
- Optional OpenTelemetry integration.

### v0.8.0 — Security and MCP

- Tool permissions.
- Approval policies.
- Sandbox integration.
- MCP client.
- External tool discovery.
- Remote tool execution.

### v0.9.0 — Workflows and Multi-Agent

- Sequential workflows.
- Conditional execution.
- Workflow state.
- Agent delegation.
- Agent coordination.
- Multi-agent execution tracing.

### v1.0.0 — Stable SDK

- Stable public API.
- Complete core documentation.
- Automated test coverage.
- Provider integration tests.
- Working examples.
- Packaging and installation validation.
- Release notes and changelog.
- Backward compatibility policy.

## Release Criteria

A release should have:

- Working implementation for its stated scope.
- Relevant automated tests.
- Updated documentation.
- No known critical regressions.
- A clear changelog entry.

A planned feature should not be marked complete merely because its interface has been created.

## Notes

The version sequence is a planning guide.

A component may be developed earlier or integrated with another milestone when that makes the architecture simpler.

Advanced features do not need to block a useful v1.0.0 release if the core SDK is stable and well documented.
