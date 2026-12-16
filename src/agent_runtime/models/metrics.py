"""Normalized model generation performance metrics."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True, slots=True)
class ModelMetrics:
    """Performance measurements for one model generation.

    All duration values are expressed in seconds.
    output_tokens_per_second is a generation throughput measurement.

    These are measurements, not billing information.
    """

    time_to_first_token: float | None = None
    total_duration: float | None = None
    load_duration: float | None = None
    prompt_eval_duration: float | None = None
    generation_duration: float | None = None

    output_tokens_per_second: float | None = None

    def __post_init__(self) -> None:
        numeric_fields = (
            "time_to_first_token",
            "total_duration",
            "load_duration",
            "prompt_eval_duration",
            "generation_duration",
            "output_tokens_per_second",
        )

        for name in numeric_fields:
            value = getattr(self, name)

            if value is None:
                continue

            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise TypeError(f"{name} must be a number or None")

            if not isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and non-negative")
