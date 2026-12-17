
# Context Management Engine

The Context Management Engine constructs and manages normalized
conversation context before it is passed to a model provider.

## Responsibilities

- Represent normalized messages and content parts.
- Preserve text, image and file references.
- Estimate token usage.
- Assemble system instructions, developer instructions and messages.
- Enforce configurable input token budgets.
- Remove older messages when the context exceeds its budget.
- Report token-estimation completeness and truncation information.

### Context Engine

Prepares and manages model-ready context from structured information supplied by the runtime or application.

Responsibilities:

- Define normalized message and content structures.
- Assemble model-ready messages.
- Estimate token usage.
- Manage context token budgets.
- Preserve required instructions and recent messages.
- Apply basic message selection and truncation.
- Report context budget status and dropped messages.

Future capabilities:

- Model-assisted summarization.
- Semantic history selection.
- Tool-call-aware history management.
- Provider-specific token counting.

## Context Construction

The ContextBuilder accepts:

- Optional system instructions.
- Optional developer instructions.
- An ordered sequence of normalized messages.
- An optional context budget.

The builder preserves message order and structured content.

## Budget Management

The available input budget is calculated as:

`max_context_tokens - reserved_output_tokens - safety_margin_tokens`

When the estimated context exceeds the available budget, the builder
removes older conversation messages first.

System and developer instructions and the latest conversation message
are protected.

The builder raises ContextBudgetExceededError when the required
context cannot fit.

Messages are removed as complete units. Partial message truncation
and LLM-based summarization are not currently supported.

## Token Estimation

ApproximateTokenCounter uses a configurable character-based heuristic.

It is not an exact model tokenizer.

- Text receives an estimated token count.
- Images may receive a configured estimate.
- File references are not counted because their contents are unknown.
- Message overhead is configurable.

TokenUsage exposes:

- `is_approximate`: whether the counting method is approximate.
- `is_complete`: whether all content parts have an estimate.
- `uncounted_content_parts`: how many content parts were not counted.

A budget result is not confirmed when the estimate is incomplete.

Applications are responsible for displaying appropriate warnings.

## Outside the Current Scope

The Context Engine does not:

- Retrieve documents or memories.
- Extract or process PDF files.
- Store conversation history.
- Call language models.
- Summarize messages using an LLM.
- Convert normalized messages into provider-specific requests.
- Configure application logging or terminal output.

These responsibilities belong to other SDK components or the
application integrating the SDK.
