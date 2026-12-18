# Agent Runtime & Harness

A modular, model-independent Python SDK for building and executing AI agents.

> **Status:** Early development — v0.7.0 Observability implementation completed; final documentation and example verification in progress.

## Overview

Agent Runtime & Harness is a reusable Python SDK that provides the core infrastructure for building AI agents.

It brings together model communication, context construction, tool execution, agent orchestration, session persistence, and optional execution observability through modular components with clearly defined interfaces.

The SDK is designed to be reusable across different applications rather than tied to a particular assistant, user interface, model provider, or storage backend.

## Project Goals

- Provide a reusable Python SDK for building AI agents.
- Support multiple model providers through a common interface.
- Provide a flexible tool registration and execution system.
- Construct model-ready context and manage token budgets.
- Coordinate bounded agent execution.
- Persist conversation sessions and messages.
- Provide execution events, tracing, and metrics through an optional observability layer.
- Support external tools through MCP.
- Provide foundations for controlled execution, workflows, and multi-agent systems.

## Implemented Components

| Component | Responsibility | Status |
|---|---|---|
| Context Engine | Normalized messages, context construction, and token budgeting | Implemented |
| Model Layer | Provider-independent model contracts and adapters | Implemented |
| Tool Engine | Tool registration, validation, and execution | Implemented |
| Agent Runtime | Bounded model and tool orchestration | Implemented |
| Memory & Persistence | Session storage, message history, and long-term memory records | Implemented |
| Observability | Runtime events, identifiers, metric contracts, recorders, and execution summaries | Implemented |
| Security & Sandbox | Permission policies, approval workflows, and controlled sandbox execution | Implemented |
| MCP Integration | External MCP-compatible tool integration | Planned |
| Workflow Engine | Multi-step workflow execution | Planned |
| Multi-Agent | Agent coordination and delegation | Planned |

The status describes the current implementation, not just the existence of an interface or design document.

## Architecture

The SDK follows a modular architecture within a single installable Python package.

Each component owns a specific responsibility and communicates through explicit interfaces. The Agent Runtime coordinates execution without taking ownership of provider communication, tool implementation, context construction, or persistence.

See:

- [Architecture](docs/architecture.md)
- [SDK Foundation](docs/sdk-foundation.md)
- [Component Documentation](docs/README.md)

## Supported Model Providers

Initial provider adapters:

- Ollama
- llama.cpp

The Model Layer uses normalized contracts so additional providers can be integrated without changing the Agent Runtime.


## Observability

The SDK provides optional runtime observability through structured events and an event recorder interface.

The initial implementation includes:

- Run and model/tool lifecycle events.
- Run, step, event, and tool-call identifiers.
- In-memory and console event recorders.
- Custom recorder support.
- Model and tool metric contracts.
- Runtime execution summaries.

Observability works independently of the selected model provider and does not require an external telemetry backend.

See [Observability Documentation](docs/components/observability.md) and [Observability Examples](docs/examples/observability.md) for details.

## Security & Sandbox

The SDK provides optional tool permission enforcement and controlled command execution.

The initial implementation includes:

- Rule-based permission policies with default-deny behavior.
- Approval-required tool execution.
- Security context propagation through Agent Runtime.
- Bubblewrap sandboxing on supported Linux environments.
- OCI container sandboxing through Docker or Podman.
- Sandbox backend discovery, readiness checks, and capability reporting.
- Filesystem, network, and environment validation.

Sandbox guarantees and resource-limit support depend on the selected backend and host environment.

See [Sandbox Security Boundaries](docs/security/sandbox-boundaries.md) for implementation details and limitations.

## Technology Stack

- Python 3.14+
- HTTPX
- JSON Schema validation
- SQLite through Python's standard library
- pytest
- pytest-asyncio
- Ruff
- uv

The core dependency set is intentionally small. Additional dependencies will be introduced when a component has a clear requirement for them.

## Installation

The SDK is currently under development and is not yet published.

For local development:

```bash
git clone https://github.com/agent-runtime-harness/agent-runtime-harness.git
cd agent-runtime-harness

uv sync
```

## Usage

The SDK provides component-level APIs. The following is an illustrative example of the current Runtime integration; it assumes a running Ollama server and the required model are available.

```python
import asyncio

from agent_runtime.context import (
    ApproximateTokenCounter,
    ContextBuilder,
    Message,
    MessageRole,
)
from agent_runtime.models import ModelRegistry, OllamaAdapter
from agent_runtime.runtime import AgentExecutor, AgentRunConfig


async def main() -> None:
    async with OllamaAdapter() as adapter:
        registry = ModelRegistry()
        registry.register(adapter)

        executor = AgentExecutor(
            model_registry=registry,
            context_builder=ContextBuilder(
                ApproximateTokenCounter(),
            ),
        )

        response = await executor.execute(
            AgentRunConfig(
                provider="ollama",
                model="llama3.2:3b",
            ),
            [
                Message(
                    role=MessageRole.USER,
                    content="Explain what an AI agent is.",
                )
            ],
        )

        final_response = response.final_response

        if final_response.message is not None:
            for part in final_response.message.content:
                if hasattr(part, "text"):
                    print(part.text)


if __name__ == "__main__":
    asyncio.run(main())
```

See the [Examples](examples/README.md) for focused examples of each component and complete SDK integration.

## Examples

Examples are organized by component:

| Directory | Demonstrates |
|---|---|
| `examples/context/` | Context construction and token budgeting |
| `examples/models/` | Model generation, concurrency, and streaming |
| `examples/tools/` | Tool registration and execution |
| `examples/runtime/` | Agent execution and tool orchestration |
| `examples/memory/` | Session persistence and memory records |
| `examples/integrated/` | A complete persistent tool-using agent |
| `examples/observability/` | Standalone event recording, custom recorders, run summaries, and runtime integration |
| `examples/security/` | Permission policies, approval workflows, sandbox backends, and backend selection |

Examples that require a model server or a particular model are documented with their prerequisites.

## Development

Install dependencies:

```bash
uv sync
```

Run the complete quality checks:

```bash
uv run python scripts/check.py
```

Format the project:

```bash
uv run python scripts/format.py
```

Run the test suite directly:

```bash
uv run pytest
```

# Documentation

This directory contains the technical documentation for Agent Runtime & Harness.

It describes the SDK architecture, component responsibilities, design decisions, and development roadmap.

## Core Documentation

| Document | Purpose |
|---|---|
| [Architecture](architecture.md) | Overall SDK architecture, component relationships, and execution flow |
| [SDK Foundation](sdk-foundation.md) | Project goals, design principles, and architectural boundaries |
| [Milestones](milestones.md) | Release targets, deliverables, and milestone status |
| [Stages](stages.md) | Implementation stages and development checklists |
| [Architecture Plan](plan/architecture.md) | Planned architectural evolution and future component integration |

## Component Documentation

## Component Documentation

| Document | Purpose |
|---|---|
| [Context Engine](components/context-engine.md) | Messages, context construction, token estimation, and budgeting |
| [Model Layer](components/model-layer.md) | Normalized model contracts, adapters, and provider integration |
| [Tool Engine](components/tool-engine.md) | Tool registration, validation, and execution |
| [Agent Runtime](components/agent-runtime.md) | Agent execution lifecycle, tool orchestration, and session integration |
| [Memory & Persistence](components/memory-persistence.md) | Session storage, message history, and long-term memory records |
| [Observability](components/observability.md) | Runtime events, identifiers, metrics, recorders, and execution summaries |

Observability documentation describes the current v0.7.0 implementation and its limitations.

## Examples

Runnable examples are maintained separately in [`../examples/README.md`](../examples/README.md).

They demonstrate individual component usage and complete SDK integration.

## How to Use These Documents

### Architecture

Read this first to understand how the SDK components interact.

### SDK Foundation

Use this to understand the design principles and boundaries that guide implementation.

### Component Documentation

Read the relevant component document when using or extending an individual module.

### Milestones and Stages

Use milestones to track release progress and stages to follow implementation work.

### Architecture Plan

Use this to understand intended future architecture. Planned capabilities in this document must not be interpreted as implemented functionality.

## Documentation Guidelines

- Keep documentation aligned with the actual implementation.
- Do not describe planned functionality as implemented.
- Update component documentation when public interfaces or responsibilities change.
- Keep implementation details close to the component they describe.
- Avoid duplicating the same technical explanation across multiple documents.
- Link to component documentation instead of copying entire sections.


## Development Roadmap

1. SDK Foundation — completed.
2. Context Engine — completed.
3. Model Layer — completed.
4. Tool Engine — completed.
5. Agent Runtime — completed.
6. Memory & Persistence — completed.
7. Observability — completed.
8. Security & MCP — completed.
9. Workflows & Multi-Agent — completed.
10. SDK Stabilization — planned.

See [Milestones](docs/milestones.md) for release targets and [Stages](docs/stages.md) for implementation details.

## Project Scope

This project focuses on reusable agent infrastructure.

It is not intended to be:

- A personal AI assistant application.
- A frontend or chat application.
- A model training framework.
- A replacement for model inference servers.
- A general-purpose operating system automation tool.

Applications such as personal assistants, research agents, and coding agents can be built using the SDK.

## Contributing

Contributions, discussions, bug reports, and suggestions are welcome.

See [CONTRIBUTING.md](CONTRIBUTING.md) for development guidelines.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.