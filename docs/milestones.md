# Development Milestones

This document tracks the development and release progress of Agent Runtime & Harness.

Each milestone represents a meaningful improvement to the SDK. A milestone is considered complete only after its implementation, tests, documentation, and release validation are complete.

## Release Roadmap

| Version | Milestone | Status | Main Deliverable |
|---|---|---|---|
| v0.1.0 | SDK Foundation | Completed | Package structure, core interfaces, and development setup |
| v0.2.0 | Context Engine | Completed | Context construction, message management, and token budgeting |
| v0.3.0 | Model Layer | Completed | Normalized model contracts and provider adapters |
| v0.4.0 | Tool Engine | Completed | Tool registration, validation, and execution |
| v0.5.0 | Agent Runtime | Completed | Bounded agent execution and tool orchestration |
| v0.6.0 | Memory & Persistence | Completed | Session storage, message history, and memory foundations |
| v0.7.0 | Observability | Completed | Structured events, execution tracing, and metrics |
| v0.8.0 | Security & MCP | In Progress | Tool permissions, approval workflows, sandboxed execution, and MCP integration |
| v0.9.0 | Workflows & Multi-Agent | Planned | Workflow execution and agent coordination |
| v1.0.0 | Stable SDK | Planned | Stabilized API, documentation, testing, and packaging |

## Milestone Details

### v0.1.0 — SDK Foundation

**Status: Completed**

- Repository and package structure.
- Development dependencies and quality tools.
- Architecture documentation.
- Public API conventions.
- Component boundaries.
- Testing conventions.
- Initial CI setup.

### v0.2.0 — Context Engine

**Status: Completed**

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

**Status: Completed**

- Normalized model request and response structures.
- Model adapter protocol.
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

### v0.4.0 — Tool Engine

**Status: Completed**

- Tool definitions and registry.
- JSON Schema argument validation.
- Synchronous and asynchronous tool execution.
- Execution timeouts.
- Output-size limits.
- Error handling.
- Tool execution result contracts.
- Unit tests and examples.

### v0.5.0 — Agent Runtime

**Status: Completed**

- Agent run configuration.
- Model provider resolution.
- Context construction integration.
- Model request and response integration.
- Bounded execution loop.
- Model and tool coordination.
- Assistant tool-call history preservation.
- Tool result integration.
- Maximum model-step limit.
- Maximum cumulative tool-call limit.
- Runtime exception hierarchy.
- Failure handling and validation.
- Runtime integration and edge-case tests.
- Ollama tool-using agent example.

### v0.6.0 — Memory & Persistence

**Status: Completed**

- Session and memory record contracts.
- SessionStore protocol.
- MemoryStore protocol.
- SQLite persistence backend.
- Session creation and retrieval.
- Session metadata updates and deletion.
- Message persistence and restoration.
- Long-term memory record storage and filtering.
- JSON serialization and deserialization.
- Persistence error handling.
- Agent Runtime session integration.
- Session-aware execution.
- Runtime persistence error normalization.
- Unit and integration tests.
- Memory and persistence documentation.

### v0.7.0 — Observability

**Status: In Progress**

**Goal:** Make agent execution measurable, traceable, and debuggable without coupling the SDK to a particular monitoring backend.

Planned implementation:

| Stage | Scope |
|---|---|
| 7.1 | Observability contracts and event models |
| 7.2 | Execution tracing and correlation IDs |
| 7.3 | Model-call and tool-execution metrics |
| 7.4 | Runtime execution summaries |
| 7.5 | In-memory recorder and JSONL exporter |
| 7.6 | Runtime integration and tests |

Design requirements:

- Observability must be optional.
- Agent execution must work without an observability backend.
- Instrumentation must not change model or tool execution semantics.
- Events must use structured, typed contracts.
- Timing, execution status, usage, and tool outcomes should be captured where available.
- Secrets, API keys, and unrestricted prompt contents must not be recorded by default.
- External observability systems must be supported through adapters rather than mandatory dependencies.

OpenTelemetry integration is a possible future adapter, not a mandatory dependency for this milestone.

### v0.8.0 — Security & MCP

**Status: In Progress**

**Completed — Security & Sandbox**

- Tool permission contracts.
- Ordered rule-based permission policies with default-deny behavior.
- Approval-required execution and approval decision handling.
- Security enforcement integrated into Tool Engine execution.
- Security context propagation from Agent Runtime.
- Common sandbox request, result, limits, and backend contracts.
- Linux Bubblewrap sandbox backend.
- OCI container sandbox backend using Docker or Podman.
- Cross-platform sandbox backend discovery.
- Backend readiness and capability reporting.
- Automatic backend selection with explicit backend preference.
- Shared sandbox environment validation.
- Filesystem, network, and environment isolation hardening.
- Sandbox security-boundary tests.
- Security examples and documentation.

**Planned — MCP**

- MCP client integration.
- Server connection and lifecycle management.
- External tool discovery.
- Normalization of MCP tools into common Tool Engine contracts.
- Remote tool execution through the common execution path.
- Permission and approval enforcement for MCP tools.
- Connection failure and timeout handling.
- Multiple MCP server integration tests.
- MCP examples and documentation.

**Completion criteria:** Security and MCP capabilities must both be implemented, tested, documented, and validated before v0.8.0 is considered complete.

### v0.9.0 — Workflows & Multi-Agent

**Status: Planned**

Potential deliverables:

- Sequential workflows.
- Conditional execution.
- Workflow state.
- Step failure handling and retries.
- Checkpointing and resume.
- Agent registration and delegation.
- Agent coordination.
- Result aggregation.
- Execution limits.

### v1.0.0 — Stable SDK

**Status: Planned**

- Stable public API.
- Complete core documentation.
- Automated test coverage.
- Provider integration tests.
- Working examples for supported components.
- Clean installation validation.
- Packaging and release validation.
- Changelog and release notes.
- Backward compatibility policy.

## Release Criteria

A release should have:

- Working implementation for its stated scope.
- Relevant automated tests.
- Updated component and architecture documentation.
- No known critical regressions.
- A clear changelog entry.
- Verified public API exports where applicable.
- Runnable examples for the features being released.

Creating an interface or design document alone does not complete a milestone.

## Notes

The version sequence is a planning guide.

A feature should be introduced when it has a concrete requirement. Avoid implementing speculative abstractions that do not improve the SDK's current capabilities.