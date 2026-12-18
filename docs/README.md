
# Documentation

This directory contains the technical documentation for Agent Runtime & Harness.

The documentation describes the SDK architecture, design decisions, development roadmap, and implementation stages.

## Documents

| Document | Purpose |
|---|---|
| [Architecture](architecture.md) | Explains the overall SDK architecture, components, and their relationships. |
| [SDK Foundation](sdk-foundation.md) | Defines the SDK's goals, boundaries, design principles, and public API expectations. |
| [Milestones](milestones.md) | Describes planned versions and the main deliverables for each release. |
| [Stages](stages.md) | Describes the development stages and implementation checklist. |
| [MCP Integration](components/mcp.md) | Explains MCP transports, connection lifecycle, remote tool discovery, registration, execution, and security integration. |

## How to Use These Documents

### Architecture

Read this to understand how the SDK is structured and how its components communicate.

### SDK Foundation

Read this to understand what the SDK is intended to provide, what it will not provide, and the design principles guiding implementation.

### Milestones

Use this to track release progress and understand what each planned version should deliver.

### Stages

Use this as the development checklist. It describes what we need to design, implement, test, and document.

## Documentation Guidelines

- Keep documentation aligned with the actual implementation.
- Do not describe planned functionality as implemented.
- Update relevant documentation when architecture or public interfaces change.
- Keep implementation details close to the component they describe.
- Avoid duplicating information across documents.

- [Tool Execution Engine](components/tool-engine.md)
- [Workflows](components/workflows.md) — Sequential workflow execution,
  shared context, step results, and failure handling.
- [Multi-Agent Orchestration](components/multi-agent.md) — Agent registration,
  task delegation, and coordinated execution.