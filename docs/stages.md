
# Development Stages

This document describes the implementation stages of Agent Runtime & Harness.

Each stage contains the work required to design, implement, test, and integrate a component.

Stages are development activities, while milestones represent release targets.

## Stage 0 — SDK Foundation and Architecture

**Goal:** Establish the structure, conventions, and boundaries of the SDK.

- [ ] Initialize repository.
- [ ] Configure Python and uv.
- [ ] Create package structure.
- [ ] Configure Ruff and pytest.
- [ ] Define component responsibilities.
- [ ] Define component dependencies.
- [ ] Define public and internal APIs.
- [ ] Define common error conventions.
- [ ] Define asynchronous execution conventions.
- [ ] Document architecture.
- [ ] Add initial CI workflow.
- [ ] Verify package installation locally.

**Completion:** The SDK has a clean development foundation and documented architecture.

## Stage 1 — Context Management Engine

**Goal:** Build a reusable component that constructs and manages model-ready context.

- [x] Define message schemas.
- [x] Define text, image, and file-reference content.
- [x] Add token counting abstraction.
- [x] Implement approximate token counting.
- [x] Implement context builder.
- [x] Support system and developer instructions.
- [x] Implement context budgeting.
- [x] Implement basic oldest-first message truncation.
- [x] Report token usage and dropped messages.
- [ ] Complete integration tests.
- [ ] Verify required-context budget handling.
- [ ] Review public API.
- [ ] Create independent usage example.
- [ ] Document current limitations.

**Completion:** Context can be constructed and managed independently of the model provider and agent runtime.

## Stage 2 — Model Provider Layer

**Goal:** Provide a common interface for communicating with different language model providers.

### Milestone 1 — Model Contracts

- [ ] Define normalized model request.
- [ ] Define normalized model response.
- [ ] Define model message representation.
- [ ] Define generation configuration.
- [ ] Define model usage information.
- [ ] Define model capability structure.
- [ ] Define normalized tool-call representation.
- [ ] Add validation and unit tests.

### Milestone 2 — Provider Interface

- [ ] Define model adapter protocol.
- [ ] Define generation interface.
- [ ] Define streaming interface.
- [ ] Define provider identification.
- [ ] Define model identification.
- [ ] Define capability reporting.
- [ ] Define provider error hierarchy.
- [ ] Add interface tests.

### Milestone 3 — Provider Registry

- [ ] Implement provider registration.
- [ ] Implement provider lookup.
- [ ] Implement adapter resolution.
- [ ] Handle unknown providers.
- [ ] Add registry tests.

### Milestone 4 — Ollama Adapter

- [ ] Implement Ollama client integration.
- [ ] Convert normalized requests.
- [ ] Normalize model responses.
- [ ] Normalize token usage.
- [ ] Normalize tool-call responses.
- [ ] Implement streaming.
- [ ] Handle connection and provider errors.
- [ ] Add integration tests.

### Milestone 5 — llama.cpp Adapter

- [ ] Implement llama.cpp server integration.
- [ ] Convert normalized requests.
- [ ] Normalize model responses.
- [ ] Normalize token usage where available.
- [ ] Normalize tool-call responses where supported.
- [ ] Implement streaming.
- [ ] Handle connection and provider errors.
- [ ] Add integration tests.

### Milestone 6 — Integration and Public API

- [ ] Verify identical application-facing interfaces.
- [ ] Test both adapters against the common contracts.
- [ ] Test streaming event normalization.
- [ ] Test provider failure scenarios.
- [ ] Review public API.
- [ ] Create Ollama usage example.
- [ ] Create llama.cpp usage example.
- [ ] Document provider capabilities and limitations.
- [ ] Run full test and quality checks.

**Completion:** Applications can communicate with supported model providers through a common interface without depending on provider-specific request or response formats.

## Stage 3 — Tool Execution Engine

**Goal:** Create a reusable system for registering and executing tools.

- [ ] Define tool interface.
- [ ] Implement tool registry.
- [ ] Add tool discovery and lookup.
- [ ] Generate tool schemas.
- [ ] Validate tool arguments.
- [ ] Implement synchronous execution.
- [ ] Implement asynchronous execution.
- [ ] Add timeouts and error handling.
- [ ] Add permission checks.
- [ ] Create basic built-in tools.
- [ ] Add unit tests.
- [ ] Create tool usage examples.

**Completion:** Applications can register, discover, validate, and execute tools independently.

## Stage 4 — Agent Runtime

**Goal:** Connect context, model, and tools into a working agent.

- [ ] Define agent configuration.
- [ ] Define execution state.
- [ ] Implement agent lifecycle.
- [ ] Implement execution loop.
- [ ] Integrate context engine.
- [ ] Integrate model layer.
- [ ] Integrate tool engine.
- [ ] Handle model tool-call requests.
- [ ] Add iteration and execution limits.
- [ ] Add cancellation.
- [ ] Add failure handling.
- [ ] Add integration tests.
- [ ] Create a complete agent example.

**Completion:** A developer can create and run an agent that uses tools.

## Stage 5 — Memory and Persistence

**Goal:** Preserve information across sessions and executions.

- [ ] Define memory interface.
- [ ] Implement session history.
- [ ] Add SQLite persistence.
- [ ] Implement basic long-term memory.
- [ ] Add memory retrieval.
- [ ] Integrate memory with context.
- [ ] Persist execution state.
- [ ] Add checkpoints.
- [ ] Add recovery support.
- [ ] Test persistence and restoration.

**Completion:** Supported agent sessions can persist and restore their information.

## Stage 6 — Observability

**Goal:** Make agent execution inspectable and measurable.

- [ ] Implement structured logging.
- [ ] Define runtime event schemas.
- [ ] Implement event emission.
- [ ] Track model requests.
- [ ] Track tool executions.
- [ ] Implement execution traces.
- [ ] Record timing and usage metrics.
- [ ] Add error reporting.
- [ ] Add optional OpenTelemetry integration.
- [ ] Create an execution inspection example.

**Completion:** Developers can understand what happened during an execution and investigate failures.

## Stage 7 — Security and Sandbox

**Goal:** Control potentially dangerous agent operations.

- [ ] Define permission interfaces.
- [ ] Add tool permission policies.
- [ ] Add approval-required execution.
- [ ] Define sandbox interface.
- [ ] Add workspace restrictions.
- [ ] Implement an isolated execution backend.
- [ ] Add resource limits.
- [ ] Add network restrictions where supported.
- [ ] Test security boundaries.

**Completion:** Supported tools can execute under defined security and isolation policies.

## Stage 8 — MCP Integration

**Goal:** Connect external MCP servers to the SDK.

- [ ] Select and integrate an MCP client implementation.
- [ ] Implement connection management.
- [ ] Discover remote tools.
- [ ] Normalize external tool definitions.
- [ ] Execute remote tools.
- [ ] Normalize results.
- [ ] Handle timeouts and connection errors.
- [ ] Map permissions.
- [ ] Test multiple MCP servers.

**Completion:** Agents can use external MCP tools through the common tool interface.

## Stage 9 — Workflow Engine

**Goal:** Support predictable multi-step execution.

- [ ] Define workflow interface.
- [ ] Implement sequential steps.
- [ ] Implement conditional execution.
- [ ] Manage workflow state.
- [ ] Add step failure handling.
- [ ] Add retries.
- [ ] Add checkpointing and resume.
- [ ] Test workflow execution.

**Completion:** Developers can create and execute multi-step workflows.

## Stage 10 — Multi-Agent Orchestration

**Goal:** Allow multiple agents to work together.

- [ ] Define agent registry.
- [ ] Define delegation interface.
- [ ] Implement task assignment.
- [ ] Implement agent communication.
- [ ] Add shared execution state.
- [ ] Implement coordinator pattern.
- [ ] Support parallel execution.
- [ ] Add result aggregation.
- [ ] Add delegation limits.
- [ ] Integrate multi-agent tracing.
- [ ] Test failure and cancellation scenarios.

**Completion:** Multiple agents can coordinate through the SDK.

## Stage 11 — SDK Stabilization and Release

**Goal:** Make the SDK usable by external developers.

- [ ] Review public API.
- [ ] Remove unnecessary internal API exposure.
- [ ] Verify installation in a clean environment.
- [ ] Complete usage documentation.
- [ ] Add working examples.
- [ ] Verify provider integrations.
- [ ] Review error messages.
- [ ] Review backward compatibility.
- [ ] Configure package build.
- [ ] Configure release automation.
- [ ] Create final changelog.
- [ ] Publish release.

**Completion:** The SDK is documented, tested, installable, and ready for external use.
