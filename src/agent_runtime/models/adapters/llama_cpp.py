"""llama.cpp model provider adapter."""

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


class LlamaCppAdapter:
    """Communicate with models through the llama.cpp OpenAI-compatible API."""

    provider = "llama_cpp"

    def __init__(
        self,
        base_url: str = "http://localhost:8080",
        timeout: float = 120.0,
        api_key: str | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("base_url must not be empty")

        if timeout <= 0:
            raise ValueError("timeout must be positive")

        headers: dict[str, str] = {}

        if api_key is not None:
            if not api_key.strip():
                raise ValueError("api_key must not be empty")

            headers["Authorization"] = f"Bearer {api_key}"

        self._client = http_client or httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            timeout=timeout,
            headers=headers,
        )
        self._owns_client = http_client is None

    async def generate(self, request: ModelRequest) -> ModelResponse:
        """Generate a non-streaming response through llama.cpp."""

        payload = self._build_chat_payload(request)
        started_at = perf_counter()

        try:
            response = await self._client.post(
                "/v1/chat/completions",
                json=payload,
            )
            self._raise_for_status(response)
            data = response.json()

        except httpx.TimeoutException as exc:
            raise ModelTimeoutError("llama.cpp request timed out") from exc

        except httpx.ConnectError as exc:
            raise ModelConnectionError(
                "Could not connect to the llama.cpp server"
            ) from exc

        except httpx.HTTPError as exc:
            raise ModelConnectionError(f"llama.cpp HTTP request failed: {exc}") from exc

        except ValueError as exc:
            raise ModelResponseError("llama.cpp returned invalid JSON") from exc

        elapsed = perf_counter() - started_at

        return self._parse_chat_response(
            data,
            request.model,
            client_total_duration=elapsed,
        )

    async def get_capabilities(
        self,
        model: str,
    ) -> ModelCapabilities:
        """Check model availability and return adapter capabilities."""

        if not isinstance(model, str) or not model.strip():
            raise ValueError("model must not be empty")

        try:
            response = await self._client.get("/v1/models")
            self._raise_for_status(response)
            data = response.json()

        except httpx.TimeoutException as exc:
            raise ModelTimeoutError(
                "llama.cpp model information request timed out"
            ) from exc

        except httpx.ConnectError as exc:
            raise ModelConnectionError(
                "Could not connect to the llama.cpp server"
            ) from exc

        except httpx.HTTPError as exc:
            raise ModelConnectionError(f"llama.cpp HTTP request failed: {exc}") from exc

        except ValueError as exc:
            raise ModelResponseError(
                "llama.cpp returned invalid model information"
            ) from exc

        if not isinstance(data, dict):
            raise ModelResponseError(
                "llama.cpp model information must be a JSON object"
            )

        raw_models = data.get("data")

        if not isinstance(raw_models, list):
            raise ModelResponseError(
                "llama.cpp model information is missing its data list"
            )

        available_models: set[str] = set()

        for item in raw_models:
            if not isinstance(item, dict):
                raise ModelResponseError("llama.cpp model entry must be a JSON object")

            model_id = item.get("id")

            if isinstance(model_id, str):
                available_models.add(model_id)

        if model not in available_models:
            raise ModelNotFoundError(
                f"Model '{model}' was not found on the llama.cpp server"
            )

        return ModelCapabilities(
            supports_streaming=True,
            supports_tool_calling=True,
            supports_vision=False,
            supports_json_mode=False,
            # The model listing does not reveal the server's reasoning format.
            supports_reasoning=False,
            supports_reasoning_effort=False,
            supports_reasoning_summaries=False,
            supports_reasoning_events=False,
        )

    async def stream(
        self,
        request: ModelRequest,
    ) -> AsyncIterator[ModelStreamEvent]:
        """Stream normalized events through the llama.cpp SSE API."""

        payload = self._build_chat_payload(request)
        payload["stream"] = True
        payload["stream_options"] = {"include_usage": True}

        started_at = perf_counter()
        first_text_at: float | None = None

        usage: ModelUsage | None = None
        finish_reason: object = None
        server_timings: object = None
        reasoning_active = False

        tool_calls_by_index: dict[int, dict[str, object]] = {}
        received_terminal_chunk = False

        try:
            async with self._client.stream(
                "POST",
                "/v1/chat/completions",
                json=payload,
            ) as response:
                self._raise_for_status(response)

                yield ModelStreamEvent(
                    type=StreamEventType.MESSAGE_START,
                )

                async for line in response.aiter_lines():
                    if not line:
                        continue

                    if line.startswith(":"):
                        continue

                    if not line.startswith("data:"):
                        continue

                    raw_data = line[5:].strip()

                    if raw_data == "[DONE]":
                        received_terminal_chunk = True
                        break

                    try:
                        data = json.loads(raw_data)

                    except json.JSONDecodeError as exc:
                        raise ModelResponseError(
                            "llama.cpp returned invalid streaming JSON"
                        ) from exc

                    if not isinstance(data, dict):
                        raise ModelResponseError(
                            "llama.cpp stream chunk must be a JSON object"
                        )

                    raw_usage = data.get("usage")

                    if raw_usage is not None:
                        usage = self._parse_usage(raw_usage)

                    raw_timings = data.get("timings")

                    if raw_timings is not None:
                        server_timings = raw_timings

                    choices = data.get("choices", [])

                    if not isinstance(choices, list):
                        raise ModelResponseError(
                            "llama.cpp stream choices must be a list"
                        )

                    for choice in choices:
                        if not isinstance(choice, dict):
                            raise ModelResponseError(
                                "llama.cpp stream choice must be an object"
                            )

                        delta = choice.get("delta", {})

                        if not isinstance(delta, dict):
                            raise ModelResponseError(
                                "llama.cpp stream delta must be an object"
                            )

                        # Raw reasoning fields may contain private chain-of-thought.
                        # Their presence signals a phase only; contents stay private.
                        raw_reasoning = delta.get("reasoning_content")
                        if raw_reasoning is None:
                            raw_reasoning = delta.get("reasoning")

                        if isinstance(raw_reasoning, str) and raw_reasoning:
                            if not reasoning_active:
                                reasoning_active = True
                                yield ModelStreamEvent(
                                    type=StreamEventType.REASONING_STARTED,
                                )

                        content = delta.get("content")

                        if content is not None:
                            if not isinstance(content, str):
                                raise ModelResponseError(
                                    "llama.cpp stream content must be a string"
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

                        # Only an explicitly designated summary is public.
                        # Raw reasoning_content/reasoning is never a summary.
                        summary = delta.get("reasoning_summary")

                        if isinstance(summary, str) and summary:
                            yield ModelStreamEvent(
                                type=StreamEventType.REASONING_SUMMARY_DELTA,
                                reasoning_summary=summary,
                            )

                        raw_tool_calls = delta.get("tool_calls", [])

                        if not isinstance(raw_tool_calls, list):
                            raise ModelResponseError(
                                "llama.cpp stream tool_calls must be a list"
                            )

                        for raw_call in raw_tool_calls:
                            if not isinstance(raw_call, dict):
                                raise ModelResponseError(
                                    "llama.cpp stream tool call must be an object"
                                )

                            index = raw_call.get("index")

                            if (
                                not isinstance(index, int)
                                or isinstance(index, bool)
                                or index < 0
                            ):
                                raise ModelResponseError(
                                    "llama.cpp tool call requires a valid index"
                                )

                            accumulated = tool_calls_by_index.setdefault(
                                index,
                                {
                                    "id": f"llama_cpp_{uuid4().hex}",
                                    "name": "",
                                    "arguments": "",
                                },
                            )

                            call_id = raw_call.get("id")

                            if isinstance(call_id, str) and call_id:
                                accumulated["id"] = call_id

                            function = raw_call.get("function", {})

                            if not isinstance(function, dict):
                                raise ModelResponseError(
                                    "llama.cpp tool function must be an object"
                                )

                            name = function.get("name")
                            arguments = function.get("arguments")

                            delta_name: str | None = None
                            delta_arguments: str | None = None

                            if isinstance(name, str) and name:
                                accumulated["name"] = str(accumulated["name"]) + name
                                delta_name = name

                            if isinstance(arguments, str) and arguments:
                                current_arguments = accumulated["arguments"]

                                if not isinstance(current_arguments, str):
                                    raise ModelResponseError(
                                        "Invalid accumulated llama.cpp arguments"
                                    )

                                accumulated["arguments"] = current_arguments + arguments
                                delta_arguments = arguments

                            elif isinstance(arguments, Mapping):
                                serialized = json.dumps(dict(arguments))
                                accumulated["arguments"] = serialized
                                delta_arguments = serialized

                            if (
                                delta_name is not None
                                or delta_arguments is not None
                                or call_id is not None
                            ):
                                yield ModelStreamEvent(
                                    type=StreamEventType.TOOL_CALL_DELTA,
                                    tool_call_index=index,
                                    tool_call_id=(str(accumulated["id"])),
                                    tool_name=delta_name,
                                    tool_arguments_delta=delta_arguments,
                                )

                        raw_finish_reason = choice.get("finish_reason")

                        if raw_finish_reason is not None:
                            finish_reason = raw_finish_reason

        except httpx.TimeoutException as exc:
            raise ModelTimeoutError("llama.cpp streaming request timed out") from exc

        except httpx.ConnectError as exc:
            raise ModelConnectionError(
                "Could not connect to the llama.cpp server"
            ) from exc

        except httpx.HTTPError as exc:
            raise ModelConnectionError(
                f"llama.cpp streaming HTTP request failed: {exc}"
            ) from exc

        if not received_terminal_chunk:
            raise ModelResponseError("llama.cpp stream ended without a terminal marker")

        if reasoning_active:
            yield ModelStreamEvent(
                type=StreamEventType.REASONING_ENDED,
            )

        completed_tool_calls: list[ToolCall] = []

        for index, accumulated in sorted(tool_calls_by_index.items()):
            name = accumulated["name"]
            raw_arguments = accumulated["arguments"]

            if not isinstance(name, str) or not name.strip():
                raise ModelResponseError(
                    f"llama.cpp tool call {index} has no valid name"
                )

            if not isinstance(raw_arguments, str):
                raise ModelResponseError("Invalid accumulated llama.cpp tool arguments")

            try:
                arguments = json.loads(raw_arguments or "{}")

            except json.JSONDecodeError as exc:
                raise ModelResponseError(
                    "llama.cpp tool arguments contain invalid JSON"
                ) from exc

            if not isinstance(arguments, Mapping):
                raise ModelResponseError(
                    "llama.cpp tool arguments must be a JSON object"
                )

            call_id = accumulated["id"]

            tool_call = ToolCall(
                id=(
                    call_id
                    if isinstance(call_id, str) and call_id.strip()
                    else f"llama_cpp_{uuid4().hex}"
                ),
                name=name,
                arguments=cast(
                    Mapping[str, JSONValue],
                    dict(arguments),
                ),
            )

            completed_tool_calls.append(tool_call)

            yield ModelStreamEvent(
                type=StreamEventType.TOOL_CALL_COMPLETE,
                tool_call=tool_call,
            )

        if usage is not None:
            yield ModelStreamEvent(
                type=StreamEventType.USAGE,
                usage=usage,
            )

        elapsed = perf_counter() - started_at

        time_to_first_token = (
            first_text_at - started_at if first_text_at is not None else None
        )

        metrics = self._parse_metrics(
            server_timings,
            client_total_duration=elapsed,
            time_to_first_token=time_to_first_token,
        )

        if metrics is None:
            metrics = ModelMetrics(
                time_to_first_token=time_to_first_token,
                total_duration=elapsed,
            )

        yield ModelStreamEvent(
            type=StreamEventType.METRICS,
            metrics=metrics,
        )

        yield ModelStreamEvent(
            type=StreamEventType.MESSAGE_END,
            finish_reason=self._parse_finish_reason(
                finish_reason,
                has_tool_calls=bool(completed_tool_calls),
            ),
        )

    async def aclose(self) -> None:
        """Close the internally managed HTTP client."""

        if self._owns_client:
            await self._client.aclose()

    async def __aenter__(self) -> LlamaCppAdapter:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()

    @staticmethod
    def _build_chat_payload(
        request: ModelRequest,
    ) -> dict[str, object]:
        """Convert a normalized request into OpenAI chat-completion format."""

        messages: list[dict[str, object]] = []

        for message in request.messages:
            role = message.role.value

            if message.role == MessageRole.DEVELOPER:
                role = "system"

            if not all(isinstance(part, TextContent) for part in message.content):
                raise ModelRequestError(
                    "llama.cpp adapter currently supports text content only"
                )

            content = "\n".join(
                part.text for part in message.content if isinstance(part, TextContent)
            )

            normalized_message: dict[str, object] = {
                "role": role,
                "content": content,
            }

            if message.role == MessageRole.TOOL:
                if message.name:
                    normalized_message["name"] = message.name

                if message.tool_call_id:
                    normalized_message["tool_call_id"] = message.tool_call_id

            messages.append(normalized_message)

        payload: dict[str, object] = {
            "model": request.model,
            "messages": messages,
            "stream": False,
        }

        reasoning = request.reasoning

        if (
            reasoning.enabled is not None
            or reasoning.effort is not None
            or reasoning.include_summary
        ):
            raise ModelRequestError(
                "llama.cpp reasoning configuration is server/model-specific and "
                "cannot be set reliably through this adapter. Configure the "
                "server's reasoning format and omit request-level reasoning options."
            )

        generation = request.generation

        if generation.temperature is not None:
            payload["temperature"] = generation.temperature

        if generation.top_p is not None:
            payload["top_p"] = generation.top_p

        if generation.max_output_tokens is not None:
            payload["max_tokens"] = generation.max_output_tokens

        if generation.stop:
            payload["stop"] = list(generation.stop)

        if generation.seed is not None:
            payload["seed"] = generation.seed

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
        *,
        client_total_duration: float | None = None,
    ) -> ModelResponse:
        """Convert an OpenAI-compatible response into a normalized response."""

        if not isinstance(data, dict):
            raise ModelResponseError("llama.cpp response must be a JSON object")

        choices = data.get("choices")

        if not isinstance(choices, list) or not choices:
            raise ModelResponseError("llama.cpp response is missing its choices")

        choice = choices[0]

        if not isinstance(choice, dict):
            raise ModelResponseError("llama.cpp response choice must be a JSON object")

        raw_message = choice.get("message")

        if not isinstance(raw_message, dict):
            raise ModelResponseError(
                "llama.cpp response is missing its assistant message"
            )

        content = raw_message.get("content")

        if content is None:
            content = ""

        if not isinstance(content, str):
            raise ModelResponseError("llama.cpp assistant content must be a string")

        tool_calls = LlamaCppAdapter._parse_tool_calls(
            raw_message.get("tool_calls", [])
        )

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
                "llama.cpp returned neither assistant content nor tool calls"
            )

        raw_model = data.get("model", requested_model)

        if not isinstance(raw_model, str) or not raw_model.strip():
            raise ModelResponseError("llama.cpp returned an invalid model name")

        usage = LlamaCppAdapter._parse_usage(data.get("usage"))

        metrics = LlamaCppAdapter._parse_metrics(
            data.get("timings"),
            client_total_duration=client_total_duration,
        )

        return ModelResponse(
            provider="llama_cpp",
            model=raw_model,
            message=message,
            finish_reason=LlamaCppAdapter._parse_finish_reason(
                choice.get("finish_reason"),
                has_tool_calls=bool(tool_calls),
            ),
            tool_calls=tool_calls,
            usage=usage,
            metrics=metrics,
        )

    @staticmethod
    def _parse_tool_calls(
        raw_tool_calls: object,
    ) -> tuple[ToolCall, ...]:
        """Normalize OpenAI-compatible tool-call objects."""

        if not isinstance(raw_tool_calls, list):
            raise ModelResponseError("llama.cpp tool_calls must be a list")

        tool_calls: list[ToolCall] = []

        for item in raw_tool_calls:
            if not isinstance(item, dict):
                raise ModelResponseError("llama.cpp tool call must be an object")

            function = item.get("function")

            if not isinstance(function, dict):
                raise ModelResponseError(
                    "llama.cpp tool call is missing its function object"
                )

            name = function.get("name")
            raw_arguments = function.get("arguments", {})

            if not isinstance(name, str) or not name.strip():
                raise ModelResponseError(
                    "llama.cpp tool call has an invalid function name"
                )

            if isinstance(raw_arguments, str):
                try:
                    arguments = json.loads(raw_arguments)

                except json.JSONDecodeError as exc:
                    raise ModelResponseError(
                        "llama.cpp tool call arguments contain invalid JSON"
                    ) from exc

            else:
                arguments = raw_arguments

            if not isinstance(arguments, Mapping):
                raise ModelResponseError(
                    "llama.cpp tool call arguments must be a JSON object"
                )

            raw_id = item.get("id")

            call_id = (
                raw_id
                if isinstance(raw_id, str) and raw_id.strip()
                else f"llama_cpp_{uuid4().hex}"
            )

            tool_calls.append(
                ToolCall(
                    id=call_id,
                    name=name,
                    arguments=cast(
                        Mapping[str, JSONValue],
                        dict(arguments),
                    ),
                )
            )

        return tuple(tool_calls)

    @staticmethod
    def _parse_usage(
        raw_usage: object,
    ) -> ModelUsage | None:
        """Normalize OpenAI-compatible token usage."""

        if raw_usage is None:
            return None

        if not isinstance(raw_usage, dict):
            raise ModelResponseError("llama.cpp usage must be a JSON object")

        input_tokens = raw_usage.get("prompt_tokens")
        output_tokens = raw_usage.get("completion_tokens")
        total_tokens = raw_usage.get("total_tokens")

        for name, value in (
            ("prompt_tokens", input_tokens),
            ("completion_tokens", output_tokens),
            ("total_tokens", total_tokens),
        ):
            if value is not None:
                if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                    raise ModelResponseError(
                        f"llama.cpp returned an invalid {name} value"
                    )

        if input_tokens is None and output_tokens is None and total_tokens is None:
            return None

        return ModelUsage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
        )

    @staticmethod
    def _parse_metrics(
        raw_timings: object,
        *,
        client_total_duration: float | None = None,
        time_to_first_token: float | None = None,
    ) -> ModelMetrics | None:
        """Normalize llama.cpp timings and client-observed latency."""

        if raw_timings is not None and not isinstance(raw_timings, dict):
            raise ModelResponseError("llama.cpp timings must be a JSON object")

        timings = raw_timings if isinstance(raw_timings, dict) else {}

        def milliseconds_to_seconds(
            key: str,
        ) -> float | None:
            value = timings.get(key)

            if value is None:
                return None

            if (
                not isinstance(value, (int, float))
                or isinstance(value, bool)
                or value < 0
            ):
                raise ModelResponseError(f"Invalid llama.cpp timing: {key}")

            return float(value) / 1000

        prompt_duration = milliseconds_to_seconds("prompt_ms")
        generation_duration = milliseconds_to_seconds("predicted_ms")

        tokens_per_second = timings.get("predicted_per_second")

        if tokens_per_second is not None:
            if (
                not isinstance(tokens_per_second, (int, float))
                or isinstance(tokens_per_second, bool)
                or tokens_per_second < 0
            ):
                raise ModelResponseError("Invalid llama.cpp predicted_per_second")

            tokens_per_second = float(tokens_per_second)

        total_duration = (
            client_total_duration if client_total_duration is not None else None
        )

        if all(
            value is None
            for value in (
                time_to_first_token,
                total_duration,
                prompt_duration,
                generation_duration,
                tokens_per_second,
            )
        ):
            return None

        return ModelMetrics(
            time_to_first_token=time_to_first_token,
            total_duration=total_duration,
            prompt_eval_duration=prompt_duration,
            generation_duration=generation_duration,
            output_tokens_per_second=tokens_per_second,
        )

    @staticmethod
    def _parse_finish_reason(
        reason: object,
        *,
        has_tool_calls: bool,
    ) -> FinishReason:
        """Normalize OpenAI-compatible completion reasons."""

        if has_tool_calls or reason == "tool_calls":
            return FinishReason.TOOL_CALLS

        if reason == "stop":
            return FinishReason.STOP

        if isinstance(reason, str) and reason in {"length", "max_tokens"}:
            return FinishReason.LENGTH

        if reason == "content_filter":
            return FinishReason.CONTENT_FILTER

        return FinishReason.OTHER

    @staticmethod
    def _raise_for_status(
        response: httpx.Response,
    ) -> None:
        """Translate HTTP errors into normalized SDK errors."""

        if response.status_code == 404:
            raise ModelNotFoundError(
                "Requested llama.cpp model or endpoint was not found"
            )

        if response.status_code in {400, 422}:
            raise ModelRequestError(f"llama.cpp rejected the request: {response.text}")

        if response.status_code >= 500:
            raise ModelConnectionError(
                f"llama.cpp server returned HTTP {response.status_code}"
            )

        try:
            response.raise_for_status()

        except httpx.HTTPStatusError as exc:
            raise ModelError(f"llama.cpp returned HTTP {response.status_code}") from exc
