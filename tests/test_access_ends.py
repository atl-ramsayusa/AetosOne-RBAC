"""Tests for access that ends by itself."""

from datetime import UTC, datetime
from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.core import HomeAssistant
from test_init import entry_fixture  # noqa: F401

from custom_components.aetosone_rbac.const import (
    DATA_RBAC,
    DOMAIN,
    ROLE_USER,
    STORAGE_KEY,
)
from custom_components.aetosone_rbac.store import RbacStore
from testsupport.ha_test import MockConfigEntry, WebSocketGenerator

NOON = "2026-08-26 12:00:00"
END = datetime(2026, 8, 26, 18, tzinfo=UTC)


@pytest.fixture(name="clock")
async def clock_fixture(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> FrozenDateTimeFactory:
    """Start at noon in a home that keeps UTC."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(NOON)
    return freezer


def _reads(hass: HomeAssistant, user: Any) -> bool:
    permissions = hass.data[DATA_RBAC].evaluator.async_permissions(user)
    return permissions.check_entity("light.a", POLICY_READ)


async def test_access_stops_at_the_end_and_not_before(
    clock: FrozenDateTimeFactory,
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_read_only_user: Any,
) -> None:
    """On the same evaluator, which is what an open connection keeps asking."""
    store = hass.data[DATA_RBAC].store
    await store.async_set_binding(hass_read_only_user.id, [ROLE_USER], END)

    clock.move_to("2026-08-26 17:59:59")
    assert _reads(hass, hass_read_only_user) is True
    clock.move_to("2026-08-26 18:00:00")
    assert _reads(hass, hass_read_only_user) is False


@pytest.mark.parametrize("moment", [NOON, "2026-08-27 09:00:00"])
async def test_deleting_the_role_does_not_let_the_guest_back_in(
    clock: FrozenDateTimeFactory,
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_admin_user: Any,
    moment: str,
) -> None:
    """Without the end, an unbound user has the access of their group."""
    store = hass.data[DATA_RBAC].store
    hass_admin_user.is_owner = False
    role = await store.async_create_role({"name": "Guest"})
    await store.async_set_binding(hass_admin_user.id, [role["id"]], END)
    clock.move_to(moment)
    await store.async_delete_role(role["id"])
    assert _reads(hass, hass_admin_user) is False

    # Taking every role away on purpose is a different thing.
    await store.async_set_binding(hass_admin_user.id, [])
    assert _reads(hass, hass_admin_user) is True


async def test_the_owner_never_ends(
    clock: FrozenDateTimeFactory,
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_owner_user: Any,
) -> None:
    """The way back in stays open whatever is stored."""
    store = hass.data[DATA_RBAC].store
    await store.async_set_binding(hass_owner_user.id, [ROLE_USER], END)
    clock.move_to("2026-08-27 09:00:00")
    assert _reads(hass, hass_owner_user) is True


async def test_an_end_survives_a_restart_and_an_unreadable_one_counts_as_passed(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Losing the date may only ever take access away."""
    store = RbacStore(hass)
    await store.async_load()
    await store.async_set_binding("guest", [ROLE_USER], END)
    again = RbacStore(hass)
    await again.async_load()
    assert again.access_ends == {"guest": END}

    for bad in ("soon", None, "2026-08-26 18:00:00"):
        hass_storage[STORAGE_KEY]["data"]["access_ends"]["guest"] = bad
        broken = RbacStore(hass)
        await broken.async_load()
        assert broken.access_ends["guest"] < datetime(1970, 1, 1, tzinfo=UTC), bad


async def test_a_caller_that_does_not_know_about_ends_keeps_them(
    hass: HomeAssistant,
) -> None:
    """A page from before this must not make a guest permanent."""
    store = RbacStore(hass)
    await store.async_load()
    await store.async_set_binding("guest", [ROLE_USER], END)
    await store.async_set_binding("guest", ["read_only"])
    assert store.access_ends == {"guest": END}
    await store.async_set_binding("guest", ["read_only"], None)
    assert store.access_ends == {}


async def test_the_api_reads_the_clock_of_the_home(
    clock: FrozenDateTimeFactory,
    hass: HomeAssistant,
    entry: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_user: Any,
) -> None:
    """What was typed comes back as typed, and a passed date is refused."""
    await hass.config.async_set_time_zone("Asia/Kolkata")
    store = hass.data[DATA_RBAC].store
    client = await hass_ws_client(hass)
    user_id = hass_read_only_user.id

    async def ask(kind: str, **extra: Any) -> dict[str, Any]:
        await client.send_json_auto_id({"type": f"{DOMAIN}/{kind}", **extra})
        return await client.receive_json()

    async def bind(ends: str) -> dict[str, Any]:
        return await ask(
            "bindings/set", user_id=user_id, role_ids=[ROLE_USER], ends=ends
        )

    # Noon in UTC is 17:30 there.
    for bad in ("soon", "2026-08-26 17:00:00"):
        assert (await bind(bad))["error"]["code"] == "invalid_format"
    assert user_id not in store.bindings

    assert (await bind("2026-08-26 23:30:00"))["success"]
    assert store.access_ends[user_id] == END

    clock.move_to("2026-08-26 19:00:00")
    listed = (await ask("bindings/list"))["result"]
    row = next(item for item in listed if item["user_id"] == user_id)
    assert (row["ends"], row["ended"]) == ("2026-08-26 23:30:00", True)
    # Changing the roles of someone whose access has ended is still possible.
    assert (await bind("2026-08-26 23:30:00"))["success"]

    answer = (await ask("explain", user_id=user_id, entity_id="light.a"))["result"]
    assert answer["level"] == "none"
    assert answer["assigned"] is True
    assert answer["roles"][0]["inactive"] == "ended"
