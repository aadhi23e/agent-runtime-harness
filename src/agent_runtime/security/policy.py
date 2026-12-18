"""Deterministic rule-based permission policy implementation."""

from collections.abc import Sequence
from dataclasses import dataclass

from agent_runtime.security.contracts import (
    PermissionDecision,
    PermissionEffect,
    PermissionRequest,
)


@dataclass(frozen=True, slots=True)
class PermissionRule:
    """A permission rule matching tool names and optional principals.

    A missing selector matches any value. If both selectors are omitted,
    the rule matches every permission request.

    Rules are evaluated in the order supplied to the policy engine.
    """

    policy_id: str
    effect: PermissionEffect
    tool_names: frozenset[str] | None = None
    principal_ids: frozenset[str] | None = None
    reason: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.policy_id, str):
            raise TypeError("policy_id must be a string")

        if not self.policy_id.strip():
            raise ValueError("policy_id must not be empty")

        if not isinstance(self.effect, PermissionEffect):
            raise TypeError("effect must be a PermissionEffect")

        for name in ("tool_names", "principal_ids"):
            values = getattr(self, name)

            if values is None:
                continue

            if isinstance(values, (str, bytes)):
                raise TypeError(f"{name} must be a collection of strings")

            try:
                normalized = frozenset(values)
            except TypeError as exc:
                raise TypeError(
                    f"{name} must be an iterable of strings or None"
                ) from exc

            if not normalized:
                raise ValueError(f"{name} must not be empty when provided")

            if not all(
                isinstance(value, str) and value.strip() for value in normalized
            ):
                raise ValueError(f"{name} must contain non-empty strings")

            object.__setattr__(self, name, normalized)

        if self.reason is not None and not isinstance(self.reason, str):
            raise TypeError("reason must be a string or None")

    def matches(self, request: PermissionRequest) -> bool:
        """Return whether this rule matches a permission request."""

        if self.tool_names is not None:
            if request.tool_name not in self.tool_names:
                return False

        if self.principal_ids is not None:
            if request.principal_id not in self.principal_ids:
                return False

        return True


class RuleBasedPermissionPolicy:
    """Evaluate permission requests using ordered, first-match rules.

    The first matching rule determines the decision. If no rule matches,
    the configured default decision is returned.

    The default effect is DENY so that an incomplete policy does not
    accidentally grant access.
    """

    def __init__(
        self,
        rules: Sequence[PermissionRule] = (),
        *,
        default_effect: PermissionEffect = PermissionEffect.DENY,
        default_reason: str | None = "No permission rule matched.",
        default_policy_id: str = "default",
    ) -> None:
        if isinstance(rules, (str, bytes)):
            raise TypeError("rules must be a sequence of PermissionRule instances")

        normalized_rules = tuple(rules)

        if not all(isinstance(rule, PermissionRule) for rule in normalized_rules):
            raise TypeError("rules must contain PermissionRule instances")

        if not isinstance(default_effect, PermissionEffect):
            raise TypeError("default_effect must be a PermissionEffect")

        if default_reason is not None and not isinstance(default_reason, str):
            raise TypeError("default_reason must be a string or None")

        if not isinstance(default_policy_id, str):
            raise TypeError("default_policy_id must be a string")

        if not default_policy_id.strip():
            raise ValueError("default_policy_id must not be empty")

        self._rules = normalized_rules
        self._default_effect = default_effect
        self._default_reason = default_reason
        self._default_policy_id = default_policy_id

    @property
    def rules(self) -> tuple[PermissionRule, ...]:
        """Return the configured rules in evaluation order."""

        return self._rules

    async def evaluate(
        self,
        request: PermissionRequest,
    ) -> PermissionDecision:
        """Evaluate a permission request using the first matching rule."""

        if not isinstance(request, PermissionRequest):
            raise TypeError("request must be a PermissionRequest")

        for rule in self._rules:
            if rule.matches(request):
                return PermissionDecision(
                    effect=rule.effect,
                    reason=rule.reason,
                    policy_id=rule.policy_id,
                )

        return PermissionDecision(
            effect=self._default_effect,
            reason=self._default_reason,
            policy_id=self._default_policy_id,
        )
