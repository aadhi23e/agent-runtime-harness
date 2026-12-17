## [0.5.0] - 2026-12-17

### Added

- Normalized conversation message and content representations.
- Text, image and file content references.
- Token counting interface and approximate token counter.
- Token usage reporting and estimate completeness information.
- Context construction with system and developer instructions.
- Configurable input token budgets.
- Output token reservation and safety margins.
- Oldest-first message removal when the estimated budget is exceeded.
- Context Engine unit and integration tests.
- Context Engine documentation.
- Tool registration and retrieval through `ToolRegistry`.
- Reusable tool contracts using the Model Layer's `ToolDefinition` and `ToolCall`.
- JSON Schema validation for tool definitions and invocation arguments.
- Synchronous and asynchronous tool execution.
- Normalized `ToolExecutionResult` outcomes.
- Configurable execution timeouts and output-size limits.
- Tool execution error handling and validation tests.
- Tool Engine integration tests and component documentation.

- Agent run configuration through `AgentRunConfig`.
- Bounded agent execution through `AgentExecutor`.
- Model provider resolution through `ModelRegistry`.
- Context Engine integration.
- Model request and response orchestration.
- Model-native tool-call orchestration.
- Sequential execution of multiple tool calls.
- Assistant tool-call history and tool-result integration.
- Configurable model-step and cumulative tool-call limits.
- Runtime exception hierarchy and failure handling.
- Agent Runtime unit and integration tests.
- Ollama tool-using agent example.
- Agent Runtime component documentation.

### Improved

- Runtime input and configuration validation.
- Model and Tool Engine integration error handling.
- Execution limit enforcement.
- Public API exports and documentation.

### Notes

- Token counting is approximate.
- Model-specific tokenizers are not yet implemented.
- Image and file content may have uncounted token costs.
- LLM-based summarization and partial message truncation are not supported.

- Agent execution currently uses a non-streaming `execute()` interface.
- Tool calls are executed sequentially.
- Tool execution isolation is not yet provided.
- Context token estimation remains approximate.
- Memory, persistence, dedicated observability, security, MCP, workflows, and multi-agent orchestration are planned for later releases.
