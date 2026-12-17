# Model Layer

## 1. Overview

The Model Layer provides a provider-independent interface for communicating with language models.

It hides provider-specific request formats and response structures behind normalized contracts and adapter implementations.

The Agent Runtime uses this layer to execute model requests without depending directly on Ollama, llama.cpp, or another provider.

The initial implementation focuses on local inference through:

- Ollama
- llama.cpp server

The architecture allows additional providers to be added without changing the Runtime or application-facing interfaces.

## 2. Responsibilities

The Model Layer owns:

- Normalized model request and response contracts.
- Provider adapter interfaces.
- Provider registration and lookup.
- Model capability definitions.
- Streaming response contracts and events.
- Usage and execution metrics.
- Provider-specific request and response translation.
- Provider communication and error normalization.

The Model Layer does not own:

- Agent execution loops.
- Context construction and compaction.
- Tool selection or tool execution.
- Session persistence or long-term memory.
- Application-level conversation management.
- Workflow or multi-agent orchestration.

These responsibilities belong to other SDK components.

## 3. Architecture

```mermaid
flowchart TB
    APP[Application / Agent Runtime]
    REG[Model Registry]
    PROTOCOL[Model Adapter Protocol]
    CONTRACTS[Normalized Contracts]

    APP --> REG
    APP --> CONTRACTS
    REG --> PROTOCOL

    PROTOCOL --> OLLAMA[Ollama Adapter]
    PROTOCOL --> LLAMA[llama.cpp Adapter]

    OLLAMA --> OS[Ollama Server]
    LLAMA --> LS[llama.cpp Server]

    OLLAMA --> RESPONSE[Normalized Responses]
    LLAMA --> RESPONSE
    RESPONSE --> APP
```

## 4. Core Components

### 4.1 Model Contracts

Model contracts define the provider-independent data exchanged between the application and adapters.

The normalized request represents the input to a model, including the messages and supported generation parameters.

The normalized response represents the result, including generated content, finish reason, usage information, and any normalized tool calls supported by the contract.

The purpose is to prevent provider-specific response formats from leaking into the Runtime.

### 4.2 Model Adapter Protocol

The adapter protocol defines the operations a provider implementation must support.

Each adapter is responsible for:

1. Accepting normalized requests.
2. Translating requests into provider-specific formats.
3. Communicating with the provider.
4. Translating provider responses into normalized contracts.
5. Normalizing provider errors.
6. Supporting streaming where implemented.

Provider-specific behavior stays inside the adapter.

### 4.3 Model Registry

The Model Registry manages registered model adapters and provides a consistent lookup mechanism.

The Runtime uses the registry to resolve the appropriate adapter instead of importing provider implementations directly.

This keeps provider selection separate from execution orchestration.

### 4.4 Model Capabilities

Capabilities describe the functionality supported by a model or adapter.

They provide a way for callers to inspect supported behavior rather than assuming every provider supports every feature.

Capabilities may include functionality such as streaming, tool calling, and other model features represented by the SDK contracts.

Capability declarations should reflect actual adapter support.

### 4.5 Streaming

Streaming allows generated output to be consumed incrementally instead of waiting for the complete response.

The SDK normalizes provider streaming output into its streaming event contracts.

The application can consume these events without depending on the underlying provider's event format.

Provider support and the exact events emitted may vary.

### 4.6 Metrics and Usage

The Model Layer exposes normalized execution metrics and usage information where the provider makes them available.

This information can be used by the Runtime and future Observability component to inspect model execution.

Provider-reported usage should be distinguished from estimated or unavailable usage.

## 5. Provider Adapters

### Ollama Adapter

The Ollama adapter communicates with an Ollama server through its HTTP API.

It translates normalized requests into Ollama-compatible requests and normalizes responses.

Requirements:

- A running Ollama server.
- A model pulled and available locally.
- A reachable Ollama API endpoint.

Example model:

```bash
ollama pull llama3.2:3b
ollama serve
```

### llama.cpp Adapter

The llama.cpp adapter communicates with a running llama.cpp server.

It provides a normalized interface over the server's model-generation API.

Requirements:

- A running llama.cpp server.
- A loaded model.
- A reachable server endpoint.

The adapter is responsible for translating requests and responses between the SDK contracts and the server API.

## 6. Request Lifecycle

A typical non-streaming request follows this sequence:

1. The application creates a normalized model request.
2. The application resolves an adapter through the Model Registry.
3. The adapter translates the request into the provider's format.
4. The adapter sends the request to the provider.
5. The provider generates a response.
6. The adapter normalizes the provider response.
7. The application receives a normalized model response.

Streaming follows the same initial flow but yields normalized events as generation progresses.

## 7. Error Handling

Provider-specific errors should not leak unnecessarily into the Runtime.

Adapters normalize communication and provider failures into the SDK's model error contracts.

Callers should be able to distinguish model execution failures from unrelated application errors.

Applications should still handle provider availability, timeouts, invalid requests, and unsupported capabilities.

## 8. Integration with Other Components

| Component | Relationship |
|---|---|
| Context Engine | Supplies normalized messages and context information for model requests. |
| Tool Engine | Provides tool definitions and execution results that may be passed through model requests. |
| Agent Runtime | Coordinates model execution and decides when to invoke the model. |
| Memory | Supplies persisted conversation history to the Runtime, which may then construct model context. |
| Observability | Can consume model execution metrics and runtime events. |

The Model Layer does not directly manage these components. It provides the model communication interface used by the Runtime and applications.

## 9. Current Limitations

The current implementation is intentionally focused on a small set of local inference providers.

The following should not be assumed unless explicitly implemented and tested:

- Identical feature support across all providers.
- Identical streaming event behavior across providers.
- Exact token usage from every provider.
- Automatic model discovery across arbitrary providers.
- Automatic retry or fallback between providers.
- Production-grade distributed inference management.

Additional providers and capabilities can be introduced through new adapters while preserving the normalized contracts.

## 10. Design Principles

- Keep provider-specific code inside adapters.
- Keep contracts independent of provider implementations.
- Avoid provider-specific logic in the Agent Runtime.
- Represent capabilities explicitly.
- Normalize errors and responses.
- Support streaming through common event contracts.
- Add providers only when their behavior can be tested against the shared contracts.

The Model Layer is the SDK's boundary between agent execution and model inference.
