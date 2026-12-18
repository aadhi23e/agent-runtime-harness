
# Examples

This directory contains runnable examples demonstrating how to use the Agent Runtime & Harness SDK.

The examples are organized by component, followed by integration examples that demonstrate how the components work together.

## Structure

```text
examples/
├── README.md
├── context/
│   └── context_builder.py
├── models/
│   ├── ollama_basic.py
│   ├── ollama_concurrent.py
│   └── ollama_streaming.py
├── tools/
│   ├── registry.py
│   └── execution.py
├── runtime/
│   ├── basic_agent.py
│   └── agent_with_tools.py
├── memory/
│   └── session_persistence.py
├── observability/
│   ├── basic_observability.py
│   ├── console_recorder.py
│   ├── custom_recorder.py
│   ├── ollama_agent.py
│   └── multiple_providers.py
└── integration/
    └── complete_agent.py
```

## Requirements

Install the project dependencies:

```bash
uv sync --all-groups
```

Run examples from the repository root:

```bash
uv run python examples/context/context_builder.py
```

### Ollama examples

Install and run Ollama, then pull the example model:

```bash
ollama pull llama3.2:3b
ollama serve
```

The Ollama examples require a reachable Ollama server.

If you use a different model, update the model name in the example.

## Component examples

### 1. Context Engine

| File | Description |
|---|---|
| `context/context_builder.py` | Construct messages, estimate token usage, and build a context within a token budget. |

Run:

```bash
uv run python examples/context/context_builder.py
```

The default token counter is approximate. Its estimates should not be treated as exact provider token usage.

### 2. Model Layer

| File | Description |
|---|---|
| `models/ollama_basic.py` | Register an Ollama adapter and execute a basic model request. |
| `models/ollama_concurrent.py` | Execute independent model requests concurrently. |
| `models/ollama_streaming.py` | Consume normalized streaming events from an Ollama model. |

Run:

```bash
uv run python examples/models/ollama_basic.py
uv run python examples/models/ollama_concurrent.py
uv run python examples/models/ollama_streaming.py
```

### 3. Tool Engine

| File | Description |
|---|---|
| `tools/registry.py` | Define tools, register them, and retrieve definitions. |
| `tools/execution.py` | Execute synchronous and asynchronous tools with validated arguments. |

Run:

```bash
uv run python examples/tools/registry.py
uv run python examples/tools/execution.py
```

These examples do not require an inference server.

### 4. Agent Runtime

| File | Description |
|---|---|
| `runtime/basic_agent.py` | Execute a basic agent request using the Runtime. |
| `runtime/agent_with_tools.py` | Execute an agent that can request and run registered tools. |

Run:

```bash
uv run python examples/runtime/basic_agent.py
uv run python examples/runtime/agent_with_tools.py
```

These examples require Ollama to be running.

### 5. Memory & Persistence

| File | Description |
|---|---|
| `memory/session_persistence.py` | Create a persistent session, execute requests, and continue the conversation using stored history. |

Run:

```bash
uv run python examples/memory/session_persistence.py
```

The example uses a local SQLite database. It initializes the store explicitly before performing persistence operations.

### 6. Observability

| File | Description |
|---|---|
| `observability/basic_observability.py` | Create and record lifecycle events directly, without running an agent. |
| `observability/console_recorder.py` | Send structured events to Python logging. |
| `observability/custom_recorder.py` | Implement an application-specific event recorder. |
| `observability/ollama_agent.py` | Observe an Ollama-backed agent execution and build a run summary. |
| `observability/multiple_providers.py` | Demonstrate sharing the same observability integration across registered model providers. |

Run the standalone examples:

```bash
uv run python examples/observability/basic_observability.py
uv run python examples/observability/console_recorder.py
uv run python examples/observability/custom_recorder.py
```

These examples do not require a model server.

Run the Ollama integration example:

```bash
uv run python examples/observability/ollama_agent.py
```

This example requires a running Ollama server and the configured model.

The multiple-provider example is a configuration template. Register the model adapters available in your environment and configure their provider and model identifiers before running it.

Observability is independent of the model provider. The same event recorder interface can be used with different registered adapters.

See [Observability Documentation](../docs/components/observability.md) and [Observability Example Guide](../docs/examples/observability.md) for further details.

### 7. Complete Integration

| File | Description |
|---|---|
| `integration/complete_agent.py` | Combine context management, model inference, tool execution, agent orchestration, and session persistence. |

Run:

```bash
uv run python examples/integration/complete_agent.py
```

This example demonstrates how the SDK components cooperate in a single application workflow.

## Workflows

| Example | Description |
|---|---|
| `workflows/research_pipeline.py` | Demonstrates a sequential workflow with multiple steps and shared state. |
| `workflows/agent_workflow.py` | Demonstrates a workflow coordinating multiple agents. |

## Multi-Agent

| Example | Description |
|---|---|
| `multi_agent/delegation.py` | Demonstrates agent registration and task delegation through AgentCoordinator. |

## Running examples

All commands are executed from the repository root.

Examples that communicate with Ollama require the Ollama server to be running. Context, tool, and standalone observability examples can run independently.

Some examples are configuration templates and require provider adapters or model names to be configured before execution.

## Design principles

- Keep each example focused on one component or workflow.
- Prefer public SDK imports over internal implementation imports.
- Keep examples small enough to understand without hiding important behavior.
- Use realistic inputs and explicit configuration.
- Avoid introducing application frameworks or unnecessary dependencies.
- Demonstrate component composition in the integration directory.
- Keep examples aligned with the current public API.
