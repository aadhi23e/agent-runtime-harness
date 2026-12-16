
# Agent Runtime & Harness

A modular, model-independent Python Agent SDK for building, orchestrating, and observing AI agents.

> **Status:** Early development — architecture and SDK foundation.

## Overview

Agent Runtime & Harness is a reusable Python SDK designed to provide the core infrastructure required to build AI agents.

Instead of implementing model communication, tool execution, context management, and agent orchestration separately in every application, developers can use a common framework with clearly defined interfaces.

The goal is to make agent development more reusable, extensible, testable, and observable.

## Project Goals

- Provide a reusable Python SDK for building AI agents.
- Support multiple model providers through a common interface.
- Provide a flexible tool registration and execution system.
- Manage conversation context and token budgets.
- Orchestrate agent execution through a controlled execution loop.
- Support session memory and persistent execution state.
- Provide execution events, tracing, logging, and metrics.
- Integrate with external tools through MCP.
- Support secure and controlled tool execution.
- Provide foundations for workflows and multi-agent systems.

## Planned Components

| Component | Responsibility |
|---|---|
| Context Engine | Builds and manages model-ready context |
| Model Layer | Provides a common interface for model providers |
| Tool Engine | Registers, validates, and executes tools |
| Agent Runtime | Coordinates agent execution and the execution loop |
| Memory | Stores and retrieves information |
| Persistence | Stores sessions and execution state |
| Observability | Provides events, logs, traces, and metrics |
| Sandbox | Supports isolated and restricted execution |
| MCP Integration | Connects external MCP-compatible tools |
| Workflow Engine | Coordinates multi-step workflows |
| Multi-Agent | Supports collaboration between agents |

These components will be implemented progressively. Not all features are available yet.

## Architecture

The project follows a modular package architecture.

Each component has a defined responsibility and communicates with other components through explicit interfaces.

The Agent Runtime coordinates the components but does not implement every component's internal functionality.

See [Architecture](docs/architecture.md) and [SDK Foundation](docs/sdk-foundation.md).

## Planned Model Providers

Initial providers:

- Ollama
- llama.cpp

The provider interface is designed to allow additional integrations without changing the core runtime.

## Technology Stack

- Python 3.14
- Pydantic
- HTTPX
- pytest
- pytest-asyncio
- Ruff
- uv

Additional dependencies will be introduced only when required by a component.

## Installation

The SDK is currently under development and is not yet published.

For local development:

```bash
git clone https://github.com/agent-runtime-harness/agent-runtime-harness.git
cd agent-runtime-harness

uv sync
```

## Quick Start

The public API is still being designed. The following illustrates the intended developer experience, not an available implementation.

```python
from agent_runtime import Agent

agent = Agent(
    model="ollama/llama3.2:3b",
    instructions="You are a helpful assistant.",
)

result = await agent.run("Hello!")

print(result)
```

## Development

Run the test suite:

```bash
uv run pytest
```

Run linting:

```bash
uv run ruff check .
```

Format code:

```bash
uv run ruff format .
```

## Documentation

| Document | Purpose |
|---|---|
| [Documentation Index](docs/README.md) | Navigate project documentation |
| [Architecture](docs/architecture.md) | Understand component relationships |
| [SDK Foundation](docs/sdk-foundation.md) | Understand design principles and boundaries |
| [Milestones](docs/milestones.md) | Track planned releases and deliverables |
| [Stages](docs/stages.md) | Track the implementation sequence |

## Development Roadmap

The planned progression is:

1. SDK foundation and architecture.
2. Context Management Engine.
3. Model Provider Layer.
4. Tool Execution Engine.
5. Agent Runtime and execution loop.
6. Memory and persistence.
7. Observability.
8. Security and sandbox.
9. MCP integration.
10. Workflow engine.
11. Multi-agent orchestration.
12. SDK stabilization and release.

See [Milestones](docs/milestones.md) for release targets and [Stages](docs/stages.md) for implementation details.

## Project Scope

This project focuses on reusable agent infrastructure.

It is not intended to be:

- A personal AI assistant application.
- A frontend or chat application.
- A model training framework.
- A replacement for model inference servers.
- A general-purpose operating system automation tool.

Applications such as personal assistants, research agents, and coding agents can be built using this SDK.

## Contributing

Contributions, discussions, bug reports, and suggestions are welcome.

See [CONTRIBUTING.md](CONTRIBUTING.md) for development guidelines.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
