## [0.4.0] - 2026-12-17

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

### Notes

- Token counting is approximate.
- Model-specific tokenizers are not yet implemented.
- Image and file content may have uncounted token costs.
- LLM-based summarization and partial message truncation are not supported.