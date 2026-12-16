## [0.2.0] - 2026-12-16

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

### Notes

- Token counting is approximate.
- Model-specific tokenizers are not yet implemented.
- Image and file content may have uncounted token costs.
- LLM-based summarization and partial message truncation are not supported.