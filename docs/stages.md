# Development Stages

This document describes the implementation stages of Agent Runtime & Harness.

Stages are development activities, while milestones represent release targets. The stages below reflect completed work and the planned implementation sequence.

## Stage 0 — SDK Foundation

**Status: Completed**

- [x] Initialize repository and package structure.
- [x] Configure Python and uv.
- [x] Configure Ruff and pytest.
- [x] Define component responsibilities and boundaries.
- [x] Define public and internal API conventions.
- [x] Define common error conventions.
- [x] Establish asynchronous execution conventions.
- [x] Document architecture.
- [x] Add initial CI workflow.
- [x] Verify package installation locally.

**Completion:** The SDK has a clean development foundation and documented architecture.

## Stage 1 — Context Management Engine

**Status: Completed**

- [x] Define message schemas.
- [x] Define text, image, and file-reference content.
- [x] Add token-counting abstraction.
- [x] Implement approximate token counting.
- [x] Implement context builder.
- [x] Support system and developer instructions.
- [x] Implement context budgeting.
- [x] Implement basic oldest-first message truncation.
- [x] Report token usage and dropped messages.
- [x] Test required-context budget handling.
- [x] Review public API.
- [x] Document current limitations.

**Completion:** Context can be constructed and managed independently of the model provider and Agent Runtime.

## Stage 2 — Model Provider Layer

**Status: Completed**

### Model contracts

- [x] Define normalized model requests and responses.
- [x] Define model usage and capability structures.
- [x] Define normalized tool-call representation.
- [x] Add validation and unit tests.

### Provider interface and registry

- [x] Define model adapter protocol.
- [x] Define generation and streaming interfaces.
- [x] Define provider and model identification.
- [x] Implement provider registration and lookup.
- [x] Handle unknown providers.
- [x] Define provider error handling.

### Provider adapters

- [x] Implement Ollama adapter.
- [x] Implement llama.cpp adapter.
- [x] Convert normalized requests.
- [x] Normalize provider responses.
- [x] Support streaming.
- [x] Normalize tool-call responses where supported.
- [x] Handle connection and provider errors.

### Integration

- [x] Verify common application-facing interfaces.
- [x] Test normalized streaming events.
- [x] Test provider failure scenarios.
- [x] Review public API.
- [x] Document provider capabilities and limitations.

**Completion:** Applications can communicate with supported model providers through a common interface.

## Stage 3 — Tool Execution Engine

**Status: Completed**

- [x] Define tool contracts.
- [x] Implement tool registry.
- [x] Add tool discovery and lookup.
- [x] Define tool schemas.
- [x] Validate tool arguments using JSON Schema.
- [x] Implement synchronous execution.
- [x] Implement asynchronous execution.
- [x] Add execution timeouts.
- [x] Add output-size limits.
- [x] Normalize execution results and errors.
- [x] Add unit tests.
- [x] Document tool usage and limitations.

**Completion:** Applications can register, discover, validate, and execute local Python tools independently.

## Stage 4 — Agent Runtime

**Status: Completed**

- [x] Define agent run configuration.
- [x] Resolve model providers.
- [x] Integrate Context Engine.
- [x] Integrate Model Layer.
- [x] Integrate Tool Engine.
- [x] Implement bounded execution loop.
- [x] Handle model tool-call requests.
- [x] Preserve assistant tool-call messages.
- [x] Append tool results to conversation history.
- [x] Add model-step limits.
- [x] Add cumulative tool-call limits.
- [x] Add failure handling and validation.
- [x] Add runtime integration and edge-case tests.
- [x] Document runtime behavior and limitations.

**Completion:** A developer can run a bounded agent that coordinates model generation, context construction, and local tool execution.

## Stage 5 — Memory and Persistence

**Status: Completed**

- [x] Define session records.
- [x] Define long-term memory records.
- [x] Define session query and memory query contracts.
- [x] Define `SessionStore` protocol.
- [x] Define `MemoryStore` protocol.
- [x] Implement SQLite persistence.
- [x] Persist session records.
- [x] Persist session messages.
- [x] Persist long-term memory records.
- [x] Implement serialization and deserialization.
- [x] Implement memory query filtering.
- [x] Add session and memory persistence tests.
- [x] Integrate `SessionStore` with Agent Runtime.
- [x] Load persisted history during session-aware execution.
- [x] Persist incoming messages, assistant tool calls, tool results, and final responses.
- [x] Add runtime persistence error handling.
- [x] Document persistence behavior and limitations.

**Completion:** Applications can persist sessions and memory records, and the Agent Runtime can optionally restore and update session history.

## Stage 6 — Observability

**Milestone:** v0.7.0

**Status: Next**

**Goal:** Make agent execution measurable, traceable, and debuggable through optional observability interfaces.

### Stage 6.1 — Observability Contracts and Event Models

- [ ] Define observability component boundaries.
- [ ] Define structured event contracts.
- [ ] Define event types and common metadata.
- [ ] Define event timestamps and identifiers.
- [ ] Define event severity or outcome representation where appropriate.
- [ ] Define an event recorder protocol.
- [ ] Define an exporter protocol.
- [ ] Add validation and unit tests.
- [ ] Document event contracts and data-handling rules.

**Completion:** The SDK has stable, typed contracts for representing and consuming execution events.

### Stage 6.2 — Execution Tracing and Correlation IDs

- [ ] Define trace and execution identifiers.
- [ ] Define parent-child relationships for related operations.
- [ ] Track execution lifecycle events.
- [ ] Propagate correlation information across model and tool operations.
- [ ] Add tests for identifier propagation and isolation between runs.

**Completion:** Events from one execution can be correlated into a trace.

### Stage 6.3 — Model and Tool Metrics

- [ ] Record model request duration.
- [ ] Record model outcome and failure information.
- [ ] Capture token usage when provided by the model adapter.
- [ ] Record tool execution duration.
- [ ] Record tool success and failure outcomes.
- [ ] Record relevant tool identifiers without exposing sensitive arguments.
- [ ] Add unit tests for metric accuracy and missing usage data.

**Completion:** Model and tool operations expose consistent execution metrics where information is available.

### Stage 6.4 — Runtime Execution Summaries

- [ ] Define execution summary contracts.
- [ ] Record execution outcome.
- [ ] Record model request and tool execution counts.
- [ ] Aggregate available duration and usage information.
- [ ] Include trace identifiers.
- [ ] Handle failed and partially completed executions.
- [ ] Add unit tests.

**Completion:** Applications can inspect a concise summary of an agent run.

### Stage 6.5 — In-Memory Recorder and JSONL Exporter

- [ ] Implement an in-memory event recorder.
- [ ] Implement JSONL event export.
- [ ] Define serialization behavior.
- [ ] Handle exporter failures without changing agent execution semantics.
- [ ] Add tests for recording, serialization, and export failures.

**Completion:** Developers can record events during tests and export structured event data for inspection.

### Stage 6.6 — Runtime Integration and Tests

- [ ] Add optional observability configuration to the runtime.
- [ ] Emit execution lifecycle events.
- [ ] Instrument model operations.
- [ ] Instrument tool operations.
- [ ] Produce runtime execution summaries.
- [ ] Verify execution works without an observability backend.
- [ ] Verify instrumentation does not change execution results.
- [ ] Verify sensitive information is not recorded by default.
- [ ] Add runtime integration tests.
- [ ] Update component and architecture documentation.

**Completion:** Agent executions can be inspected through optional observability integrations without changing normal runtime behavior.

## Stage 7 — Security and Sandbox

**Milestone:** v0.8.0

**Status: Planned**

- [ ] Define permission interfaces.
- [ ] Add tool permission policies.
- [ ] Add approval-required execution.
- [ ] Define sandbox interface.
- [ ] Add workspace restrictions.
- [ ] Implement or integrate an isolated execution backend.
- [ ] Add resource limits.
- [ ] Add network restrictions where supported.
- [ ] Test security boundaries.
- [ ] Document supported isolation guarantees.

**Completion:** Supported tools can execute under defined permission and isolation policies.

## Stage 8 — MCP Integration

**Milestone:** v0.8.0

**Status: Planned**

- [ ] Select and integrate an MCP client implementation.
- [ ] Implement connection management.
- [ ] Discover remote tools.
- [ ] Normalize external tool definitions.
- [ ] Execute remote tools.
- [ ] Normalize results.
- [ ] Handle timeouts and connection errors.
- [ ] Map permissions where supported.
- [ ] Test multiple MCP servers.
- [ ] Document integration and limitations.

**Completion:** Agents can use external MCP tools through the SDK's common tool interface.

## Stage 9 — Workflow Engine

**Milestone:** v0.9.0

**Status: Planned**

- [ ] Define workflow contracts.
- [ ] Implement sequential steps.
- [ ] Implement conditional execution.
- [ ] Manage workflow state.
- [ ] Add step failure handling.
- [ ] Add retries.
- [ ] Add checkpointing and resume.
- [ ] Integrate observability where appropriate.
- [ ] Test workflow execution.

**Completion:** Developers can define and execute controlled multi-step workflows.

## Stage 10 — Multi-Agent Orchestration

**Milestone:** v0.9.0

**Status: Planned**

- [ ] Define agent registration.
- [ ] Define task delegation contracts.
- [ ] Implement task assignment.
- [ ] Implement agent communication.
- [ ] Add shared execution state.
- [ ] Implement a coordinator pattern.
- [ ] Support bounded parallel execution.
- [ ] Add result aggregation.
- [ ] Add delegation limits.
- [ ] Integrate execution tracing.
- [ ] Test failure and cancellation scenarios.

**Completion:** Multiple agents can coordinate through the SDK with bounded execution and inspectable results.

## Stage 11 — SDK Stabilization and Release

**Milestone:** v1.0.0

**Status: Planned**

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

**Completion:** The SDK is documented, tested, installable, and ready for external developers.

## Development conventions

- Complete implementation and tests before marking a stage complete.
- Update documentation when public behavior or contracts change.
- Keep optional integrations optional.
- Prefer focused abstractions over speculative frameworks.
- Run formatting, linting, tests, and diff checks before committing.
- A milestone is complete only when its implementation, tests, documentation, and release requirements are satisfied.