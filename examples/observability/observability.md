
# Observability examples

Runnable examples are available in `examples/observability/`.

Run commands from the repository root.

## Basic observability without an agent

```bash
uv run python examples/observability/basic_observability.py
```

Demonstrates:
- Creating lifecycle events directly.
- Recording events with `InMemoryEventRecorder`.
- Building a `RunSummary`.

This is useful when integrating observability into an application that does not use `AgentExecutor`.

## Console recorder

```bash
uv run python examples/observability/console_recorder.py
```

Demonstrates:
- Using `ConsoleEventRecorder`.
- Sending structured JSON events through Python logging.

## Custom recorder

```bash
uv run python examples/observability/custom_recorder.py
```

Demonstrates:
- Implementing the `EventRecorder` protocol.
- Collecting events in an application-owned destination.

Use this as a starting point for database, queue, or telemetry integrations.

## Ollama agent integration

Start Ollama and make sure the model is available:

```bash
ollama pull llama3.2:3b
ollama serve
```

Then run:

```bash
uv run python examples/observability/ollama_agent.py
```

Demonstrates:
- Registering an Ollama adapter.
- Injecting a recorder into `AgentExecutor`.
- Observing model and run lifecycle events.
- Building a summary from the recorded events.

## Multiple model providers

```bash
uv run python examples/observability/multiple_providers.py
```

Demonstrates:
- Registering multiple adapters in one `ModelRegistry`.
- Sharing the same recorder and runtime integration across providers.
- Selecting the provider through `AgentRunConfig`.

Configure the providers and model names for the adapters available in your environment.
