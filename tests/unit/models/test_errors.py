"""Tests for normalized model errors."""

import pytest

from agent_runtime.models import (
    ModelConnectionError,
    ModelError,
    ModelNotFoundError,
    ModelRequestError,
    ModelResponseError,
    ModelTimeoutError,
)


@pytest.mark.parametrize(
    "error_type",
    [
        ModelConnectionError,
        ModelNotFoundError,
        ModelRequestError,
        ModelResponseError,
        ModelTimeoutError,
    ],
)
def test_provider_errors_inherit_from_model_error(
    error_type: type[ModelError],
) -> None:
    error = error_type("Provider error")

    assert isinstance(error, ModelError)
    assert str(error) == "Provider error"


def test_model_error_can_be_raised_directly() -> None:
    with pytest.raises(ModelError, match="Model failure"):
        raise ModelError("Model failure")
