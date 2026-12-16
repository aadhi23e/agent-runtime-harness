"""llama.cpp model provider adapter."""

from __future__ import annotations

import json
from collections.abc import Mapping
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
        if not base_url.strip():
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

        return self._parse_chat_response(data, request.model)

    async def get_capabilities(self, model: str) -> ModelCapabilities:
        """Check model availability and return adapter capabilities."""

        if not model.strip():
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
            supports_json_mode=True,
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
    def _build_chat_payload(request: ModelRequest) -> dict[str, object]:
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

        finish_reason = LlamaCppAdapter._parse_finish_reason(
            choice.get("finish_reason"),
            has_tool_calls=bool(tool_calls),
        )

        return ModelResponse(
            provider="llama_cpp",
            model=raw_model,
            message=message,
            finish_reason=finish_reason,
            tool_calls=tool_calls,
            usage=usage,
        )

    @staticmethod
    def _parse_tool_calls(raw_tool_calls: object) -> tuple[ToolCall, ...]:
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
                    arguments=cast(Mapping[str, JSONValue], dict(arguments)),
                )
            )

        return tuple(tool_calls)

    @staticmethod
    def _parse_usage(raw_usage: object) -> ModelUsage | None:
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
            if value is not None and (not isinstance(value, int) or value < 0):
                raise ModelResponseError(f"llama.cpp returned an invalid {name} value")

        if input_tokens is None and output_tokens is None and total_tokens is None:
            return None

        return ModelUsage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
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
    def _raise_for_status(response: httpx.Response) -> None:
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
