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

**Status: Implementation completed; final documentation and example verification pending**

**Goal:** Make agent execution measurable, traceable, and debuggable through optional observability interfaces.

### Stage 6.1 — Observability Contracts and Event Models

**Status: Completed**

- [x] Define observability component boundaries.
- [x] Define structured event contracts.
- [x] Define event types and common metadata.
- [x] Define event timestamps and identifiers.
- [x] Define an event recorder protocol.
- [x] Add validation and unit tests.
- [x] Document event contracts and data-handling limitations.

**Deferred:**
- [ ] Event severity levels.
- [ ] A separate exporter protocol.

**Completion:** The SDK has typed contracts for representing and consuming runtime execution events.

### Stage 6.2 — Execution Tracing and Correlation IDs

**Status: Completed — basic correlation**

- [x] Define run identifiers.
- [x] Define model-step identifiers.
- [x] Define event identifiers.
- [x] Associate events with their execution run.
- [x] Associate model and tool events with relevant steps or tool calls.
- [x] Add tests for identifier generation and event association.
- [x] Verify identifiers remain consistent within a run.

**Deferred:**
- [ ] Parent-child span relationships.
- [ ] Distributed trace propagation.
- [ ] External tracing backend integration.

**Completion:** Events can be correlated to a run and its model/tool operations using run, step, event, and tool-call identifiers.

### Stage 6.3 — Model and Tool Metrics

**Status: Completed — available metrics**

- [x] Define model execution metric contracts.
- [x] Record model request duration.
- [x] Record model provider and model identifiers.
- [x] Record model execution completion and failure events.
- [x] Define optional token usage fields.
- [x] Define optional cost and time-to-first-token fields.
- [x] Define tool execution metric contracts.
- [x] Record tool execution duration.
- [x] Record tool success and failure outcomes.
- [x] Include tool identifiers without recording tool arguments by default.
- [x] Add unit tests for metric contracts and missing values.

**Current limitations:**
- [ ] Populate token usage from the actual model response.
- [ ] Populate cost from provider/model pricing information.
- [ ] Capture time-to-first-token from streaming runtime execution.

**Completion:** Model and tool operations expose normalized metric contracts and the runtime records available execution measurements. Unavailable measurements remain `None`.

### Stage 6.4 — Runtime Execution Summaries

**Status: Completed**

- [x] Define execution summary contracts.
- [x] Record execution outcome.
- [x] Record model request and tool execution counts.
- [x] Aggregate available model and tool durations.
- [x] Aggregate token usage and cost when corresponding event attributes are available.
- [x] Handle failed executions.
- [x] Handle incomplete event streams.
- [x] Filter summaries by run identifier.
- [x] Add unit tests.

**Completion:** Applications can build a concise summary for a completed, failed, or incomplete agent run.

### Stage 6.5 — Event Recorders

**Status: Completed — initial recorder implementations**

- [x] Implement a no-op event recorder.
- [x] Implement an in-memory event recorder.
- [x] Implement a console event recorder using Python logging.
- [x] Define recorder behavior through the `EventRecorder` protocol.
- [x] Handle recorder failures without changing normal agent execution semantics.
- [x] Add tests for recording and recorder failure behavior.

**Deferred:**
- [ ] JSONL event exporter.
- [ ] Persistent event storage.
- [ ] External telemetry exporters.

**Completion:** Developers can discard, inspect, log, or forward events through the recorder interface. Persistent export is not part of the initial implementation.

### Stage 6.6 — Runtime Integration, Examples, and Documentation

**Status: In Progress — final verification**

- [x] Add optional observability configuration to the runtime.
- [x] Emit run lifecycle events.
- [x] Instrument model operations.
- [x] Instrument tool operations.
- [x] Generate run and step identifiers.
- [x] Produce run summaries from recorded events.
- [x] Verify execution works without a configured observability backend.
- [x] Verify recorder failures do not interrupt normal execution.
- [x] Add runtime integration tests.
- [x] Add standalone observability examples.
- [x] Add runtime-integrated observability examples.
- [ ] Verify all examples against the current public API.
- [ ] Complete component and architecture documentation updates.
- [ ] Run full formatting, linting, and test checks.

**Deferred security work:**
- [ ] Define and implement sensitive-data filtering/redaction.
- [ ] Add explicit configurable event attribute policies.
- [ ] Add tests proving sensitive values are excluded.

**Completion:** Agent executions can be inspected through optional observability integrations without changing normal runtime behavior. Documentation and examples must be verified before the milestone is considered complete.

## Observability Scope Decisions

The initial v0.7.0 implementation intentionally provides lightweight in-process observability.

It does not currently include:

- An OpenTelemetry dependency or built-in integration.
- A JSONL exporter.
- A persistent event database.
- Distributed tracing or parent-child spans.
- Automatic prompt, credential, or sensitive-data redaction.
- Guaranteed token usage, cost, or time-to-first-token measurements.

These capabilities can be introduced in later milestones when there is a concrete requirement.

## Stage 7 — Security and Sandbox

**Milestone:** v0.8.0

**Status: Completed**

### Security Contracts and Policies

- [x] Define security context and permission contracts.
- [x] Define permission effects and decisions.
- [x] Implement ordered rule-based permission policies.
- [x] Implement default-deny behavior.
- [x] Define approval provider interface.
- [x] Implement approval coordination and decision handling.
- [x] Add security policy and approval tests.

### Tool Execution Enforcement

- [x] Integrate permission evaluation into Tool Engine execution.
- [x] Validate tool arguments before permission evaluation.
- [x] Propagate security context from Agent Runtime.
- [x] Enforce approval decisions before tool invocation.
- [x] Normalize security failures into tool execution results.
- [x] Test allowed, denied, and approval-required execution.

### Sandbox Infrastructure

- [x] Define sandbox request, result, limits, and backend contracts.
- [x] Implement Linux Bubblewrap backend.
- [x] Implement OCI container backend using Docker and Podman.
- [x] Add cross-platform backend discovery.
- [x] Add backend readiness and capability reporting.
- [x] Implement backend selection and execution management.
- [x] Validate sandbox environment variables.
- [x] Apply filesystem and network isolation controls.
- [x] Apply supported resource limits.
- [x] Verify sandbox security boundaries.
- [x] Add backend and manager tests.
- [x] Add runnable security examples.
- [x] Document isolation guarantees and limitations.

**Completion:** Tool execution can be controlled through permission and approval policies, and supported commands can execute through configured sandbox backends with documented isolation guarantees and limitations.

## Stage 8 — MCP Integration

**Milestone:** v0.8.0

**Status: Planned**

- [ ] Select and integrate an MCP client implementation.
- [ ] Implement connection management.
- [ ] Discover remote tools.
- [ ] Normalize external tool definitions.
- [ ] Execute remote tools through the common Tool Engine path.
- [ ] Normalize results.
- [ ] Handle timeouts and connection errors.
- [ ] Preserve permission and approval enforcement.
- [ ] Test multiple MCP servers.
- [ ] Document integration and limitations.

**Completion:** Agents can use external MCP tools through the SDK's common tool interface without bypassing Tool Engine security enforcement.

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