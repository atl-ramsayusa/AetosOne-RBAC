"""Turning roles on and off from the tab, and staying reachable in recovery mode."""

import socket
from collections.abc import AsyncGenerator
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.setup import async_setup_component

from custom_components.aetosone_rbac import (
    async_setup,
    async_setup_entry,
    async_unload_entry,
)
from custom_components.aetosone_rbac.const import (
    CONF_BIND_ADDRESS,
    CONF_MANAGE_HTTP,
    CONF_PROXY_PORT,
    CONF_RESTORE_ON_REMOVAL,
    CONF_UPSTREAM_HOST,
    CONF_UPSTREAM_PORT,
    DATA_PREVIOUS_HTTP,
    DATA_RBAC,
    DOMAIN,
)
from testsupport.ha_test import MockConfigEntry, WebSocketGenerator

MODULE = "custom_components.aetosone_rbac"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(name="ready")
async def ready_fixture(
    hass: HomeAssistant, socket_enabled: None
) -> AsyncGenerator[HomeAssistant]:
    """Return an instance with the integration loaded and roles off."""
    for domain in ("http", "websocket_api", "config"):
        await async_setup_component(hass, domain, {"http": {}})
    assert await async_setup(hass, {})
    await hass.async_block_till_done()
    yield hass
    for entry in hass.config_entries.async_entries(DOMAIN):
        if DATA_RBAC in hass.data:
            await async_unload_entry(hass, entry)


async def _ask(ws: Any, command: str) -> dict[str, Any]:
    await ws.send_json_auto_id({"type": f"{DOMAIN}/{command}"})
    return await ws.receive_json()


def _entry(hass: HomeAssistant, **data: Any) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_PROXY_PORT: _free_port(),
            CONF_BIND_ADDRESS: "127.0.0.1",
            CONF_UPSTREAM_HOST: "127.0.0.1",
            CONF_UPSTREAM_PORT: 8124,
            CONF_MANAGE_HTTP: True,
            **data,
        },
    )
    entry.add_to_hass(hass)
    return entry


async def test_the_page_can_ask_while_roles_are_off(
    ready: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """A new system has the tab, and no config entry behind it."""
    reply = await _ask(await hass_ws_client(ready), "status")
    assert reply["success"]
    assert not reply["result"]["enabled"]
    assert not reply["result"]["loaded"]
    assert not reply["result"]["enforcing"]
    assert "/aetosone-rbac-panel.js?v=" in reply["result"]["module_url"]


@pytest.mark.parametrize("command", ["status", "enable", "disable"])
async def test_only_an_admin_can_switch(
    ready: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
    command: str,
) -> None:
    """Anyone else could give themselves back what a role took away."""
    ws = await hass_ws_client(ready, hass_read_only_access_token)
    reply = await _ask(ws, command)
    assert not reply["success"]
    assert reply["error"]["code"] == "unauthorized"


async def test_turning_on_creates_the_entry_with_the_move(
    ready: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """One press is enough: nothing is left to fill in."""
    ws = await hass_ws_client(ready)
    with (
        patch(f"{MODULE}.http_config.async_can_manage", return_value=True),
        patch.object(ready.config_entries, "async_setup", return_value=True),
    ):
        assert (await _ask(ws, "enable"))["success"]
    (entry,) = ready.config_entries.async_entries(DOMAIN)
    assert entry.data[CONF_MANAGE_HTTP]
    assert entry.data[CONF_PROXY_PORT] != entry.data[CONF_UPSTREAM_PORT]


async def test_turning_on_says_why_it_cannot(
    ready: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """An instance with its own certificate can't have anything in front."""
    ws = await hass_ws_client(ready)
    with patch(f"{MODULE}.http_config.terminates_tls", return_value=True):
        reply = await _ask(ws, "enable")
    assert reply["error"]["code"] == "failed"
    assert "certificate" in reply["error"]["message"]
    assert not ready.config_entries.async_entries(DOMAIN)


async def test_turning_off_always_restores_the_network(
    ready: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Even when the entry failed to set up, or says to leave the network alone."""
    restarts: list[ServiceCall] = []
    ready.services.async_register("homeassistant", "restart", restarts.append)
    _entry(
        ready,
        **{
            DATA_PREVIOUS_HTTP: {"server_port": 8123},
            CONF_RESTORE_ON_REMOVAL: False,
        },
    )
    ws = await hass_ws_client(ready)
    with (
        patch(f"{MODULE}.http_config.async_current", return_value={}),
        patch(f"{MODULE}.http_config.async_restore") as restore,
    ):
        assert (await _ask(ws, "disable"))["success"]
        await ready.async_block_till_done()
    assert restore.await_count == 1
    assert len(restarts) == 1
    assert not ready.config_entries.async_entries(DOMAIN)


@pytest.mark.parametrize("aligned", [True, False])
async def test_recovery_mode_serves_only_after_the_move(
    hass: HomeAssistant, socket_enabled: None, aligned: bool
) -> None:
    """Recovery mode sets up no entries, and nobody could reach it otherwise."""
    for domain in ("http", "websocket_api"):
        await async_setup_component(hass, domain, {"http": {}})
    entry = _entry(hass)
    hass.config.recovery_mode = True
    restarts: list[ServiceCall] = []
    hass.services.async_register("homeassistant", "restart", restarts.append)
    with (
        patch(f"{MODULE}.http_config.is_aligned", return_value=aligned),
        patch(f"{MODULE}.http_config.async_promote"),
    ):
        assert await async_setup(hass, {})
        await hass.async_block_till_done()
        assert (DATA_RBAC in hass.data) is aligned
        if aligned:
            assert hass.data[DATA_RBAC].proxy is not None
            await async_unload_entry(hass, entry)
    assert not restarts


async def test_a_built_in_copy_adds_no_sidebar_page(ready: HomeAssistant) -> None:
    """AetosOne's own frontend has the tab, so a second place would be a leftover."""
    entry = _entry(ready, **{CONF_MANAGE_HTTP: False})
    with (
        patch(f"{MODULE}.panel_custom.async_register_panel") as register,
        patch("homeassistant.loader.Integration.is_built_in", new=True),
    ):
        assert await async_setup_entry(ready, entry)
    register.assert_not_called()
