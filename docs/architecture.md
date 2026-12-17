
# Architecture

## 1. Overview

Agent Runtime & Harness is a modular Python SDK for building and executing AI agents.

The SDK provides reusable components for model communication, context management, tool execution, and agent orchestration.

It follows a modular architecture within a single installable Python package. Each component owns a specific responsibility and communicates with other components through defined interfaces.

The architecture is designed to support additional capabilities such as memory, observability, security, MCP, workflows, and multi-agent orchestration as the SDK evolves.

## 2. High-Level Architecture

```mermaid
flowchart TB
    APP["Application using the SDK"]

    subgraph SDK["Agent Runtime & Harness SDK"]
        RUNTIME["Agent Runtime"]
        CONTEXT["Context Engine"]
        MODELS["Model Layer"]
        TOOLS["Tool Engine"]

        MEMORY["Memory & Persistence<br/>(Planned)"]
        OBS["Observability<br/>(Planned)"]
        SECURITY["Security & Sandbox<br/>(Planned)"]
        MCP["MCP Integration<br/>(Planned)"]
        WORKFLOW["Workflow Engine<br/>(Planned)"]
        MULTI["Multi-Agent Orchestration<br/>(Planned)"]

        RUNTIME --> CONTEXT
        RUNTIME --> MODELS
        RUNTIME --> TOOLS

        RUNTIME -.-> MEMORY
        RUNTIME -.-> OBS
        RUNTIME -.-> SECURITY
        RUNTIME -.-> WORKFLOW
        RUNTIME -.-> MULTI

        MCP -.-> TOOLS
    end

    APP --> RUNTIME

    MODELS --> PROVIDERS["Ollama / llama.cpp / Other Providers"]
    MEMORY -.-> STORAGE["Storage Backends"]
    SECURITY -.-> EXECUTION["Controlled Execution Environment"]
    MCP -.-> SERVERS["External MCP Servers"]
```

Solid connections represent the currently implemented core architecture. Dashed connections represent planned integrations.

## 3. Main Components

### Agent Runtime

The execution coordinator responsible for controlling an agent run.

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
- Return the final model response.
- Normalize runtime execution failures.

The runtime depends on the Context Engine, Model Layer, and Tool Engine rather than implementing their underlying responsibilities.

Future capabilities:

- Persistent execution state.
- Runtime event emission.
- Execution cancellation and recovery.
- Workflow and multi-agent coordination.

### Context Engine

Prepares and manages model-ready context from structured information supplied by the runtime or application.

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

Future capabilities:

- Model-assisted summarization.
- Semantic history selection.
- Tool-call-aware history management.
- Provider-specific token counting.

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

The Model Layer translates normalized requests into provider-specific API requests.

It does not manage the agent execution loop or execute local tools.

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

Future capabilities:

- Tool permissions.
- Approval policies.
- Execution isolation.
- Remote tool integrations.

### Memory and Persistence (Planned)

Manages information across executions and sessions.

Planned responsibilities:

- Store conversation history.
- Retrieve relevant memories.
- Manage persistent execution state.
- Support execution checkpoints and recovery.

### Observability (Planned)

Makes agent executions inspectable.

Planned responsibilities:

- Structured logging.
- Runtime events.
- Execution traces.
- Model and tool timing.
- Token usage where available.
- Execution metrics.
- Error reporting.

### Security and Sandbox (Planned)

Provides controls for potentially risky operations.

Planned responsibilities:

- Tool permissions.
- Approval policies.
- Workspace restrictions.
- Execution isolation.
- Resource limits.

A permission check is not equivalent to process isolation. Actual sandboxing requires an appropriate isolated execution environment.

### MCP Integration (Planned)

Connects the SDK to external MCP-compatible servers.

Planned responsibilities:

- Connect to MCP servers.
- Discover available tools.
- Convert external tool definitions.
- Execute remote tool calls.
- Normalize results.
- Manage connection lifecycle.

MCP tools should eventually be exposed to the runtime through the common tool interface.

### Workflow Engine (Planned)

Provides controlled multi-step execution.

Planned responsibilities:

- Sequential steps.
- Conditional steps.
- Workflow state.
- Step retries.
- Checkpointing and resume.

### Multi-Agent Orchestration (Planned)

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
    C["Resolve model adapter"]
    D["Context Engine builds model-ready context"]
    E["Runtime creates ModelRequest"]
    F["Model Layer generates response"]
    G{"Tool calls returned?"}
    H["Runtime checks tool-call limits"]
    I["Tool Engine executes tools"]
    J["Runtime appends tool results"]
    K["Return final ModelResponse"]

    A --> B --> C --> D --> E --> F --> G
    G -->|Yes| H --> I --> J --> D
    G -->|No| K
```

The execution loop is bounded by:

- `max_steps`: maximum number of model requests in one run.
- `max_tool_calls`: maximum number of individual tool executions in one run.

The Context Engine applies its configured context budget independently.

## 5. Model Tool Calling

The SDK uses provider-native tool-calling capabilities where supported.

The runtime owns the orchestration process, while the Tool Engine owns local tool execution.

The process is:

1. The Tool Engine provides registered tool definitions.
2. The runtime includes those definitions in the model request.
3. The model adapter translates them into the provider's expected format.
4. The model returns normalized tool-call requests.
5. The runtime checks execution limits.
6. The Tool Engine validates and executes each requested tool.
7. The runtime appends tool results to the conversation.
8. The runtime requests another model response.

Tool execution failures returned as normal tool results can be passed back to the model so it can decide how to proceed.

Unexpected failures in the execution infrastructure are surfaced as runtime exceptions.

The SDK must not assume that all providers or models support tool calling.

## 6. Component Relationships

- The runtime coordinates the implemented components.
- The Context Engine prepares model-ready messages.
- The Model Layer communicates with model providers.
- The Tool Engine handles local Python tool execution.
- The runtime supplies available tool definitions to the Model Layer.
- The runtime maintains the conversation during a tool-calling cycle.
- Future Memory components will provide stored information to the runtime.
- Future Observability components will expose execution information.
- Future MCP integrations will connect external tools to the Tool Engine.

The Context Engine constructs model-ready context from the information supplied to it. It does not independently fetch information from other components.

## 7. Architectural Decisions

### Single Package, Modular Internals

The SDK is distributed as one installable Python package.

Components are separated into modules rather than independently published packages.

This simplifies development, testing, integration, and version management.

### Interface-Based Design

Components communicate through defined interfaces.

Provider-specific, storage-specific, and tool-specific implementations should be replaceable without requiring changes throughout the runtime.

### Async-First Execution

The runtime and I/O-oriented components use asynchronous interfaces where appropriate.

Synchronous tools are supported through controlled execution.

### Provider Independence

The runtime does not contain provider-specific HTTP logic or response parsing.

Those responsibilities belong to model adapters.

### Normalized Contracts

Shared structures such as messages, model requests, model responses, tool calls, and tool definitions are defined centrally and reused across components.

This avoids duplicate contracts and keeps component boundaries consistent.

### Incremental Implementation

Components are implemented and tested progressively.

Integration happens throughout development rather than only at the end.

## 8. Current Scope

The implemented SDK currently provides:

- Normalized message and content structures.
- Context construction and token budgeting.
- Approximate token counting.
- Normalized model requests and responses.
- Ollama and llama.cpp adapters.
- Non-streaming and streaming model generation.
- Python tool registration and execution.
- Tool argument validation.
- Tool execution limits and error handling.
- Model-native tool-call normalization.
- Bounded agent execution.
- Model and tool orchestration.
- Runtime configuration and error handling.

The current implementation focuses on a reusable agent execution foundation rather than a complete production agent platform.

## 9. Future Applications

The SDK is independent of any particular application.

Potential consumers include:

- Personal AI assistants.
- Research agents.
- Coding agents.
- Document analysis applications.
- Workflow automation systems.
