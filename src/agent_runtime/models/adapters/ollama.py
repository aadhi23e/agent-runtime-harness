"""Ollama model provider adapter."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Mapping
from time import perf_counter
from typing import cast
from uuid import uuid4

import httpx

from agent_runtime.context import Message, MessageRole, TextContent
from agent_runtime.models.capabilities import ModelCapabilities
from agent_runtime.models.contracts import (
    FinishReason,
    JSONValue,
    ModelRequest,
    ModelResponse,
    ModelUsage,
    ToolCall,
)
from agent_runtime.models.errors import (
    ModelConnectionError,
    ModelError,
    ModelNotFoundError,
    ModelRequestError,
    ModelResponseError,
    ModelTimeoutError,
)
from agent_runtime.models.metrics import ModelMetrics
from agent_runtime.models.streaming import (
    ModelStreamEvent,
    StreamEventType,
)


class OllamaAdapter:
    """Communicate with models through the Ollama HTTP API."""

    provider = "ollama"

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        timeout: float = 120.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("base_url must not be empty")

        if timeout <= 0:
            raise ValueError("timeout must be positive")

        self._client = http_client or httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            timeout=timeout,
        )
        self._owns_client = http_client is None

    async def generate(self, request: ModelRequest) -> ModelResponse:
        """Generate a non-streaming response through Ollama."""

        payload = self._build_chat_payload(request)

        try:
            response = await self._client.post("/api/chat", json=payload)
            self._raise_for_status(response)
            data = response.json()

        except httpx.TimeoutException as exc:
            raise ModelTimeoutError("Ollama request timed out") from exc

        except httpx.ConnectError as exc:
            raise ModelConnectionError(
                "Could not connect to the Ollama server"
            ) from exc

        except httpx.HTTPError as exc:
            raise ModelConnectionError(f"Ollama HTTP request failed: {exc}") from exc

        except ValueError as exc:
            raise ModelResponseError("Ollama returned invalid JSON") from exc

        return self._parse_chat_response(data, request.model)

    async def get_capabilities(self, model: str) -> ModelCapabilities:
        """Retrieve model capabilities from Ollama."""

        if not isinstance(model, str) or not model.strip():
            raise ValueError("model must not be empty")

        try:
            response = await self._client.post(
                "/api/show",
                json={"model": model},
            )
            self._raise_for_status(response)
            data = response.json()

        except httpx.TimeoutException as exc:
            raise ModelTimeoutError(
                "Ollama model information request timed out"
            ) from exc

        except httpx.ConnectError as exc:
            raise ModelConnectionError(
                "Could not connect to the Ollama server"
            ) from exc

        except httpx.HTTPError as exc:
            raise ModelConnectionError(f"Ollama HTTP request failed: {exc}") from exc

        except ValueError as exc:
            raise ModelResponseError(
                "Ollama returned invalid model information"
            ) from exc

        if not isinstance(data, dict):
            raise ModelResponseError("Ollama model information must be a JSON object")

        raw_capabilities = data.get("capabilities", [])

        if not isinstance(raw_capabilities, list):
            raise ModelResponseError("Ollama model capabilities must be a list")

        capabilities = {item for item in raw_capabilities if isinstance(item, str)}

        supports_reasoning = "thinking" in capabilities

        return ModelCapabilities(
            supports_streaming=True,
            supports_tool_calling="tools" in capabilities,
            supports_vision="vision" in capabilities,
            # JSON mode is not currently mapped by this adapter's request builder.
            supports_json_mode=False,
            supports_reasoning=supports_reasoning,
            supports_reasoning_effort=supports_reasoning,
            supports_reasoning_summaries=False,
            supports_reasoning_events=supports_reasoning,
            context_window_tokens=self._extract_context_window(data),
        )

    async def stream(
        self,
        request: ModelRequest,
    ) -> AsyncIterator[ModelStreamEvent]:
        """Stream normalized generation events through Ollama."""

        payload = self._build_chat_payload(request)
        payload["stream"] = True

        tool_calls_by_index: dict[int, dict[str, object]] = {}

        usage: ModelUsage | None = None
        metrics: ModelMetrics | None = None
        done_reason: object = None

        has_tool_calls = False
        received_terminal_chunk = False
        reasoning_active = False

        started_at = perf_counter()
        first_text_at: float | None = None

        try:
            async with self._client.stream(
                "POST",
                "/api/chat",
                json=payload,
            ) as response:
                self._raise_for_status(response)

                yield ModelStreamEvent(
                    type=StreamEventType.MESSAGE_START,
                )

                async for line in response.aiter_lines():
                    if not line.strip():
                        continue

                    try:
                        data = json.loads(line)

                    except json.JSONDecodeError as exc:
                        raise ModelResponseError(
                            "Ollama returned invalid streaming JSON"
                        ) from exc

                    if not isinstance(data, dict):
                        raise ModelResponseError(
                            "Ollama stream chunk must be a JSON object"
                        )

                    raw_message = data.get("message", {})

                    if not isinstance(raw_message, dict):
                        raise ModelResponseError(
                            "Ollama stream message must be a JSON object"
                        )

                    # Ollama's `thinking` field is private reasoning content.
                    # Use its presence only to signal the phase; never expose it.
                    raw_thinking = raw_message.get("thinking")

                    if isinstance(raw_thinking, str) and raw_thinking:
                        if not reasoning_active:
                            reasoning_active = True
                            yield ModelStreamEvent(
                                type=StreamEventType.REASONING_STARTED,
                            )

                    content = raw_message.get("content", "")

                    if not isinstance(content, str):
                        raise ModelResponseError(
                            "Ollama stream content must be a string"
                        )

                    if content:
                        if reasoning_active:
                            reasoning_active = False
                            yield ModelStreamEvent(
                                type=StreamEventType.REASONING_ENDED,
                            )

                        if first_text_at is None:
                            first_text_at = perf_counter()

                        yield ModelStreamEvent(
                            type=StreamEventType.TEXT_DELTA,
                            text=content,
                        )

                    # Only an explicitly designated provider summary is public.
                    # Raw `thinking` is deliberately never mapped to this event.
                    reasoning_summary = raw_message.get("reasoning_summary")

                    if isinstance(reasoning_summary, str) and reasoning_summary:
                        yield ModelStreamEvent(
                            type=StreamEventType.REASONING_SUMMARY_DELTA,
                            reasoning_summary=reasoning_summary,
                        )

                    raw_tool_calls = raw_message.get("tool_calls", [])

                    if not isinstance(raw_tool_calls, list):
                        raise ModelResponseError(
                            "Ollama stream tool_calls must be a list"
                        )

                    for index, raw_call in enumerate(raw_tool_calls):
                        if not isinstance(raw_call, dict):
                            raise ModelResponseError(
                                "Ollama stream tool call must be an object"
                            )

                        function = raw_call.get("function")

                        if not isinstance(function, dict):
                            raise ModelResponseError(
                                "Ollama stream tool call is missing its function"
                            )

                        accumulated = tool_calls_by_index.setdefault(
                            index,
                            {
                                "id": f"ollama_{uuid4().hex}",
                                "name": "",
                                "arguments": {},
                            },
                        )

                        name = function.get("name")
                        arguments = function.get("arguments", {})

                        delta_name: str | None = None
                        delta_arguments: str | None = None

                        if isinstance(name, str) and name:
                            accumulated["name"] = name
                            delta_name = name

                        if isinstance(arguments, Mapping):
                            current_arguments = accumulated["arguments"]

                            if not isinstance(current_arguments, dict):
                                raise ModelResponseError(
                                    "Invalid accumulated Ollama tool arguments"
                                )

                            current_arguments.update(arguments)
                            delta_arguments = json.dumps(dict(arguments))

                        elif isinstance(arguments, str) and arguments:
                            current_arguments = accumulated["arguments"]

                            if not isinstance(current_arguments, str):
                                current_arguments = ""

                            accumulated["arguments"] = current_arguments + arguments
                            delta_arguments = arguments

                        elif arguments not in ({}, None):
                            raise ModelResponseError(
                                "Ollama tool arguments must be an object or JSON string"
                            )

                        has_tool_calls = True

                        if delta_name is not None or delta_arguments is not None:
                            call_id = accumulated["id"]

                            yield ModelStreamEvent(
                                type=StreamEventType.TOOL_CALL_DELTA,
                                tool_call_index=index,
                                tool_call_id=(
                                    call_id if isinstance(call_id, str) else None
                                ),
                                tool_name=delta_name,
                                tool_arguments_delta=delta_arguments,
                            )

                    if data.get("done") is True:
                        received_terminal_chunk = True

                        if reasoning_active:
                            reasoning_active = False
                            yield ModelStreamEvent(
                                type=StreamEventType.REASONING_ENDED,
                            )

                        usage = self._parse_usage(data)
                        done_reason = data.get("done_reason")

                        time_to_first_token = (
                            first_text_at - started_at
                            if first_text_at is not None
                            else None
                        )

                        metrics = self._parse_metrics(
                            data,
                            time_to_first_token=time_to_first_token,
                        )

        except httpx.TimeoutException as exc:
            raise ModelTimeoutError("Ollama streaming request timed out") from exc

        except httpx.ConnectError as exc:
            raise ModelConnectionError(
                "Could not connect to the Ollama server"
            ) from exc

        except httpx.HTTPError as exc:
            raise ModelConnectionError(
                f"Ollama streaming HTTP request failed: {exc}"
            ) from exc

        if not received_terminal_chunk:
            raise ModelResponseError("Ollama stream ended without a terminal chunk")

        for index, accumulated in tool_calls_by_index.items():
            name = accumulated["name"]
            arguments = accumulated["arguments"]
            call_id = accumulated["id"]

            if not isinstance(name, str) or not name.strip():
                raise ModelResponseError(
                    f"Ollama stream tool call {index} has no valid name"
                )

            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)

                except json.JSONDecodeError as exc:
                    raise ModelResponseError(
                        "Ollama stream tool arguments contain invalid JSON"
                    ) from exc

            if not isinstance(arguments, Mapping):
                raise ModelResponseError(
                    "Ollama stream tool arguments must be a JSON object"
                )

            tool_call = ToolCall(
                id=(
                    call_id
                    if isinstance(call_id, str) and call_id.strip()
                    else f"ollama_{uuid4().hex}"
                ),
                name=name,
                arguments=cast(
                    Mapping[str, JSONValue],
                    dict(arguments),
                ),
            )

            yield ModelStreamEvent(
                type=StreamEventType.TOOL_CALL_COMPLETE,
                tool_call=tool_call,
            )

        if usage is not None:
            yield ModelStreamEvent(
                type=StreamEventType.USAGE,
                usage=usage,
            )

        if metrics is not None:
            yield ModelStreamEvent(
                type=StreamEventType.METRICS,
                metrics=metrics,
            )

        yield ModelStreamEvent(
            type=StreamEventType.MESSAGE_END,
            finish_reason=self._parse_finish_reason(
                done_reason,
                has_tool_calls=has_tool_calls,
            ),
        )

    async def aclose(self) -> None:
        """Close the internally managed HTTP client."""

        if self._owns_client:
            await self._client.aclose()

    async def __aenter__(self) -> OllamaAdapter:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()

    @staticmethod
    def _build_chat_payload(
        request: ModelRequest,
    ) -> dict[str, object]:
        """Convert a normalized request into Ollama's chat format."""

        messages: list[dict[str, object]] = []

        for message in request.messages:
            role = message.role.value

            if message.role == MessageRole.DEVELOPER:
                role = "system"

            if not all(isinstance(part, TextContent) for part in message.content):
                raise ModelRequestError(
                    "Ollama adapter currently supports text content only"
                )

            content = "\n".join(
                part.text for part in message.content if isinstance(part, TextContent)
            )

            normalized_message: dict[str, object] = {
                "role": role,
                "content": content,
            }

            if message.role == MessageRole.TOOL and message.name:
                normalized_message["tool_name"] = message.name

            if message.tool_calls:
                normalized_message["tool_calls"] = [
                    {
                        "type": "function",
                        "function": {
                            "name": call["name"],
                            "arguments": dict(call["arguments"]),
                        },
                    }
                    for call in message.tool_calls
                ]

            messages.append(normalized_message)

        payload: dict[str, object] = {
            "model": request.model,
            "messages": messages,
            "stream": False,
        }

        options: dict[str, object] = {}
        generation = request.generation

        if generation.temperature is not None:
            options["temperature"] = generation.temperature

        if generation.top_p is not None:
            options["top_p"] = generation.top_p

        if generation.max_output_tokens is not None:
            options["num_predict"] = generation.max_output_tokens

        if generation.stop:
            options["stop"] = list(generation.stop)

        if generation.seed is not None:
            options["seed"] = generation.seed

        if options:
            payload["options"] = options

        reasoning = request.reasoning

        if reasoning.include_summary:
            raise ModelRequestError(
                "Ollama does not provide a supported reasoning-summary option"
            )

        if reasoning.enabled is not None:
            if reasoning.enabled:
                payload["think"] = reasoning.effort or True
            else:
                payload["think"] = False
        elif reasoning.effort is not None:
            payload["think"] = reasoning.effort

        if request.tools:
            payload["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": dict(tool.parameters_schema),
                    },
                }
                for tool in request.tools
            ]

        return payload

    @staticmethod
    def _parse_chat_response(
        data: object,
        requested_model: str,
    ) -> ModelResponse:
        """Convert an Ollama chat response into a normalized response."""

        if not isinstance(data, dict):
            raise ModelResponseError("Ollama response must be a JSON object")

        raw_message = data.get("message")

        if not isinstance(raw_message, dict):
            raise ModelResponseError("Ollama response is missing its message object")

        content = raw_message.get("content", "")

        if not isinstance(content, str):
            raise ModelResponseError("Ollama assistant content must be a string")

        tool_calls = OllamaAdapter._parse_tool_calls(raw_message.get("tool_calls", []))

        message = (
            Message(
                role=MessageRole.ASSISTANT,
                content=content,
            )
            if content.strip()
            else None
        )

        if message is None and not tool_calls:
            raise ModelResponseError(
                "Ollama returned neither assistant content nor tool calls"
            )

        raw_model = data.get("model", requested_model)

        if not isinstance(raw_model, str) or not raw_model.strip():
            raise ModelResponseError("Ollama returned an invalid model name")

        return ModelResponse(
            provider="ollama",
            model=raw_model,
            message=message,
            finish_reason=OllamaAdapter._parse_finish_reason(
                data.get("done_reason"),
                has_tool_calls=bool(tool_calls),
            ),
            tool_calls=tool_calls,
            usage=OllamaAdapter._parse_usage(data),
            metrics=OllamaAdapter._parse_metrics(data),
        )

    @staticmethod
    def _parse_tool_calls(
        raw_tool_calls: object,
    ) -> tuple[ToolCall, ...]:
        """Normalize Ollama tool-call objects."""

        if not isinstance(raw_tool_calls, list):
            raise ModelResponseError("Ollama tool_calls must be a list")

        tool_calls: list[ToolCall] = []

        for item in raw_tool_calls:
            if not isinstance(item, dict):
                raise ModelResponseError("Ollama tool call must be an object")

            function = item.get("function")

            if not isinstance(function, dict):
                raise ModelResponseError(
                    "Ollama tool call is missing its function object"
                )

            name = function.get("name")
            arguments = function.get("arguments", {})

            if not isinstance(name, str) or not name.strip():
                raise ModelResponseError(
                    "Ollama tool call has an invalid function name"
                )

            if not isinstance(arguments, Mapping):
                raise ModelResponseError("Ollama tool call arguments must be an object")

            tool_calls.append(
                ToolCall(
                    id=f"ollama_{uuid4().hex}",
                    name=name,
                    arguments=cast(
                        Mapping[str, JSONValue],
                        dict(arguments),
                    ),
                )
            )

        return tuple(tool_calls)

    @staticmethod
    def _parse_usage(data: dict[str, object]) -> ModelUsage | None:
        """Normalize token usage reported by Ollama."""

        input_tokens = data.get("prompt_eval_count")
        output_tokens = data.get("eval_count")

        for name, value in (
            ("prompt_eval_count", input_tokens),
            ("eval_count", output_tokens),
        ):
            if value is not None:
                if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                    raise ModelResponseError(f"Invalid Ollama token count: {name}")

        if input_tokens is None and output_tokens is None:
            return None

        total_tokens = (
            input_tokens + output_tokens
            if input_tokens is not None and output_tokens is not None
            else None
        )

        return ModelUsage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
        )

    @staticmethod
    def _parse_metrics(
        data: dict[str, object],
        *,
        time_to_first_token: float | None = None,
    ) -> ModelMetrics | None:
        """Normalize performance metrics reported by Ollama."""

        def duration_seconds(key: str) -> float | None:
            value = data.get(key)

            if value is None:
                return None

            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ModelResponseError(f"Invalid Ollama metric: {key}")

            return value / 1_000_000_000

        total_duration = duration_seconds("total_duration")
        load_duration = duration_seconds("load_duration")
        prompt_eval_duration = duration_seconds("prompt_eval_duration")
        generation_duration = duration_seconds("eval_duration")

        output_tokens = data.get("eval_count")

        if output_tokens is not None:
            if (
                not isinstance(output_tokens, int)
                or isinstance(output_tokens, bool)
                or output_tokens < 0
            ):
                raise ModelResponseError("Invalid Ollama output token count")

        tokens_per_second = None

        if (
            output_tokens is not None
            and output_tokens > 0
            and generation_duration is not None
            and generation_duration > 0
        ):
            tokens_per_second = output_tokens / generation_duration

        if all(
            value is None
            for value in (
                time_to_first_token,
                total_duration,
                load_duration,
                prompt_eval_duration,
                generation_duration,
                tokens_per_second,
            )
        ):
            return None

        return ModelMetrics(
            time_to_first_token=time_to_first_token,
            total_duration=total_duration,
            load_duration=load_duration,
            prompt_eval_duration=prompt_eval_duration,
            generation_duration=generation_duration,
            output_tokens_per_second=tokens_per_second,
        )

    @staticmethod
    def _parse_finish_reason(
        reason: object,
        *,
        has_tool_calls: bool,
    ) -> FinishReason:
        """Normalize Ollama completion reasons."""

        if has_tool_calls:
            return FinishReason.TOOL_CALLS

        if reason == "stop":
            return FinishReason.STOP

        if isinstance(reason, str) and reason in {"length", "max_tokens"}:
            return FinishReason.LENGTH

        if reason == "content_filter":
            return FinishReason.CONTENT_FILTER

        return FinishReason.OTHER

    @staticmethod
    def _extract_context_window(
        data: dict[str, object],
    ) -> int | None:
        """Find a context length in Ollama model metadata."""

        model_info = data.get("model_info")

        if not isinstance(model_info, dict):
            return None

        for key, value in model_info.items():
            if (
                isinstance(key, str)
                and key.endswith(".context_length")
                and isinstance(value, int)
                and not isinstance(value, bool)
                and value > 0
            ):
                return value

        return None

    @staticmethod
    def _raise_for_status(
        response: httpx.Response,
    ) -> None:
        """Translate Ollama HTTP errors into normalized SDK errors."""

        if response.status_code == 404:
            raise ModelNotFoundError("Requested Ollama model was not found")

        if response.status_code in {400, 422}:
            raise ModelRequestError(f"Ollama rejected the request: {response.text}")

        if response.status_code >= 500:
            raise ModelConnectionError(
                f"Ollama server returned HTTP {response.status_code}"
            )

        try:
            response.raise_for_status()

        except httpx.HTTPStatusError as exc:
            raise ModelError(f"Ollama returned HTTP {response.status_code}") from exc
