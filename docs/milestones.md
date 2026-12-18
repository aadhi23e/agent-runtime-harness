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
| v0.8.0 | Security & MCP | completed | Tool permissions, approval workflows, sandboxed execution, and MCP integration |
| v0.9.0 | Workflows & Multi-Agent | completed | Workflow execution and agent coordination |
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

**Status: Completed**

- Observability contracts and event models.
- Execution tracing and correlation IDs.
- Model-call and tool-execution metrics.
- Runtime execution summaries.
- In-memory recorder and JSONL exporter.
- Runtime integration and tests.
- Observability documentation and examples.

### v0.8.0 — Security & MCP

**Status: Completed — pending release validation**

**Security & Sandbox**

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

**MCP Integration**

- MCP client integration.
- Stdio and Streamable HTTP transport configuration.
- Server connection and lifecycle management.
- Remote tool discovery.
- MCP tool normalization into common Tool Engine contracts.
- Namespaced remote tool registration.
- Remote execution through the common ToolExecutor path.
- Permission and approval enforcement through existing security integration.
- Connection and remote execution error normalization.
- MCP unit tests and integration examples.
- MCP component documentation.

**Release validation**

The combined Security & MCP milestone is complete when implementation, tests, documentation, examples, public API verification, and release checks pass.

The v0.8.0 release tag is created only after that validation.

### v0.9.0 — Workflows & Multi-Agent Orchestration

**Status:** Completed — pending release validation

**Deliverables:**

- Sequential workflow definition and execution.
- Shared workflow context and step outputs.
- Workflow results and execution status tracking.
- Step-level failure handling and timeout support.
- Workflow lifecycle observability events.
- Agent definitions and agent registry.
- Multi-agent task delegation through existing AgentExecutor instances.
- Delegation and task lifecycle observability events.
- Security context propagation for delegated execution.
- Workflow and Multi-Agent public APIs.
- Workflow and Multi-Agent examples.
- Unit and integration test coverage.

**Completion criteria:**

- [x] Workflow execution and result handling implemented.
- [x] Multi-Agent registry and delegation implemented.
- [x] Observability integration implemented.
- [x] Security context propagated during delegation.
- [x] Public APIs verified.
- [x] Examples implemented and executed successfully.
- [x] Test suite passes.
- [ ] Documentation and release validation completed.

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