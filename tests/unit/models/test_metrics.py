"""Tests for normalized model metrics and usage."""

import pytest

from agent_runtime.models.contracts import CostBreakdown, ModelUsage
from agent_runtime.models.metrics import ModelMetrics


def test_create_model_metrics() -> None:
    metrics = ModelMetrics(
        time_to_first_token=0.5,
        total_duration=3.0,
        load_duration=0.2,
        prompt_eval_duration=0.8,
        generation_duration=2.0,
        output_tokens_per_second=40.0,
    )

    assert metrics.time_to_first_token == 0.5
    assert metrics.total_duration == 3.0
    assert metrics.load_duration == 0.2
    assert metrics.prompt_eval_duration == 0.8
    assert metrics.generation_duration == 2.0
    assert metrics.output_tokens_per_second == 40.0


def test_metrics_allow_unavailable_values() -> None:
    metrics = ModelMetrics()

    assert metrics.time_to_first_token is None
    assert metrics.total_duration is None
    assert metrics.load_duration is None
    assert metrics.prompt_eval_duration is None
    assert metrics.generation_duration is None
    assert metrics.output_tokens_per_second is None


@pytest.mark.parametrize(
    "field",
    [
        "time_to_first_token",
        "total_duration",
        "load_duration",
        "prompt_eval_duration",
        "generation_duration",
        "output_tokens_per_second",
    ],
)
@pytest.mark.parametrize("value", [-1, float("inf"), float("nan")])
def test_metrics_reject_invalid_numeric_values(
    field: str,
    value: float,
) -> None:
    with pytest.raises(ValueError):
        ModelMetrics(**{field: value})


def test_metrics_reject_boolean_numeric_values() -> None:
    with pytest.raises(TypeError, match="time_to_first_token"):
        ModelMetrics(time_to_first_token=True)


def test_create_cost_breakdown() -> None:
    cost = CostBreakdown(
        total_cost=0.001,
        currency="USD",
        input_cost=0.0003,
        output_cost=0.0007,
        is_estimate=True,
    )

    assert cost.total_cost == 0.001
    assert cost.currency == "USD"
    assert cost.input_cost == 0.0003
    assert cost.output_cost == 0.0007
    assert cost.is_estimate is True


def test_cost_breakdown_allows_optional_values() -> None:
    cost = CostBreakdown(
        total_cost=0.001,
        currency="USD",
    )

    assert cost.input_cost is None
    assert cost.cached_input_cost is None
    assert cost.output_cost is None
    assert cost.reasoning_cost is None
    assert cost.is_estimate is True


@pytest.mark.parametrize(
    "field",
    [
        "total_cost",
        "input_cost",
        "cached_input_cost",
        "output_cost",
        "reasoning_cost",
    ],
)
@pytest.mark.parametrize("value", [-1, float("inf"), float("nan")])
def test_cost_breakdown_rejects_invalid_numeric_values(
    field: str,
    value: float,
) -> None:
    kwargs: dict[str, float | str] = {
        "total_cost": 0.001,
        "currency": "USD",
    }
    kwargs[field] = value

    with pytest.raises(ValueError):
        CostBreakdown(**kwargs)


def test_cost_breakdown_rejects_boolean_numeric_values() -> None:
    with pytest.raises(TypeError, match="total_cost"):
        CostBreakdown(
            total_cost=True,
            currency="USD",
        )


def test_cost_breakdown_rejects_empty_currency() -> None:
    with pytest.raises(ValueError, match="currency"):
        CostBreakdown(
            total_cost=0.01,
            currency="   ",
        )


def test_model_usage_supports_optional_usage_details() -> None:
    usage = ModelUsage(
        input_tokens=100,
        output_tokens=50,
        total_tokens=150,
        reasoning_tokens=10,
        cached_input_tokens=20,
    )

    assert usage.is_complete
    assert usage.reasoning_tokens == 10
    assert usage.cached_input_tokens == 20


def test_model_usage_rejects_negative_token_counts() -> None:
    with pytest.raises(ValueError, match="reasoning_tokens"):
        ModelUsage(reasoning_tokens=-1)


def test_model_usage_rejects_boolean_token_counts() -> None:
    with pytest.raises(TypeError, match="input_tokens"):
        ModelUsage(input_tokens=True)
