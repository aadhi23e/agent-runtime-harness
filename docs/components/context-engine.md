# Context Management Engine

The Context Management Engine constructs and manages normalized conversation context before it is passed to a model provider.

It is independent of model providers and persistence implementations. The runtime or application supplies the information that needs to be considered; the Context Engine prepares that information for model requests.

## Responsibilities

- Represent normalized messages and content parts.
- Preserve text, image, and file references.
- Estimate token usage through a token-counter interface.
- Assemble system instructions, developer instructions, and messages.
- Enforce configurable input token budgets.
- Remove older conversation messages when context exceeds its budget.
- Report token-estimation completeness and truncation information.

## Context construction

`ContextBuilder` accepts:

- Optional system instructions.
- Optional developer instructions.
- An ordered sequence of normalized messages.
- An optional context budget.

The builder preserves message order and structured content while assembling the context.

## Budget management

The available input budget is calculated as:

`max_context_tokens - reserved_output_tokens - safety_margin_tokens`

When the estimated context exceeds the available budget, the builder removes older conversation messages first.

System and developer instructions and the latest conversation message are protected.

The builder raises `ContextBudgetExceededError` when the required context cannot fit.

Messages are removed as complete units. Partial message truncation and model-assisted summarization are not currently supported.

## Token estimation

`ApproximateTokenCounter` uses a configurable character-based heuristic. It is not an exact model tokenizer.

- Text receives an estimated token count.
- Images may receive a configured estimate.
- File references are not counted when their contents are unknown.
- Message overhead is configurable.

`TokenUsage` exposes:

- `is_approximate`: whether the counting method is approximate.
- `is_complete`: whether all content parts have an estimate.
- `uncounted_content_parts`: how many content parts were not counted.

A budget result is not confirmed when the estimate is incomplete. Applications should communicate this limitation rather than treating an incomplete estimate as an exact token count.

## Component boundaries

| Component | Responsibility |
|---|---|
| Context Engine | Construct model-ready context and manage context budgets |
| Agent Runtime | Supply conversation information and coordinate execution |
| Memory | Persist and retrieve session or memory records |
| Model Layer | Convert normalized requests into provider-specific operations |

The Context Engine does not access the database, retrieve documents, call language models, or perform application logging.

## Current limitations

- Token estimation is approximate unless a more accurate counter is supplied.
- File references do not imply that file contents have been extracted.
- Images and files are represented as content references; this component does not process their contents.
- Message truncation removes complete older messages.
- Model-assisted summarization and semantic history selection are not implemented.

Potential future capabilities include provider-specific token counting, tool-call-aware history management, semantic history selection, and model-assisted summarization.