
# Architecture

## 1. Overview

Agent Runtime & Harness is a modular Python SDK for building and executing AI agents.

The SDK provides reusable components for model communication, context management, tool execution, agent orchestration, memory, observability, and integrations.

The architecture follows a modular design within a single Python package.

Each component owns a specific responsibility and communicates with other components through defined interfaces.

## 2. High-Level Architecture

```mermaid
flowchart TB
    APP["Application using the SDK"]

    subgraph SDK["Agent Runtime & Harness SDK"]
        RUNTIME["Agent Runtime"]

        CONTEXT["Context Engine"]
        MODELS["Model Layer"]
        TOOLS["Tool Engine"]
        MEMORY["Memory & Persistence"]
        OBS["Observability"]
        SECURITY["Security & Sandbox"]
        MCP["MCP Integration"]
        WORKFLOW["Workflow Engine"]
        MULTI["Multi-Agent Orchestration"]

        RUNTIME --> CONTEXT
        RUNTIME --> MODELS
        RUNTIME --> TOOLS
        RUNTIME --> MEMORY
        RUNTIME --> OBS
        RUNTIME --> SECURITY
        RUNTIME --> WORKFLOW
        RUNTIME --> MULTI

        MCP --> TOOLS
    end

    APP --> RUNTIME

    MODELS --> PROVIDERS["Ollama / llama.cpp / Other Providers"]
    MCP --> SERVERS["External MCP Servers"]
    MEMORY --> STORAGE["Storage Backends"]
    SECURITY --> EXECUTION["Controlled Execution Environment"]
```

## 3. Main Components

### Agent Runtime

The central execution coordinator.

Responsibilities:

- Initialize agent executions.
- Maintain execution state.
- Coordinate context construction.
- Request model responses.
- Process model tool-call requests.
- Coordinate tool execution.
- Control execution limits.
- Determine when an execution is complete.

The runtime should depend on component interfaces rather than provider-specific or tool-specific implementations.

### Context Engine

Prepares the information sent to a model.

Responsibilities:

- Manage conversation messages.
- Assemble model-ready context.
- Manage token budgets.
- Select relevant history.
- Handle context overflow.
- Compact or summarize older context.
- Include relevant tool results and retrieved information.

### Model Layer

Provides a normalized interface for communicating with language models.

Responsibilities:

- Define model request and response structures.
- Define provider interfaces.
- Register model adapters.
- Normalize provider responses.
- Support streaming.
- Expose model capabilities.
- Handle provider-specific errors.

Initial integrations:

- Ollama.
- llama.cpp.

### Tool Engine

Provides a common system for registering and executing tools.

Responsibilities:

- Register and discover tools.
- Define tool metadata and schemas.
- Validate arguments.
- Execute synchronous and asynchronous tools.
- Handle timeouts and exceptions.
- Apply tool-level permissions.

### Memory and Persistence

Manages information across executions and sessions.

Responsibilities:

- Store conversation history.
- Retrieve relevant memories.
- Manage persistent execution state.
- Support execution checkpoints and recovery.

### Observability

Makes agent executions inspectable.

Responsibilities:

- Structured logging.
- Runtime events.
- Execution traces.
- Model and tool timing.
- Token usage where available.
- Execution metrics.
- Error reporting.

### Security and Sandbox

Provides controls for potentially risky operations.

Responsibilities:

- Tool permissions.
- Approval policies.
- Workspace restrictions.
- Execution isolation.
- Resource limits.

A permission check is not equivalent to process isolation. Actual sandboxing requires an appropriate isolated execution environment.

### MCP Integration

Connects the SDK to external MCP-compatible servers.

Responsibilities:

- Connect to MCP servers.
- Discover available tools.
- Convert external tool definitions.
- Execute remote tool calls.
- Normalize results.
- Manage connection lifecycle.

MCP tools should be exposed to the runtime through the common tool interface.

### Workflow Engine

Provides controlled multi-step execution.

Responsibilities:

- Sequential steps.
- Conditional steps.
- Workflow state.
- Step retries.
- Checkpointing and resume.

### Multi-Agent Orchestration

Provides coordination between multiple agents.

Responsibilities:

- Agent registration.
- Task delegation.
- Agent communication.
- Shared execution state.
- Result aggregation.
- Execution limits.

## 4. Execution Flow

A typical agent execution follows this sequence:

```mermaid
flowchart TD
    A["Application submits input"] --> B["Runtime initializes execution"]
    B --> C["Context Engine builds context"]
    C --> D["Model Layer sends request"]
    D --> E{"Model response"}
    E -->|Final response| F["Complete execution"]
    E -->|Tool call| G["Tool Engine validates request"]
    G --> H["Execute tool"]
    H --> I["Record tool result"]
    I --> C
```

The loop is bounded by runtime policies such as maximum iterations, tool calls, and execution duration.

## 5. Model Tool Calling

The SDK uses provider-native tool-calling capabilities when available.

The runtime owns tool execution.

The process is:

1. The tool engine provides available tool definitions.
2. The model adapter translates them into the provider's expected format.
3. The model returns a tool-call request.
4. The runtime validates the request.
5. The tool engine executes the requested tool.
6. The result is added to the conversation.
7. The runtime requests another model response.

The SDK must not assume that all providers or models support tool calling.

## 6. Component Relationships

- The runtime coordinates the components.
- The context engine prepares model requests.
- The model layer communicates with providers.
- The tool engine handles local tool execution.
- MCP connects external tools to the tool system.
- Memory provides stored information to context construction.
- Observability records activity across components.
- Security controls permitted operations.
- Persistence stores sessions and execution state.

## 7. Architectural Decisions

### Single Package, Modular Internals

The initial implementation uses one installable Python package.

Components are separated into modules rather than independently published packages.

This simplifies development, testing, integration, and version management.

### Interface-Based Design

Components communicate through defined interfaces.

Provider-specific, storage-specific, and tool-specific implementations should be replaceable without requiring changes throughout the runtime.

### Async-First Execution

The runtime and I/O-oriented components will use asynchronous interfaces where appropriate.

Synchronous tools may be supported through a controlled execution mechanism.

### Provider Independence

The runtime should not contain provider-specific HTTP logic or response parsing.

Those responsibilities belong to model adapters.

### Incremental Implementation

Components will be implemented and tested progressively.

Integration will happen throughout development rather than only at the end.

## 8. Initial Scope

The initial working agent will support:

- Ollama and llama.cpp adapters.
- Context construction.
- Python tool registration and execution.
- Model tool-call handling.
- A bounded agent execution loop.
- Basic execution events and errors.

Advanced memory, sandboxing, MCP, workflows, and multi-agent capabilities will be introduced in later stages.

## 9. Future Applications

The SDK is independent of any particular application.

Potential consumers include:

- Personal AI assistants.
- Research agents.
- Coding agents.
- Document analysis applications.
- Workflow automation systems.
