"""A core action has two names on AetosOne Core, and a rule covers both.

AetosOne Core registers its own actions as `aetosone.restart` and still accepts
the name the upstream core uses. A role that denies one of them must not be
beaten by calling the other.
"""

from typing import Any

import pytest
from homeassistant.auth.permissions.const import (
    CAT_ENTITIES,
    POLICY_CONTROL,
    POLICY_READ,
    SUBCAT_ALL,
)
from homeassistant.auth.permissions.models import PermissionLookup
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

from custom_components.aetosone_rbac.catalog import Catalog
from custom_components.aetosone_rbac.const import CORE_SERVICE_DOMAINS, TIER_ADMIN
from custom_components.aetosone_rbac.decide import (
    KIND_HTTP,
    KIND_WS,
    REASON_RESOURCE,
    REASON_TIER,
    Decider,
)
from custom_components.aetosone_rbac.filters import REGISTRY
from custom_components.aetosone_rbac.policy import Permissions, compile_role

EVERYTHING = {CAT_ENTITIES: {SUBCAT_ALL: {POLICY_READ: True, POLICY_CONTROL: True}}}


@pytest.fixture
async def decider(hass: HomeAssistant) -> Decider:
    """Return a decider for a core whose own actions are registered."""
    await async_setup_component(hass, "homeassistant", {})
    await async_setup_component(hass, "api", {})
    await async_setup_component(hass, "websocket_api", {})
    await hass.async_block_till_done()
    catalog = Catalog(hass)
    catalog.rebuild()
    return Decider(hass, catalog, REGISTRY)


def _permissions(hass: HomeAssistant, **role: Any) -> Permissions:
    """Compile one role that may control everything, plus the given blocks."""
    lookup = PermissionLookup(er.async_get(hass), dr.async_get(hass))
    stored = {"id": "r", "name": "r", "allow": EVERYTHING, **role}
    return Permissions(roles=[compile_role(hass, stored, lookup)])


def _restart(domain: str) -> dict[str, Any]:
    return {"type": "call_service", "domain": domain, "service": "restart"}


@pytest.mark.parametrize("called", CORE_SERVICE_DOMAINS)
@pytest.mark.parametrize("denied", CORE_SERVICE_DOMAINS)
async def test_denying_one_name_denies_the_other(
    hass: HomeAssistant, decider: Decider, denied: str, called: str
) -> None:
    """An administrator's role with restart taken out cannot use either name."""
    permissions = _permissions(
        hass, tiers={"max": TIER_ADMIN, "deny": [f"{denied}.restart"]}
    )
    over_ws = decider.decide(permissions, KIND_WS, "call_service", _restart(called))
    path = f"/api/services/{called}/restart"
    over_rest = decider.decide(permissions, KIND_HTTP, f"POST {path}", {})

    for decision in (over_ws, over_rest):
        assert decision.allowed is False
        assert decision.reason == REASON_TIER
        # Refused for the action, not for `call_service` as a whole.
        assert f"{called}.restart" in decision.detail


@pytest.mark.parametrize("called", CORE_SERVICE_DOMAINS)
@pytest.mark.parametrize("allowed", CORE_SERVICE_DOMAINS)
async def test_allowing_one_name_allows_the_other(
    hass: HomeAssistant, decider: Decider, allowed: str, called: str
) -> None:
    """Existing roles keep working whichever name the client sends."""
    permissions = _permissions(hass, tiers={"allow": [f"{allowed}.restart"]})
    assert decider.decide(
        permissions, KIND_WS, "call_service", _restart(called)
    ).allowed


@pytest.mark.parametrize("called", CORE_SERVICE_DOMAINS)
async def test_restart_is_administrative_by_either_name(
    hass: HomeAssistant, decider: Decider, called: str
) -> None:
    """The marking is read from the registry, whichever name it is under."""
    assert decider._catalog.service_is_admin_only(called, "restart") is True
    decision = decider.decide(
        _permissions(hass), KIND_WS, "call_service", _restart(called)
    )
    assert decision.reason == REASON_TIER
    assert f"{called}.restart" in decision.detail


@pytest.mark.parametrize("called", CORE_SERVICE_DOMAINS)
@pytest.mark.parametrize("denied", CORE_SERVICE_DOMAINS)
async def test_denying_the_domain_denies_both_names(
    hass: HomeAssistant, decider: Decider, denied: str, called: str
) -> None:
    """A non-administrative action answers to the domain rule for both names."""
    for domain in CORE_SERVICE_DOMAINS:
        hass.services.async_register(domain, "harmless", lambda call: None)
    permissions = _permissions(hass, deny={CAT_ENTITIES: {"domains": {denied: True}}})
    decision = decider.decide(
        permissions,
        KIND_WS,
        "call_service",
        {"type": "call_service", "domain": called, "service": "harmless"},
    )
    assert decision.allowed is False
    assert decision.reason == REASON_RESOURCE
