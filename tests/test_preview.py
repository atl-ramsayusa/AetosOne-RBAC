"""Tests for the answers the panel gives before and after a role is saved."""

import itertools
from typing import Any

import pytest
from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from test_init import entry_fixture  # noqa: F401

from custom_components.aetosone_rbac.const import DATA_RBAC, DOMAIN
from custom_components.aetosone_rbac.policy import ROLE_SCHEMA, compile_role
from custom_components.aetosone_rbac.starters import starters
from testsupport.ha_test import MockConfigEntry, WebSocketGenerator

READ = {"read": True}
CONTROL = {"read": True, "control": True}
ENTITIES = (
    "light.kitchen",
    "light.porch",
    "lock.front",
    "camera.drive",
    "person.sam",
    "switch.pump",
)


@pytest.fixture(name="house")
def house_fixture(hass: HomeAssistant) -> None:
    """Add a few entities: one placed directly, one through its device."""
    kitchen = ar.async_get(hass).async_create("Kitchen")
    porch = ar.async_get(hass).async_create("Porch")
    config_entry = MockConfigEntry(domain="test")
    config_entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=config_entry.entry_id, identifiers={("test", "lock")}
    )
    dr.async_get(hass).async_update_device(device.id, area_id=porch.id)
    registry = er.async_get(hass)
    light = registry.async_get_or_create(
        "light", "test", "1", suggested_object_id="kitchen"
    )
    registry.async_update_entity(light.entity_id, area_id=kitchen.id)
    registry.async_get_or_create(
        "lock", "test", "2", suggested_object_id="front", device_id=device.id
    )
    for entity_id in ENTITIES:
        hass.states.async_set(entity_id, "on")


async def _ask(client: Any, kind: str, **extra: Any) -> dict[str, Any]:
    await client.send_json_auto_id({"type": f"{DOMAIN}/{kind}", **extra})
    return await client.receive_json()


async def test_a_preview_counts_by_area_and_stores_nothing(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    house: None,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """An unsaved edit is judged by the real rules and leaves the role alone."""
    store = hass.data[DATA_RBAC].store
    role = await store.async_create_role(
        {"name": "R", "allow": {"entities": {"all": READ}}}
    )
    before = dict(store.roles[role["id"]])
    total = len(hass.states.async_entity_ids())

    client = await hass_ws_client(hass)
    answer = await _ask(
        client,
        "preview",
        role_id=role["id"],
        changes={
            "allow": {"entities": {"all": READ, "domains": {"light": CONTROL}}},
            "deny": {"entities": {"domains": {"lock": True}}},
        },
    )
    result = answer["result"]

    assert result["totals"] == {"control": 2, "read": total - 3, "none": 1}
    areas = {row["name"]: row for row in result["areas"]}
    assert areas["Kitchen"]["control"] == 1
    # Placed by its device rather than by itself.
    assert areas["Porch"]["none"] == 1
    assert result["areas"][-1]["name"] is None, "what has no area comes last"
    assert [c["entity_id"] for c in result["changes"]["gained"]] == [
        "light.kitchen",
        "light.porch",
    ]
    assert result["changes"]["lost"] == [
        {"entity_id": "lock.front", "from": "read", "to": "none"}
    ]
    assert store.roles[role["id"]] == before


async def test_a_preview_of_a_bad_edit_or_an_unknown_role_is_an_error(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Neither may come back looking like an answer."""
    client = await hass_ws_client(hass)
    assert (await _ask(client, "preview", role_id="nope"))["error"]["code"] == (
        "not_found"
    )
    bad = await _ask(client, "preview", role_id="user", changes={"tiers": 3})
    assert bad["error"]["code"] == "invalid_format"


async def test_an_explanation_names_the_role_and_the_reason(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    house: None,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_user: Any,
) -> None:
    """The person's answer is enforced access; each role says why it gave its own."""
    store = hass.data[DATA_RBAC].store
    denies = await store.async_create_role(
        {
            "name": "Denies",
            "allow": {"entities": {"all": READ}},
            "deny": {"entities": {"domains": {"lock": True}}},
        }
    )
    closed = await store.async_create_role(
        {
            "name": "Elsewhere",
            "allow": {"entities": {"all": CONTROL}},
            # Nobody is linked to this user, so where they are is unknown.
            "location": {"zones": ["zone.home"]},
        }
    )
    await store.async_set_binding(hass_read_only_user.id, [denies["id"], closed["id"]])
    client = await hass_ws_client(hass)

    result = (
        await _ask(
            client, "explain", user_id=hass_read_only_user.id, entity_id="lock.front"
        )
    )["result"]
    assert result["level"] == "none", "a role not in force must not count"
    assert [(r["name"], r["inactive"], r["because"]) for r in result["roles"]] == [
        ("Denies", None, "denied"),
        ("Elsewhere", "location", "allowed"),
    ]

    result = (
        await _ask(
            client, "explain", user_id=hass_read_only_user.id, entity_id="light.porch"
        )
    )["result"]
    assert result["level"] == "read"
    assert result["recording"] is False

    hass.data[DATA_RBAC].recorder.start(denies["id"])
    result = (
        await _ask(
            client, "explain", user_id=hass_read_only_user.id, entity_id="lock.front"
        )
    )["result"]
    assert result["recording"] is True, "a recording outranks the rules"


async def test_the_reason_never_disagrees_with_the_verdict(
    hass: HomeAssistant, entry: MockConfigEntry, house: None
) -> None:
    """`why` repeats the order `check` decides in, so the two are pinned."""
    evaluator = hass.data[DATA_RBAC].evaluator
    granting = {"allowed", "dashboard"}
    bases = ({}, {"all": READ}, {"all": CONTROL})
    exceptions = ({}, {"domains": {"light": READ}}, {"entity_ids": {"lock.front": {}}})
    denials = ({}, {"entities": {"domains": {"lock": True}}})
    boards = ({}, {"dashboards": {"main": "content"}})
    for base, exception, deny, apps in itertools.product(
        bases, exceptions, denials, boards
    ):
        role = ROLE_SCHEMA(
            {
                "id": "x",
                "name": "x",
                "allow": {"entities": {**base, **exception}},
                "deny": deny,
                "apps": apps,
            }
        )
        compiled = compile_role(
            hass, role, evaluator._perm_lookup, lambda _: {"lock.front", "light.porch"}
        )
        for entity_id in ENTITIES:
            for key in (POLICY_READ, POLICY_CONTROL):
                assert compiled.check(entity_id, key) == (
                    compiled.why(entity_id, key) in granting
                ), (role, entity_id, key)


async def test_starters_are_valid_roles_that_keep_their_promise(
    hass: HomeAssistant, entry: MockConfigEntry, house: None
) -> None:
    """Every one says what it leaves out, so that has to be what is enforced."""
    evaluator = hass.data[DATA_RBAC].evaluator
    store = hass.data[DATA_RBAC].store
    seen = {}
    for starter in starters():
        role = await store.async_create_role(starter["role"])
        compiled = evaluator.compile_draft(role)
        assert compiled.tier_max == "user"
        assert not compiled.full_access
        assert not compiled.reaches_settings
        assert compiled.check("light.kitchen", POLICY_CONTROL)
        assert not compiled.check("lock.front", POLICY_READ)
        seen[starter["id"]] = compiled

    for name in ("guest", "child", "helper"):
        assert not seen[name].check("camera.drive", POLICY_READ), name
    assert not seen["guest"].check("switch.pump", POLICY_READ)
    assert seen["child"].check("switch.pump", POLICY_READ)
    assert not seen["child"].check("switch.pump", POLICY_CONTROL)
    assert seen["helper"].schedule["rules"]
    for name in ("child", "tablet"):
        assert seen[name].attribute_rules[0].covers("person.sam"), name
        assert not seen[name].attribute_rules[0].covers("zone.home"), name
