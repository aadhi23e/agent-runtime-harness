## [0.5.0] - 2026-12-17

### Added

- Normalized conversation message and content representations.
- Text, image and file content references.
- Token counting interface and approximate token counter.
- Token usage reporting and estimate completeness information.
- Context construction with system and developer instructions.
- Configurable input token budgets.
- Output token reservation and safety margins.
- Oldest-first message removal when the estimated budget is exceeded.
- Context Engine unit and integration tests.
- Context Engine documentation.
- Tool registration and retrieval through `ToolRegistry`.
- Reusable tool contracts using the Model Layer's `ToolDefinition` and `ToolCall`.
- JSON Schema validation for tool definitions and invocation arguments.
- Synchronous and asynchronous tool execution.
- Normalized `ToolExecutionResult` outcomes.
- Configurable execution timeouts and output-size limits.
- Tool execution error handling and validation tests.
- Tool Engine integration tests and component documentation.

- Agent run configuration through `AgentRunConfig`.
- Bounded agent execution through `AgentExecutor`.
- Model provider resolution through `ModelRegistry`.
- Context Engine integration.
- Model request and response orchestration.
- Model-native tool-call orchestration.
- Sequential execution of multiple tool calls.
- Assistant tool-call history and tool-result integration.
- Configurable model-step and cumulative tool-call limits.
- Runtime exception hierarchy and failure handling.
- Agent Runtime unit and integration tests.
- Ollama tool-using agent example.
- Agent Runtime component documentation.

### Improved

- Runtime input and configuration validation.
- Model and Tool Engine integration error handling.
- Execution limit enforcement.
- Public API exports and documentation.

### Notes

- Token counting is approximate.
- Model-specific tokenizers are not yet implemented.
- Image and file content may have uncounted token costs.
- LLM-based summarization and partial message truncation are not supported.

- Agent execution currently uses a non-streaming `execute()` interface.
- Tool calls are executed sequentially.
- Tool execution isolation is not yet provided.
- Context token estimation remains approximate.
- Memory, persistence, dedicated observability, security, MCP, workflows, and multi-agent orchestration are planned for later releases.

## [Unreleased]

### Added

- Structured agent execution results through `AgentRunResult`.
- Per-model-invocation execution details through `AgentStepResult`.
- Tool execution history associated with individual model steps.
- Aggregated model-step and tool-execution counts.
- Successful and failed tool-execution summaries.

### Improved

- Runtime execution result inspection.
- Runtime examples updated to use the structured execution result API.

### Notes

- `AgentExecutor.execute()` returns `AgentRunResult` instead of `ModelResponse`.
- The final model response is accessible through `AgentRunResult.final_response`.
- Individual model invocations and their tool executions are accessible through `AgentRunResult.steps`.
- Execution failures still raise runtime exceptions; partial run-result recovery is not yet supported.


### Added

- Observability event contracts and normalized lifecycle event types.
- Run, step, and event identifiers for execution correlation.
- Event recorder protocol with no-op, in-memory, and console implementations.
- Optional observability integration with `AgentExecutor`.
- Run lifecycle, model-call, and tool-execution events.
- Model and tool execution metric contracts.
- Run summaries for completed, failed, and incomplete executions.
- Standalone observability examples.
- Custom event recorder example.
- Ollama runtime observability integration example.
- Observability component and architecture documentation.
- Security context, permission request, and permission decision contracts.
- Ordered rule-based permission policies with default-deny behavior.
- Approval provider protocol and approval coordination.
- Tool execution permission enforcement and Agent Runtime security-context propagation.
- Sandbox request, result, limits, and backend protocols.
- Linux Bubblewrap sandbox backend.
- OCI container sandbox backend for Docker and Podman.
- Cross-platform sandbox backend discovery.
- Sandbox backend readiness and capability reporting.
- Sandbox manager with automatic and explicit backend selection.
- Shared sandbox environment validation.
- Sandbox filesystem, network, and environment hardening.
- Sandbox security-boundary tests and security examples.
- Security and sandbox documentation.
- Added sequential workflow orchestration with shared workflow context,
  step results, timeout handling, and configurable failure behavior.
- Added Multi-Agent orchestration with agent registration, task delegation,
  and structured task results.
- Added workflow and delegation lifecycle events to observability.
- Added workflow and Multi-Agent examples.

### Improved

- Runtime execution visibility through structured lifecycle events.
- Runtime diagnostics without requiring an observability backend.
- Run inspection through aggregated execution summaries.
- Documentation of implemented observability capabilities and limitations.
- Tool execution now enforces configured permission and approval policies before invoking tools.
- Sandbox execution now supports backend discovery, readiness inspection, and capability-aware selection.
- Sandbox workspace, environment, and isolation configuration validation.
- Extended orchestration integration with the existing Agent Runtime,
  security context, and EventRecorder interfaces.

### Notes

- Observability is optional; the runtime continues to operate without a configured recorder.
- Recorder failures are isolated from normal runtime execution.
- The initial implementation provides in-process recording through no-op, in-memory, and console recorders.
- Token usage and cost summaries depend on corresponding values being available in model-completion event attributes.
- Time-to-first-token is not available through the current non-streaming Agent Runtime execution path.
- JSONL export, persistent event storage, distributed tracing, OpenTelemetry integration, and automatic sensitive-data redaction are not included in this milestone.
- Security enforcement is optional when no permission policy is configured.
- Rule-based permission policies default to deny when no rule matches.
- Approval-required tools cannot execute without an approval provider and an approved decision.
- Bubblewrap is supported on Linux environments with the required namespace capabilities.
- OCI sandbox execution requires a working Docker or Podman runtime and a locally available image.
- Bubblewrap does not currently enforce configured memory and CPU resource limits.
- OCI CPU quota is supported, but total CPU-time limits are not.
- Sandbox capabilities and isolation guarantees depend on the selected backend and host environment.
- MCP integration remains planned and is not part of the current implementation.
- Multi-Agent task execution is sequential in this release.
- Workflow execution does not currently provide durable resumption or
  distributed scheduling.
- Agent executors and model configurations must be prepared by the
  application before registration.
