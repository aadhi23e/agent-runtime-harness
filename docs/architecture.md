# Architecture

## 1. Overview

Agent Runtime & Harness is a modular Python SDK for building and executing AI agents.

The SDK provides reusable components for model communication, context management, tool execution, agent orchestration, structured execution results, and persistence.

It follows a modular architecture within a single installable Python package. Each component owns a specific responsibility and communicates with other components through defined interfaces.

The architecture is designed to support additional capabilities such as observability, security, MCP, workflows, and multi-agent orchestration as the SDK evolves.

## 2. High-Level Architecture

```mermaid
flowchart TB
    APP["Application using the SDK"]

    subgraph SDK["Agent Runtime & Harness SDK"]
        RUNTIME["Agent Runtime"]
        RESULTS["Structured Run Results"]
        CONTEXT["Context Engine"]
        MODELS["Model Layer"]
        TOOLS["Tool Engine"]
        MEMORY["Memory & Persistence"]
        OBS["Observability"]
        SECURITY["Security & Sandbox (planned)"]
        MCP["MCP Integration (planned)"]
        WORKFLOW["Workflow Engine (planned)"]
        MULTI["Multi-Agent Orchestration (planned)"]

        RUNTIME --> CONTEXT
        RUNTIME --> MODELS
        RUNTIME --> TOOLS
        RUNTIME --> MEMORY
        RUNTIME --> RESULTS

        RESULTS -.-> OBS
        OBS --> EVENTS["Runtime Events / Run Summaries"]
        RUNTIME -.-> SECURITY
        RUNTIME -.-> WORKFLOW
        RUNTIME -.-> MULTI

        MCP -.-> TOOLS
    end

    APP --> RUNTIME
    RESULTS --> APP

    MODELS --> PROVIDERS["Ollama / llama.cpp / Other Providers"]
    MEMORY --> STORAGE["SQLite"]
    SECURITY -.-> EXECUTION["Controlled Execution Environment"]
    MCP -.-> SERVERS["External MCP Servers"]
```

Solid connections represent implemented component relationships. Dashed connections represent planned integrations. Observability is implemented as an optional runtime integration.

Structured Run Results are part of the implemented Runtime API. Their output can eventually be consumed by Observability without coupling execution orchestration to logging or tracing implementations.

## 3. Main Components

### Agent Runtime

Coordinates an agent run.

Current responsibilities:

- Validate agent run configuration and input messages.
- Resolve the configured model provider.
- Coordinate context construction.
- Create model requests.
- Supply available tool definitions.
- Process model tool-call requests.
- Coordinate tool execution.
- Maintain conversation state during execution.
- Enforce model-step and tool-call limits.
- Optionally load and persist session messages through Memory.
- Collect structured execution information.
- Return a structured result for successful runs.
- Normalize runtime execution failures.

The runtime depends on the Context Engine, Model Layer, Tool Engine, and optional Memory interfaces rather than implementing their underlying responsibilities.

The runtime does not own logging, tracing, telemetry export, or observability backends.

### Structured Execution Results

Provides a normalized representation of a completed agent execution.

The result contracts are:

**`AgentStepResult`**

Represents one model invocation and the tool executions associated with that invocation.

Current information includes:

- Model step number.
- Model response.
- Tool execution results for that step.

A model invocation without tool calls has an empty `tool_executions` tuple.

**`AgentRunResult`**

Represents a successfully completed agent run.

Current information includes:

- Final model response.
- Ordered execution steps.
- Total model-step count.
- Total tool execution count.
- Successful tool execution count.
- Failed tool execution count.

The final model response is available through `final_response`.

The complete execution history is available through `steps`.

The runtime returns `AgentRunResult` from `AgentExecutor.execute()`.

Execution failures are currently surfaced through runtime exceptions. Partial run-result recovery is not yet supported.

Structured results are execution data, not an observability implementation. They provide a foundation for future logging, tracing, reporting, and telemetry integrations.

### Context Engine

Prepares model-ready context from structured information supplied by the runtime or application.

Current responsibilities:

- Define normalized message and content structures.
- Support text, image, and file-reference content.
- Assemble model-ready messages.
- Estimate token usage.
- Manage context token budgets.
- Preserve system and developer instructions.
- Preserve recent conversation messages.
- Apply basic message selection and truncation.
- Report budget status and dropped messages.

Current token estimation uses an approximate implementation. A token-counting abstraction allows more accurate implementations to be introduced later.

The Context Engine does not retrieve documents, query memory, or call models. The runtime or application supplies the information that needs to be included in context.

### Model Layer

Provides a normalized interface for communicating with different language model providers.

Current responsibilities:

- Define normalized model requests and responses.
- Define provider adapter interfaces.
- Define model capabilities.
- Register and resolve model providers.
- Normalize provider-specific responses.
- Support asynchronous generation.
- Support streaming responses through normalized events.
- Normalize provider tool-call requests.
- Expose usage and generation metrics where available.

Initial provider integrations:

- Ollama.
- llama.cpp.

The Model Layer translates normalized requests into provider-specific API requests. It does not manage the agent execution loop or execute local tools.

Although the Model Layer supports streaming interfaces, the current `AgentExecutor.execute()` orchestration path uses non-streaming model generation.

### Tool Engine

Provides a common system for registering and executing tools.

Current responsibilities:

- Register and discover tools.
- Define tool metadata and JSON schemas.
- Validate tool arguments.
- Execute synchronous and asynchronous Python tools.
- Handle execution timeouts.
- Handle execution and serialization errors.
- Enforce tool output-size limits.
- Return normalized execution results.

Tool execution results represent individual execution attempts, including successful and unsuccessful outcomes.

Future capabilities include tool permissions, approval policies, execution isolation, and remote tool integrations.

### Memory and Persistence

Provides persistence interfaces and an initial SQLite implementation.

Current responsibilities:

- Create and manage sessions.
- Store and retrieve session messages.
- Create, retrieve, search, update, and delete long-term memory records.
- Serialize and deserialize persisted data.
- Provide storage protocols for alternative implementations.
- Integrate session history with the Agent Runtime through `SessionStore`.

Current limitations include the absence of automatic semantic memory retrieval, memory extraction, and memory-aware context construction.


### Observability (v0.7.0)

Provides optional instrumentation for inspecting agent execution.

Current responsibilities:

- Define normalized runtime event contracts.
- Generate run, step, and event identifiers.
- Correlate model and tool operations with their run.
- Record run lifecycle events.
- Record model-call lifecycle events and available durations.
- Record tool execution lifecycle events and outcomes.
- Provide model and tool metric contracts.
- Build summaries for completed, failed, and incomplete runs.
- Provide no-op, in-memory, and console recorders.
- Allow custom recorder implementations.
- Integrate with `AgentExecutor` without making observability mandatory.

The runtime emits events through an `EventRecorder` interface. The recorder owns event handling; the runtime does not own logging configuration, telemetry storage, or external export.

The implementation is provider-independent. The same recorder interface works with different model adapters registered in the Model Layer.

Current limitations:

- No built-in JSONL exporter or persistent event storage.
- No OpenTelemetry dependency or built-in integration.
- No distributed tracing or parent-child span relationships.
- Token usage and cost are only available when corresponding event attributes are supplied.
- Time-to-first-token is not available through the current non-streaming runtime execution path.
- Automatic sensitive-data filtering and redaction are not implemented.

Observability remains optional. The runtime must continue to work when no recorder is configured, and recorder failures must not normally interrupt execution.

### Security and Sandbox (planned)

Provides controls for potentially risky operations.

Planned responsibilities:

- Tool permissions.
- Approval policies.
- Workspace restrictions.
- Execution isolation.
- Resource limits.

A permission check is not equivalent to process isolation. Actual sandboxing requires an appropriate isolated execution environment.

### MCP Integration (planned)

Connects the SDK to external MCP-compatible servers.

Planned responsibilities:

- Connect to MCP servers.
- Discover available tools.
- Convert external tool definitions.
- Execute remote tool calls.
- Normalize results.
- Manage connection lifecycle.

MCP tools should eventually be exposed to the runtime through the common tool interface.

### Workflow Engine (planned)

Provides controlled multi-step execution.

Planned responsibilities:

- Sequential steps.
- Conditional steps.
- Workflow state.
- Step retries.
- Checkpointing and resume.

### Multi-Agent Orchestration (planned)

Provides coordination between multiple agents.

Planned responsibilities:

- Agent registration.
- Task delegation.
- Agent communication.
- Shared execution state.
- Result aggregation.
- Execution limits.

## 4. Execution Flow

The current agent execution follows this sequence:

```mermaid
flowchart TD
    A["Application submits messages and configuration"]
    B["Agent Runtime validates inputs"]
    C{"Session ID provided?"}
    D["Load existing session history"]
    E["Append incoming messages"]
    F["Resolve model adapter"]
    G["Context Engine builds model-ready context"]
    H["Runtime creates ModelRequest"]
    I["Model Layer generates response"]
    J{"Tool calls returned?"}
    K["Runtime checks tool-call limits"]
    L["Tool Engine validates and executes tools"]
    M["Runtime appends tool results"]
    N["Record AgentStepResult"]
    O["Continue model execution"]
    P["Record final AgentStepResult"]
    Q["Persist final response if session-backed"]
    R["Build AgentRunResult"]
    S["Return structured execution result"]

    A --> B --> C
    C -->|Yes| D --> E
    C -->|No| F
    E --> F
    F --> G --> H --> I --> J
    J -->|Yes| K --> L --> M --> N --> O --> G
    J -->|No| P --> Q --> R --> S
```

The execution loop is bounded by:

- `max_steps`: maximum number of model requests in one run.
- `max_tool_calls`: maximum number of individual tool executions in one run.

The Context Engine applies its configured context budget independently.

A successful run returns an `AgentRunResult` containing the final response and the recorded model steps.

When an event recorder is configured, the runtime also emits lifecycle events during execution. These events describe run start and completion or failure, model-call execution, and tool execution. Observability records these events independently of the structured `AgentRunResult`.

The event stream can be used to inspect execution as it happens and to build a `RunSummary`. It does not replace the structured result returned by the runtime.

### Execution Result Structure

A simplified example:

```text
AgentRunResult
|
|-- final_response
|
|-- steps
    |
    |-- AgentStepResult (step 1)
    |   |-- response
    |   |-- tool_executions
    |       |-- ToolExecutionResult
    |
    |-- AgentStepResult (step 2)
        |-- response
        |-- tool_executions: ()
```

For an execution involving one tool call, the first step contains the tool execution result. The subsequent model step contains the final response and has no tool executions.

## 5. Model Tool Calling

The SDK uses provider-native tool-calling capabilities where supported.

The runtime owns orchestration, while the Tool Engine owns local tool execution.

The process is:

1. The Tool Engine provides registered tool definitions.
2. The runtime includes those definitions in the model request.
3. The model adapter translates them into the provider's expected format.
4. The model returns normalized tool-call requests.
5. The runtime checks execution limits.
6. The Tool Engine validates and executes each requested tool.
7. The runtime appends tool results to the conversation.
8. The runtime records the associated tool executions in an `AgentStepResult`.
9. The runtime requests another model response.
10. The completed run returns an `AgentRunResult`.

Tool execution failures returned as normal tool results can be passed back to the model so it can decide how to proceed.

Unexpected failures in the execution infrastructure are surfaced as runtime exceptions.

The SDK must not assume that all providers or models support tool calling.

## 6. Component Relationships

- The runtime coordinates the implemented components.
- The Context Engine prepares model-ready messages.
- The Model Layer communicates with model providers.
- The Tool Engine handles local Python tool execution.
- Memory provides persistence through storage protocols.
- The runtime optionally loads and persists session messages.
- `AgentStepResult` records one model invocation and its associated tool executions.
- `AgentRunResult` represents the completed run and aggregates execution information.
- The Context Engine constructs context from information supplied to it; it does not independently fetch data.
- Observability optionally consumes runtime lifecycle events and builds execution summaries without owning agent orchestration.
- Future MCP integrations will connect external tools to the Tool Engine.

## 7. Architectural Decisions

### Single Package, Modular Internals

The SDK is distributed as one installable Python package. Components are separated into modules rather than independently published packages.

### Interface-Based Design

Components communicate through defined interfaces. Provider-specific, storage-specific, and tool-specific implementations should be replaceable without requiring changes throughout the runtime.

### Async-First Execution

The runtime and I/O-oriented components use asynchronous interfaces where appropriate. Synchronous tools are supported through controlled execution.

### Provider Independence

The runtime does not contain provider-specific HTTP logic or response parsing. Those responsibilities belong to model adapters.

### Normalized Contracts

Shared structures such as messages, model requests, model responses, tool calls, tool definitions, and execution results are defined centrally and reused across components.

### Separation of Runtime and Observability

The Agent Runtime emits lifecycle events through an optional recorder interface.

Observability owns event contracts, identifiers, metric contracts, recorders, and summary construction. It does not own the execution loop or replace `AgentRunResult`.

The event stream provides incremental visibility, including for failed executions. The structured result represents a successfully completed run.

Recorder failures are isolated from normal execution semantics. External storage and telemetry integrations belong in recorder implementations rather than the runtime.

### Incremental Implementation

Components are implemented and tested progressively. Integration happens throughout development rather than only at the end.

## 8. Current Scope

The implemented SDK currently provides:

- Normalized message and content structures.
- Context construction and token budgeting.
- Approximate token counting.
- Normalized model requests and responses.
- Ollama and llama.cpp adapters.
- Non-streaming and streaming model generation at the Model Layer.
- Python tool registration and execution.
- Tool argument validation.
- Tool execution limits and error handling.
- Model-native tool-call normalization.
- Bounded agent execution.
- Model and tool orchestration.
- Structured agent execution results.
- Per-step model responses and tool execution history.
- Aggregated model-step and tool-execution counts.
- Runtime configuration and error handling.
- Session and long-term memory storage protocols.
- SQLite persistence for sessions, messages, and memory records.
- Optional runtime session-history loading and persistence.
- Structured runtime lifecycle events.
- Run, step, event, and tool-call identifiers.
- Optional event recording through a common protocol.
- No-op, in-memory, and console event recorders.
- Model and tool execution metric contracts.
- Runtime execution summaries for completed, failed, and incomplete runs.
- Optional observability integration with Agent Runtime.

The current Agent Runtime execution interface is non-streaming. Tool calls are executed sequentially. Tool execution isolation is not yet provided.

Observability is implemented as an optional in-process component. JSONL export, persistent event storage, distributed tracing, OpenTelemetry integration, and automatic sensitive-data redaction are not yet implemented.

Security and sandboxing, MCP integration, workflows, and multi-agent orchestration remain future milestones.

## 9. Future Applications

The SDK is independent of any particular application.

Potential consumers include:

- Personal AI assistants.
- Research agents.
- Coding agents.
- Document analysis applications.
- Workflow automation systems.
- Tool-using conversational agents.