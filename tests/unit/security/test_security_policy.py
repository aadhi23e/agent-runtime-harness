"""Tests for the rule-based permission policy."""

import pytest

from agent_runtime.security import (
    PermissionDecision,
    PermissionEffect,
    PermissionRequest,
    PermissionRule,
    RuleBasedPermissionPolicy,
)


@pytest.fixture
def request_for_search() -> PermissionRequest:
    return PermissionRequest(
        tool_name="search",
        tool_call_id="call-1",
        principal_id="user-1",
        run_id="run-1",
        arguments={"query": "example"},
    )


@pytest.mark.asyncio
async def test_matching_rule_allows_request(
    request_for_search: PermissionRequest,
) -> None:
    policy = RuleBasedPermissionPolicy(
        [
            PermissionRule(
                policy_id="search-allow",
                effect=PermissionEffect.ALLOW,
                tool_names={"search"},
                principal_ids={"user-1"},
                reason="Search is permitted.",
            )
        ]
    )

    decision = await policy.evaluate(request_for_search)

    assert decision == PermissionDecision(
        effect=PermissionEffect.ALLOW,
        reason="Search is permitted.",
        policy_id="search-allow",
    )


@pytest.mark.asyncio
async def test_matching_rule_denies_request(
    request_for_search: PermissionRequest,
) -> None:
    policy = RuleBasedPermissionPolicy(
        [
            PermissionRule(
                policy_id="search-deny",
                effect=PermissionEffect.DENY,
                tool_names={"search"},
            )
        ]
    )

    decision = await policy.evaluate(request_for_search)

    assert decision.effect is PermissionEffect.DENY
    assert decision.policy_id == "search-deny"


@pytest.mark.asyncio
async def test_matching_rule_can_require_approval(
    request_for_search: PermissionRequest,
) -> None:
    policy = RuleBasedPermissionPolicy(
        [
            PermissionRule(
                policy_id="approval-required",
                effect=PermissionEffect.REQUIRE_APPROVAL,
                tool_names={"search"},
            )
        ]
    )

    decision = await policy.evaluate(request_for_search)

    assert decision.effect is PermissionEffect.REQUIRE_APPROVAL


@pytest.mark.asyncio
async def test_first_matching_rule_wins(
    request_for_search: PermissionRequest,
) -> None:
    policy = RuleBasedPermissionPolicy(
        [
            PermissionRule(
                policy_id="first",
                effect=PermissionEffect.DENY,
                tool_names={"search"},
            ),
            PermissionRule(
                policy_id="second",
                effect=PermissionEffect.ALLOW,
                tool_names={"search"},
            ),
        ]
    )

    decision = await policy.evaluate(request_for_search)

    assert decision.effect is PermissionEffect.DENY
    assert decision.policy_id == "first"


@pytest.mark.asyncio
async def test_non_matching_tool_uses_default_deny(
    request_for_search: PermissionRequest,
) -> None:
    policy = RuleBasedPermissionPolicy(
        [
            PermissionRule(
                policy_id="file-read",
                effect=PermissionEffect.ALLOW,
                tool_names={"read_file"},
            )
        ]
    )

    decision = await policy.evaluate(request_for_search)

    assert decision.effect is PermissionEffect.DENY
    assert decision.policy_id == "default"
    assert decision.reason == "No permission rule matched."


@pytest.mark.asyncio
async def test_non_matching_principal_uses_default_deny(
    request_for_search: PermissionRequest,
) -> None:
    policy = RuleBasedPermissionPolicy(
        [
            PermissionRule(
                policy_id="trusted-user",
                effect=PermissionEffect.ALLOW,
                tool_names={"search"},
                principal_ids={"admin"},
            )
        ]
    )

    decision = await policy.evaluate(request_for_search)

    assert decision.effect is PermissionEffect.DENY


@pytest.mark.asyncio
async def test_missing_principal_does_not_match_specific_principal_rule() -> None:
    request = PermissionRequest(
        tool_name="search",
        tool_call_id="call-2",
    )
    policy = RuleBasedPermissionPolicy(
        [
            PermissionRule(
                policy_id="user-only",
                effect=PermissionEffect.ALLOW,
                principal_ids={"user-1"},
            )
        ]
    )

    decision = await policy.evaluate(request)

    assert decision.effect is PermissionEffect.DENY


@pytest.mark.asyncio
async def test_omitted_selectors_match_any_request(
    request_for_search: PermissionRequest,
) -> None:
    policy = RuleBasedPermissionPolicy(
        [
            PermissionRule(
                policy_id="global-deny",
                effect=PermissionEffect.DENY,
            )
        ]
    )

    decision = await policy.evaluate(request_for_search)

    assert decision.effect is PermissionEffect.DENY
    assert decision.policy_id == "global-deny"


@pytest.mark.asyncio
async def test_custom_default_decision_is_used(
    request_for_search: PermissionRequest,
) -> None:
    policy = RuleBasedPermissionPolicy(
        default_effect=PermissionEffect.REQUIRE_APPROVAL,
        default_reason="Unmatched requests require approval.",
        default_policy_id="approval-fallback",
    )

    decision = await policy.evaluate(request_for_search)

    assert decision.effect is PermissionEffect.REQUIRE_APPROVAL
    assert decision.reason == "Unmatched requests require approval."
    assert decision.policy_id == "approval-fallback"


def test_rule_normalizes_tool_names_to_frozenset() -> None:
    rule = PermissionRule(
        policy_id="search",
        effect=PermissionEffect.ALLOW,
        tool_names={"search", "lookup"},
    )

    assert rule.tool_names == frozenset({"search", "lookup"})


def test_rule_rejects_empty_tool_names() -> None:
    with pytest.raises(ValueError, match="tool_names must not be empty"):
        PermissionRule(
            policy_id="invalid",
            effect=PermissionEffect.ALLOW,
            tool_names=set(),
        )


def test_rule_rejects_string_as_tool_name_collection() -> None:
    with pytest.raises(TypeError, match="collection of strings"):
        PermissionRule(
            policy_id="invalid",
            effect=PermissionEffect.ALLOW,
            tool_names="search",  # type: ignore[arg-type]
        )


def test_rule_rejects_empty_policy_id() -> None:
    with pytest.raises(ValueError, match="policy_id must not be empty"):
        PermissionRule(
            policy_id=" ",
            effect=PermissionEffect.ALLOW,
        )


def test_policy_rejects_invalid_rules() -> None:
    with pytest.raises(TypeError, match="PermissionRule"):
        RuleBasedPermissionPolicy(["not-a-rule"])  # type: ignore[list-item]


@pytest.mark.asyncio
async def test_policy_rejects_invalid_request() -> None:
    policy = RuleBasedPermissionPolicy()

    with pytest.raises(TypeError, match="PermissionRequest"):
        await policy.evaluate("not-a-request")  # type: ignore[arg-type]
